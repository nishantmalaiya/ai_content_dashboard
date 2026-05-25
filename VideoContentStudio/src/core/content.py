from __future__ import annotations
from datetime import timedelta
from typing import Any
from pydantic import BaseModel, Field


class VideoMetadata(BaseModel):
    title: str = ""
    description: str = ""
    duration: timedelta | None = None
    platform: str = "generic"
    url: str = ""
    tags: list[str] = Field(default_factory=list)
    language: str = "en"
    category: str = ""
    thumbnail_url: str = ""


class ContentPiece(BaseModel):
    template_type: str
    content: dict[str, Any] = Field(default_factory=dict)
    language: str = "en"
    platform: str = "generic"
    metadata: VideoMetadata = Field(default_factory=VideoMetadata)

    def render(self) -> str:
        from src.templates import ScriptTemplate, SocialMediaTemplate, SubtitleTemplate, SEOTemplate, ContentWriterTemplate
        registry = {
            "script": ScriptTemplate,
            "social": SocialMediaTemplate,
            "subtitle": SubtitleTemplate,
            "seo": SEOTemplate,
            "content_writer": ContentWriterTemplate,
        }
        cls = registry.get(self.template_type)
        if cls is None:
            msg = f"Unknown template type: {self.template_type}"
            raise ValueError(msg)
        return cls().render(self.content)

    def to_translation_payload(self) -> dict[str, str]:
        flat = {}
        for key, value in self.content.items():
            if isinstance(value, str):
                flat[key] = value
        return flat


class ContentPack(BaseModel):
    video: VideoMetadata = Field(default_factory=VideoMetadata)
    pieces: list[ContentPiece] = Field(default_factory=list)

    def add(self, piece: ContentPiece) -> None:
        self.pieces.append(piece)

    def by_language(self, lang: str) -> list[ContentPiece]:
        return [p for p in self.pieces if p.language == lang]

    def by_template(self, template_type: str) -> list[ContentPiece]:
        return [p for p in self.pieces if p.template_type == template_type]

    def export_all(self, fmt: str = "txt") -> dict[str, str]:
        from src.core.exporter import ContentExporter
        exporter = ContentExporter()
        return {f"{p.template_type}_{p.language}": exporter.export(p, fmt) for p in self.pieces}
