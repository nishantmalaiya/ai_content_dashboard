from __future__ import annotations
from typing import Any

from src.core.content import ContentPack, ContentPiece, VideoMetadata
from src.platforms.base import BasePlatform


class YouTubePlatform(BasePlatform):
    def __init__(self) -> None:
        super().__init__()
        self.name = "youtube"

    MAX_TITLE_LENGTH = 100
    MAX_DESCRIPTION_LENGTH = 5000
    MAX_TAGS = 500

    def generate_content_pack(self, metadata: dict[str, Any]) -> ContentPack:
        video_meta = VideoMetadata(
            title=metadata.get("title", ""),
            description=metadata.get("description", ""),
            platform="youtube",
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
            platform="youtube",
            metadata=video_meta,
        )
        pack.add(seo_piece)

        description_piece = ContentPiece(
            template_type="social",
            content={
                "platform": "YouTube",
                "content_type": "Video Description",
                "caption": video_meta.description,
                "hashtags": video_meta.tags[:15],
                "call_to_action": metadata.get("cta", "Like & Subscribe!"),
                "seo_keywords": video_meta.tags[:10],
            },
            language=video_meta.language,
            platform="youtube",
            metadata=video_meta,
        )
        pack.add(description_piece)

        if "sections" in metadata:
            script_piece = ContentPiece(
                template_type="script",
                content={
                    "title": video_meta.title,
                    "duration": metadata.get("duration", ""),
                    "language": video_meta.language,
                    "sections": metadata["sections"],
                    "closing_statement": metadata.get("closing_statement", ""),
                },
                language=video_meta.language,
                platform="youtube",
                metadata=video_meta,
            )
            pack.add(script_piece)

        return pack

    def validate_content(self, content_pack: ContentPack) -> list[str]:
        warnings: list[str] = []
        if len(content_pack.video.title) > self.MAX_TITLE_LENGTH:
            warnings.append(f"Title exceeds {self.MAX_TITLE_LENGTH} chars ({len(content_pack.video.title)})")
        if len(content_pack.video.description) > self.MAX_DESCRIPTION_LENGTH:
            warnings.append(f"Description exceeds {self.MAX_DESCRIPTION_LENGTH} chars")
        if len(content_pack.video.tags) > self.MAX_TAGS:
            warnings.append(f"Tags exceed {self.MAX_TAGS}")
        return warnings
