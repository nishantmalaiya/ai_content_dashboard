from __future__ import annotations
from abc import ABC, abstractmethod
from typing import Any

from src.core.content import ContentPack


class BasePlatform(ABC):
    def __init__(self) -> None:
        self.name = "generic"

    @abstractmethod
    def generate_content_pack(self, metadata: dict[str, Any]) -> ContentPack:
        ...

    @abstractmethod
    def validate_content(self, content_pack: ContentPack) -> list[str]:
        ...

    def format_for_upload(self, content_pack: ContentPack) -> dict[str, str]:
        return content_pack.export_all()
