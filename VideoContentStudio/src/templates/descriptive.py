from __future__ import annotations
from typing import Any

from src.templates.base import BaseTemplate


class DescriptiveArticle(BaseTemplate):
    def template_type(self) -> str:
        return "descriptive"

    def template_string(self) -> str:
        return """\
# {{ title }}

{{ intro_paragraph }}

---

## {{ section1_heading }}
{{ section1_body }}

## {{ section2_heading }}
{{ section2_body }}

## {{ section3_heading }}
{{ section3_body }}

---

{{ closing_paragraph }}

{{ contact_info }}
"""

    def fill_sample(self) -> dict[str, Any]:
        return {
            "title": "Hotel Sunshine Stay - Comfort & Convenience",
            "intro_paragraph": "Experience comfort and convenience at Hotel Sunshine Stay, a well-managed hotel owned by Puneet Singh, offering a wide range of accommodation options designed to suit every guest's needs. Whether you are planning a short visit or an extended stay, this hotel ensures a pleasant and relaxing experience.",
            "section1_heading": "Well-Designed Rooms for Every Stay",
            "section1_body": "Choose from Air-Conditioned and Non-Air-Conditioned rooms, thoughtfully prepared to provide comfort, cleanliness, and affordability. Each room is maintained with care to ensure a peaceful and satisfying stay experience for guests.",
            "section2_heading": "Ideal Venue for Celebrations & Events",
            "section2_body": "Looking for a space to celebrate special moments? Hotel Sunshine Stay features a spacious and well-arranged hall suitable for: Birthday parties, Kitty parties, Family gatherings, Small and large functions. The venue is designed to make every occasion memorable with a peaceful and welcoming environment.",
            "section3_heading": "Quality Service & Excellent Facilities",
            "section3_body": "Hotel Sunshine Stay focuses on delivering excellent hospitality services, ensuring guests enjoy a smooth and hassle-free experience. From check-in to stay completion, attention is given to comfort, cleanliness, and guest satisfaction.",
            "closing_paragraph": "For those seeking a reliable stay option along with a perfect celebration space, Hotel Sunshine Stay stands as a convenient and trusted choice.",
            "contact_info": "Located at: Hotel Sunshine Stay, Near Toll Plaza, Ring Road, Rewa, Madhya Pradesh, 486003.\nContact no.: 9993070027.",
        }

    def render(self, data: dict[str, Any]) -> str:
        merged = {
            "title": data.get("title", "Article"),
            "intro_paragraph": data.get("intro_paragraph", ""),
            "section1_heading": data.get("section1_heading", "Overview"),
            "section1_body": data.get("section1_body", ""),
            "section2_heading": data.get("section2_heading", "Key Features"),
            "section2_body": data.get("section2_body", ""),
            "section3_heading": data.get("section3_heading", "Services"),
            "section3_body": data.get("section3_body", ""),
            "closing_paragraph": data.get("closing_paragraph", ""),
            "contact_info": data.get("contact_info", ""),
        }
        return super().render(merged)
