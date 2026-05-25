from __future__ import annotations
from typing import Any

from src.templates.base import BaseTemplate


class SocialMediaTemplate(BaseTemplate):
    def template_type(self) -> str:
        return "social"

    def template_string(self) -> str:
        return """\
---
## {{ platform }} - {{ content_type }}

**Caption:**
{{ caption }}

{% if hashtags %}
**Hashtags:**
{% for tag in hashtags %}#{{ tag }} {% endfor %}
{% endif %}

{% if call_to_action %}
**CTA:** {{ call_to_action }}
{% endif %}

{% if seo_keywords %}
**Keywords:** {{ seo_keywords | join(", ") }}
{% endif %}
---
"""

    def render(self, data: dict[str, Any]) -> str:
        merged = {
            "platform": data.get("platform", "Instagram"),
            "content_type": data.get("content_type", "Post"),
            "caption": data.get("caption", ""),
            "hashtags": data.get("hashtags", []),
            "call_to_action": data.get("call_to_action", ""),
            "seo_keywords": data.get("seo_keywords", []),
        }
        return super().render(merged)

    def fill_sample(self) -> dict[str, Any]:
        return {
            "platform": "YouTube",
            "content_type": "Video Description",
            "caption": "Check out our latest video on AI technology!",
            "hashtags": ["AI", "MachineLearning", "Tech"],
            "call_to_action": "Like and subscribe for more!",
            "seo_keywords": ["artificial intelligence", "machine learning tutorial"],
        }
