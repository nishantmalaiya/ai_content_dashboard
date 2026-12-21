from __future__ import annotations

import os
import re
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
    "hinglish": "Hinglish",
}

# Common romanized Hindi (Hinglish) words that are not normal English words.
_HINGLISH_WORDS: set[str] = {
    "hai", "hain", "hoon", "hun", "ki", "ke", "ka", "ko", "mein", "nahi", "nahin",
    "aur", "se", "par", "per", "kya", "kyaa", "yeh", "ye", "vah", "vo", "woh",
    "hum", "ham", "hamko", "humko", "aap", "tum", "apne", "apna", "apni", "mera",
    "meri", "mere", "mujhe", "hamara", "hamari", "hamare", "tumhara", "tumhari",
    "aapka", "aapki", "aapke", "usko", "isko", "jise", "jisko", "jinka", "jinki",
    "jinke", "jisme", "jismein", "isme", "usme", "unme", "unhone", "hamne", "maine",
    "tumne", "aapne", "karta", "karti", "karte", "karna", "karne", "karai", "kiya",
    "kiye", "kijiye", "karo", "dijiye", "diya", "diye", "liya", "liye", "lena",
    "leta", "leti", "lete", "dena", "deta", "deti", "dete", "raha", "rahi", "rahe",
    "hua", "hui", "hue", "tha", "thi", "hoga", "hogi", "honge", "bhi", "toh",
    "tab", "jab", "kyun", "kyunki", "kaise", "kaisa", "kaisi", "kahan", "kab",
    "kabhi", "kuch", "kuchh", "sab", "sabhi", "sabko", "sabse", "bacche", "bacchon",
    "bacha", "achha", "accha", "achhi", "acchi", "achhe", "acche", "bahut", "bohot",
    "abhi", "aaj", "kal", "phir", "fir", "saath", "sath", "bina", "wala", "wali",
    "wale", "chahiye", "chahie", "hota", "hoti", "hote", "sakte", "sakta", "sakti",
    "sirf", "matlab", "waise", "jaise", "jaisa", "jaisi", "isliye", "lekin", "magar",
    "warna", "yahan", "yahaan", "wahan", "idhar", "udhar", "upar", "neeche", "andar",
    "bahar", "bhai", "dost", "dekho", "dekhte", "dekhenge", "dekha", "samajh", "batao",
    "bataiye", "pata", "kafi", "sari", "saari", "sare", "saare", "chijen", "cheez",
    "cheezein", "tarah", "taraf", "vaise", "vagaira", "vagairah", "khud", "janm",
    "jindagi", "zindagi", "safar", "gana", "gane", "kahana", "kehna", "kaha", "chahunga",
    "chahata", "chahta", "chahti", "padha", "padhai", "padhate", "padhta", "padhti",
    "padhte", "padhana", "padhaana", "sikhana", "sikhate", "sikhenge", "banaye", "banaen",
    "banane", "koi", "kisi", "kahin", "hamesha", "aise", "waisa", "aisa", "itna", "itni",
    "utna", "thoda", "thodi", "zyada", "jyada", "chale", "chal", "jao", "aao", "jaao",
    "ruko", "suno", "bolo", "kaho", "mila", "mili", "mile", "milta", "milti", "milte",
    "milegi", "milega", "lagna", "lagta", "lagti", "lagte", "dikhaya", "dikhaiye",
    "dikha", "dikhate", "sara", "desh", "logon",
}


class LanguageDetector:
    """Automatic language detection for audio and text."""

    def __init__(self) -> None:
        self.lang_names = LANGUAGE_NAMES

    @staticmethod
    def _hinglish_ratio(text: str) -> tuple[float, int, int]:
        """Return (ratio, marker_hits, latin_word_count) for romanized Hindi text."""
        words = re.findall(r"[A-Za-z]+", text.lower())
        if not words:
            return 0.0, 0, 0
        hits = sum(1 for w in words if w in _HINGLISH_WORDS)
        return hits / len(words), hits, len(words)

    def detect_from_text(self, text: str) -> Dict[str, Any]:
        """Detect language from text input."""
        if not text or not text.strip():
            return {"language": "English", "language_code": "en", "confidence": 1.0}

        # Romanized Hindi (Hinglish) check. Pure English rarely reaches 3 markers and 8% share.
        ratio, hits, total_words = self._hinglish_ratio(text)
        if hits >= 3 and ratio >= 0.08:
            confidence = round(min(0.99, 0.6 + ratio), 3)
            return {"language": "Hinglish", "language_code": "hinglish", "confidence": confidence}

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
