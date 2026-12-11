from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Dict

LANGUAGE_NAMES: Dict[str, str] = {
    "en": "English",
    "hi": "Hindi",
    "gu": "Gujarati",
    "mr": "Marathi",
    "pa": "Punjabi",
    "ta": "Tamil",
    "te": "Telugu",
    "kn": "Kannada",
    "ml": "Malayalam",
    "bn": "Bengali",
    "ur": "Urdu",
    "ar": "Arabic",
    "fr": "French",
    "de": "German",
    "es": "Spanish",
    "pt": "Portuguese",
    "it": "Italian",
    "ru": "Russian",
    "zh": "Chinese",
    "ja": "Japanese",
    "ko": "Korean",
    "th": "Thai",
}


class LanguageDetector:
    """Automatic language detection for audio and text."""

    def __init__(self) -> None:
        self.lang_names = LANGUAGE_NAMES

    def detect_from_text(self, text: str) -> Dict[str, Any]:
        """Detect language from text input."""
        if not text or not text.strip():
            return {"language": "English", "language_code": "en", "confidence": 1.0}

        try:
            from langdetect import detect_langs
            results = detect_langs(text)
            if results:
                best = results[0]
                code = best.lang.lower()
                lang_name = self.lang_names.get(code, code.title())
                return {
                    "language": lang_name,
                    "language_code": code,
                    "confidence": round(float(best.prob), 3),
                }
        except Exception:
            pass

        # Native script heuristic fallback
        return self._heuristic_script_detect(text)

    def detect_from_audio(self, audio_path: str | Path) -> Dict[str, Any]:
        """Detect spoken language from an audio file."""
        path = Path(audio_path)
        if not path.exists():
            return {"language": "English", "language_code": "en", "confidence": 0.5}

        # Try Whisper API / local whisper if available
        try:
            if os.getenv("OPENAI_API_KEY"):
                import openai
                client = openai.OpenAI()
                with open(path, "rb") as f:
                    resp = client.audio.transcriptions.create(
                        model="whisper-1", file=f, response_format="verbose_json"
                    )
                    code = getattr(resp, "language", "en") or "en"
                    lang_name = self.lang_names.get(code, code.title())
                    return {
                        "language": lang_name,
                        "language_code": code,
                        "confidence": 0.99,
                    }
        except Exception:
            pass

        try:
            import whisper
            model = whisper.load_model("tiny")
            audio = whisper.load_audio(str(path))
            audio = whisper.pad_or_trim(audio)
            mel = whisper.log_mel_spectrogram(audio).to(model.device)
            _, probs = model.detect_language(mel)
            best_lang = max(probs, key=probs.get)
            lang_name = self.lang_names.get(best_lang, best_lang.title())
            return {
                "language": lang_name,
                "language_code": best_lang,
                "confidence": round(float(probs[best_lang]), 3),
            }
        except Exception:
            pass

        # Fallback to speech recognition transcription then text script detection
        try:
            import speech_recognition as sr
            recognizer = sr.Recognizer()
            with sr.AudioFile(str(path)) as source:
                audio_data = recognizer.record(source)
            sample_text = recognizer.recognize_google(audio_data)
            return self.detect_from_text(sample_text)
        except Exception:
            return {"language": "English", "language_code": "en", "confidence": 0.8}

    def _heuristic_script_detect(self, text: str) -> Dict[str, Any]:
        """Unicode script character range heuristic detection."""
        script_counts = {
            "gu": 0,  # Gujarati
            "hi": 0,  # Devanagari (Hindi/Marathi)
            "bn": 0,  # Bengali
            "ta": 0,  # Tamil
            "te": 0,  # Telugu
            "kn": 0,  # Kannada
            "ml": 0,  # Malayalam
            "pa": 0,  # Gurmukhi/Punjabi
            "ar": 0,  # Arabic/Urdu
            "zh": 0,  # CJK
            "ru": 0,  # Cyrillic
            "th": 0,  # Thai
        }

        for ch in text:
            code = ord(ch)
            if 0x0A80 <= code <= 0x0AFF:
                script_counts["gu"] += 1
            elif 0x0900 <= code <= 0x097F:
                script_counts["hi"] += 1
            elif 0x0980 <= code <= 0x09FF:
                script_counts["bn"] += 1
            elif 0x0B80 <= code <= 0x0BFF:
                script_counts["ta"] += 1
            elif 0x0C00 <= code <= 0x0C7F:
                script_counts["te"] += 1
            elif 0x0C80 <= code <= 0x0CFF:
                script_counts["kn"] += 1
            elif 0x0D00 <= code <= 0x0D7F:
                script_counts["ml"] += 1
            elif 0x0A00 <= code <= 0x0A7F:
                script_counts["pa"] += 1
            elif 0x0600 <= code <= 0x06FF:
                script_counts["ar"] += 1
            elif 0x4E00 <= code <= 0x9FFF:
                script_counts["zh"] += 1
            elif 0x0400 <= code <= 0x04FF:
                script_counts["ru"] += 1
            elif 0x0E00 <= code <= 0x0E7F:
                script_counts["th"] += 1

        best_code, highest = max(script_counts.items(), key=lambda item: item[1])
        if highest > 2:
            return {
                "language": self.lang_names.get(best_code, best_code.title()),
                "language_code": best_code,
                "confidence": 0.95,
            }

        return {"language": "English", "language_code": "en", "confidence": 0.90}
