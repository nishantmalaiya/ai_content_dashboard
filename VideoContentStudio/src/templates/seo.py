from __future__ import annotations
from typing import Any

from src.templates.base import BaseTemplate


class SEOTemplate(BaseTemplate):
    def template_type(self) -> str:
        return "seo"

    def template_string(self) -> str:
        return """\
# SEO Metadata
**Title:** {{ title }}
**Language:** {{ language }}

**Description:**
{{ description }}

**Tags:** {{ tags | join(", ") }}

**Category:** {{ category }}

**File Name:** {{ file_name }}

**Thumbnail Alt Text:** {{ thumbnail_alt }}

**Target Audience:** {{ target_audience }}
"""

    def render(self, data: dict[str, Any]) -> str:
        merged = {
            "title": data.get("title", ""),
            "language": data.get("language", "English"),
            "description": data.get("description", ""),
            "tags": data.get("tags", []),
            "category": data.get("category", ""),
            "file_name": data.get("file_name", ""),
            "thumbnail_alt": data.get("thumbnail_alt", ""),
            "target_audience": data.get("target_audience", "General"),
        }
        return super().render(merged)

    def fill_sample(self) -> dict[str, Any]:
        return {
            "title": "Python Tutorial for Beginners 2026",
            "language": "English",
            "description": "Learn Python programming from scratch with this comprehensive tutorial.",
            "tags": ["python", "programming", "beginner", "tutorial", "coding"],
            "category": "Education",
            "file_name": "python-beginners-tutorial-2026",
            "thumbnail_alt": "Python programming tutorial thumbnail",
            "target_audience": "Beginner developers",
        }
