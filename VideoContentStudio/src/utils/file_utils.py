from __future__ import annotations
from pathlib import Path
from typing import Any

import json
import yaml


def load_template(path: str | Path) -> dict[str, Any]:
    path = Path(path)
    content = path.read_text(encoding="utf-8")
    if path.suffix in (".yml", ".yaml"):
        return yaml.safe_load(content) or {}
    if path.suffix == ".json":
        return json.loads(content)
    msg = f"Unsupported template format: {path.suffix}"
    raise ValueError(msg)


def save_content(content: str, path: str | Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return path


def list_available_templates(template_dir: str | Path = "data/templates") -> list[Path]:
    base = Path(template_dir)
    if not base.exists():
        return []
    return sorted(base.glob("*.*"))


def detect_language(text: str) -> str:
    try:
        from deep_translator import GoogleTranslator
        return GoogleTranslator(source="auto", target="en").translate(text)
    except Exception:
        return "en"
