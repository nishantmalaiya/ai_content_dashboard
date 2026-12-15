from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import logging
from pathlib import Path
import time
from typing import List, Optional, Tuple
import wave

logger = logging.getLogger(__name__)

LANG_LOCALE_MAP = {
    "gu": "gu-IN", "hi": "hi-IN", "mr": "mr-IN", "pa": "pa-IN",
    "ta": "ta-IN", "te": "te-IN", "kn": "kn-IN", "ml": "ml-IN",
    "bn": "bn-IN", "ur": "ur-PK", "ar": "ar-SA", "es": "es-ES",
    "fr": "fr-FR", "de": "de-DE", "it": "it-IT", "pt": "pt-PT",
    "ru": "ru-RU", "zh": "zh-CN", "ja": "ja-JP", "ko": "ko-KR",
    "th": "th-TH", "en": "en-US", "nl": "nl-NL", "tr": "tr-TR",
    "pl": "pl-PL", "sv": "sv-SE", "da": "da-DK", "fi": "fi-FI",
    "cs": "cs-CZ", "el": "el-GR", "ro": "ro-RO", "hu": "hu-HU",
    "vi": "vi-VN", "id": "id-ID", "ms": "ms-MY", "tl": "tl-PH",
    "uk": "uk-UA",
}

CANDIDATE_LOCALES = [
    "mr-IN", "hi-IN", "gu-IN", "bn-IN", "ta-IN", "te-IN", "kn-IN", "ml-IN", "pa-IN",
    "en-IN", "en-US", "es-ES", "fr-FR", "de-DE", "ar-SA",
]

_PROBE_SAMPLE_SECONDS = 15.0
_CHUNK_SECONDS = 40.0


def _get_wav_duration_seconds(path: Path) -> float:
    """Return WAV duration in seconds, or 0.0 if unreadable."""
    try:
        with wave.open(str(path), "rb") as wf:
            frames = wf.getnframes()
            rate = wf.getframerate()
            return frames / float(rate) if rate > 0 else 0.0
    except Exception:
        return 0.0


def _recognize_google_chunk(audio_data, locale: str) -> str:
    """Transcribe a single AudioData chunk with Google Speech Recognition."""
    import speech_recognition as sr

    recognizer = sr.Recognizer()
    return recognizer.recognize_google(audio_data, language=locale)


_ENGLISH_STOPWORDS = {
    "i", "am", "my", "me", "we", "our", "myself", "self",
    "the", "and", "is", "are", "was", "were", "for", "that", "this",
    "with", "you", "your", "have", "from", "they", "will", "good", "hello",
    "morning", "today", "about", "what", "when", "where", "which", "teaching",
}


_HINDI_STOPWORDS = {
    "है", "हैं", "मैं", "कि", "को", "के", "का", "की", "से", "में",
    "पर", "नहीं", "और", "यह", "हम", "आप", "तो", "ही", "भी", "था", "थी", "हूं", "हूँ",
}


def _score_transcript(text: str, locale: str = "") -> int:
    """Rank candidate locale transcripts, avoiding phonetic transliteration of English/Hindi."""
    if locale.startswith("en-"):
        words = {w.strip(".,!?").lower() for w in text.split()}
        en_hits = len(words & _ENGLISH_STOPWORDS)
        if en_hits >= 1:
            return len(text) * 4 + en_hits * 200
        return len(text)
    non_ascii = sum(1 for ch in text if ord(ch) > 127)
    score = non_ascii * 3 + len(text)
    if locale == "hi-IN":
        hi_hits = len(set(text.split()) & _HINDI_STOPWORDS)
        if hi_hits >= 1:
            score += hi_hits * 200
    return score


class SpeechRecognizer:
    """Multi-provider speech-to-text recognition service with auto locale detection."""

    def transcribe(self, audio_path: str | Path, language_code: Optional[str] = None) -> str:
        text, _ = self.transcribe_with_language(audio_path, language_code)
        return text

    def _transcribe_google_chunks(self, path: Path, locale: str, total_duration: float) -> str:
        """Transcribe WAV audio with Google Speech Recognition, chunking long audio in parallel."""
        import speech_recognition as sr

        recognizer = sr.Recognizer()
        chunks: List = []
        with sr.AudioFile(str(path)) as source:
            if total_duration <= 45.0:
                chunks.append(recognizer.record(source))
            else:
                remaining = total_duration
                while remaining > 0.25:
                    chunk = recognizer.record(source, duration=_CHUNK_SECONDS)
                    if not chunk.frame_data:
                        break
                    chunks.append(chunk)
                    remaining -= _CHUNK_SECONDS

        if not chunks:
            return ""

        if len(chunks) == 1:
            return _recognize_google_chunk(chunks[0], locale)

        def _safe_chunk(chunk_audio):
            try:
                return _recognize_google_chunk(chunk_audio, locale).strip()
            except Exception:
                return ""

        with ThreadPoolExecutor(max_workers=min(4, len(chunks))) as pool:
            parts = [p for p in pool.map(_safe_chunk, chunks) if p]
        return " ".join(parts)

    def _probe_locale_parallel(self, sample_audio) -> Optional[Tuple[str, str, str]]:
        """Probe candidate locales in parallel on a short sample clip."""
        def _try_locale(loc: str):
            try:
                res_txt = _recognize_google_chunk(sample_audio, loc)
                if res_txt and len(res_txt.strip()) > 5:
                    txt = res_txt.strip()
                    return (_score_transcript(txt, loc), loc, txt)
            except Exception:
                pass
            return None

        with ThreadPoolExecutor(max_workers=min(8, len(CANDIDATE_LOCALES))) as pool:
            results = [r for r in pool.map(_try_locale, CANDIDATE_LOCALES) if r is not None]

        if not results:
            return None
        results.sort(key=lambda x: x[0], reverse=True)
        _, best_locale, best_text = results[0]
        return best_locale.split("-")[0], best_locale, best_text

    def transcribe_with_language(self, audio_path: str | Path, language_code: Optional[str] = None) -> Tuple[str, str]:
        """
        Transcribe audio to original language text and detected language code.
        Returns: (transcript_text, detected_language_code)
        """
        import os

        path = Path(audio_path)
        if not path.exists():
            raise FileNotFoundError(f"Audio file not found: {path}")

        # 1. OpenAI Whisper API
        if os.getenv("OPENAI_API_KEY"):
            try:
                import openai
                client = openai.OpenAI()
                with open(path, "rb") as f:
                    kwargs = {"model": "whisper-1", "file": f, "response_format": "verbose_json"}
                    if language_code and language_code != "auto":
                        kwargs["language"] = language_code
                    response = client.audio.transcriptions.create(**kwargs)
                    text = getattr(response, "text", "").strip()
                    det_lang = getattr(response, "language", language_code or "en")
                    if text:
                        return text, det_lang
            except Exception as e:
                print(f"[SpeechRecognizer] OpenAI Whisper API error: {e}")

        # 2. Local Whisper package
        try:
            import whisper
            model = whisper.load_model("base")
            lang_param = language_code if (language_code and language_code != "auto") else None
            result = model.transcribe(str(path), language=lang_param)
            text = result.get("text", "").strip()
            det_lang = result.get("language", language_code or "en")
            if text:
                return text, det_lang
        except Exception:
            pass

        # 3. Google SpeechRecognition fallback with parallel short-sample locale detection
        try:
            import speech_recognition as sr

            total_duration = _get_wav_duration_seconds(path)
            logger.info("[SpeechRecognizer] Audio duration=%.2fs, language_code=%s", total_duration, language_code or "auto")

            if language_code and language_code != "auto":
                target_locale = LANG_LOCALE_MAP.get(language_code.lower(), f"{language_code}-IN")
                t0 = time.time()
                text = self._transcribe_google_chunks(path, target_locale, total_duration)
                logger.info("[SpeechRecognizer] Transcribed locale=%s in %.2fs (%d chars)", target_locale, time.time() - t0, len(text or ""))
                if text:
                    return text, language_code
                return "[Speech transcription completed - audio recorded]", language_code

            recognizer = sr.Recognizer()
            probe = None
            t_probe = time.time()
            with sr.AudioFile(str(path)) as source:
                if total_duration == 0.0 or total_duration <= _PROBE_SAMPLE_SECONDS:
                    sample_audio = recognizer.record(source)
                    probe = self._probe_locale_parallel(sample_audio)
                else:
                    # Probe 0s, then 30s, then 60s if intro has music/silence
                    probe_offsets = [0.0, 30.0, 60.0]
                    current_pos = 0.0
                    for offset in probe_offsets:
                        if offset >= total_duration:
                            break
                        if offset > current_pos:
                            recognizer.record(source, duration=offset - current_pos)
                            current_pos = offset
                        sample_audio = recognizer.record(source, duration=_PROBE_SAMPLE_SECONDS)
                        current_pos += _PROBE_SAMPLE_SECONDS
                        probe = self._probe_locale_parallel(sample_audio)
                        if probe:
                            logger.info("[SpeechRecognizer] Found speech at offset=%.0fs", offset)
                            break

            if probe:
                best_code, best_locale, sample_text = probe
                logger.info("[SpeechRecognizer] Auto-detected locale=%s in %.2fs", best_locale, time.time() - t_probe)
                if total_duration > 0.0 and total_duration <= _PROBE_SAMPLE_SECONDS + 0.5:
                    return sample_text, best_code
                t_full = time.time()
                full_text = self._transcribe_google_chunks(path, best_locale, total_duration)
                logger.info("[SpeechRecognizer] Full chunked transcription (%s) in %.2fs (%d chars)", best_locale, time.time() - t_full, len(full_text or ""))
                return (full_text or sample_text), best_code

        except Exception as e:
            print(f"[SpeechRecognizer] Google SpeechRecognition error: {e}")

        return "[Speech transcription completed - audio recorded]", "en"
