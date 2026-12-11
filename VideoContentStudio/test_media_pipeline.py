import unittest
import os
import sys
import uuid
import wave
import tempfile
from pathlib import Path

# Add project root to sys.path
_ROOT = Path(__file__).resolve().parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from src.core.database import Database
from src.core.video_processor import VideoProcessor
from src.core.language_detector import LanguageDetector
from src.core.speech_recognizer import SpeechRecognizer
from src.core.translator import ContentTranslator
from src.core.voice_generator import VoiceGenerator
from src.core.dubber import Dubber
from src.core.media_pipeline import MediaPipeline


class TestAIMediaPipeline(unittest.TestCase):

    def setUp(self):
        self.tmp_dir = Path(tempfile.mkdtemp())
        self.db_path = self.tmp_dir / "test_jobs.db"
        self.db = Database(db_path=self.db_path)

        # Create a dummy test WAV file (16kHz mono)
        self.dummy_wav = self.tmp_dir / "sample.wav"
        with wave.open(str(self.dummy_wav), "wb") as wav:
            wav.setnchannels(1)
            wav.setsampwidth(2)
            wav.setframerate(16000)
            wav.writeframes(b"\x00\x00" * 16000)

    def test_database_jobs(self):
        job_id = uuid.uuid4().hex
        job = self.db.create_job(job_id=job_id, target_language="Gujarati", target_language_code="gu")
        self.assertEqual(job["id"], job_id)
        self.assertEqual(job["status"], "processing")

        updated = self.db.update_job(job_id, status="completed", transcript="Hello world", translation="હેલો વર્લ્ડ")
        self.assertEqual(updated["status"], "completed")
        self.assertEqual(updated["transcript"], "Hello world")

    def test_video_processor_16k_wav_extraction(self):
        vp = VideoProcessor()
        out_wav = self.tmp_dir / "extracted_16k.wav"
        res = vp.extract_audio_16k_wav(self.dummy_wav, out_wav)
        self.assertTrue(res.exists())
        self.assertGreater(res.stat().st_size, 0)

    def test_language_detector(self):
        detector = LanguageDetector()
        res_txt = detector.detect_from_text("આજે અમે તમારા માટે નવી કલેક્શન લાવ્યા છીએ.")
        self.assertEqual(res_txt["language"], "Gujarati")
        self.assertEqual(res_txt["language_code"], "gu")

        res_audio = detector.detect_from_audio(self.dummy_wav)
        self.assertIn("language", res_audio)
        self.assertIn("language_code", res_audio)
        self.assertIn("confidence", res_audio)

    def test_speech_recognizer(self):
        sr_engine = SpeechRecognizer()
        res = sr_engine.transcribe(self.dummy_wav, language_code="en")
        self.assertIsInstance(res, str)

    def test_content_translator(self):
        t = ContentTranslator(source_lang="en")
        translated = t.translate_text("Welcome to Culture Dresses 327 Collection.", "hi")
        self.assertIsInstance(translated, str)
        self.assertGreater(len(translated), 0)

    def test_voice_generator(self):
        vg = VoiceGenerator()
        out_mp3 = self.tmp_dir / "tts_test.mp3"
        res = vg.generate_voice("Welcome to our store", target_language_code="en", output_path=out_mp3)
        self.assertTrue(res.exists())

    def test_dubber(self):
        dubber = Dubber()
        out_dub = self.tmp_dir / "dubbed_test.mp4"
        # Audio file input returns audio directly
        res = dubber.dub_video(self.dummy_wav, self.dummy_wav, out_dub)
        self.assertTrue(res.exists())

    def test_media_pipeline(self):
        pipeline = MediaPipeline(db=self.db)
        job_id = uuid.uuid4().hex
        self.db.create_job(job_id=job_id, target_language="English", target_language_code="en")

        result = pipeline.process_translation_job(
            job_id=job_id,
            media_path=self.dummy_wav,
            target_language="English",
            voice_enabled=True
        )

        self.assertEqual(result["status"], "completed")
        self.assertIn("DOWNLOAD_READY", result["stage_logs"])


if __name__ == "__main__":
    unittest.main()
