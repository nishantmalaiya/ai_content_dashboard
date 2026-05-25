"""Example: Complete content pipeline — generate + translate + export"""

import json
from pathlib import Path

from src.core.content import ContentPack, ContentPiece, VideoMetadata
from src.core.translator import ContentTranslator
from src.core.exporter import ContentExporter
from src.platforms.youtube import YouTubePlatform


def main() -> None:
    print("=" * 60)
    print("VideoContentStudio - Complete Workflow Example")
    print("=" * 60)

    # Step 1: Load video metadata
    data_file = Path(__file__).parent / "sample_video_data.json"
    metadata = json.loads(data_file.read_text(encoding="utf-8"))
    print(f"\n[1/5] Loaded metadata for: {metadata['title']}")

    # Step 2: Generate YouTube content pack (SEO + Description + Script)
    platform = YouTubePlatform()
    pack = platform.generate_content_pack(metadata)
    print(f"[2/5] Generated {len(pack.pieces)} content pieces for YouTube")

    # Step 3: Translate everything to Spanish & French
    translator = ContentTranslator(source_lang="en")
    target_langs = ["es", "fr"]

    for lang in target_langs:
        print(f"[3/5] Translating to {lang.upper()}...")
        for piece in pack.pieces:
            translated_content = translator.translate_content(piece.content, lang)
            translated_piece = ContentPiece(
                template_type=piece.template_type,
                content=translated_content,
                language=lang,
                platform=piece.platform,
                metadata=piece.metadata,
            )
            pack.add(translated_piece)

    print(f"    Total pieces in pack: {len(pack.pieces)}")

    # Step 4: Export all pieces
    exporter = ContentExporter()
    output_dir = Path(__file__).parent.parent / "data" / "translations"
    output_dir.mkdir(parents=True, exist_ok=True)

    for piece in pack.pieces:
        filename = f"{piece.template_type}_{piece.language}.txt"
        out_path = output_dir / filename
        exporter.save(piece, out_path)
        print(f"[4/5] Exported: {out_path.name}")

    # Step 5: Preview one piece in console
    print(f"\n[5/5] Preview (SEO - Spanish):")
    print("-" * 40)
    seo_es = pack.by_template("seo")
    if seo_es:
        es_piece = [p for p in seo_es if p.language == "es"]
        if es_piece:
            print(exporter.export(es_piece[0], "txt"))

    print("\n" + "=" * 60)
    print("Pipeline complete! All outputs in data/translations/")
    print("=" * 60)


if __name__ == "__main__":
    main()
