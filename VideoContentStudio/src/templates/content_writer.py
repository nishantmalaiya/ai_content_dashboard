from __future__ import annotations
from typing import Any

from src.templates.base import BaseTemplate


class ContentWriterTemplate(BaseTemplate):
    def template_type(self) -> str:
        return "content_writer"

    def template_string(self) -> str:
        return """\
{{ business_id }}

{{ tagline_1 }}
{{ tagline_2 }}

{{ section1_heading }}
{{ section1_body }}

{{ section2_heading }}
{{ section2_body }}

{{ section3_heading }}
{{ section3_body }}

{{ section4_heading }}
{{ section4_body }}

{{ footer }}
"""

    def fill_sample(self) -> dict[str, Any]:
        return {
            "business_id": "3002-Puneet Singh (Hotel Sunshine Stay)",
            "tagline_1": "Experience comfort and convenience at Hotel Sunshine Stay, a well-managed hotel owned by Puneet Singh, offering a wide range of accommodation options designed to suit every guest\u2019s needs.",
            "tagline_2": "Whether you are planning a short visit or an extended stay, this hotel ensures a pleasant and relaxing experience.",
            "section1_heading": "Well-Designed Rooms for Every Stay",
            "section1_body": "Choose from Air-Conditioned and Non-Air-Conditioned rooms, thoughtfully prepared to provide comfort, cleanliness, and affordability. Each room is maintained with care to ensure a peaceful and satisfying stay experience for guests.",
            "section2_heading": "Ideal Venue for Celebrations & Events",
            "section2_body": "Looking for a space to celebrate special moments? \nHotel Sunshine Stay features a spacious and well-arranged hall suitable for:\nBirthday parties\nKitty parties\nFamily gatherings\nSmall and large functions\nThe venue is designed to make every occasion memorable with a peaceful and welcoming environment.",
            "section3_heading": "Quality Service & Excellent Facilities",
            "section3_body": "Hotel Sunshine Stay focuses on delivering excellent hospitality services, ensuring guests enjoy a smooth and hassle-free experience. From check-in to stay completion, attention is given to comfort, cleanliness, and guest satisfaction.",
            "section4_heading": "A Place Worth Visiting",
            "section4_body": "For those seeking a reliable stay option along with a perfect celebration space, Hotel Sunshine Stay stands as a convenient and trusted choice.",
            "footer": "Located at: Hotel Sunshine Stay, Near Toll Plaza, Ring Road, Rewa, Madhya Pradesh, 486003.\nContact no.: 9993070027.",
        }

    def render(self, data: dict[str, Any]) -> str:
        merged = {
            "business_id": data.get("business_id", ""),
            "tagline_1": data.get("tagline_1", ""),
            "tagline_2": data.get("tagline_2", ""),
            "section1_heading": data.get("section1_heading", ""),
            "section1_body": data.get("section1_body", ""),
            "section2_heading": data.get("section2_heading", ""),
            "section2_body": data.get("section2_body", ""),
            "section3_heading": data.get("section3_heading", ""),
            "section3_body": data.get("section3_body", ""),
            "section4_heading": data.get("section4_heading", ""),
            "section4_body": data.get("section4_body", ""),
            "footer": data.get("footer", ""),
        }
        return super().render(merged)
