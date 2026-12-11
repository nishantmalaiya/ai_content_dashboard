import sys
import uuid
from pathlib import Path

_ROOT = Path(__file__).resolve().parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from src.core.database import Database
from src.core.media_pipeline import MediaPipeline

file_path = r"C:\Users\nishant\Downloads\Copy of PXL_20260710_090539078.mp4"

print(f"Testing MediaPipeline on: {file_path}")

db = Database()
job_id = uuid.uuid4().hex
db.create_job(job_id=job_id, target_language="English", target_language_code="en")

pipeline = MediaPipeline(db=db)
result = pipeline.process_translation_job(
    job_id=job_id,
    media_path=file_path,
    target_language="English",
    voice_enabled=True
)

print("\n================ PIPELINE EXECUTION RESULT ================")
print(f"Status: {result.get('status')}")
print(f"Source Language: {result.get('source_language')} ({result.get('source_language_code')})")
print(f"Confidence: {result.get('confidence')}")
print(f"Original Transcript: {result.get('transcript')}")
print(f"Translated Transcript: {result.get('translation')}")
print(f"Audio URL: {result.get('audio_url')}")
print(f"Video URL: {result.get('video_url')}")
print(f"Stage Logs: {result.get('stage_logs')}")
print(f"Execution Time: {result.get('execution_time_ms')} ms")
if result.get("error_log"):
    print(f"Error Log: {result.get('error_log')}")
print("===========================================================\n")
