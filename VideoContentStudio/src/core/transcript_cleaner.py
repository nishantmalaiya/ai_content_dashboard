from __future__ import annotations

import json
import os
from urllib import request as urllib_request

_CLEAN_PROMPT = """\
You are a transcript proofreader for Hindi, Hinglish, and English speech-to-text output.
Fix obvious speech-recognition (ASR) phonetic errors using surrounding context, and add proper punctuation.
Rules:
- Keep the exact same language/script (do NOT translate).
- Do NOT summarize, omit, or invent facts.
- Fix misheard words (e.g. "chemistry padhta hun" -> "chemistry padhata hoon" when spoken by a teacher, "Chus karne" -> "choose karne", "price game" -> "prize gain", "acchi nahi rahi" -> "achhooti nahi rahi").
- Return ONLY the corrected transcript text, nothing else.

Transcript:
{text}
"""


def proofread_transcript(text: str) -> str:
    """Use local Ollama (or OpenAI if configured) to fix phonetic ASR errors."""
    if not text or len(text.strip()) < 15:
        return text

    if os.getenv("OPENAI_API_KEY"):
        try:
            import openai
            client = openai.OpenAI()
            resp = client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[{"role": "user", "content": _CLEAN_PROMPT.replace("{text}", text[:12000])}],
                temperature=0.1,
            )
            cleaned = (resp.choices[0].message.content or "").strip()
            if cleaned:
                return cleaned
        except Exception:
            pass

    ollama_host = os.getenv("OLLAMA_HOST", "http://localhost:11434")
    ai_model = os.getenv("AI_MODEL", "qwen3.5:4b")
    try:
        payload = json.dumps({
            "model": ai_model,
            "prompt": _CLEAN_PROMPT.replace("{text}", text[:12000]),
            "stream": False,
            "options": {"temperature": 0.1},
        }).encode("utf-8")
        req = urllib_request.Request(
            f"{ollama_host}/api/generate",
            data=payload,
            headers={"Content-Type": "application/json"},
        )
        with urllib_request.urlopen(req, timeout=8) as resp:
            cleaned = (json.loads(resp.read().decode("utf-8")).get("response") or "").strip()
            if cleaned and len(cleaned) >= len(text) * 0.5:
                return cleaned
    except Exception:
        pass

    return text
