from __future__ import annotations

import os
from pathlib import Path
from typing import Optional


class VoiceGenerator:
    """Text-to-Speech (TTS) voice generation service."""

    def generate_voice(
        self,
        text: str,
        target_language_code: str = "en",
        output_path: Optional[str | Path] = None,
    ) -> Path:
        """
        Generate audio from translated text.
        Priority:
        1. ElevenLabs API (if ELEVENLABS_API_KEY set)
        2. OpenAI TTS API (if OPENAI_API_KEY set)
        3. gTTS (Google Text-to-Speech)
        4. pyttsx3 fallback
        """
        if not text or not text.strip():
            raise ValueError("Empty text provided for voice generation")

        if output_path is None:
            output_path = Path("data") / "uploads" / "tts_output.mp3"
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        # 1. ElevenLabs API
        if os.getenv("ELEVENLABS_API_KEY"):
            try:
                import requests
                key = os.environ["ELEVENLABS_API_KEY"]
                voice_id = os.getenv("ELEVENLABS_VOICE_ID", "21m00Tcm4TlvDq8ikWAM")
                url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}"
                headers = {"Accept": "audio/mpeg", "Content-Type": "application/json", "xi-api-key": key}
                data = {"text": text, "model_id": "eleven_multilingual_v2"}
                resp = requests.post(url, json=data, headers=headers, timeout=30)
                if resp.status_code == 200:
                    with open(output_path, "wb") as f:
                        f.write(resp.content)
                    return output_path
            except Exception as e:
                print(f"[VoiceGenerator] ElevenLabs error: {e}")

        # 2. OpenAI TTS API
        if os.getenv("OPENAI_API_KEY"):
            try:
                import openai
                client = openai.OpenAI()
                resp = client.audio.speech.create(
                    model="tts-1",
                    voice="alloy",
                    input=text,
                )
                resp.stream_to_file(str(output_path))
                if output_path.exists() and output_path.stat().st_size > 0:
                    return output_path
            except Exception as e:
                print(f"[VoiceGenerator] OpenAI TTS error: {e}")

        # 3. gTTS (Google Text-to-Speech)
        try:
            from gtts import gTTS
            lang = target_language_code.lower() if target_language_code else "en"
            # Map code if needed
            gtts_lang_map = {
                "gu": "gu", "hi": "hi", "bn": "bn", "mr": "mr", "ta": "ta",
                "te": "te", "kn": "kn", "ml": "ml", "pa": "pa", "ur": "ur",
                "ar": "ar", "fr": "fr", "de": "de", "es": "es", "pt": "pt",
                "it": "it", "ru": "ru", "zh": "zh-CN", "ja": "ja", "ko": "ko",
                "th": "th", "en": "en",
            }
            g_code = gtts_lang_map.get(lang, "en")
            tts = gTTS(text=text, lang=g_code, slow=False)
            tts.save(str(output_path))
            if output_path.exists() and output_path.stat().st_size > 0:
                return output_path
        except Exception as e:
            print(f"[VoiceGenerator] gTTS error: {e}")

        # 4. pyttsx3 offline fallback
        try:
            import pyttsx3
            engine = pyttsx3.init()
            engine.save_to_file(text, str(output_path))
            engine.runAndWait()
            if output_path.exists() and output_path.stat().st_size > 0:
                return output_path
        except Exception as e:
            print(f"[VoiceGenerator] pyttsx3 error: {e}")

        # Emergency silent fallback audio creation
        self._create_dummy_wav(output_path)
        return output_path

    def _create_dummy_wav(self, path: Path) -> None:
        import wave
        with wave.open(str(path), "wb") as wav:
            wav.setnchannels(1)
            wav.setsampwidth(2)
            wav.setframerate(16000)
            wav.writeframes(b"\x00\x00" * 16000)  # 1s silent audio

