from __future__ import annotations

from pathlib import Path

from src.core.translator import LANGUAGE_MAP


SUPPORTED_LANGUAGES = set(LANGUAGE_MAP.keys())
SUPPORTED_FORMATS = {"txt", "json", "srt", "vtt", "csv"}


def validate_language_code(code: str) -> bool:
    return code in SUPPORTED_LANGUAGES


def validate_video_url(url: str) -> bool:
    import re
    patterns = [
        r"^https?://(www\.)?youtube\.com/watch\?v=[\w-]+",
        r"^https?://youtu\.be/[\w-]+",
        r"^https?://(www\.)?vimeo\.com/\d+",
        r"^https?://(www\.)?dailymotion\.com/video/[\w-]+",
    ]
    return any(re.match(p, url) for p in patterns)


def validate_file_extension(path: str | Path) -> bool:
    ext = Path(path).suffix.lstrip(".").lower()
    return ext in SUPPORTED_FORMATS
