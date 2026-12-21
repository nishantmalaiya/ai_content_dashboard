from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

from src.core.content import VideoMetadata

_FFMPEG_EXE: str | None = None


def _get_ffmpeg_exe() -> str:
    """Resolve and cache the ffmpeg executable path."""
    global _FFMPEG_EXE
    if _FFMPEG_EXE is not None:
        return _FFMPEG_EXE
    found = shutil.which("ffmpeg")
    if found:
        _FFMPEG_EXE = found
        return _FFMPEG_EXE
    try:
        import imageio_ffmpeg
        _FFMPEG_EXE = imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError:
        _FFMPEG_EXE = "ffmpeg"
    return _FFMPEG_EXE


class VideoProcessor:
    SUPPORTED_EXTENSIONS = {
        ".mp4", ".avi", ".mov", ".mkv", ".webm", ".flv", ".wmv", ".m4v",
        ".mp3", ".wav", ".aac", ".m4a",
    }
    _AUDIO_ONLY_EXTENSIONS = {".mp3", ".wav", ".aac", ".m4a"}

    @staticmethod
    def is_supported(path: str | Path) -> bool:
        return Path(path).suffix.lower() in VideoProcessor.SUPPORTED_EXTENSIONS

    def probe_media(self, video_path: str | Path) -> tuple[VideoMetadata, bool]:
        """Return (VideoMetadata, has_audio) in a single probe pass."""
        path = Path(video_path)
        if not path.exists():
            raise FileNotFoundError(f"File not found: {path}")
        if not self.is_supported(path):
            raise ValueError(
                f"Unsupported video format: {path.suffix}. Supported: {', '.join(self.SUPPORTED_EXTENSIONS)}"
            )

        probed = self._probe_ffprobe(path)
        if probed is not None:
            return probed

        probed = self._probe_moviepy(path)
        if probed is not None:
            return probed

        return self._basic_fallback(path), path.suffix.lower() in self._AUDIO_ONLY_EXTENSIONS

    def extract_metadata(self, video_path: str | Path) -> VideoMetadata:
        metadata, _ = self.probe_media(video_path)
        return metadata

    def _probe_ffprobe(self, path: Path) -> tuple[VideoMetadata, bool] | None:
        try:
            result = subprocess.run(
                ["ffprobe", "-v", "quiet", "-print_format", "json", "-show_format", "-show_streams", str(path)],
                capture_output=True, text=True, timeout=30,
            )
            if result.returncode != 0:
                return None
            data = json.loads(result.stdout)
            streams = data.get("streams", [])
            has_audio = any(s.get("codec_type") == "audio" for s in streams)
            fmt = data.get("format", {})

            duration = float(fmt.get("duration", 0))
            tags = fmt.get("tags", {})
            title = tags.get("title", path.stem)

            meta = VideoMetadata(
                title=title,
                duration=self._seconds_to_timedelta(duration),
                tags=[tags.get("comment", "")] if tags.get("comment") else [],
                category=tags.get("genre", "") or tags.get("category", ""),
            )
            return meta, has_audio
        except (FileNotFoundError, subprocess.TimeoutExpired, json.JSONDecodeError, KeyError, ValueError):
            return None

    def _try_ffprobe(self, path: Path) -> VideoMetadata | None:
        probed = self._probe_ffprobe(path)
        return probed[0] if probed is not None else None

    def _probe_moviepy(self, path: Path) -> tuple[VideoMetadata, bool] | None:
        try:
            from moviepy import AudioFileClip, VideoFileClip

            if path.suffix.lower() in self._AUDIO_ONLY_EXTENSIONS:
                with AudioFileClip(str(path)) as clip:
                    duration = clip.duration or 0
                    return VideoMetadata(title=path.stem, duration=self._seconds_to_timedelta(duration)), duration > 0

            with VideoFileClip(str(path)) as clip:
                duration = clip.duration or 0
                has_audio = clip.audio is not None
                return VideoMetadata(title=path.stem, duration=self._seconds_to_timedelta(duration)), has_audio
        except Exception:
            return None

    def _try_moviepy(self, path: Path) -> VideoMetadata | None:
        probed = self._probe_moviepy(path)
        return probed[0] if probed is not None else None

    def _basic_fallback(self, path: Path) -> VideoMetadata:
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
        if not path.exists():
            return False
        probed = self._probe_ffprobe(path)
        if probed is not None:
            return probed[1]
        probed = self._probe_moviepy(path)
        return probed[1] if probed is not None else False

    def extract_audio(self, video_path: str | Path, output_path: str | Path | None = None) -> Path:
        path = Path(video_path)
        if not path.exists():
            msg = f"File not found: {path}"
            raise FileNotFoundError(msg)

        if output_path is None:
            output_path = path.with_suffix(".mp3")
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        ffmpeg_exe = _get_ffmpeg_exe()
        cmd = [ffmpeg_exe, "-y", "-i", str(path), "-vn", "-q:a", "2", str(output_path)]
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode == 0 and output_path.exists() and output_path.stat().st_size > 0:
            return output_path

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

    def extract_audio_16k_wav(self, video_path: str | Path, output_path: str | Path | None = None) -> Path:
        path = Path(video_path)
        if not path.exists():
            raise FileNotFoundError(f"File not found: {path}")

        if output_path is None:
            output_path = path.with_suffix(".16k.wav")
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        ffmpeg_exe = _get_ffmpeg_exe()

        cmd = [
            ffmpeg_exe,
            "-y",
            "-i", str(path),
            "-vn",
            "-af", "dynaudnorm",
            "-acodec", "pcm_s16le",
            "-ac", "1",
            "-ar", "16000",
            str(output_path),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode != 0 or not output_path.exists() or output_path.stat().st_size == 0:
            # Fallback to moviepy/pydub audio extraction
            self.extract_audio(path, output_path)

        return output_path


    def transcribe(self, video_path: str | Path, language: str | None = None) -> str:
        path = Path(video_path)
        if not path.exists():
            msg = f"File not found: {path}"
            raise FileNotFoundError(msg)

        import tempfile
        tmp_audio = Path(tempfile.mktemp(suffix=".wav"))

        try:
            audio_path = self.extract_audio_16k_wav(path, tmp_audio)
            from src.core.speech_recognizer import SpeechRecognizer
            recognizer = SpeechRecognizer()
            lang_code = language if (language and language != "en-US") else "auto"
            text = recognizer.transcribe(audio_path, language_code=lang_code)
            return text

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
