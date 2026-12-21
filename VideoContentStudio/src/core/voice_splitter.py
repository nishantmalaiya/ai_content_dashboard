"""Real voice split: split speakers from the audio track, not from question words.

Steps:
1. Extract a 16 kHz mono WAV from the media file WITHOUT loudness normalization.
   (The normalized WAV raises quiet background sounds to speech level.)
2. Find speech pieces with ffmpeg silencedetect.
3. Drop quiet pieces: anything more than 12 dB below the loud speech level.
4. Measure the pitch (F0) of each piece with numpy autocorrelation.
5. Cluster the pitches into 1 or 2 voices. Two voices need a clear pitch gap.
6. Transcribe each piece with Google Speech Recognition (same engine as the app).
7. Join pieces of the same voice into turns and add role labels when the words
   clearly show which voice asks questions and which voice answers.
"""
from __future__ import annotations

import re
import subprocess
import tempfile
import wave
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Optional

import numpy as np

from src.core.speaker_detector import (
    INTERVIEWER_LABEL,
    QUESTIONER_LABEL,
    classify_text_role,
)

SAMPLE_RATE = 16000
SILENCE_DB = -35
SILENCE_MIN_SEC = 0.35
MIN_SEG_SEC = 0.30
LOUDNESS_MARGIN_DB = 12.0
MIN_VOICE_RATIO = 1.22
MIN_SEPARATION = 2.0
VOICE_1 = "Voice 1"
VOICE_2 = "Voice 2"


def locale_for_language(language_code: Optional[str]) -> Optional[str]:
    """Pick a Google speech locale from the detected language code (None = probe)."""
    if not language_code:
        return None
    from src.core.speech_recognizer import LANG_LOCALE_MAP
    code = language_code.lower()
    if code in ("hinglish", "hi-latn"):
        return "en-IN"
    return LANG_LOCALE_MAP.get(code)


def _ffmpeg_exe() -> str:
    try:
        from src.core.video_processor import _get_ffmpeg_exe
        return _get_ffmpeg_exe()
    except Exception:
        return "ffmpeg"


def _load_wav(wav_path: Path) -> tuple[np.ndarray, int]:
    with wave.open(str(wav_path), "rb") as wf:
        rate = wf.getframerate()
        channels = wf.getnchannels()
        raw = wf.readframes(wf.getnframes())
    data = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    if channels > 1:
        data = data.reshape(-1, channels).mean(axis=1)
    return data, rate


def extract_analysis_wav(media_path: str | Path, output_path: str | Path) -> Path:
    """Extract 16 kHz mono WAV with the original volume levels (no dynaudnorm)."""
    cmd = [
        _ffmpeg_exe(), "-y", "-i", str(media_path),
        "-vn", "-acodec", "pcm_s16le", "-ac", "1", "-ar", str(SAMPLE_RATE),
        str(output_path),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    out = Path(output_path)
    if res.returncode != 0 or not out.exists() or out.stat().st_size == 0:
        raise RuntimeError(f"Could not extract analysis audio: {res.stderr[-300:]}")
    return out


def detect_speech_pieces(samples: np.ndarray, rate: int, wav_path: Path) -> list[dict[str, Any]]:
    """Find loud speech pieces; return [{'start','end','rms'}]."""
    cmd = [
        _ffmpeg_exe(), "-hide_banner", "-i", str(wav_path),
        "-af", f"silencedetect=noise={SILENCE_DB}dB:d={SILENCE_MIN_SEC}",
        "-f", "null", "-",
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    starts = [float(x) for x in re.findall(r"silence_start: ([0-9.]+)", res.stderr)]
    ends = [float(x) for x in re.findall(r"silence_end: ([0-9.]+)", res.stderr)]
    duration = len(samples) / float(rate)
    silences = list(zip(starts, ends))

    spans: list[tuple[float, float]] = []
    pos = 0.0
    for s, e in silences:
        if s > pos + 0.02:
            spans.append((pos, s))
        pos = e
    if duration > pos + 0.02:
        spans.append((pos, duration))

    pieces: list[dict[str, Any]] = []
    for s, e in spans:
        if e - s < MIN_SEG_SEC:
            continue
        clip = samples[int(s * rate):int(e * rate)]
        if len(clip) == 0:
            continue
        rms = float(np.sqrt(np.mean(clip * clip)))
        pieces.append({"start": round(s, 2), "end": round(e, 2), "rms": rms})

    if not pieces:
        return []
    loud_ref = float(np.percentile([p["rms"] for p in pieces], 75))
    threshold = loud_ref * (10 ** (-LOUDNESS_MARGIN_DB / 20.0))
    return [p for p in pieces if p["rms"] >= threshold]


def _frame_f0(frame: np.ndarray, rate: int, rms_floor: float) -> Optional[float]:
    if len(frame) < 8 or float(np.sqrt(np.mean(frame * frame))) < rms_floor:
        return None
    f = frame.astype(np.float64)
    f = f - f.mean()
    n = len(f)
    spec = np.fft.rfft(f, 2 * n)
    ac = np.fft.irfft(spec * np.conj(spec))[:n]
    if ac[0] <= 0:
        return None
    ac = ac / ac[0]
    min_lag, max_lag = int(rate / 320), int(rate / 65)
    seg = ac[min_lag:max_lag]
    if not len(seg):
        return None
    peak = int(np.argmax(seg)) + min_lag
    if ac[peak] < 0.5:
        return None
    # Octave check: prefer a longer period when it is nearly as strong.
    lag = peak
    for mult in (2, 3):
        cand = peak * mult
        if cand < max_lag and ac[cand] >= 0.85 * ac[lag]:
            lag = cand
    return float(rate / lag)


def estimate_pitch(clip: np.ndarray, rate: int, rms: float) -> tuple[Optional[float], int]:
    """Return (median F0, voiced frame count) for one speech piece."""
    frame_len = int(0.046 * rate)
    hop = int(0.02 * rate)
    rms_floor = max(0.012, rms * 0.3)
    f0s: list[float] = []
    for start in range(0, max(1, len(clip) - frame_len), hop):
        f0 = _frame_f0(clip[start:start + frame_len], rate, rms_floor)
        if f0:
            f0s.append(f0)
    if len(f0s) < 5:
        return None, len(f0s)
    return float(np.median(f0s)), len(f0s)


def cluster_pitches(f0s: list[float]) -> Optional[list[int]]:
    """Try to split pitch values into 2 voices. Return labels or None for one voice."""
    if len(f0s) < 4:
        return None
    vals = np.log2(np.array(f0s, dtype=float))
    c1, c2 = float(np.percentile(vals, 25)), float(np.percentile(vals, 75))
    if abs(c1 - c2) < 1e-6:
        return None

    labels = np.zeros(len(vals), dtype=bool)
    for _ in range(30):
        labels = np.abs(vals - c1) <= np.abs(vals - c2)
        if labels.all() or (~labels).all():
            return None
        n1, n2 = float(vals[labels].mean()), float(vals[~labels].mean())
        if abs(n1 - c1) < 1e-6 and abs(n2 - c2) < 1e-6:
            break
        c1, c2 = n1, n2

    if labels.all() or (~labels).all():
        return None
    n_a, n_b = int(labels.sum()), int((~labels).sum())
    if min(n_a, n_b) < 2 or min(n_a, n_b) / len(vals) < 0.15:
        return None

    center_ratio = 2 ** abs(c2 - c1)
    var_a = float(vals[labels].var()) if n_a > 1 else 0.0
    var_b = float(vals[~labels].var()) if n_b > 1 else 0.0
    within_std = float(np.sqrt(((n_a * var_a) + (n_b * var_b)) / max(1, len(vals) - 2)))
    separation = abs(c2 - c1) / max(within_std, 0.04)
    if center_ratio < MIN_VOICE_RATIO or separation < MIN_SEPARATION:
        return None
    return [0 if x else 1 for x in labels]


def _transcribe_pieces(wav_path: Path, pieces: list[dict[str, Any]], locale: Optional[str]) -> tuple[str, list[str]]:
    import speech_recognition as sr

    samples, rate = _load_wav(wav_path)
    raw16 = (samples * 32768.0).clip(-32768, 32767).astype(np.int16)

    def _audio_for(piece: dict[str, Any]) -> sr.AudioData:
        a, b = int(piece["start"] * rate), int(piece["end"] * rate)
        return sr.AudioData(raw16[a:b].tobytes(), rate, 2)

    if not locale:
        longest = max(pieces, key=lambda p: p["end"] - p["start"])
        try:
            from src.core.speech_recognizer import SpeechRecognizer
            probe = SpeechRecognizer()._probe_locale_parallel(_audio_for(longest))
            locale = probe[1] if probe else "en-IN"
        except Exception:
            locale = "en-IN"

    def _one(piece: dict[str, Any]) -> str:
        rec = sr.Recognizer()
        audio = _audio_for(piece)
        for loc in ([locale] if locale == "hi-IN" else [locale, "hi-IN"]):
            try:
                text = rec.recognize_google(audio, language=loc)
                if text and text.strip():
                    return text.strip()
            except Exception:
                continue
        return ""

    with ThreadPoolExecutor(max_workers=min(4, len(pieces))) as pool:
        texts = list(pool.map(_one, pieces))
    return locale, texts


def _assign_roles(voice_turns: dict[str, list[str]]) -> dict[str, str]:
    """Map Voice 1/Voice 2 to Questioner/Interviewer when the words are clear."""
    role_by_voice: dict[str, str] = {v: v for v in voice_turns}
    if set(voice_turns.keys()) != {VOICE_1, VOICE_2}:
        return role_by_voice
    shares: dict[str, float] = {}
    totals: dict[str, int] = {}
    for voice, texts in voice_turns.items():
        labels = [classify_text_role(t) for t in texts if t.strip()]
        totals[voice] = len(labels)
        shares[voice] = (sum(1 for l in labels if l == QUESTIONER_LABEL) / len(labels)) if labels else 0.0
    if totals[VOICE_1] == 0 or totals[VOICE_2] == 0:
        return role_by_voice
    if shares[VOICE_1] >= 0.6 and shares[VOICE_2] <= 0.4:
        role_by_voice[VOICE_1] = QUESTIONER_LABEL
        role_by_voice[VOICE_2] = INTERVIEWER_LABEL
    elif shares[VOICE_2] >= 0.6 and shares[VOICE_1] <= 0.4:
        role_by_voice[VOICE_2] = QUESTIONER_LABEL
        role_by_voice[VOICE_1] = INTERVIEWER_LABEL
    return role_by_voice


def split_voices_by_audio(
    media_path: Optional[str | Path] = None,
    wav_path: Optional[str | Path] = None,
    locale: Optional[str] = None,
) -> dict[str, Any]:
    """
    Split speakers from the audio. Pass media_path (or a 16 kHz mono wav_path).
    Returns voice_count 0/1/2, turns, and labeled_transcript (empty for one voice).
    """
    result: dict[str, Any] = {
        "ok": False,
        "method": "audio",
        "voice_count": 0,
        "two_speakers": False,
        "locale": locale or "",
        "voices": [],
        "segments": [],
        "labeled_transcript": "",
        "error": "",
    }
    tmp_dir: Optional[tempfile.TemporaryDirectory] = None
    try:
        if wav_path is None:
            if media_path is None:
                result["error"] = "No media or wav path given"
                return result
            tmp_dir = tempfile.TemporaryDirectory(prefix="voice_split_")
            wav_path = Path(tmp_dir.name) / "analysis_16k.wav"
            extract_analysis_wav(media_path, wav_path)
        wav = Path(wav_path)
        samples, rate = _load_wav(wav)

        pieces = detect_speech_pieces(samples, rate, wav)
        if not pieces:
            result["ok"] = True
            result["error"] = "No loud speech found"
            return result

        pitches: list[Optional[float]] = []
        for piece in pieces:
            clip = samples[int(piece["start"] * rate):int(piece["end"] * rate)]
            f0, frames = estimate_pitch(clip, rate, piece["rms"])
            piece["f0"] = round(f0, 1) if f0 else None
            piece["voiced_frames"] = frames
            pitches.append(f0)

        voiced_idx = [i for i, p in enumerate(pitches) if p]
        cluster_labels = cluster_pitches([pitches[i] for i in voiced_idx]) if voiced_idx else None
        two_voices = cluster_labels is not None

        seg_voice: list[str] = [VOICE_1] * len(pieces)
        if two_voices:
            for pos, idx in enumerate(voiced_idx):
                seg_voice[idx] = VOICE_1 if cluster_labels[pos] == 0 else VOICE_2
            # Pieces without pitch follow the previous voiced piece.
            last = VOICE_1
            for i in range(len(pieces)):
                if pitches[i]:
                    last = seg_voice[i]
                else:
                    seg_voice[i] = last

        chosen_locale, texts = _transcribe_pieces(wav, pieces, locale)
        result["locale"] = chosen_locale

        for piece, voice, text in zip(pieces, seg_voice, texts):
            piece["voice"] = voice
            piece["text"] = text
            result["segments"].append({
                "voice": voice,
                "start": piece["start"],
                "end": piece["end"],
                "f0": piece["f0"],
                "text": text,
            })

        result["ok"] = True
        if not two_voices:
            result["voice_count"] = 1
            result["voices"] = [{"id": VOICE_1, "role": VOICE_1, "turns": len(pieces),
                                 "median_f0": round(float(np.median([p for p in pitches if p])), 1) if voiced_idx else None}]
            return result

        # Join consecutive pieces of the same voice into turns.
        turns: list[dict[str, Any]] = []
        for piece, voice, text in zip(pieces, seg_voice, texts):
            if turns and turns[-1]["voice"] == voice:
                if text:
                    turns[-1]["text"] = f"{turns[-1]['text']} {text}".strip()
                turns[-1]["end"] = piece["end"]
            else:
                turns.append({"voice": voice, "start": piece["start"], "end": piece["end"], "text": text})

        voice_turns: dict[str, list[str]] = {VOICE_1: [], VOICE_2: []}
        for turn in turns:
            if turn["text"]:
                voice_turns[turn["voice"]].append(turn["text"])
        role_by_voice = _assign_roles(voice_turns)

        for turn in turns:
            turn["label"] = role_by_voice.get(turn["voice"], turn["voice"])
        lines = [f"{t['label']}: {t['text']}" for t in turns if t["text"]]
        result["voice_count"] = 2
        result["two_speakers"] = True
        result["turns"] = turns
        result["voices"] = [
            {
                "id": v,
                "role": role_by_voice.get(v, v),
                "turns": sum(1 for t in turns if t["voice"] == v and t["text"]),
                "median_f0": round(float(np.median([pitches[i] for i in voiced_idx if seg_voice[i] == v])), 1)
                if any(seg_voice[i] == v for i in voiced_idx) else None,
            }
            for v in (VOICE_1, VOICE_2)
        ]
        result["labeled_transcript"] = "\n".join(lines)
        return result
    except Exception as e:
        result["error"] = f"{type(e).__name__}: {e}"
        return result
    finally:
        if tmp_dir is not None:
            try:
                tmp_dir.cleanup()
            except Exception:
                pass
