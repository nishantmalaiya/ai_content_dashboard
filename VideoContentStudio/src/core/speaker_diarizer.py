from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Dict, List
import wave

import numpy as np


def _read_wav_mono_16k(path: Path) -> tuple[np.ndarray, int]:
    with wave.open(str(path), "rb") as wf:
        rate = wf.getframerate()
        frames = wf.readframes(wf.getnframes())
        samples = np.frombuffer(frames, dtype=np.int16).astype(np.float32)
        if wf.getnchannels() > 1:
            samples = samples.reshape(-1, wf.getnchannels()).mean(axis=1)
        return samples, rate


def _spectral_centroid(segment: np.ndarray, rate: int) -> float:
    if len(segment) < 256:
        return 0.0
    windowed = segment * np.hanning(len(segment))
    mag = np.abs(np.fft.rfft(windowed))
    freqs = np.fft.rfftfreq(len(segment), d=1.0 / rate)
    denom = float(np.sum(mag))
    return float(np.sum(freqs * mag) / denom) if denom > 1e-6 else 0.0


def segment_speakers(wav_path: str | Path, min_pause_s: float = 0.8, min_turn_s: float = 1.5) -> List[Dict[str, Any]]:
    """
    Segment a 16kHz WAV into Speaker 1 / Speaker 2 turns using pause boundaries
    and spectral-centroid clustering (lightweight numpy-only diarization).
    """
    path = Path(wav_path)
    if not path.exists():
        return []

    samples, rate = _read_wav_mono_16k(path)
    if len(samples) == 0 or rate <= 0:
        return []

    hop = int(rate * 0.1)  # 100ms frames
    rms_list = [
        float(np.sqrt(np.mean(samples[i : i + hop] ** 2)))
        for i in range(0, len(samples) - hop + 1, hop)
    ]
    if not rms_list:
        return []

    noise_floor = float(np.percentile(rms_list, 30))
    speech_thresh = max(noise_floor * 1.6, 150.0)
    min_pause_frames = max(1, int(min_pause_s / 0.1))

    # Find speech intervals separated by pauses >= min_pause_s
    raw_turns: list[tuple[int, int]] = []
    in_speech = False
    start_idx = 0
    silent_count = 0

    for idx, rms in enumerate(rms_list):
        if rms >= speech_thresh:
            if not in_speech:
                in_speech = True
                start_idx = idx
            silent_count = 0
        elif in_speech:
            silent_count += 1
            if silent_count >= min_pause_frames:
                end_idx = idx - silent_count + 1
                if (end_idx - start_idx) * 0.1 >= min_turn_s:
                    raw_turns.append((start_idx * hop, end_idx * hop))
                in_speech = False
                silent_count = 0

    if in_speech:
        end_idx = len(rms_list)
        if (end_idx - start_idx) * 0.1 >= min_turn_s:
            raw_turns.append((start_idx * hop, end_idx * hop))

    if not raw_turns:
        return [{"speaker": "Speaker 1", "start_s": 0.0, "end_s": round(len(samples) / rate, 2), "start_sample": 0, "end_sample": len(samples)}]

    centroids = [_spectral_centroid(samples[s:e], rate) for s, e in raw_turns]
    s1_centroid = centroids[0] if centroids else 0.0

    turns: List[Dict[str, Any]] = []
    for (s, e), c in zip(raw_turns, centroids):
        rel_diff = abs(c - s1_centroid) / max(s1_centroid, 1.0)
        speaker = "Speaker 2" if rel_diff >= 0.22 else "Speaker 1"
        turns.append({
            "speaker": speaker,
            "start_s": round(s / rate, 2),
            "end_s": round(e / rate, 2),
            "start_sample": s,
            "end_sample": e,
        })
    return turns


def transcribe_speaker_turns(wav_path: str | Path, locale: str = "en-IN", max_turns: int = 20) -> List[Dict[str, Any]]:
    """Transcribe detected Speaker 1 / Speaker 2 turns in parallel."""
    import speech_recognition as sr

    path = Path(wav_path)
    turns = segment_speakers(path)[:max_turns]
    if not turns:
        return []

    with wave.open(str(path), "rb") as wf:
        rate = wf.getframerate()
        sampwidth = wf.getsampwidth()
        raw_bytes = wf.readframes(wf.getnframes())

    def _transcribe_one(turn: Dict[str, Any]) -> Dict[str, Any]:
        max_chunk_samples = rate * 35
        s_idx = turn["start_sample"]
        e_idx = turn["end_sample"]
        parts = []
        recognizer = sr.Recognizer()
        while s_idx < e_idx:
            sub_end = min(s_idx + max_chunk_samples, e_idx)
            b_start = s_idx * sampwidth
            b_end = sub_end * sampwidth
            audio_data = sr.AudioData(raw_bytes[b_start:b_end], rate, sampwidth)
            try:
                t = recognizer.recognize_google(audio_data, language=locale).strip()
                if t:
                    parts.append(t)
            except Exception:
                pass
            s_idx = sub_end
        return {
            "speaker": turn["speaker"],
            "start_s": turn["start_s"],
            "end_s": turn["end_s"],
            "text": " ".join(parts),
        }

    with ThreadPoolExecutor(max_workers=min(4, len(turns))) as pool:
        results = [r for r in pool.map(_transcribe_one, turns) if r["text"]]
    return results
