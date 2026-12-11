from __future__ import annotations
import re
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

    def clean_title(self, raw_title: str) -> str:
        """Removes technical file metadata, resolution tags, numbers, and noise."""
        if not raw_title:
            return ""
        # Remove resolution (e.g. 1080X1920, 720p, 4K)
        t = re.sub(r'\b\d{3,4}[xX]\d{3,4}\b', '', raw_title, flags=re.I)
        t = re.sub(r'\b(1080p|720p|4k|2k|hd|sd)\b', '', t, flags=re.I)
        # Remove metadata keywords
        t = re.sub(r'\b(wm|watermark|local|video|with|logo|final|v\d+|edit|mp4|mov|avi)\b', '', t, flags=re.I)
        # Remove leading numbers/IDs
        t = re.sub(r'^\d+\s*', '', t)
        t = t.replace("_", " ").replace("-", " ").strip()
        t = re.sub(r'\s+', ' ', t).title()
        return t

    def generate_5_writers(self, title_clean: str, body: str) -> dict[str, str]:
        """Generates 5 distinct creative content writer variations focusing on clean text."""
        cleaned_topic = self.clean_title(title_clean)
        
        sentences = [s.strip() for s in re.split(r'(?<=[.!?।])\s+', body) if s.strip()]
        if not sentences:
            sentences = [body.strip()] if body.strip() else ["Collection overview."]

        hook = sentences[0]
        part1 = ". ".join(sentences[1:4]) if len(sentences) > 1 else body[:300]
        part2 = ". ".join(sentences[4:8]) if len(sentences) > 4 else (body[300:700] if len(body) > 300 else body)
        closing = sentences[-1] if len(sentences) > 2 else "Contact us for more details."

        # Writer 1: High Energy Promotional (Clean & Engaging)
        w1_highlights = []
        for s in sentences[1:5]:
            w1_highlights.append(f"• {s}")
        if not w1_highlights:
            w1_highlights = ["• Exclusive collection curated for you", "• High quality and authentic design"]
        w1_highlights_str = "\n".join(w1_highlights)

        title_header = f"✨ {cleaned_topic.upper()}\n\n" if cleaned_topic else ""
        w2_header = f"Hey everyone! 👋 Here's a look at {cleaned_topic}:\n\n" if cleaned_topic else "Hey everyone! 👋\n\n"
        w3_header = f"SUMMARY: {cleaned_topic.upper()}\n\n" if cleaned_topic else ""
        w4_header = f"⚡ {cleaned_topic.upper()}\n\n" if cleaned_topic else ""
        w5_header = f"THE STORY OF {cleaned_topic.upper()}\n\n" if cleaned_topic else ""

        writer_1 = f"""{title_header}✨ {hook}

🌟 KEY HIGHLIGHTS:
{w1_highlights_str}

📸 OVERVIEW:
{part1}

{part2}

👉 {closing}"""

        # Writer 2: Conversational & Friendly Blogger
        writer_2 = f"""{w2_header}{hook}

{part1}

👉 {part2}

{closing}"""

        # Writer 3: Professional & Polished Executive Summary
        writer_3 = f"""{w3_header}OVERVIEW:
{hook}

KEY DETAILS:
{w1_highlights_str}

DETAILS:
{part1}

CONCLUSION:
{closing}"""

        # Writer 4: Short, Snappy & Punchy (Social Media / Ad Copy)
        w4_bullets = "\n".join([f"⚡ {s}" for s in sentences[1:4]]) if len(sentences) > 1 else f"⚡ {part1}"
        writer_4 = f"""{w4_header}💥 {hook}

{w4_bullets}

🎯 {closing}"""

        # Writer 5: Narrative & Storyteller Flow
        writer_5 = f"""{w5_header}{hook}

{part1}

{part2}

{closing}"""

        return {
            "content_writer_1": writer_1.strip(),
            "content_writer_2": writer_2.strip(),
            "content_writer_3": writer_3.strip(),
            "content_writer_4": writer_4.strip(),
            "content_writer_5": writer_5.strip(),
            "content_writer": writer_1.strip(),
        }

