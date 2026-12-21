from __future__ import annotations

from pathlib import Path
from typing import Any

import click
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich import print as rprint

from dotenv import load_dotenv

load_dotenv(dotenv_path=str(Path(__file__).resolve().parents[2] / ".env"))

from src.core.content import ContentPack, ContentPiece, VideoMetadata
from src.core.translator import ContentTranslator
from src.core.exporter import ContentExporter
from src.core.video_processor import VideoProcessor
from src.core.humanizer import ContentHumanizer, DEFAULT_MODEL
from src.platforms.youtube import YouTubePlatform
from src.platforms.vimeo import VimeoPlatform

console = Console(legacy_windows=True, force_terminal=False)
TRANSLATOR = ContentTranslator()


@click.group()
def cli() -> None:
    """VideoContentStudio - Multi-language video content toolkit"""


@cli.command()
@click.option("--title", prompt="Video title", help="Title of the video")
@click.option("--desc", prompt="Description", help="Video description")
@click.option("--lang", default="en", help="Source language code (e.g. en, es, fr)")
@click.option("--tags", default="", help="Comma-separated tags")
@click.option("--platform", type=click.Choice(["youtube", "vimeo"]), default="youtube")
def create(title: str, desc: str, lang: str, tags: str, platform: str) -> None:
    """Generate a content pack from video metadata"""
    tag_list = [t.strip() for t in tags.split(",") if t.strip()]
    meta = {
        "title": title,
        "description": desc,
        "language": lang,
        "tags": tag_list,
        "sections": [
            {"heading": "Introduction", "body": f"Welcome to {title}", "notes": "Hook the viewer"},
            {"heading": "Main Content", "body": desc, "notes": ""},
            {"heading": "Conclusion", "body": "Thanks for watching!", "notes": "Call to action"},
        ],
        "closing_statement": "Like and subscribe for more!",
    }

    if platform == "youtube":
        pack = YouTubePlatform().generate_content_pack(meta)
    else:
        pack = VimeoPlatform().generate_content_pack(meta)

    table = Table(title="Generated Content Pack")
    table.add_column("Template", style="cyan")
    table.add_column("Language", style="green")
    table.add_column("Preview", style="white")
    for piece in pack.pieces:
        preview = list(piece.content.values())
        preview_str = str(preview[0])[:60] if preview else ""
        table.add_row(piece.template_type, piece.language, preview_str)
    console.print(table)
    console.print(f"\n[bold green]+ Content pack created with {len(pack.pieces)} pieces[/]")


@cli.command()
@click.argument("source_lang", default="en")
@click.argument("target_langs", nargs=-1, required=True)
@click.option("--text", default="", help="Text to translate")
@click.option("--file", type=click.Path(exists=True), help="JSON file with content to translate")
def translate(source_lang: str, target_langs: tuple[str, ...], text: str, file: str | None) -> None:
    """Translate content into multiple languages"""
    translator = ContentTranslator(source_lang=source_lang)

    if file:
        import json
        data = json.loads(Path(file).read_text(encoding="utf-8"))
        texts_to_translate: list[str] = []
        if isinstance(data, dict):
            texts_to_translate = [v for v in data.values() if isinstance(v, str)]
        elif isinstance(data, list):
            texts_to_translate = [item for item in data if isinstance(item, str)]

        for lang in target_langs:
            console.print(f"\n[bold cyan]-> Translating to {lang}...[/]")
            translated = translator.translate_content(data, lang) if isinstance(data, dict) else data
            out_path = Path(file).with_suffix(f".{lang}.json")
            out_path.write_text(json.dumps(translated, indent=2, ensure_ascii=False), encoding="utf-8")
            console.print(f"  [green]+ Saved to {out_path}[/]")
    elif text:
        for lang in target_langs:
            result = translator.translate_text(text, lang)
            rprint(Panel(result, title=f"[bold]{lang}[/]", border_style="cyan"))
    else:
        click.echo("Provide --text or --file")


@cli.command()
@click.argument("template_type", type=click.Choice(["script", "social", "subtitle", "seo", "content_writer"]))
@click.argument("output", type=click.Path())
@click.option("--data", default="", help="JSON string of content data")
@click.option("--data-file", type=click.Path(exists=True), help="JSON file with content data")
@click.option("--format", "fmt", type=click.Choice(["txt", "json", "srt", "vtt", "csv"]), default="txt")
def render(template_type: str, output: str, data: str, data_file: str | None, fmt: str) -> None:
    """Render content using a template and export"""
    import json

    if data_file:
        content_data: dict[str, Any] = json.loads(Path(data_file).read_text(encoding="utf-8"))
    elif data:
        content_data = json.loads(data)
    else:
        click.echo("Provide --data or --data-file")
        return

    piece = ContentPiece(template_type=template_type, content=content_data)
    exporter = ContentExporter()
    result = exporter.export(piece, fmt)

    out_path = Path(output)
    out_path.write_text(result, encoding="utf-8")
    console.print(f"[green]+ Rendered to {out_path.resolve()}[/]")


@cli.command()
@click.argument("source_file", type=click.Path(exists=True))
@click.argument("lang", required=True)
@click.argument("output", type=click.Path())
@click.option("--source-lang", default="auto", help="Source language code")
def translate_subtitles(source_file: str, lang: str, output: str, source_lang: str) -> None:
    """Translate SRT/VTT subtitle files"""
    source = Path(source_file)
    content = source.read_text(encoding="utf-8")

    blocks: list[dict[str, Any]] = []
    import re
    pattern = re.compile(r"(\d+:\d+:\d+[.,]\d+)\s*-->\s*(\d+:\d+:\d+[.,]\d+)\s*\n(.+?)(?=\n\n|\Z)", re.DOTALL)
    for match in pattern.finditer(content):
        start = match.group(1)
        end = match.group(2)
        text = match.group(3).strip().replace("\n", " ")
        blocks.append({"start": start, "end": end, "text": text})

    if not blocks:
        console.print("[red]No subtitle blocks found[/]")
        return

    translator = ContentTranslator(source_lang=source_lang)

    for block in blocks:
        block["text"] = translator.translate_text(block["text"], lang)

    ext = Path(output).suffix.lower()
    lines: list[str] = []
    if ext == ".vtt":
        lines.append("WEBVTT")
        lines.append("")
        for block in blocks:
            lines.append(f"{block['start'].replace(',', '.')} --> {block['end'].replace(',', '.')}")
            lines.append(block["text"])
            lines.append("")
    else:
        for i, block in enumerate(blocks, 1):
            lines.append(str(i))
            lines.append(f"{block['start']} --> {block['end']}")
            lines.append(block["text"])
            lines.append("")

    out_path = Path(output)
    out_path.write_text("\n".join(lines), encoding="utf-8")
    console.print(f"[green]+ Translated subtitles saved to {out_path.resolve()}[/]")


@cli.command()
def list_languages() -> None:
    """List all supported languages"""
    langs = TRANSLATOR.list_supported_languages()  # type: ignore[arg-type]
    table = Table(title="Supported Languages")
    table.add_column("Code", style="cyan")
    table.add_column("Language", style="green")
    for code, name in sorted(langs.items()):
        table.add_row(code, name.capitalize())
    console.print(table)


@cli.command()
@click.argument("template_type", type=click.Choice(["script", "social", "subtitle", "seo", "content_writer"]))
def preview(template_type: str) -> None:
    """Preview a template with sample data"""
    from src.templates import ScriptTemplate, SocialMediaTemplate, SubtitleTemplate, SEOTemplate, ContentWriterTemplate
    registry = {
        "script": ScriptTemplate,
        "social": SocialMediaTemplate,
        "subtitle": SubtitleTemplate,
        "seo": SEOTemplate,
        "content_writer": ContentWriterTemplate,
    }
    cls = registry[template_type]
    instance = cls()
    sample = instance.fill_sample()
    rendered = instance.render(sample)
    rprint(Panel(rendered, title=f"[bold cyan]{template_type} template[/]", border_style="cyan"))


@cli.command()
@click.argument("video_path", type=click.Path(exists=True))
def process(video_path: str) -> None:
    """Extract metadata from a video file and generate content"""
    path = Path(video_path)
    processor = VideoProcessor()

    if not processor.is_supported(path):
        console.print(f"[red]Unsupported format: {path.suffix}. Supported: {', '.join(processor.SUPPORTED_EXTENSIONS)}[/]")
        return

    with console.status(f"[cyan]Processing {path.name}...[/]"):
        metadata = processor.extract_metadata(path)

    file_size_mb = path.stat().st_size / (1024 * 1024)

    meta_table = Table(title=f"Video Metadata: {path.name}")
    meta_table.add_column("Property", style="cyan")
    meta_table.add_column("Value", style="white")
    meta_table.add_row("Title", metadata.title or path.stem)
    meta_table.add_row("File Size", f"{file_size_mb:.2f} MB")
    if metadata.duration:
        total_sec = int(metadata.duration.total_seconds())
        h, rem = divmod(total_sec, 3600)
        m, s = divmod(rem, 60)
        dur_str = f"{h:02d}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"
        meta_table.add_row("Duration", dur_str)
    if metadata.tags:
        meta_table.add_row("Tags", ", ".join(metadata.tags))
    console.print(meta_table)

    if click.confirm("\nGenerate content pack from this video?", default=True):
        meta = {
            "title": metadata.title or path.stem,
            "description": click.prompt("Description", default=f"Video: {path.stem}"),
            "language": click.prompt("Language code", default="en"),
            "tags": [t.strip() for t in click.prompt("Tags (comma-separated)", default="").split(",") if t.strip()],
            "sections": [
                {"heading": "Introduction", "body": f"Welcome to {metadata.title or path.stem}", "notes": ""},
                {"heading": "Main Content", "body": "Main content of the video...", "notes": ""},
                {"heading": "Conclusion", "body": "Thanks for watching!", "notes": "Call to action"},
            ],
            "closing_statement": "Like and subscribe!",
        }
        platform_name = click.prompt("Platform", type=click.Choice(["youtube", "vimeo"]), default="youtube")
        if platform_name == "youtube":
            pack = YouTubePlatform().generate_content_pack(meta)
        else:
            pack = VimeoPlatform().generate_content_pack(meta)

        table = Table(title="Generated Content Pack")
        table.add_column("Template", style="cyan")
        table.add_column("Language", style="green")
        table.add_column("Preview", style="white")
        for piece in pack.pieces:
            preview = list(piece.content.values())
            preview_str = str(preview[0])[:60] if preview else ""
            table.add_row(piece.template_type, piece.language, preview_str)
        console.print(table)
        console.print(f"[bold green]+ Content pack created with {len(pack.pieces)} pieces[/]")


@cli.command()
@click.argument("directory", type=click.Path(exists=True, file_okay=False))
def scan(directory: str) -> None:
    """Scan a directory for video files and show their metadata"""
    processor = VideoProcessor()
    with console.status(f"[cyan]Scanning {directory}...[/]"):
        results = processor.scan_directory(directory)

    if not results:
        console.print("[yellow]No supported video files found.[/]")
        return

    table = Table(title=f"Videos in {directory}")
    table.add_column("File", style="cyan")
    table.add_column("Size", style="white")
    table.add_column("Duration", style="green")
    table.add_column("Status", style="yellow")
    for r in results:
        if "error" in r:
            table.add_row(r["file"], "-", "-", f"[red]Error: {r['error']}[/]")
        else:
            meta = r["metadata"]
            dur = ""
            if meta.duration:
                total_sec = int(meta.duration.total_seconds())
                m, s = divmod(total_sec, 60)
                dur = f"{m:02d}:{s:02d}"
            table.add_row(r["file"], f"{r['size_mb']} MB", dur, "[green]OK[/]")
    console.print(table)


@cli.command()
@click.argument("text", required=False, default="")
@click.option("--file", type=click.Path(exists=True), help="Read content from a text file")
@click.option("--model", default=DEFAULT_MODEL, help=f"Ollama model to use (default: {DEFAULT_MODEL})")
@click.option("--output", type=click.Path(), help="Save output to file")
def humanize(text: str, file: str | None, model: str, output: str | None) -> None:
    """Rewrite content with human touch and emotion using AI"""
    if file:
        text = Path(file).read_text(encoding="utf-8")
    elif not text:
        text = click.prompt("Enter text to humanize", default="")
        if not text.strip():
            console.print("[red]No text provided[/]")
            return

    with console.status(f"[cyan]Humanizing with {model}...[/]"):
        humanizer = ContentHumanizer(model=model)
        result = humanizer.humanize(text)

    if output:
        Path(output).write_text(result, encoding="utf-8")
        console.print(f"[green]+ Saved to {output}[/]")
    else:
        rprint(Panel(result, title="[bold green]Humanized Content[/]", border_style="green"))


if __name__ == "__main__":
    cli()
