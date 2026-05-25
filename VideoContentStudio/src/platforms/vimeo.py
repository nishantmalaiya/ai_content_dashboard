from __future__ import annotations
from typing import Any

from src.core.content import ContentPack, ContentPiece, VideoMetadata
from src.platforms.base import BasePlatform


class VimeoPlatform(BasePlatform):
    def __init__(self) -> None:
        super().__init__()
        self.name = "vimeo"

    MAX_TITLE_LENGTH = 128
    MAX_DESCRIPTION_LENGTH = 3000

    def generate_content_pack(self, metadata: dict[str, Any]) -> ContentPack:
        video_meta = VideoMetadata(
            title=metadata.get("title", ""),
            description=metadata.get("description", ""),
            platform="vimeo",
            tags=metadata.get("tags", []),
            category=metadata.get("category", ""),
            language=metadata.get("language", "en"),
        )
        pack = ContentPack(video=video_meta)

        seo_piece = ContentPiece(
            template_type="seo",
            content={
                "title": video_meta.title,
                "description": video_meta.description,
                "tags": video_meta.tags,
                "category": video_meta.category,
                "language": video_meta.language,
                "file_name": video_meta.title.lower().replace(" ", "-") if video_meta.title else "",
                "thumbnail_alt": f"Thumbnail for {video_meta.title}",
                "target_audience": metadata.get("target_audience", "General"),
            },
            language=video_meta.language,
            platform="vimeo",
            metadata=video_meta,
        )
        pack.add(seo_piece)

        if "subtitles" in metadata:
            subtitle_piece = ContentPiece(
                template_type="subtitle",
                content={"subtitles": metadata["subtitles"]},
                language=video_meta.language,
                platform="vimeo",
                metadata=video_meta,
            )
            pack.add(subtitle_piece)

        return pack

    def validate_content(self, content_pack: ContentPack) -> list[str]:
        warnings: list[str] = []
        if len(content_pack.video.title) > self.MAX_TITLE_LENGTH:
            warnings.append(f"Title exceeds {self.MAX_TITLE_LENGTH} chars")
        if len(content_pack.video.description) > self.MAX_DESCRIPTION_LENGTH:
            warnings.append(f"Description exceeds {self.MAX_DESCRIPTION_LENGTH} chars")
        return warnings
