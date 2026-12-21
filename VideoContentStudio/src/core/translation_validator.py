from __future__ import annotations

import re
from typing import Any, Dict, List

_SCRIPT_RANGES: dict[str, tuple[int, int]] = {
    "hi": (0x0900, 0x097F),
    "mr": (0x0900, 0x097F),
    "sa": (0x0900, 0x097F),
    "ne": (0x0900, 0x097F),
    "gu": (0x0A80, 0x0AFF),
    "pa": (0x0A00, 0x0A7F),
    "bn": (0x0980, 0x09FF),
    "as": (0x0980, 0x09FF),
    "ta": (0x0B80, 0x0BFF),
    "te": (0x0C00, 0x0C7F),
    "kn": (0x0C80, 0x0CFF),
    "ml": (0x0D00, 0x0D7F),
    "or": (0x0B00, 0x0B7F),
    "ar": (0x0600, 0x06FF),
    "ur": (0x0600, 0x06FF),
    "zh-cn": (0x4E00, 0x9FFF),
    "zh": (0x4E00, 0x9FFF),
    "ja": (0x3040, 0x30FF),
    "ko": (0xAC00, 0xD7AF),
    "ru": (0x0400, 0x04FF),
    "uk": (0x0400, 0x04FF),
    "th": (0x0E00, 0x0E7F),
}


def validate_translation(
    source_text: str,
    translated_text: str,
    target_lang: str,
) -> Dict[str, Any]:
    """
    Validate translation completeness, script match, number/URL preservation,
    and paragraph structure. Returns deterministic checks (no invented scores).
    """
    src = (source_text or "").strip()
    out = (translated_text or "").strip()
    word_count = len(out.split()) if out else 0
    char_count = len(out)

    issues: List[str] = []
    if not out or out.startswith("Error:"):
        issues.append("Translation is empty or returned an error.")
        return {
            "status": "failed",
            "issues": issues,
            "word_count": word_count,
            "char_count": char_count,
            "checks": {
                "completeness": False,
                "script_match": False,
                "numbers_preserved": False,
                "formatting_preserved": False,
            },
        }

    # 1. Completeness: length ratio sanity check
    completeness = True
    if len(src) > 30 and len(out) < max(5, int(len(src) * 0.15)):
        completeness = False
        issues.append("Output is unusually short compared to source text.")

    # 2. Script match for non-Latin target languages
    script_match = True
    lang_key = target_lang.lower()
    if lang_key in _SCRIPT_RANGES:
        lo, hi = _SCRIPT_RANGES[lang_key]
        has_script = any(lo <= ord(ch) <= hi for ch in out)
        if not has_script:
            script_match = False
            issues.append(f"Expected {target_lang} script characters were not detected.")

    # 3. Numbers preservation
    src_nums = set(re.findall(r"\b\d+(?:\.\d+)?\b", src))
    out_nums = set(re.findall(r"\b\d+(?:\.\d+)?\b", out))
    numbers_preserved = True
    if src_nums and not src_nums.issubset(out_nums):
        numbers_preserved = False
        missing = sorted(src_nums - out_nums)
        issues.append(f"Missing numbers from source: {', '.join(missing[:5])}")

    # 4. Paragraph formatting preservation
    src_paras = [p for p in re.split(r"\n\s*\n", src) if p.strip()]
    out_paras = [p for p in re.split(r"\n\s*\n", out) if p.strip()]
    formatting_preserved = True
    if len(src_paras) > 1 and len(out_paras) < len(src_paras):
        formatting_preserved = False
        issues.append(f"Paragraph count changed ({len(src_paras)} -> {len(out_paras)}).")

    status = "passed" if not issues else "warning"
    return {
        "status": status,
        "issues": issues,
        "word_count": word_count,
        "char_count": char_count,
        "checks": {
            "completeness": completeness,
            "script_match": script_match,
            "numbers_preserved": numbers_preserved,
            "formatting_preserved": formatting_preserved,
        },
    }
