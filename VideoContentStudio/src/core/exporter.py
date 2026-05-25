from __future__ import annotations
from pathlib import Path
from src.core.content import ContentPiece


class ContentExporter:
    def export(self, piece: ContentPiece, fmt: str = "txt") -> str:
        exporters = {
            "txt": self._export_txt,
            "json": self._export_json,
            "srt": self._export_srt,
            "vtt": self._export_vtt,
            "csv": self._export_csv,
        }
        exporter = exporters.get(fmt)
        if exporter is None:
            msg = f"Unsupported format: {fmt}"
            raise ValueError(msg)
        return exporter(piece)

    def _export_txt(self, piece: ContentPiece) -> str:
        lines = [f"[{piece.template_type.upper()}]", f"Language: {piece.language}", ""]
        for key, value in piece.content.items():
            if isinstance(value, list):
                lines.append(f"{key}:")
                for item in value:
                    lines.append(f"  - {item}")
            elif isinstance(value, dict):
                lines.append(f"{key}:")
                for k, v in value.items():
                    lines.append(f"  {k}: {v}")
            else:
                lines.append(f"{key}: {value}")
        return "\n".join(lines)

    def _export_json(self, piece: ContentPiece) -> str:
        import json
        return json.dumps(piece.model_dump(), indent=2, ensure_ascii=False, default=str)

    def _export_srt(self, piece: ContentPiece) -> str:
        blocks = piece.content.get("subtitles", [])
        lines = []
        for i, block in enumerate(blocks, 1):
            start = self._to_srt_time(block.get("start", 0))
            end = self._to_srt_time(block.get("end", 0))
            text = block.get("text", "")
            lines.extend([str(i), f"{start} --> {end}", text, ""])
        return "\n".join(lines)

    def _export_vtt(self, piece: ContentPiece) -> str:
        blocks = piece.content.get("subtitles", [])
        lines = ["WEBVTT", ""]
        for block in blocks:
            start = self._to_vtt_time(block.get("start", 0))
            end = self._to_vtt_time(block.get("end", 0))
            text = block.get("text", "")
            lines.append(f"{start} --> {end}")
            lines.extend([text, ""])
        return "\n".join(lines)

    def _export_csv(self, piece: ContentPiece) -> str:
        blocks = piece.content.get("subtitles", [])
        if blocks:
            import io, csv
            output = io.StringIO()
            writer = csv.writer(output)
            writer.writerow(["index", "start", "end", "text"])
            for i, block in enumerate(blocks, 1):
                writer.writerow([i, block.get("start", 0), block.get("end", 0), block.get("text", "")])
            return output.getvalue()
        import csv, io
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["key", "value"])
        for key, value in piece.content.items():
            writer.writerow([key, value])
        return output.getvalue()

    def save(self, piece: ContentPiece, path: str | Path, fmt: str | None = None) -> Path:
        path = Path(path)
        if fmt is None:
            fmt = path.suffix.lstrip(".") or "txt"
        content = self.export(piece, fmt)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return path

    @staticmethod
    def _to_srt_time(seconds: float) -> str:
        h = int(seconds // 3600)
        m = int((seconds % 3600) // 60)
        s = int(seconds % 60)
        ms = int((seconds - int(seconds)) * 1000)
        return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"

    @staticmethod
    def _to_vtt_time(seconds: float) -> str:
        h = int(seconds // 3600)
        m = int((seconds % 3600) // 60)
        s = int(seconds % 60)
        ms = int((seconds - int(seconds)) * 1000)
        return f"{h:02d}:{m:02d}:{s:02d}.{ms:03d}"
