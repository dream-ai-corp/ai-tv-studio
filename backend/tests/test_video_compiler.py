"""Unit tests for VideoCompiler (mocks ffmpeg subprocess calls)."""
import asyncio
import os
import tempfile
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.services.video_compiler import VideoCompiler


class TestVideoCompilerEdgeCases:
    """Tests for VideoCompiler edge cases (no real ffmpeg needed)."""

    def setup_method(self):
        self.compiler = VideoCompiler()

    @pytest.mark.asyncio
    async def test_compile_raises_if_clip_missing(self):
        with pytest.raises(FileNotFoundError, match="Clip not found"):
            await self.compiler.compile_episode(
                ["/nonexistent/clip.mp4"],
                "/tmp/out.mp4",
            )

    @pytest.mark.asyncio
    async def test_compile_concat_calls_ffmpeg(self):
        with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as f1, \
             tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as f2:
            clip1, clip2 = f1.name, f2.name

        try:
            ran_cmds = []

            async def fake_run(cmd):
                ran_cmds.append(cmd)

            self.compiler._run = fake_run
            await self.compiler._compile_concat([clip1, clip2], "/tmp/episode.mp4")

            assert len(ran_cmds) == 1
            cmd = ran_cmds[0]
            assert "ffmpeg" in cmd
            assert "-f" in cmd
            assert "concat" in cmd
        finally:
            os.unlink(clip1)
            os.unlink(clip2)

    @pytest.mark.asyncio
    async def test_compile_with_fade_calls_ffmpeg(self):
        with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as f1, \
             tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as f2:
            clip1, clip2 = f1.name, f2.name

        try:
            ran_cmds = []

            async def fake_run(cmd):
                ran_cmds.append(cmd)

            self.compiler._run = fake_run
            await self.compiler._compile_with_xfade([clip1, clip2], "/tmp/episode.mp4", 0.3)

            assert len(ran_cmds) == 1
            cmd = ran_cmds[0]
            assert "xfade" in " ".join(cmd)
        finally:
            os.unlink(clip1)
            os.unlink(clip2)

    @pytest.mark.asyncio
    async def test_compile_single_clip_no_fade(self):
        """Single clip with fade should just copy — no xfade filter needed."""
        with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as f:
            clip = f.name
        try:
            ran_cmds = []

            async def fake_run(cmd):
                ran_cmds.append(cmd)

            self.compiler._run = fake_run
            await self.compiler._compile_with_xfade([clip], "/tmp/out.mp4", 0.3)

            cmd = ran_cmds[0]
            assert "-filter_complex" not in cmd
            assert "-c" in cmd
            assert "copy" in cmd
        finally:
            os.unlink(clip)

    @pytest.mark.asyncio
    async def test_run_raises_on_nonzero_exit(self):
        """_run should raise RuntimeError when ffmpeg exits non-zero."""
        proc_mock = AsyncMock()
        proc_mock.returncode = 1
        proc_mock.communicate = AsyncMock(return_value=(b"", b"some ffmpeg error"))

        with patch("asyncio.create_subprocess_exec", return_value=proc_mock):
            with pytest.raises(RuntimeError, match="ffmpeg failed"):
                await self.compiler._run(["ffmpeg", "-i", "input.mp4", "output.mp4"])
