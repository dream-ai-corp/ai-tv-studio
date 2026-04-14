"""
Video compiler service.

Uses ffmpeg (available in the Docker image) to:
1. Concatenate a list of 10-second .mp4 clips into a single episode file
2. Optionally add a fade-in/out between clips
"""
import asyncio
import logging
import os
import tempfile
from pathlib import Path

logger = logging.getLogger(__name__)


class VideoCompiler:
    """Compile individual scene clips into a single episode video."""

    async def compile_episode(
        self,
        clip_paths: list[str],
        output_path: str,
        fade_duration: float = 0.3,
    ) -> str:
        """
        Concatenate clips into a single episode file.

        Args:
            clip_paths: Ordered list of absolute paths to .mp4 clip files.
            output_path: Where to write the final episode .mp4.
            fade_duration: Seconds for crossfade between clips (0 = hard cut).

        Returns:
            output_path on success.

        Raises:
            RuntimeError: If ffmpeg exits non-zero.
            FileNotFoundError: If any clip_path does not exist.
        """
        for p in clip_paths:
            if not Path(p).exists():
                raise FileNotFoundError(f"Clip not found: {p}")

        Path(output_path).parent.mkdir(parents=True, exist_ok=True)

        if fade_duration > 0:
            return await self._compile_with_xfade(clip_paths, output_path, fade_duration)
        return await self._compile_concat(clip_paths, output_path)

    # ── Strategies ────────────────────────────────────────────────────────

    async def _compile_concat(self, clip_paths: list[str], output_path: str) -> str:
        """Simple concat demuxer — fastest, no re-encode."""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False) as flist:
            for p in clip_paths:
                flist.write(f"file '{p}'\n")
            flist_path = flist.name

        cmd = [
            "ffmpeg", "-y",
            "-f", "concat",
            "-safe", "0",
            "-i", flist_path,
            "-c", "copy",
            output_path,
        ]
        await self._run(cmd)
        os.unlink(flist_path)
        return output_path

    async def _compile_with_xfade(
        self, clip_paths: list[str], output_path: str, fade_duration: float
    ) -> str:
        """Apply xfade filter between clips (requires re-encode)."""
        if len(clip_paths) == 1:
            # Nothing to fade — just copy
            cmd = ["ffmpeg", "-y", "-i", clip_paths[0], "-c", "copy", output_path]
            await self._run(cmd)
            return output_path

        # Build a complex filtergraph: [0][1]xfade=...[v01]; [v01][2]xfade=...[v012]; ...
        inputs = []
        for p in clip_paths:
            inputs += ["-i", p]

        filter_parts = []
        prev = "[0:v]"
        for i in range(1, len(clip_paths)):
            out_label = f"[v{i}]"
            offset = i * 10 - fade_duration * i  # approximate offset per 10s clip
            filter_parts.append(
                f"{prev}[{i}:v]xfade=transition=fade:duration={fade_duration}:offset={offset}{out_label}"
            )
            prev = out_label

        filtergraph = ";".join(filter_parts)
        cmd = [
            "ffmpeg", "-y",
            *inputs,
            "-filter_complex", filtergraph,
            "-map", prev,
            "-c:v", "libx264",
            "-preset", "fast",
            "-crf", "23",
            output_path,
        ]
        await self._run(cmd)
        return output_path

    # ── Helpers ───────────────────────────────────────────────────────────

    async def _run(self, cmd: list[str]) -> None:
        logger.info("Running: %s", " ".join(cmd))
        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        _, stderr = await proc.communicate()
        if proc.returncode != 0:
            raise RuntimeError(
                f"ffmpeg failed (exit {proc.returncode}): {stderr.decode()[-2000:]}"
            )

    async def get_duration(self, path: str) -> float:
        """Return duration in seconds using ffprobe."""
        cmd = [
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            path,
        ]
        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, _ = await proc.communicate()
        return float(stdout.decode().strip())
