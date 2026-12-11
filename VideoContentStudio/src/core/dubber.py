from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Optional


class Dubber:
    """Video audio replacement & dubbing service using FFmpeg."""

    def dub_video(
        self,
        video_path: str | Path,
        audio_path: str | Path,
        output_path: Optional[str | Path] = None,
    ) -> Path:
        v_path = Path(video_path)
        a_path = Path(audio_path)

        if not v_path.exists():
            raise FileNotFoundError(f"Video file not found: {v_path}")
        if not a_path.exists():
            raise FileNotFoundError(f"Audio file not found: {a_path}")

        ext = v_path.suffix.lower()
        if ext in {".mp3", ".wav", ".aac", ".m4a"}:
            # Media is audio-only, returned translated audio directly
            return a_path

        if output_path is None:
            output_path = v_path.parent / f"dubbed_{v_path.stem}.mp4"
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        ffmpeg_exe = "ffmpeg"
        try:
            import imageio_ffmpeg
            ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
        except ImportError:
            pass

        cmd = [
            ffmpeg_exe,
            "-y",
            "-i", str(v_path),
            "-i", str(a_path),
            "-c:v", "copy",
            "-c:a", "aac",
            "-map", "0:v:0",
            "-map", "1:a:0",
            "-shortest",
            str(output_path),
        ]

        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode != 0 or not output_path.exists() or output_path.stat().st_size == 0:
            # Fallback re-encode if video stream copy failed
            cmd_reencode = [
                ffmpeg_exe,
                "-y",
                "-i", str(v_path),
                "-i", str(a_path),
                "-c:v", "libx264",
                "-c:a", "aac",
                "-map", "0:v:0",
                "-map", "1:a:0",
                "-shortest",
                str(output_path),
            ]
            subprocess.run(cmd_reencode, capture_output=True, text=True)

        if not output_path.exists() or output_path.stat().st_size == 0:
            # Emergency fallback: return original video
            return v_path

        return output_path
