from __future__ import annotations

import os
import time
import uuid
from pathlib import Path
from typing import Any, Dict, Optional

from src.core.database import Database
from src.core.dubber import Dubber
from src.core.language_detector import LanguageDetector
from src.core.speech_recognizer import SpeechRecognizer
from src.core.translator import ContentTranslator, LANGUAGE_MAP
from src.core.video_processor import VideoProcessor
from src.core.voice_generator import VoiceGenerator

_UPLOAD_DIR = Path(__file__).resolve().parent.parent.parent / "data" / "uploads"
_UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


class MediaPipeline:
    """Master AI Translation Pipeline orchestrating all processing stages."""

    def __init__(self, db: Optional[Database] = None) -> None:
        self.db = db or Database()
        self.processor = VideoProcessor()
        self.language_detector = LanguageDetector()
        self.recognizer = SpeechRecognizer()
        self.voice_generator = VoiceGenerator()
        self.dubber = Dubber()

    def process_translation_job(
        self,
        job_id: str,
        media_path: str | Path,
        target_language: str,
        voice_enabled: bool = False,
    ) -> Dict[str, Any]:
        """Execute full end-to-end translation pipeline with structured logging."""
        start_time = time.time()
        path = Path(media_path)

        # Code mapping for target language
        target_lang_code = target_language.lower()
        if target_lang_code in LANGUAGE_MAP:
            target_lang_name = LANGUAGE_MAP[target_lang_code]
        else:
            # Reverse lookup name to code
            found_code = "en"
            for code, name in LANGUAGE_MAP.items():
                if name.lower() == target_language.lower():
                    found_code = code
                    target_language = name
                    break
            target_lang_code = found_code
            target_lang_name = target_language

        self.db.update_job(
            job_id,
            status="processing",
            target_language=target_lang_name,
            target_language_code=target_lang_code,
        )

        try:
            # 1. AUDIO_EXTRACTED
            wav_path = _UPLOAD_DIR / f"{job_id}_extracted.wav"
            self.processor.extract_audio_16k_wav(path, wav_path)
            self.db.append_log(job_id, "AUDIO_EXTRACTED")

            # 2. TRANSCRIPTION & LANGUAGE DETECTION
            transcript, detected_code = self.recognizer.transcribe_with_language(wav_path, language_code="auto")
            lang_info = self.language_detector.detect_from_text(transcript) if transcript and not transcript.startswith("[") else self.language_detector.detect_from_audio(wav_path)

            source_lang_code = lang_info.get("language_code", detected_code)
            source_lang_name = LANGUAGE_MAP.get(source_lang_code, lang_info.get("language", "English"))
            confidence = lang_info.get("confidence", 0.99)

            self.db.update_job(
                job_id,
                source_language=source_lang_name,
                source_language_code=source_lang_code,
                confidence=confidence,
            )
            self.db.append_log(job_id, "LANGUAGE_DETECTED")

            # 3. TRANSCRIPTION_COMPLETED
            self.db.update_job(job_id, transcript=transcript)
            self.db.append_log(job_id, "TRANSCRIPTION_COMPLETED")

            # Real audio voice split + text fallback for speaker labels
            try:
                from src.core.speaker_detector import analyze_speakers, merge_speaker_analysis
                from src.core.voice_splitter import split_voices_by_audio, locale_for_language
                text_analysis = analyze_speakers(transcript)
                voice_split = split_voices_by_audio(
                    media_path=path,
                    locale=locale_for_language(source_lang_code),
                )
                speaker_analysis = merge_speaker_analysis(text_analysis, voice_split)
                self.db.update_job(job_id, speaker_analysis=speaker_analysis)
            except Exception as e:
                print(f"[MediaPipeline] Speaker analysis error: {e}")

            # 4. TRANSLATION_COMPLETED
            translator = ContentTranslator(source_lang=source_lang_code)
            translation = translator.translate_text(transcript, target_lang_code)
            self.db.update_job(job_id, translation=translation)
            self.db.append_log(job_id, "TRANSLATION_COMPLETED")

            audio_url = None
            video_url = None

            # 5. VOICE_GENERATED (Optional)
            if voice_enabled:
                tts_path = _UPLOAD_DIR / f"{job_id}_translated.mp3"
                self.voice_generator.generate_voice(
                    translation, target_language_code=target_lang_code, output_path=tts_path
                )
                audio_url = f"/download/{tts_path.name}"
                self.db.update_job(job_id, audio_url=audio_url)
                self.db.append_log(job_id, "VOICE_GENERATED")

                # 6. VIDEO_DUBBED (Optional if original file is video)
                if path.suffix.lower() in {".mp4", ".mov", ".avi", ".mkv", ".webm"}:
                    dubbed_path = _UPLOAD_DIR / f"{job_id}_dubbed.mp4"
                    self.dubber.dub_video(path, tts_path, output_path=dubbed_path)
                    video_url = f"/download/{dubbed_path.name}"
                    self.db.update_job(job_id, video_url=video_url)
                    self.db.append_log(job_id, "VIDEO_DUBBED")

            # 7. DOWNLOAD_READY
            execution_time = int((time.time() - start_time) * 1000)
            self.db.append_log(job_id, "DOWNLOAD_READY")
            final_job = self.db.update_job(
                job_id,
                status="completed",
                execution_time_ms=execution_time,
            )

            # Cleanup temp 16k wav
            try:
                if wav_path.exists():
                    wav_path.unlink(missing_ok=True)
            except Exception:
                pass

            return final_job or {}

        except Exception as e:
            execution_time = int((time.time() - start_time) * 1000)
            error_str = f"{type(e).__name__}: {str(e)}"
            final_job = self.db.update_job(
                job_id,
                status="failed",
                error_log=error_str,
                execution_time_ms=execution_time,
            )
            return final_job or {"status": "failed", "error": error_str}
