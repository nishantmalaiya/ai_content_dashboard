from __future__ import annotations
import json
import os
import traceback
from typing import Any
from urllib import request as urllib_request
from urllib.error import URLError


OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://localhost:11434")
DEFAULT_MODEL = os.getenv("AI_MODEL", "llama3:latest")

HUMANIZE_PROMPT = """\
You are a professional content writer who rewrites business descriptions to sound warm, human, and emotionally engaging.

Rewrite the following content to have a natural, conversational tone with human touch. Use:
- Direct address to the reader (you, your)
- Warm, inviting language
- Natural paragraph flow and line breaks
- Emotional triggers (comfort, care, trust, joy)
- Keep all factual information intact
- Do NOT use markdown formatting, bullet symbols, or asterisks
- Preserve the original meaning and all key details

Content to rewrite:
{text}

Return only the rewritten content, nothing else.
"""


class ContentHumanizer:
    def __init__(self, model: str = DEFAULT_MODEL) -> None:
        self.model = model
        self.api_url = f"{OLLAMA_HOST}/api/generate"

    def humanize(self, text: str) -> str:
        if not text.strip():
            return text

        prompt = HUMANIZE_PROMPT.replace("{text}", text)
        payload = json.dumps({
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "options": {"temperature": 0.7, "top_p": 0.9},
        }).encode("utf-8")

        req = urllib_request.Request(
            self.api_url,
            data=payload,
            headers={"Content-Type": "application/json"},
        )
        with urllib_request.urlopen(req, timeout=180) as resp:
            result = json.loads(resp.read().decode("utf-8"))
            return result.get("response", text).strip()

    def humanize_content(self, content: dict[str, Any]) -> dict[str, Any]:
        humanized: dict[str, Any] = {}
        for key, value in content.items():
            if isinstance(value, str):
                humanized[key] = self.humanize(value)
            elif isinstance(value, list):
                humanized[key] = [
                    self.humanize(item) if isinstance(item, str) else item
                    for item in value
                ]
            else:
                humanized[key] = value
        return humanized
