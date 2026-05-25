from __future__ import annotations
from typing import Any

from src.templates.base import BaseTemplate


class ScriptTemplate(BaseTemplate):
    def template_type(self) -> str:
        return "script"

    def template_string(self) -> str:
        return """\
# {{ title }}
**Duration:** {{ duration }}
**Language:** {{ language }}

{% for section in sections %}
---
### {{ section.heading }}
{{ section.body }}

{% if section.notes %}
*Notes:* {{ section.notes }}
{% endif %}
{% endfor %}

{{ closing_statement }}
"""

    def render(self, data: dict[str, Any]) -> str:
        merged = {
            "title": data.get("title", "Video Script"),
            "duration": data.get("duration", ""),
            "language": data.get("language", "English"),
            "sections": data.get("sections", []),
            "closing_statement": data.get("closing_statement", ""),
        }
        return super().render(merged)

    def fill_sample(self) -> dict[str, Any]:
        return {
            "title": "Introduction to AI",
            "duration": "5:23",
            "language": "English",
            "sections": [
                {"heading": "Hook", "body": "Have you ever wondered how machines learn?", "notes": "Use engaging tone"},
                {"heading": "Main Content", "body": "AI works by processing data through neural networks...", "notes": ""},
            ],
            "closing_statement": "Subscribe for more AI content!",
        }
