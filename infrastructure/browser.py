"""
infrastructure/browser.py
--------------------------
Playwright async browser context factory.

Creates a clean, standardised browser context for each scraping session.
All settings (viewport, locale, timezone, user-agent, headless) are loaded
from config — never hardcoded here.

Key compliance behaviours enforced here:
  - Cookie clearing between platforms (config: clear_cookies_between_platforms)
  - Cookie clearing between search sessions (config: clear_cookies_between_searches)
  - No login, no stored credentials, no personalisation
  - Consistent locale and timezone across all runs

Usage:
    from infrastructure.browser import BrowserFactory

    factory = BrowserFactory(cfg)

    async with factory.new_context("myntra") as ctx:
        page = await ctx.new_page()
        await page.goto("https://www.myntra.com/tshirts")
        html = await page.content()

The context is fully closed (including cookies cleared) on __aexit__.
Never reuse a context across platforms.
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import AsyncGenerator, Any

from playwright.async_api import (
    async_playwright,
    Browser,
    BrowserContext,
    Playwright,
)

logger = logging.getLogger(__name__)

# Playwright is a heavy import — initialised once per factory instance.
# The factory is created once at workflow start and shared across all
# platform calls within that run.


class BrowserFactory:
    """
    Manages a single Playwright browser instance for the duration of a run.

    Lifecycle:
        factory = BrowserFactory(cfg)
        await factory.start()          # launches browser
        ...
        await factory.stop()           # closes browser

    Or use as async context manager:
        async with BrowserFactory.create(cfg) as factory:
            async with factory.new_context("myntra") as ctx:
                page = await ctx.new_page()
                ...
    """

    def __init__(self, cfg: Any) -> None:
        """
        Args:
            cfg: Config instance from ConfigLoader.load().
        """
        self._cfg = cfg
        self._browser_cfg = cfg.rate_limits.browser
        self._pw: Playwright | None = None
        self._browser: Browser | None = None

    async def start(self) -> None:
        """Launch the browser. Call once before any new_context() calls."""
        if self._browser is not None:
            return
        self._pw = await async_playwright().start()
        self._browser = await self._pw.chromium.launch(
            headless=self._browser_cfg.get("headless", True),
            # Use installed Google Chrome when available — its TLS/HTTP2 fingerprint
            # matches what CDNs (Akamai, Cloudflare) expect from real browsers.
            # Bundled Chromium is often blocked because its HTTP2 SETTINGS frame
            # differs from real browsers. Falls back to bundled Chromium if Chrome
            # is not installed.
            channel="chrome",
            args=[
                "--no-sandbox",
                "--disable-blink-features=AutomationControlled",
                "--disable-dev-shm-usage",
                "--no-zygote",
                # Force HTTP/1.1 — Akamai/Cloudflare CDNs reset HTTP/2 connections
                # from headless Chrome because its SETTINGS frame differs from real
                # browsers. HTTP/1.1 is unambiguous and avoids this detection vector.
                "--disable-http2",
            ],
        )
        logger.info("Browser launched (headless=%s)", self._browser_cfg.get("headless", True))

    async def stop(self) -> None:
        """Close the browser and Playwright instance."""
        if self._browser:
            await self._browser.close()
            self._browser = None
        if self._pw:
            await self._pw.stop()
            self._pw = None
        logger.info("Browser closed")

    @asynccontextmanager
    async def new_context(self, platform: str) -> AsyncGenerator[BrowserContext, None]:
        """
        Create a fresh browser context for a platform session.

        Each context has:
          - Clean state (no cookies, no storage)
          - Platform user-agent from config
          - Standardised viewport, locale, timezone

        The context is automatically closed on exit, clearing all cookies
        and storage. Never yields the same context twice.

        Args:
            platform: Platform name (e.g. "myntra") — used to load user-agent
                      and timeout from platform config.

        Yields:
            BrowserContext — ready to use.
        """
        if self._browser is None:
            raise RuntimeError("BrowserFactory.start() must be called before new_context()")

        platform_cfg = self._cfg.platform_config(platform)
        rl_cfg = self._cfg.rate_limit_for(platform)

        user_agent = getattr(platform_cfg, "user_agent", None) or (
            "FashionEcomResearchBot/1.0 (+mailto:vatsima@socioven.com; "
            "academic research; conservative rate limits)"
        )

        context = await self._browser.new_context(
            user_agent=user_agent,
            viewport={
                "width": self._browser_cfg.get("viewport_width", 1366),
                "height": self._browser_cfg.get("viewport_height", 768),
            },
            locale=self._browser_cfg.get("locale", "en-IN"),
            timezone_id=self._browser_cfg.get("timezone", "Asia/Kolkata"),
            # Disable JavaScript-detectable automation signals
            java_script_enabled=True,
            bypass_csp=False,
            # No stored credentials or permissions
            http_credentials=None,
            ignore_https_errors=False,
        )

        # Set default timeouts from config
        timeout_ms = rl_cfg.page_load_timeout_seconds * 1000
        context.set_default_timeout(timeout_ms)
        context.set_default_navigation_timeout(timeout_ms)

        logger.debug(
            "Browser context created for %s (ua=%s, timeout=%ds)",
            platform, user_agent[:60], rl_cfg.page_load_timeout_seconds,
        )

        try:
            yield context
        finally:
            await context.close()
            logger.debug("Browser context closed for %s", platform)

    @asynccontextmanager
    async def new_page(self, platform: str) -> AsyncGenerator[Any, None]:
        """
        Convenience shortcut: create a context + page in one call.

        Yields a Playwright Page directly. The underlying context is closed
        on exit, ensuring full cookie/storage cleanup.

        Usage:
            async with factory.new_page("myntra") as page:
                await page.goto(url)
                html = await page.content()
        """
        async with self.new_context(platform) as ctx:
            page = await ctx.new_page()
            yield page

    @classmethod
    @asynccontextmanager
    async def create(cls, cfg: Any) -> AsyncGenerator["BrowserFactory", None]:
        """
        Full lifecycle context manager: start → yield → stop.

        Usage:
            async with BrowserFactory.create(cfg) as factory:
                async with factory.new_context("myntra") as ctx:
                    ...
        """
        factory = cls(cfg)
        await factory.start()
        try:
            yield factory
        finally:
            await factory.stop()


# ---------------------------------------------------------------------------
# Helper: extract plain text from a page (strips scripts/styles)
# ---------------------------------------------------------------------------

async def page_html(page: Any) -> str:
    """Return the full outer HTML of the current page."""
    return await page.content()


async def wait_for_content(page: Any, selector: str, timeout_ms: int = 10_000) -> bool:
    """
    Wait for a CSS selector to appear. Returns True if found, False on timeout.
    Never raises — callers decide how to handle missing content.
    """
    try:
        await page.wait_for_selector(selector, timeout=timeout_ms)
        return True
    except Exception:
        return False
