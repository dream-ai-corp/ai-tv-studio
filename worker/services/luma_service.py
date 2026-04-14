"""
Luma AI (Dream Machine) video generation adapter.

Free tier available at lumalabs.ai/dream-machine.
Uses Playwright browser automation — no paid API required.
"""
import logging
from pathlib import Path

import httpx
from playwright.async_api import Browser, BrowserContext, Page, async_playwright

from worker.services.base_video_service import BaseVideoService, GenerationResult

logger = logging.getLogger(__name__)

_BASE_URL = "https://lumalabs.ai"
_APP_URL = f"{_BASE_URL}/dream-machine"


class LumaService(BaseVideoService):
    """Luma Dream Machine browser automation adapter."""

    def __init__(self, email: str, password: str) -> None:
        self._email = email
        self._password = password
        self._playwright = None
        self._browser: Browser | None = None
        self._context: BrowserContext | None = None
        self._page: Page | None = None

    async def login(self) -> None:
        self._playwright = await async_playwright().start()
        self._browser = await self._playwright.chromium.launch(
            headless=True,
            args=["--no-sandbox", "--disable-dev-shm-usage"],
        )
        self._context = await self._browser.new_context(
            viewport={"width": 1280, "height": 900},
        )
        self._page = await self._context.new_page()

        logger.info("Navigating to Luma login")
        await self._page.goto(_APP_URL, wait_until="networkidle")
        await self._page.wait_for_timeout(2000)

        # Handle Google/email login — find the email sign-in option
        try:
            await self._page.get_by_text("Sign in with email").click()
            await self._page.get_by_placeholder("Email").fill(self._email)
            await self._page.get_by_role("button", name="Continue").click()
            await self._page.get_by_placeholder("Password").fill(self._password)
            await self._page.get_by_role("button", name="Sign in").click()
            await self._page.wait_for_url(f"{_BASE_URL}/**", timeout=15000)
        except Exception as exc:
            logger.error("Luma login failed: %s", exc)
            raise

        logger.info("Luma login successful")

    async def close(self) -> None:
        if self._browser:
            await self._browser.close()
        if self._playwright:
            await self._playwright.stop()

    async def submit_prompt(self, prompt: str, duration_seconds: int = 10) -> str:
        page = self._page
        assert page

        await page.goto(_APP_URL, wait_until="networkidle")
        await page.wait_for_timeout(1500)

        textarea = page.get_by_placeholder("Describe your video")
        await textarea.click()
        await textarea.fill(prompt)
        await page.keyboard.press("Enter")

        await page.wait_for_timeout(3000)
        # Extract generation ID from URL or DOM
        current_url = page.url
        external_id = current_url.split("/")[-1].split("?")[0]
        if not external_id:
            raise RuntimeError("Could not extract Luma generation ID")

        logger.info("Luma generation submitted: %s", external_id)
        return external_id

    async def poll_status(self, external_id: str) -> GenerationResult:
        page = self._page
        assert page

        gen_url = f"{_APP_URL}/{external_id}"
        await page.goto(gen_url, wait_until="networkidle")
        await page.wait_for_timeout(1000)

        video_el = page.locator("video")
        if await video_el.count() > 0:
            download_url = await video_el.first.get_attribute("src") or ""
            return GenerationResult(external_id=external_id, download_url=download_url, status="done")

        return GenerationResult(external_id=external_id, download_url="", status="processing")

    async def download(self, download_url: str, output_path: str) -> str:
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        cookies = await self._context.cookies()
        cookie_header = "; ".join(f"{c['name']}={c['value']}" for c in cookies)

        async with httpx.AsyncClient(timeout=120, follow_redirects=True) as client:
            async with client.stream("GET", download_url, headers={"Cookie": cookie_header}) as resp:
                resp.raise_for_status()
                with open(output_path, "wb") as f:
                    async for chunk in resp.aiter_bytes(65536):
                        f.write(chunk)

        logger.info("Downloaded Luma clip to %s", output_path)
        return output_path
