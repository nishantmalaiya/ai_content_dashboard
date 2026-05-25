from __future__ import annotations
from typing import Any

from src.templates.base import BaseTemplate


class SubtitleTemplate(BaseTemplate):
    def template_type(self) -> str:
        return "subtitle"

    def template_string(self) -> str:
        return """\
WEBVTT

{% for block in subtitles %}
{{ format_time(block.start) }} --> {{ format_time(block.end) }}
{{ block.text }}

{% endfor %}
"""

    def render(self, data: dict[str, Any]) -> str:
        merged = {
            "subtitles": data.get("subtitles", []),
            "format_time": self._format_time,
        }
        return super().render(merged)

    def fill_sample(self) -> dict[str, Any]:
        return {
            "subtitles": [
                {"start": 0.0, "end": 2.5, "text": "Welcome to this video."},
                {"start": 2.5, "end": 5.0, "text": "Today we will learn about Python."},
                {"start": 5.0, "end": 8.0, "text": "Let's get started!"},
            ],
        }

    @staticmethod
    def _format_time(seconds: float) -> str:
        h = int(seconds // 3600)
        m = int((seconds % 3600) // 60)
        s = int(seconds % 60)
        ms = int((seconds - int(seconds)) * 1000)
        return f"{h:02d}:{m:02d}:{s:02d}.{ms:03d}"
