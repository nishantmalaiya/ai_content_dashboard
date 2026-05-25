from __future__ import annotations
from typing import Any

from src.templates.base import BaseTemplate


class EducationalScript(BaseTemplate):
    def template_type(self) -> str:
        return "educational"

    def template_string(self) -> str:
        return """\
# Educational Script: {{ title }}

**Format:** Step-by-Step Tutorial
**Duration:** {{ duration }}
**Difficulty:** {{ difficulty }}

---

## Hook (0:00 - 0:30)
{{ hook }}

## Prerequisites
{% for item in prerequisites %}
- {{ item }}
{% endfor %}

---

## Step 1: {{ step1_title }}
{{ step1_body }}

*Key Takeaway:* {{ step1_key }}

## Step 2: {{ step2_title }}
{{ step2_body }}

*Key Takeaway:* {{ step2_key }}

## Step 3: {{ step3_title }}
{{ step3_body }}

*Key Takeaway:* {{ step3_key }}

---

## Summary & Next Steps
{{ summary }}

## Call to Action
{{ cta }}
"""

    def fill_sample(self) -> dict[str, Any]:
        return {
            "title": "Python for Beginners",
            "duration": "15:00",
            "difficulty": "Beginner",
            "hook": "Ever wanted to learn Python? Let's start today!",
            "prerequisites": ["Python installed", "A code editor"],
            "step1_title": "Setting Up",
            "step1_body": "Download Python from python.org and install it.",
            "step1_key": "Choose the right version",
            "step2_title": "First Program",
            "step2_body": "Open your editor and type print('Hello World').",
            "step2_key": "Syntax is simple",
            "step3_title": "Variables",
            "step3_body": "Learn how to store data in variables.",
            "step3_key": "No type declaration needed",
            "summary": "You now know the basics of Python.",
            "cta": "Subscribe for more tutorials!",
        }

    def render(self, data: dict[str, Any]) -> str:
        merged = {
            "title": data.get("title", "Tutorial"),
            "duration": data.get("duration", ""),
            "difficulty": data.get("difficulty", "Beginner"),
            "hook": data.get("hook", ""),
            "prerequisites": data.get("prerequisites", []),
            "step1_title": data.get("step1_title", ""),
            "step1_body": data.get("step1_body", ""),
            "step1_key": data.get("step1_key", ""),
            "step2_title": data.get("step2_title", ""),
            "step2_body": data.get("step2_body", ""),
            "step2_key": data.get("step2_key", ""),
            "step3_title": data.get("step3_title", ""),
            "step3_body": data.get("step3_body", ""),
            "step3_key": data.get("step3_key", ""),
            "summary": data.get("summary", ""),
            "cta": data.get("cta", ""),
        }
        return super().render(merged)
