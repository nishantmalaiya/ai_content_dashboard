from __future__ import annotations
from typing import Any

from src.templates.base import BaseTemplate


class StorytellingScript(BaseTemplate):
    def template_type(self) -> str:
        return "storytelling"

    def template_string(self) -> str:
        return """\
# Story: {{ title }}

**Tone:** {{ tone }}
**Duration:** {{ duration }}

---

## Act 1 - Setup (0:00 - {{ act1_end }})
{{ hook }}

**The World / Context:**
{{ context }}

**The Protagonist / Situation:**
{{ character_intro }}

## Act 2 - Conflict ({{ act2_start }} - {{ act2_end }})
**Rising Action:**
{{ rising_action }}

**The Challenge:**
{{ challenge }}

**Climax:**
{{ climax }}

## Act 3 - Resolution ({{ act3_start }} - {{ act3_end }})
**Turning Point:**
{{ turning_point }}

**The Lesson:**
{% for item in lessons %}
- {{ item }}
{% endfor %}

**Ending:**
{{ resolution }}

---

## Closing
{{ final_message }}

{{ cta }}
"""

    def fill_sample(self) -> dict[str, Any]:
        return {
            "title": "From Zero to Developer",
            "duration": "8:00",
            "tone": "Inspirational",
            "hook": "I started with zero coding knowledge.",
            "act1_end": "1:30",
            "context": "I was working a 9-to-5 job I hated.",
            "character_intro": "Meet past me: scared but curious.",
            "act2_start": "1:30",
            "act2_end": "6:00",
            "rising_action": "I started learning after work every night.",
            "challenge": "Imposter syndrome hit hard.",
            "climax": "I built my first full app and it worked!",
            "act3_start": "6:00",
            "act3_end": "7:30",
            "turning_point": "I got my first developer job.",
            "lessons": ["Consistency beats talent", "Build projects, not just courses"],
            "resolution": "Today I lead a team of 5 developers.",
            "final_message": "Your background doesn't define your future.",
            "cta": "What's your story? Share below!",
        }

    def render(self, data: dict[str, Any]) -> str:
        merged = {
            "title": data.get("title", "Story"),
            "duration": data.get("duration", ""),
            "tone": data.get("tone", "Neutral"),
            "hook": data.get("hook", ""),
            "act1_end": data.get("act1_end", "1:30"),
            "context": data.get("context", ""),
            "character_intro": data.get("character_intro", ""),
            "act2_start": data.get("act2_start", "1:30"),
            "act2_end": data.get("act2_end", "6:00"),
            "rising_action": data.get("rising_action", ""),
            "challenge": data.get("challenge", ""),
            "climax": data.get("climax", ""),
            "act3_start": data.get("act3_start", "6:00"),
            "act3_end": data.get("act3_end", "7:30"),
            "turning_point": data.get("turning_point", ""),
            "lessons": data.get("lessons", []),
            "resolution": data.get("resolution", ""),
            "final_message": data.get("final_message", ""),
            "cta": data.get("cta", ""),
        }
        return super().render(merged)
