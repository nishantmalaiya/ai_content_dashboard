from __future__ import annotations
from typing import Any

from deep_translator import GoogleTranslator


LANGUAGE_MAP = {
    "en": "english", "es": "spanish", "fr": "french", "de": "german",
    "it": "italian", "pt": "portuguese", "ru": "russian", "zh": "chinese",
    "ja": "japanese", "ko": "korean", "ar": "arabic", "hi": "hindi",
    "nl": "dutch", "tr": "turkish", "pl": "polish", "sv": "swedish",
    "da": "danish", "fi": "finnish", "cs": "czech", "el": "greek",
    "ro": "romanian", "hu": "hungarian", "th": "thai", "vi": "vietnamese",
    "id": "indonesian", "ms": "malay", "tl": "filipino", "uk": "ukrainian",
}


class ContentTranslator:
    SUPPORTED_LANGUAGES: dict[str, str] = LANGUAGE_MAP

    def __init__(self, source_lang: str = "auto") -> None:
        self.source_lang = source_lang

    def translate_text(self, text: str, target_lang: str) -> str:
        if not text.strip():
            return text
        try:
            translated = GoogleTranslator(
                source=self.source_lang if self.source_lang != "auto" else "auto",
                target=target_lang,
            ).translate(text)
            return translated or text
        except Exception:
            return text

    def translate_content(self, content: dict[str, Any], target_lang: str) -> dict[str, Any]:
        translated: dict[str, Any] = {}
        for key, value in content.items():
            if isinstance(value, str):
                translated[key] = self.translate_text(value, target_lang)
            elif isinstance(value, list):
                translated[key] = [
                    self.translate_text(item, target_lang) if isinstance(item, str) else item
                    for item in value
                ]
            else:
                translated[key] = value
        return translated

    def translate_subtitle_block(self, blocks: list[dict[str, Any]], target_lang: str) -> list[dict[str, Any]]:
        translated_blocks = []
        for block in blocks:
            new_block = dict(block)
            if "text" in new_block:
                new_block["text"] = self.translate_text(new_block["text"], target_lang)
            translated_blocks.append(new_block)
        return translated_blocks

    def list_supported_languages(self) -> dict[str, str]:
        return dict(GoogleTranslator().get_supported_languages(as_dict=True))
