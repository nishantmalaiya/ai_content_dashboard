from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path
from typing import Any

from src.core.content import VideoMetadata


class VideoProcessor:
    SUPPORTED_EXTENSIONS = {".mp4", ".avi", ".mov", ".mkv", ".webm", ".flv", ".wmv", ".m4v"}

    @staticmethod
    def is_supported(path: str | Path) -> bool:
        return Path(path).suffix.lower() in VideoProcessor.SUPPORTED_EXTENSIONS

    def extract_metadata(self, video_path: str | Path) -> VideoMetadata:
        path = Path(video_path)
        if not path.exists():
            msg = f"File not found: {path}"
            raise FileNotFoundError(msg)
        if not self.is_supported(path):
            msg = f"Unsupported video format: {path.suffix}. Supported: {', '.join(self.SUPPORTED_EXTENSIONS)}"
            raise ValueError(msg)

        metadata = self._try_ffprobe(path)
        if metadata is not None:
            return metadata

        metadata = self._try_moviepy(path)
        if metadata is not None:
            return metadata

        return self._basic_fallback(path)

    def _try_ffprobe(self, path: Path) -> VideoMetadata | None:
        try:
            result = subprocess.run(
                ["ffprobe", "-v", "quiet", "-print_format", "json", "-show_format", "-show_streams", str(path)],
                capture_output=True, text=True, timeout=30,
            )
            if result.returncode != 0:
                return None
            data = json.loads(result.stdout)

            video_stream = next(
                (s for s in data.get("streams", []) if s.get("codec_type") == "video"), None
            )
            fmt = data.get("format", {})

            duration = float(fmt.get("duration", 0))
            width = video_stream.get("width", 0) if video_stream else 0
            height = video_stream.get("height", 0) if video_stream else 0
            codec = video_stream.get("codec_name", "") if video_stream else ""
            size = int(fmt.get("size", 0))
            bitrate = int(fmt.get("bit_rate", 0))

            tags = fmt.get("tags", {})
            title = tags.get("title", path.stem)

            return VideoMetadata(
                title=title,
                duration=self._seconds_to_timedelta(duration),
                tags=[tags.get("comment", "")] if tags.get("comment") else [],
                category=tags.get("genre", "") or tags.get("category", ""),
            )

        except (FileNotFoundError, subprocess.TimeoutExpired, json.JSONDecodeError, KeyError, ValueError):
            return None

    def _try_moviepy(self, path: Path) -> VideoMetadata | None:
        try:
            from moviepy import VideoFileClip

            with VideoFileClip(str(path)) as clip:
                duration = clip.duration or 0
                w = clip.size[0] if clip.size else 0
                h = clip.size[1] if clip.size else 0
                fps = clip.fps or 0
                audio = clip.audio is not None

                return VideoMetadata(
                    title=path.stem,
                    duration=self._seconds_to_timedelta(duration),
                )
        except Exception:
            return None

    def _basic_fallback(self, path: Path) -> VideoMetadata:
        stat = path.stat()
        size_mb = stat.st_size / (1024 * 1024)
        return VideoMetadata(
            title=path.stem,
            duration=None,
        )

    @staticmethod
    def _seconds_to_timedelta(seconds: float) -> Any:
        from datetime import timedelta
        return timedelta(seconds=int(seconds))

    def has_audio(self, video_path: str | Path) -> bool:
        path = Path(video_path)
        try:
            from moviepy import AudioFileClip, VideoFileClip
            ext = path.suffix.lower()
            if ext in self.SUPPORTED_EXTENSIONS:
                with VideoFileClip(str(path)) as clip:
                    return clip.audio is not None
            else:
                with AudioFileClip(str(path)) as clip:
                    return clip.duration is not None
        except Exception:
            return False

    def extract_audio(self, video_path: str | Path, output_path: str | Path | None = None) -> Path:
        path = Path(video_path)
        if not path.exists():
            msg = f"File not found: {path}"
            raise FileNotFoundError(msg)

        if output_path is None:
            output_path = path.with_suffix(".mp3")
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        try:
            from moviepy import AudioFileClip, VideoFileClip
            ext = path.suffix.lower()
            if ext in VideoProcessor.SUPPORTED_EXTENSIONS:
                with VideoFileClip(str(path)) as clip:
                    if clip.audio is None:
                        msg = f"No audio stream found in {path.name}"
                        raise ValueError(msg)
                    clip.audio.write_audiofile(str(output_path), logger=None)
            else:
                with AudioFileClip(str(path)) as clip:
                    clip.write_audiofile(str(output_path), logger=None)
            return output_path
        except ImportError:
            msg = "moviepy is required for audio extraction. Install: pip install moviepy"
            raise ImportError(msg)

    def transcribe(self, video_path: str | Path, language: str = "en-US") -> str:
        path = Path(video_path)
        if not path.exists():
            msg = f"File not found: {path}"
            raise FileNotFoundError(msg)

        import tempfile
        import os
        import speech_recognition as sr

        tmp_audio = Path(tempfile.mktemp(suffix=".wav"))

        try:
            audio_path = self.extract_audio(path, tmp_audio)

            from imageio_ffmpeg import get_ffmpeg_exe
            ffmpeg_dir = os.path.dirname(get_ffmpeg_exe())
            if ffmpeg_dir not in os.environ["PATH"]:
                os.environ["PATH"] += os.pathsep + ffmpeg_dir

            recognizer = sr.Recognizer()
            with sr.AudioFile(str(audio_path)) as source:
                recognizer.adjust_for_ambient_noise(source, duration=0.5)
                audio_data = recognizer.record(source)

            text = recognizer.recognize_google(audio_data, language=language)
            return text

        except sr.UnknownValueError:
            return "[Could not understand audio - no speech detected]"
        except sr.RequestError as e:
            return f"[Speech recognition API unavailable: {e}]"
        except ImportError:
            return "[Transcription libraries not installed. Install: pip install SpeechRecognition pydub]"
        except Exception as e:
            return f"[Transcription failed: {e}]"
        finally:
            try:
                if tmp_audio.exists():
                    tmp_audio.unlink(missing_ok=True)
            except Exception:
                pass

    def scan_directory(self, directory: str | Path) -> list[dict[str, Any]]:
        dir_path = Path(directory)
        if not dir_path.is_dir():
            msg = f"Not a directory: {dir_path}"
            raise NotADirectoryError(msg)

        results: list[dict[str, Any]] = []
        for f in sorted(dir_path.iterdir()):
            if f.is_file() and self.is_supported(f):
                try:
                    meta = self.extract_metadata(f)
                    results.append({
                        "file": f.name,
                        "path": str(f.resolve()),
                        "size_mb": round(f.stat().st_size / (1024 * 1024), 2),
                        "metadata": meta,
                    })
                except Exception as e:
                    results.append({
                        "file": f.name,
                        "path": str(f.resolve()),
                        "error": str(e),
                    })
        return results
