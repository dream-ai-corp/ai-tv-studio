"""
Grok (xAI / X.com) video generation adapter.

Uses Playwright browser automation to interact with Grok on x.com.
No paid API required — browser automation only.

Requirements:
  - An X (Twitter) account with Grok access (X Premium recommended for video generation).

Flow:
  1. login()         → authenticate at x.com via multi-step login (username → Next → password → Log in)
  2. submit_prompt() → navigate to x.com/i/grok, send video generation prompt, detect generation card
  3. poll_status()   → check for <video> element in the Grok response; detect paywall/error
  4. download()      → stream mp4 to local disk with browser cookie auth
  5. close()         → tear down Playwright browser
"""
import logging
import uuid
from pathlib import Path

import httpx
from playwright.async_api import Browser, BrowserContext, Page, async_playwright

from worker.services.base_video_service import BaseVideoService, GenerationResult

logger = logging.getLogger(__name__)

_X_BASE_URL = "https://x.com"
_LOGIN_URL = f"{_X_BASE_URL}/login"
_GROK_URL = f"{_X_BASE_URL}/i/grok"

# How long to wait (ms) after navigation / interactions for React UI to settle
_NAV_SETTLE_MS = 2500
_INTERACT_SETTLE_MS = 2000

# Selectors — may need updating if X changes their DOM
_USERNAME_INPUT = 'input[autocomplete="username"]'
_PASSWORD_INPUT = 'input[autocomplete="current-password"]'
_NEXT_BTN = 'button:has-text("Next")'
_LOGIN_BTN = 'button:has-text("Log in")'
_GROK_TEXTAREA = 'textarea[placeholder]'  # Grok chat input
_VIDEO_LOCATOR = "article video, [data-testid='videoComponent'] video, div[class*='video'] video"
_PAYWALL_PHRASES = [
    "upgrade to premium",
    "subscribe to x premium",
    "x premium required",
    "grok is only available",
]


class GrokService(BaseVideoService):
    """Grok (xAI on X.com) browser automation adapter for video generation."""

    def __init__(self, email: str, password: str) -> None:
        self._email = email
        self._password = password
        self._playwright = None
        self._browser: Browser | None = None
        self._context: BrowserContext | None = None
        self._page: Page | None = None
        # Maps external_id (UUID) → conversation context needed to re-find the video
        self._generation_context: dict[str, str] = {}

    # ── Lifecycle ─────────────────────────────────────────────────────────

    async def login(self) -> None:
        """Open Chromium, navigate to x.com/login, handle two-step auth flow."""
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

        logger.info("Navigating to X login page")
        await self._page.goto(_LOGIN_URL, wait_until="networkidle")
        await self._page.wait_for_timeout(_NAV_SETTLE_MS)

        # Step 1 — username / email
        username_input = self._page.locator(_USERNAME_INPUT)
        await username_input.wait_for(state="visible", timeout=15000)
        await username_input.fill(self._email)
        await self._page.wait_for_timeout(_INTERACT_SETTLE_MS)

        next_btn = self._page.locator(_NEXT_BTN)
        await next_btn.first.click()
        await self._page.wait_for_timeout(_NAV_SETTLE_MS)

        # Step 2 — password
        password_input = self._page.locator(_PASSWORD_INPUT)
        await password_input.wait_for(state="visible", timeout=15000)
        await password_input.fill(self._password)
        await self._page.wait_for_timeout(_INTERACT_SETTLE_MS)

        login_btn = self._page.locator(_LOGIN_BTN)
        await login_btn.first.click()

        # Wait for post-login redirect (home timeline)
        await self._page.wait_for_url(f"{_X_BASE_URL}/**", timeout=20000)
        await self._page.wait_for_timeout(_NAV_SETTLE_MS)

        logger.info("X login successful (current URL: %s)", self._page.url)

    async def close(self) -> None:
        if self._browser:
            await self._browser.close()
        if self._playwright:
            await self._playwright.stop()

    # ── Core operations ───────────────────────────────────────────────────

    async def submit_prompt(self, prompt: str, duration_seconds: int = 10) -> str:
        """Navigate to Grok, submit a video generation prompt, return a job UUID."""
        page = self._page
        assert page, "Must call login() first"

        full_prompt = f"Generate a video of: {prompt}"
        logger.info("Navigating to Grok: %s", _GROK_URL)
        await page.goto(_GROK_URL, wait_until="networkidle")
        await page.wait_for_timeout(_NAV_SETTLE_MS)

        # Check for paywall before attempting submission
        await self._raise_if_paywall(page)

        # Locate the Grok chat textarea
        textarea = page.locator(_GROK_TEXTAREA).first
        await textarea.wait_for(state="visible", timeout=15000)
        await textarea.click()
        await textarea.fill(full_prompt)
        await page.wait_for_timeout(_INTERACT_SETTLE_MS)

        # Submit via Enter key (Grok uses Enter to send, Shift+Enter for newlines)
        await page.keyboard.press("Enter")
        logger.info("Prompt submitted to Grok: %.60s…", full_prompt)

        # Wait for Grok to begin processing (look for a response article appearing)
        await page.wait_for_timeout(3000)

        # Check paywall again — might appear after prompt is sent
        await self._raise_if_paywall(page)

        # Generate a UUID as the external ID (Grok does not expose a job ID in the DOM)
        external_id = str(uuid.uuid4())

        # Store the current URL so poll_status can navigate back to it
        self._generation_context[external_id] = page.url

        logger.info("Grok generation started, assigned external_id=%s", external_id)
        return external_id

    async def poll_status(self, external_id: str) -> GenerationResult:
        """
        Poll for a completed video generation.

        Re-navigates to the Grok conversation URL stored during submit_prompt(),
        then looks for a <video> element in the most recent Grok response.
        """
        page = self._page
        assert page

        conversation_url = self._generation_context.get(external_id, _GROK_URL)
        await page.goto(conversation_url, wait_until="networkidle")
        await page.wait_for_timeout(_NAV_SETTLE_MS)

        # Check for paywall / error state
        try:
            await self._raise_if_paywall(page)
        except RuntimeError as exc:
            return GenerationResult(
                external_id=external_id,
                download_url="",
                status="error",
                error=str(exc),
            )

        # Look for error indicators
        error_el = page.locator("[class*='error']:visible, [data-testid*='error']:visible")
        if await error_el.count() > 0:
            error_text = await error_el.first.inner_text()
            return GenerationResult(
                external_id=external_id,
                download_url="",
                status="error",
                error=error_text,
            )

        # Look for a video element in Grok's response
        video_el = page.locator(_VIDEO_LOCATOR)
        if await video_el.count() > 0:
            # Prefer the last video (most recent Grok response)
            last_video = video_el.last
            download_url = (
                await last_video.get_attribute("src")
                or await last_video.locator("source").first.get_attribute("src")
                or ""
            )

            if download_url:
                logger.info("Grok video ready for %s: %s", external_id, download_url[:80])
                return GenerationResult(
                    external_id=external_id,
                    download_url=download_url,
                    status="done",
                )

        logger.debug("Grok video not ready yet for %s", external_id)
        return GenerationResult(
            external_id=external_id,
            download_url="",
            status="processing",
        )

    async def download(self, download_url: str, output_path: str) -> str:
        """Stream the mp4 from download_url to output_path using browser cookies."""
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)

        cookies = await self._context.cookies()
        cookie_header = "; ".join(f"{c['name']}={c['value']}" for c in cookies)

        async with httpx.AsyncClient(timeout=120, follow_redirects=True) as client:
            async with client.stream(
                "GET",
                download_url,
                headers={
                    "Cookie": cookie_header,
                    "User-Agent": (
                        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                        "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
                    ),
                },
            ) as resp:
                resp.raise_for_status()
                with open(output_path, "wb") as f:
                    async for chunk in resp.aiter_bytes(chunk_size=65536):
                        f.write(chunk)

        logger.info(
            "Downloaded Grok clip to %s (%d bytes)",
            output_path,
            Path(output_path).stat().st_size,
        )
        return output_path

    # ── Helpers ───────────────────────────────────────────────────────────

    async def _raise_if_paywall(self, page: Page) -> None:
        """Raise RuntimeError if a Premium / paywall prompt is detected."""
        try:
            body_text = (await page.locator("body").inner_text()).lower()
        except Exception:
            return

        for phrase in _PAYWALL_PHRASES:
            if phrase in body_text:
                raise RuntimeError(
                    f"Grok paywall detected ('{phrase}'). "
                    "Video generation requires an X Premium account."
                )
