"""
Kling AI video generation adapter.

Uses Playwright browser automation to interact with klingai.com free tier.
No paid API required.

Flow:
  1. login()         → authenticate via email/password
  2. submit_prompt() → navigate to video generation, enter prompt, click generate
  3. poll_status()   → check if video is ready
  4. download()      → fetch mp4 to local disk
"""
import asyncio
import logging
import os
from pathlib import Path

import httpx
from playwright.async_api import Browser, BrowserContext, Page, async_playwright

from worker.services.base_video_service import BaseVideoService, GenerationResult

logger = logging.getLogger(__name__)

_BASE_URL = "https://klingai.com"
_LOGIN_URL = f"{_BASE_URL}/login"
_VIDEO_URL = f"{_BASE_URL}/text-to-video/new"


class KlingService(BaseVideoService):
    """Kling AI browser automation adapter."""

    def __init__(self, email: str, password: str) -> None:
        self._email = email
        self._password = password
        self._playwright = None
        self._browser: Browser | None = None
        self._context: BrowserContext | None = None
        self._page: Page | None = None

    # ── Lifecycle ─────────────────────────────────────────────────────────

    async def login(self) -> None:
        self._playwright = await async_playwright().start()
        self._browser = await self._playwright.chromium.launch(
            headless=True,
            args=["--no-sandbox", "--disable-dev-shm-usage"],
        )
        self._context = await self._browser.new_context(
            viewport={"width": 1280, "height": 900},
            user_agent=(
                "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            ),
        )
        self._page = await self._context.new_page()

        logger.info("Navigating to Kling login page")
        await self._page.goto(_LOGIN_URL, wait_until="networkidle")
        await self._page.wait_for_timeout(1000)

        # Fill email
        await self._page.get_by_placeholder("Email").fill(self._email)
        await self._page.get_by_placeholder("Password").fill(self._password)
        await self._page.get_by_role("button", name="Log in").click()

        # Wait for redirect to home
        await self._page.wait_for_url(f"{_BASE_URL}/**", timeout=15000)
        logger.info("Kling login successful")

    async def close(self) -> None:
        if self._browser:
            await self._browser.close()
        if self._playwright:
            await self._playwright.stop()

    # ── Core operations ───────────────────────────────────────────────────

    async def submit_prompt(self, prompt: str, duration_seconds: int = 10) -> str:
        page = self._page
        assert page, "Must call login() first"

        logger.info("Submitting prompt to Kling: %.60s…", prompt)
        await page.goto(_VIDEO_URL, wait_until="networkidle")
        await page.wait_for_timeout(1500)

        # Enter prompt in the textarea
        textarea = page.get_by_placeholder("Describe the video content")
        await textarea.click()
        await textarea.fill(prompt)

        # Select duration (10 seconds)
        try:
            duration_btn = page.get_by_role("button", name="10s")
            await duration_btn.click()
        except Exception:
            logger.warning("Could not set duration to 10s — using default")

        # Click generate
        await page.get_by_role("button", name="Generate").click()

        # Wait for the generation to be queued and grab the task ID from the URL or response
        await page.wait_for_timeout(3000)

        # Extract the task/generation ID from the current URL
        current_url = page.url
        external_id = current_url.split("/")[-1].split("?")[0]

        if not external_id or external_id == "new":
            # Try to get it from the page content (fallback)
            external_id = await page.evaluate(
                "() => document.querySelector('[data-task-id]')?.dataset?.taskId || ''"
            )

        if not external_id:
            raise RuntimeError("Could not extract task ID from Kling after submission")

        logger.info("Kling task submitted: %s", external_id)
        return external_id

    async def poll_status(self, external_id: str) -> GenerationResult:
        page = self._page
        assert page

        status_url = f"{_BASE_URL}/text-to-video/{external_id}"
        await page.goto(status_url, wait_until="networkidle")
        await page.wait_for_timeout(1000)

        # Check if video element is present (generation done)
        video_el = page.locator("video source")
        if await video_el.count() > 0:
            download_url = await video_el.first.get_attribute("src") or ""
            return GenerationResult(
                external_id=external_id,
                download_url=download_url,
                status="done",
            )

        # Check for error state
        error_el = page.locator("[class*='error']")
        if await error_el.count() > 0:
            error_text = await error_el.first.inner_text()
            return GenerationResult(
                external_id=external_id,
                download_url="",
                status="error",
                error=error_text,
            )

        return GenerationResult(
            external_id=external_id,
            download_url="",
            status="processing",
        )

    async def download(self, download_url: str, output_path: str) -> str:
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)

        # Use cookies from the browser context for authenticated downloads
        cookies = await self._context.cookies()
        cookie_header = "; ".join(f"{c['name']}={c['value']}" for c in cookies)

        async with httpx.AsyncClient(timeout=120, follow_redirects=True) as client:
            async with client.stream(
                "GET",
                download_url,
                headers={"Cookie": cookie_header},
            ) as resp:
                resp.raise_for_status()
                with open(output_path, "wb") as f:
                    async for chunk in resp.aiter_bytes(chunk_size=65536):
                        f.write(chunk)

        logger.info("Downloaded clip to %s (%d bytes)", output_path, Path(output_path).stat().st_size)
        return output_path
