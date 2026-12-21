from __future__ import annotations

import json
import os
import re
from typing import Dict
from urllib import request as urllib_request

ASPECT_LABELS = [
    ("introduction", "Introduction"),
    ("profession", "Profession"),
    ("early_life", "Early Life (Born & Brought Up, Childhood)"),
    ("role_models", "Role Models"),
    ("favourite_quote", "Favourite Quote"),
    ("struggle_and_achievements", "Struggle & Achievements"),
    ("advice_for_youth", "Advice for Youth"),
    ("general_message", "General Message for Audience"),
]

_ASPECT_KEYWORDS: dict[str, tuple[str, ...]] = {
    "introduction": (
        "hello", "good morning", "good evening", "namaste", "welcome", "i am ",
        "my name", "myself", "introduce",
    ),
    "profession": (
        "professor", "trainer", "corporate", "business school", "coordinator",
        "program", "curriculum", "author", "book", "research", "publication",
        "teaching", "academics", "experiential learning", "management",
    ),
    "early_life": (
        "born", "childhood", "child", "family", "grandfather", "father is",
        "mother", "udaipur", "lake", "fatehsagar", "brought up", "school",
        "8th class", "graduation", "graduating", "memories",
    ),
    "role_models": (
        "role model", "inspired", "inspire", "mentor", "my father",
        "father reminded", "look up to",
    ),
    "favourite_quote": (
        "quote", "single step", "thousand miles", "1000 miles", "motto",
        "believe that", "truly believe", "systems are better", "volcanoes",
    ),
    "struggle_and_achievements": (
        "challenge", "struggle", "toxic", "politics", "failure", "failed",
        "learning curve", "awarded", "award", "won", "debate", "competition",
        "orator", "scopus", "amazon", "47 countries", "proud of",
    ),
    "advice_for_youth": (
        "youth", "students", "aspirants", "mba", "generation", "alpha", "beta",
        "habit", "habits", "willpower", "will power", "guidance", "approach",
        "instagram", "experiment",
    ),
    "general_message": (
        "message", "parents", "welcome all", "connect with us", "thank you",
        "watching", "jay hind", "jay bharat", "meri kahani",
    ),
}

_ASPECT_PROMPT = """\
Divide the following video transcription into these exact 8 sections.
Return ONLY valid JSON with these exact keys:
- "introduction"
- "profession"
- "early_life"
- "role_models"
- "favourite_quote"
- "struggle_and_achievements"
- "advice_for_youth"
- "general_message"

Rules:
- Use only facts from the transcription. Do not invent anything.
- Place every sentence of the transcription into the most suitable section. Do not drop any sentence.
- Copy each sentence exactly as written in the transcription. Do not rewrite sentences.
- A greeting, welcome, or "today we will learn" line goes to "introduction". Closing lines and thanks go to "general_message".
- If nothing fits a section, set that section to "".
- Write every section value in the same language and script as the transcription. Do NOT translate.

Transcription:
{text}
"""


def _split_clauses(text: str) -> list[str]:
    """Split raw/unpunctuated speech transcripts into manageable clauses."""
    sentences = [s.strip() for s in re.split(r"(?<=[.!?।])\s+", text.strip()) if s.strip()]
    if len(sentences) >= 8:
        return sentences
    words = text.strip().split()
    chunk_size = 22
    return [" ".join(words[i : i + chunk_size]) for i in range(0, len(words), chunk_size) if words[i : i + chunk_size]]


def _sentence_coverage(text: str, aspects: Dict[str, str]) -> float:
    """Return the share of source sentences that appear in the divided aspects."""
    sentences = [s.strip() for s in re.split(r"(?<=[.!?।])\s+", text.strip()) if s.strip()]
    if not sentences:
        return 0.0
    combined_words = set(re.findall(r"\w+", " ".join(aspects.values()).lower()))
    covered = 0
    for sentence in sentences:
        words = re.findall(r"\w+", sentence.lower())
        if not words:
            continue
        hits = sum(1 for w in words if w in combined_words)
        if hits / len(words) >= 0.8:
            covered += 1
    return covered / len(sentences)


def _rule_based_divide(text: str) -> Dict[str, str]:
    buckets: dict[str, list[str]] = {key: [] for key, _ in ASPECT_LABELS}
    clauses = _split_clauses(text)
    last_key = "introduction"

    for idx, clause in enumerate(clauses):
        lower = clause.lower()
        best_key = None
        best_hits = 0
        for key, keywords in _ASPECT_KEYWORDS.items():
            hits = sum(1 for kw in keywords if kw in lower)
            if hits > best_hits:
                best_hits = hits
                best_key = key

        if best_key is None:
            best_key = "introduction" if idx == 0 else last_key
        buckets[best_key].append(clause)
        last_key = best_key

    return {key: " ".join(buckets[key]).strip() for key, _ in ASPECT_LABELS}


def divide_transcription_into_aspects(text: str) -> Dict[str, str]:
    """Divide a video transcription into the 8 structured interview/story aspects."""
    if not text or not text.strip():
        return {key: "" for key, _ in ASPECT_LABELS}

    if os.getenv("OPENAI_API_KEY"):
        try:
            import openai
            client = openai.OpenAI()
            resp = client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[{"role": "user", "content": _ASPECT_PROMPT.replace("{text}", text[:12000])}],
                response_format={"type": "json_object"},
                temperature=0.2,
            )
            parsed = json.loads(resp.choices[0].message.content or "{}")
            return {key: str(parsed.get(key, "")).strip() for key, _ in ASPECT_LABELS}
        except Exception:
            pass

    ollama_host = os.getenv("OLLAMA_HOST", "http://localhost:11434")
    ai_model = os.getenv("AI_MODEL", "llama3:latest")
    timeout = int(os.getenv("OLLAMA_TIMEOUT", "180"))
    num_ctx = int(os.getenv("OLLAMA_NUM_CTX", "16384"))
    retry_note = (
        "IMPORTANT: You left out some sentences. Copy every sentence from the transcription "
        "into a section, exactly as written.\n\n"
    )
    for attempt in range(2):
        prompt_text = text[:12000] if attempt == 0 else (retry_note + text[:12000])
        try:
            payload = json.dumps({
                "model": ai_model,
                "prompt": _ASPECT_PROMPT.replace("{text}", prompt_text),
                "format": "json",
                "stream": False,
                "think": False,
                "options": {"num_ctx": num_ctx, "temperature": 0.2},
            }).encode("utf-8")
            req = urllib_request.Request(
                f"{ollama_host}/api/generate",
                data=payload,
                headers={"Content-Type": "application/json"},
            )
            with urllib_request.urlopen(req, timeout=timeout) as resp:
                raw = json.loads(resp.read().decode("utf-8")).get("response", "{}")
            raw = re.sub(r"<think>.*?</think>", "", raw, flags=re.S).strip()
            parsed = json.loads(raw)
            if isinstance(parsed, dict) and any(parsed.get(k) for k, _ in ASPECT_LABELS):
                result = {key: str(parsed.get(key, "")).strip() for key, _ in ASPECT_LABELS}
                if _sentence_coverage(text, result) >= 0.8:
                    return result
        except Exception:
            break

    return _rule_based_divide(text)


def format_aspects_markdown(aspects: Dict[str, str]) -> str:
    """Format the 8 aspects into a readable markdown section."""
    lines = ["# Structured Transcription Breakdown", ""]
    for key, label in ASPECT_LABELS:
        val = (aspects.get(key) or "").strip() or "Not mentioned in transcription."
        lines.append(f"## {label}")
        lines.append(val)
        lines.append("")
    return "\n".join(lines).strip()
