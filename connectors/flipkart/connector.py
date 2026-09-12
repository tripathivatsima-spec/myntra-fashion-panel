"""
connectors/flipkart/connector.py
----------------------------------
Flipkart platform connector — implements BaseConnector.

Access method: Playwright headless browser (JS rendering required).

Flipkart's listing pages use full client-side rendering: product data is
fetched via XHR from rome.api.flipkart.com after the page shell loads.
curl_cffi (static fetch) returns only the shell — no product data.
Playwright executes the page JS and waits for product cards to appear.

Search URL strategy:
  robots.txt disallows: /search?, *sort=*, *page=*
  ALLOWED: SID-based category paths (/clothing/tshirts/pr?sid=clo,ash,axe)
  The connector maps (gender, category) → SID URL, never uses /search?.

⚠ Known limitation (2026-06-18):
  Headless Playwright suppresses Flipkart's XHR data-fetch call (bot detection).
  In production, use non-headless Playwright or apply additional stealth measures.
  The connector is structurally complete; anti-detection is a separate concern.
  search() returns empty list if product cards don't render within timeout.

Prerequisites before first run:
  1. Review COMPLIANCE_NOTES.md — complete ToS review [REQUIRED].
  2. Verify SID-based category URLs resolve correctly for your target categories.
  3. Test with headless=False or a stealth-patched Playwright build.
"""

from __future__ import annotations

import asyncio
import logging
import urllib.parse
from datetime import date
from typing import Any

from connectors.base import (
    BaseConnector,
    ProductNotFoundError,
    ProductUnavailableError,
    SearchResult,
    ProductSnapshot,
    VariantSnapshot,
)
from connectors.flipkart import parser as flipkart_parser
from connectors.flipkart.robots_check import check_robots
from infrastructure.browser import BrowserFactory
from infrastructure.id_generator import make_internal_id
from storage.html_archive import HtmlArchive

logger = logging.getLogger(__name__)

PLATFORM = "flipkart"

# ---------------------------------------------------------------------------
# Category SID mapping
# Flipkart identifies categories via ?sid= parameter on category listing URLs.
# (gender, category) → SID string for /clothing/.../pr?sid=<SID>
# SIDs verified against live Flipkart as of 2026-06-18; re-verify before run.
# ---------------------------------------------------------------------------
_CATEGORY_SIDS: dict[tuple[str, str], tuple[str, str]] = {
    # (gender, category): (url_path, sid)
    ("men",   "tshirts"):  ("clothing/tshirts",  "clo,ash,axe"),
    ("men",   "shirts"):   ("clothing/shirts",   "clo,ash,msa"),
    ("men",   "trousers"): ("clothing/trousers", "clo,ash,pnt"),
    ("men",   "jeans"):    ("clothing/jeans",    "clo,ash,edy"),
    ("men",   "jackets"):  ("clothing/jackets",  "clo,ash,jck"),
    ("women", "tshirts"):  ("clothing/topswear", "clo,voh,bkp"),
    ("women", "kurtas"):   ("clothing/kurtas",   "clo,voh,irt"),
    ("women", "dresses"):  ("clothing/dresses",  "clo,voh,ewv"),
    ("women", "jeans"):    ("clothing/jeans",    "clo,voh,usg"),
}

# Selector to wait for before considering a search page loaded
_SEARCH_READY_SELECTOR = "div._1AtVbE"
_PRODUCT_READY_SELECTOR = "span.B_NuCI"

# Max time (ms) to wait for product cards to appear after page load
_RENDER_WAIT_MS = 15_000


class FlipkartConnector(BaseConnector):
    """
    Flipkart connector implementing BaseConnector via Playwright.

    One instance per workflow run. Browser lifecycle managed by the caller
    via BrowserFactory context manager.
    """

    def __init__(
        self,
        config: Any,
        browser_factory: BrowserFactory,
        rate_limiter: Any,
        archive: HtmlArchive,
        snapshot_date: date,
    ) -> None:
        super().__init__(config.platform_config(PLATFORM).__dict__)
        self._cfg          = config
        self._browser      = browser_factory
        self._rl           = rate_limiter
        self._archive      = archive
        self._snapshot_date = snapshot_date
        self._rl_config    = config.rate_limit_for(PLATFORM)
        self._platform_cfg = config.platform_config(PLATFORM)
        self._ranking_cfg  = config.ranking_config_for(PLATFORM)
        self._robots_checked = False

    # -----------------------------------------------------------------------
    # BaseConnector interface
    # -----------------------------------------------------------------------

    def check_robots(self) -> None:
        """
        Validate Flipkart's robots.txt. Call once before the first request.
        Raises RobotsDisallowedError if any target path is blocked.
        """
        user_agent = getattr(self._platform_cfg, "user_agent", "")
        result = check_robots(user_agent)
        self._robots_checked = True
        logger.info(
            "Flipkart robots.txt OK — checked %d paths at %s",
            len(result["checked_paths"]),
            result["fetched_at"],
        )

    async def search(
        self,
        query: str,
        filters: dict[str, Any],
        sort_order: str,
        page: int = 1,
    ) -> list[SearchResult]:
        """
        Fetch a Flipkart category listing page and return ranked products.

        Uses SID-based category URLs (robots.txt compliant). Maps the
        (gender, category) pair from filters to the correct SID URL.

        Args:
            query:      Used for audit logging only (not used in URL).
            filters:    Must include 'gender' and 'category' keys.
            sort_order: Stored on results for audit; not applied to URL
                        (sort parameters are disallowed by robots.txt).
            page:       Pagination — page parameter is also disallowed, so
                        only page=1 is supported without violating robots.txt.
                        Subsequent pages require scroll-based pagination which
                        is not implemented in this version.

        Returns:
            List of SearchResult dicts. Empty list if page did not render.
        """
        self._assert_robots_checked()

        gender   = filters.get("gender", "").lower()
        category = filters.get("category", "").lower()
        url      = self._build_search_url(gender, category)

        html = await self._fetch_page(
            url=url,
            wait_for=_SEARCH_READY_SELECTOR,
            label=f"search:{gender}/{category}:p{page}",
        )
        if html is None:
            return []

        self._archive.save_search(
            platform=PLATFORM,
            snapshot_date=self._snapshot_date,
            query=query,
            page=page,
            html=html,
        )

        products_per_page = self._ranking_cfg.products_per_page
        results = flipkart_parser.parse_search_results(
            html=html,
            query=query,
            sort_order=sort_order,
            applied_filters=filters,
            page=page,
            products_per_page=products_per_page,
        )

        logger.info(
            "search(%r, page=%d): found %d products",
            query, page, len(results),
        )
        return results  # type: ignore[return-value]

    async def get_product(
        self,
        platform_product_id: str,
    ) -> tuple[ProductSnapshot, VariantSnapshot]:
        """
        Fetch and parse a single Flipkart product page.

        Args:
            platform_product_id: Flipkart Product ID (starts with "itm").

        Returns:
            (ProductSnapshot, VariantSnapshot) tuple.

        Raises:
            ProductNotFoundError:    Product page returned 404 or soft-404.
            ProductUnavailableError: Page loaded but product data missing.
        """
        self._assert_robots_checked()

        url = self._build_product_url(platform_product_id)
        internal_id = make_internal_id(PLATFORM, platform_product_id)

        html = await self._fetch_page(
            url=url,
            wait_for=_PRODUCT_READY_SELECTOR,
            label=f"product:{platform_product_id}",
            not_found_check=self._is_404_page,
        )

        if html is None:
            raise ProductUnavailableError(
                platform=PLATFORM,
                platform_product_id=platform_product_id,
                reason="Page failed to load after retries",
            )

        self._archive.save_product(
            platform=PLATFORM,
            snapshot_date=self._snapshot_date,
            internal_product_id=internal_id,
            html=html,
        )

        parsed = flipkart_parser.parse_product_page(html)

        if not parsed or parsed.get("product_name") is None:
            raise ProductUnavailableError(
                platform=PLATFORM,
                platform_product_id=platform_product_id,
                reason="Parser returned no product name — page may not have rendered",
            )

        parsed["platform_product_id"] = platform_product_id
        parsed["product_url"] = url

        snapshot, variants = self._split_parsed(parsed, platform_product_id)
        return snapshot, variants  # type: ignore[return-value]

    def platform_product_id_from_url(self, url: str) -> str:
        """Extract Flipkart Product ID from a product URL."""
        pid = flipkart_parser.extract_product_id(url)
        if not pid:
            raise ValueError(f"Cannot extract Product ID from URL: {url!r}")
        return pid

    # -----------------------------------------------------------------------
    # URL builders
    # -----------------------------------------------------------------------

    def _build_search_url(self, gender: str, category: str) -> str:
        """
        Build a robots.txt-compliant category listing URL using SID mapping.
        Falls back to a generic fashion URL if the category isn't mapped.
        """
        base = self._platform_cfg.base_url
        key = (gender, category)
        if key in _CATEGORY_SIDS:
            path, sid = _CATEGORY_SIDS[key]
            return f"{base}/{path}/pr?sid={urllib.parse.quote(sid)}"
        # Fallback: men's fashion landing
        logger.warning(
            "No SID mapping for (gender=%r, category=%r). "
            "Using men's tshirts fallback. Add to _CATEGORY_SIDS in connector.py.",
            gender, category,
        )
        return f"{base}/clothing/tshirts/pr?sid=clo%2Cash%2Faxe"

    def _build_product_url(self, product_id: str) -> str:
        base = self._platform_cfg.base_url
        return f"{base}/product/p/{product_id}"

    # -----------------------------------------------------------------------
    # Page fetch via Playwright
    # -----------------------------------------------------------------------

    async def _fetch_page(
        self,
        url: str,
        wait_for: str,
        label: str,
        not_found_check: Any = None,
    ) -> str | None:
        """
        Fetch a URL via Playwright and return the rendered HTML.

        Waits for `wait_for` CSS selector to appear (product cards or name)
        before extracting HTML. Returns None if the selector doesn't appear
        within _RENDER_WAIT_MS — indicating the page did not render
        (typically due to bot detection suppressing XHR calls).

        Rate-limited and retried per rl_config settings.
        """
        import random

        rl_cfg    = self._rl_config
        max_attempts = rl_cfg.max_retries + 1

        for attempt in range(max_attempts):
            try:
                async with self._rl.acquire(PLATFORM):
                    page = await self._browser.new_page()
                    try:
                        await page.goto(url, wait_until="domcontentloaded",
                                        timeout=rl_cfg.page_load_timeout_seconds * 1000)

                        # Check for 404
                        status = page.url  # may have redirected
                        try:
                            await page.wait_for_selector(
                                wait_for, timeout=_RENDER_WAIT_MS
                            )
                        except Exception:
                            html = await page.content()
                            if not_found_check and not_found_check(html):
                                raise ProductNotFoundError(
                                    platform=PLATFORM,
                                    platform_product_id=label,
                                )
                            logger.warning(
                                "_fetch_page(%r): selector %r not found "
                                "within %dms — page may not have rendered "
                                "(bot detection or stale selector).",
                                label, wait_for, _RENDER_WAIT_MS,
                            )
                            return html  # Return shell HTML; caller handles empty parse

                        html = await page.content()

                        if not_found_check and not_found_check(html):
                            raise ProductNotFoundError(
                                platform=PLATFORM,
                                platform_product_id=label,
                            )

                        logger.debug(
                            "_fetch_page(%r): OK on attempt %d/%d, %d chars",
                            label, attempt + 1, max_attempts, len(html),
                        )
                        return html

                    finally:
                        await page.close()

            except ProductNotFoundError:
                raise

            except Exception as exc:
                if attempt < max_attempts - 1:
                    delay = min(
                        rl_cfg.backoff_base ** attempt,
                        rl_cfg.backoff_max_seconds,
                    )
                    if rl_cfg.backoff_jitter:
                        delay = random.uniform(0, delay)
                    logger.warning(
                        "_fetch_page(%r): attempt %d/%d failed: %s — retrying in %.1fs",
                        label, attempt + 1, max_attempts, exc, delay,
                    )
                    await asyncio.sleep(delay)
                else:
                    logger.error(
                        "_fetch_page(%r): all %d attempts failed. Last: %s",
                        label, max_attempts, exc,
                    )
                    return None

        return None

    # -----------------------------------------------------------------------
    # Helpers
    # -----------------------------------------------------------------------

    def _assert_robots_checked(self) -> None:
        if not self._robots_checked:
            raise RuntimeError(
                "FlipkartConnector.check_robots() must be called before "
                "search() or get_product(). Add it to your workflow startup."
            )

    @staticmethod
    def _is_404_page(html: str) -> bool:
        """
        Detect Flipkart 404 or bot-redirect pages.
        Flipkart serves the homepage when it detects a bot on product pages.
        """
        lower = html.lower()
        return (
            "page not found" in lower
            or "all categories | flipkart" in lower
            or "buy products online at best price" in lower
        )

    @staticmethod
    def _split_parsed(
        parsed: dict[str, Any],
        platform_product_id: str,
    ) -> tuple[ProductSnapshot, VariantSnapshot]:
        """Split flat parsed dict into (ProductSnapshot, VariantSnapshot)."""
        variant_keys = {"available_sizes", "available_colours", "out_of_stock_variants"}

        snapshot_data: dict[str, Any] = {
            k: v for k, v in parsed.items() if k not in variant_keys
        }
        sizes   = parsed.get("available_sizes")
        colours = parsed.get("available_colours")
        sku_count = None
        if sizes is not None:
            sku_count = len(sizes) * max(len(colours) if colours else 1, 1)

        variant_data: dict[str, Any] = {
            "platform_product_id":   platform_product_id,
            "available_sizes":       sizes,
            "available_colours":     colours,
            "out_of_stock_variants": parsed.get("out_of_stock_variants", []),
            "total_sku_count":       sku_count,
        }
        return snapshot_data, variant_data  # type: ignore[return-value]
