from __future__ import annotations
from typing import Any

from src.templates.base import BaseTemplate


class DocumentaryScript(BaseTemplate):
    def template_type(self) -> str:
        return "documentary"

    def template_string(self) -> str:
        return """\
# Documentary: {{ title }}

**Subject:** {{ subject }}
**Duration:** {{ duration }}
**Narrator:** {{ narrator }}

---

## Opening Scene
{{ opening_scene }}

**Narration:**
{{ opening_narration }}

---

## Chapter 1: The Origins
{{ chapter1_intro }}

**Key Events:**
{% for event in chapter1_events %}
- {{ event }}
{% endfor %}

**Expert Insight:**
{{ chapter1_expert }}

## Chapter 2: The Turning Point
{{ chapter2_intro }}

**Evidence / Footage:**
{% for item in chapter2_evidence %}
- {{ item }}
{% endfor %}

## Chapter 3: The Impact
{{ chapter3_intro }}

**Statistics:**
{% for stat in statistics %}
- {{ stat }}
{% endfor %}

---

## Conclusion
{{ conclusion }}

**Final Narration:**
{{ final_narration }}

## Credits
{{ credits }}
"""

    def fill_sample(self) -> dict[str, Any]:
        return {
            "title": "The Rise of Renewable Energy",
            "subject": "Clean Energy Revolution",
            "duration": "20:00",
            "narrator": "David Attenborough-style",
            "opening_scene": "Aerial shot of solar farms stretching to the horizon",
            "opening_narration": "Our planet is at a crossroads.",
            "chapter1_intro": "The story begins in the Industrial Revolution.",
            "chapter1_events": ["First coal-powered plant (1882)", "Oil crisis of 1973", "First solar panel efficiency breakthrough"],
            "chapter1_expert": "Dr. Green explains the science behind solar energy.",
            "chapter2_intro": "By 2020, renewables became cheaper than coal.",
            "chapter2_evidence": ["Graph showing cost decline", "Interview with energy analysts", "Time-lapse of solar farm construction"],
            "chapter3_intro": "Today, 30% of global energy comes from renewables.",
            "statistics": ["Solar grew 20x in 10 years", "Wind power now powers 200M homes", "Battery storage dropped 90% in cost"],
            "conclusion": "The future is clean, but we must act now.",
            "final_narration": "The choice is ours. What legacy will we leave?",
            "credits": "Footage: Pexels | Music: Epidemic Sound | Research: IPCC Reports",
        }

    def render(self, data: dict[str, Any]) -> str:
        merged = {
            "title": data.get("title", "Documentary"),
            "subject": data.get("subject", ""),
            "duration": data.get("duration", ""),
            "narrator": data.get("narrator", "Narrator"),
            "opening_scene": data.get("opening_scene", ""),
            "opening_narration": data.get("opening_narration", ""),
            "chapter1_intro": data.get("chapter1_intro", ""),
            "chapter1_events": data.get("chapter1_events", []),
            "chapter1_expert": data.get("chapter1_expert", ""),
            "chapter2_intro": data.get("chapter2_intro", ""),
            "chapter2_evidence": data.get("chapter2_evidence", []),
            "chapter3_intro": data.get("chapter3_intro", ""),
            "statistics": data.get("statistics", []),
            "conclusion": data.get("conclusion", ""),
            "final_narration": data.get("final_narration", ""),
            "credits": data.get("credits", ""),
        }
        return super().render(merged)
