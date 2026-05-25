from __future__ import annotations
from typing import Any

from src.templates.base import BaseTemplate


class NewsScript(BaseTemplate):
    def template_type(self) -> str:
        return "news"

    def template_string(self) -> str:
        return """\
# News Report: {{ title }}

**Date:** {{ date }}
**Reporter:** {{ reporter }}
**Category:** {{ category }}
**Duration:** {{ duration }}

---

## Headline
{{ headline }}

## The Lead (Who, What, When, Where, Why)
{{ lead }}

---

## Key Details
{% for detail in key_details %}
- {{ detail }}
{% endfor %}

## Background Context
{{ background }}

## Expert Quote / Official Statement
> {{ quote }}
> — {{ quote_source }}

---

## Impact & Analysis
{{ impact }}

## What's Next
{{ whats_next }}

---

## Closing
{{ closing_statement }}

**For more information:** {{ more_info }}
"""

    def fill_sample(self) -> dict[str, Any]:
        return {
            "title": "Tech Company Launches AI Assistant",
            "date": "May 12, 2026",
            "reporter": "Alex Johnson",
            "category": "Technology",
            "duration": "5:00",
            "headline": "BREAKING: New AI Assistant Set to Transform Industry",
            "lead": "TechCorp announced its latest AI assistant today, promising to revolutionize how we work.",
            "key_details": ["Launch event held in San Francisco", "Available starting next month", "Free tier included"],
            "background": "The company has been working on this project for 3 years.",
            "quote": "This is the biggest leap in AI since the smartphone.",
            "quote_source": "CEO of TechCorp",
            "impact": "Analysts predict this will disrupt the entire industry.",
            "whats_next": "Beta testing begins next week.",
            "closing_statement": "Alex Johnson, reporting from San Francisco.",
            "more_info": "Visit our website for the full story.",
        }

    def render(self, data: dict[str, Any]) -> str:
        merged = {
            "title": data.get("title", "News Report"),
            "date": data.get("date", ""),
            "reporter": data.get("reporter", "Reporter"),
            "category": data.get("category", "General"),
            "duration": data.get("duration", ""),
            "headline": data.get("headline", ""),
            "lead": data.get("lead", ""),
            "key_details": data.get("key_details", []),
            "background": data.get("background", ""),
            "quote": data.get("quote", ""),
            "quote_source": data.get("quote_source", ""),
            "impact": data.get("impact", ""),
            "whats_next": data.get("whats_next", ""),
            "closing_statement": data.get("closing_statement", ""),
            "more_info": data.get("more_info", ""),
        }
        return super().render(merged)
