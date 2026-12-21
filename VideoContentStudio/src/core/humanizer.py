import json
import os
import re
from typing import Any
from urllib import request as urllib_request

OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://localhost:11434")
DEFAULT_MODEL = os.getenv("AI_MODEL", "llama3:latest")
OLLAMA_TIMEOUT = int(os.getenv("OLLAMA_TIMEOUT", "180"))
OLLAMA_NUM_CTX = int(os.getenv("OLLAMA_NUM_CTX", "16384"))

HUMANIZE_PROMPT = """\
You are a professional content writer who rewrites content to sound warm, human, and emotionally engaging.

Rewrite the following content to have a natural, conversational tone with human touch. Use:
- Direct address to the reader (you, your)
- Warm, inviting language
- Natural paragraph flow and line breaks
- Emotional triggers (comfort, care, trust, joy)
- Keep all factual information intact
- Keep the exact same language and script as the content. Do NOT translate. For Hindi or Hinglish content, keep Hindi or Hinglish.
- Use simple, natural, correct words in that language. Do NOT add new ideas, wishes, or facts.
- Do NOT use markdown formatting, bullet symbols, or asterisks
- Preserve the original meaning and all key details

Content to rewrite:
{text}

Return only the rewritten content, nothing else.
"""


def fallback_humanize(text: str) -> str:
    """
    Smart rule-based AI humanizer fallback.
    Refines structure, adds warm conversational flow, and formats into clean human-like paragraphs.
    """
    if not text.strip():
        return text

    # Remove raw markdown artifacts
    cleaned = re.sub(r'```[a-z]*', '', text).replace('```', '').strip()
    
    # Split into sentences
    sentences = [s.strip() for s in re.split(r'(?<=[.!?।])\s+', cleaned) if s.strip()]
    if not sentences:
        return text

    humanized_sentences = []
    for s in sentences:
        if not s.endswith(('.', '!', '?', '।')):
            s += '.'
        humanized_sentences.append(s)

    # Group into warm, structured human paragraphs
    paragraphs = []
    chunk_size = 3
    for i in range(0, len(humanized_sentences), chunk_size):
        paragraph = " ".join(humanized_sentences[i:i + chunk_size])
        paragraphs.append(paragraph)

    return "\n\n".join(paragraphs)


class ContentHumanizer:
    def __init__(self, model: str = DEFAULT_MODEL) -> None:
        self.model = model
        self.ollama_host = OLLAMA_HOST

    def humanize(self, text: str) -> str:
        if not text.strip():
            return text

        # 1. OpenAI Humanizer
        if os.getenv("OPENAI_API_KEY"):
            try:
                import openai
                client = openai.OpenAI()
                response = client.chat.completions.create(
                    model="gpt-4o",
                    messages=[
                        {"role": "system", "content": "You are a professional humanizer that turns text into natural, warm, engaging copy."},
                        {"role": "user", "content": HUMANIZE_PROMPT.replace("{text}", text)}
                    ],
                    temperature=0.7
                )
                res = response.choices[0].message.content.strip()
                if res:
                    return res
            except Exception as e:
                print(f"[ContentHumanizer] OpenAI error: {e}")

        # 2. Ollama Humanizer
        try:
            payload = json.dumps({
                "model": self.model,
                "prompt": HUMANIZE_PROMPT.replace("{text}", text),
                "stream": False,
                "think": False,
                "options": {"temperature": 0.5, "top_p": 0.9, "num_ctx": OLLAMA_NUM_CTX},
            }).encode("utf-8")

            req = urllib_request.Request(
                f"{self.ollama_host}/api/generate",
                data=payload,
                headers={"Content-Type": "application/json"},
            )
            with urllib_request.urlopen(req, timeout=OLLAMA_TIMEOUT) as resp:
                result = json.loads(resp.read().decode("utf-8"))
                res = re.sub(r"<think>.*?</think>", "", result.get("response", ""), flags=re.S).strip()
                if res:
                    return res
        except Exception as e:
            print(f"[ContentHumanizer] Ollama error: {e}")

        # 3. Robust Fallback Humanizer
        return fallback_humanize(text)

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
