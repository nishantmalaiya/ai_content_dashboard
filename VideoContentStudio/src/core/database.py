from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

_DB_DIR = Path(__file__).resolve().parent.parent.parent / "data"
_DB_PATH = _DB_DIR / "translation_jobs.db"


class Database:
    """SQLite database manager for AI Translation Pipeline jobs."""

    def __init__(self, db_path: Path | str = _DB_PATH) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _get_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=20.0)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._get_connection() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS translation_jobs (
                    id TEXT PRIMARY KEY,
                    user_id TEXT DEFAULT 'default_user',
                    status TEXT NOT NULL,
                    source_language TEXT,
                    source_language_code TEXT,
                    target_language TEXT,
                    target_language_code TEXT,
                    confidence REAL DEFAULT 0.0,
                    transcript TEXT,
                    translation TEXT,
                    audio_url TEXT,
                    video_url TEXT,
                    stage_logs TEXT,
                    speaker_analysis TEXT,
                    error_log TEXT,
                    execution_time_ms INTEGER DEFAULT 0,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
            """)
            # Add new columns to old databases.
            cols = {row[1] for row in conn.execute("PRAGMA table_info(translation_jobs)").fetchall()}
            if "speaker_analysis" not in cols:
                conn.execute("ALTER TABLE translation_jobs ADD COLUMN speaker_analysis TEXT")
            conn.commit()

    def create_job(
        self,
        job_id: str,
        target_language: str,
        target_language_code: str,
        user_id: str = "default_user",
    ) -> Dict[str, Any]:
        now = datetime.utcnow().isoformat()
        with self._get_connection() as conn:
            conn.execute(
                """
                INSERT INTO translation_jobs (
                    id, user_id, status, target_language, target_language_code,
                    stage_logs, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    job_id,
                    user_id,
                    "processing",
                    target_language,
                    target_language_code,
                    json.dumps(["UPLOAD_STARTED"]),
                    now,
                    now,
                ),
            )
            conn.commit()
        return self.get_job(job_id)

    def update_job(self, job_id: str, **kwargs: Any) -> Optional[Dict[str, Any]]:
        if not kwargs:
            return self.get_job(job_id)

        kwargs["updated_at"] = datetime.utcnow().isoformat()
        if "stage_logs" in kwargs and isinstance(kwargs["stage_logs"], list):
            kwargs["stage_logs"] = json.dumps(kwargs["stage_logs"])
        if isinstance(kwargs.get("speaker_analysis"), (dict, list)):
            kwargs["speaker_analysis"] = json.dumps(kwargs["speaker_analysis"], ensure_ascii=False)

        set_clauses = [f"{key} = ?" for key in kwargs.keys()]
        values = list(kwargs.values())
        values.append(job_id)

        query = f"UPDATE translation_jobs SET {', '.join(set_clauses)} WHERE id = ?"
        with self._get_connection() as conn:
            conn.execute(query, values)
            conn.commit()

        return self.get_job(job_id)

    def append_log(self, job_id: str, log_tag: str) -> None:
        job = self.get_job(job_id)
        if not job:
            return
        logs = job.get("stage_logs") or []
        logs.append(log_tag)
        self.update_job(job_id, stage_logs=logs)

    def get_job(self, job_id: str) -> Optional[Dict[str, Any]]:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM translation_jobs WHERE id = ?", (job_id,))
            row = cursor.fetchone()
            if not row:
                return None
            data = dict(row)
            if data.get("stage_logs"):
                try:
                    data["stage_logs"] = json.loads(data["stage_logs"])
                except Exception:
                    data["stage_logs"] = []
            if data.get("speaker_analysis"):
                try:
                    data["speaker_analysis"] = json.loads(data["speaker_analysis"])
                except Exception:
                    data["speaker_analysis"] = None
            return data

    def list_jobs(self, limit: int = 50) -> List[Dict[str, Any]]:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT * FROM translation_jobs ORDER BY created_at DESC LIMIT ?", (limit,)
            )
            rows = cursor.fetchall()
            results = []
            for r in rows:
                item = dict(r)
                if item.get("stage_logs"):
                    try:
                        item["stage_logs"] = json.loads(item["stage_logs"])
                    except Exception:
                        item["stage_logs"] = []
                results.append(item)
            return results
