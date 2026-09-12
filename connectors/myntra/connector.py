"""
connectors/myntra/connector.py
--------------------------------
Myntra platform connector — implements BaseConnector.

Orchestrates:
  - robots.txt check (once per run, on first use)
  - Rate limiting (via RateLimiterRegistry)
  - Retry with exponential backoff
  - Playwright page navigation
  - HTML archiving
  - Parsing (delegated to parser.py)

All platform-specific URL patterns and CSS selectors live in
config/platforms/myntra.yaml and connectors/myntra/parser.py respectively.
This file contains only orchestration logic.

Usage (called by pipelines/discovery.py and pipelines/tracking.py):
    async with BrowserFactory.create(cfg) as browser:
        connector = MyntraConnector(
            config=cfg,
            browser_factory=browser,
            rate_limiter=RateLimiterRegistry.from_config(cfg),
            archive=HtmlArchive(),
            snapshot_date=date.today().replace(day=1),
        )
        await connector.check_robots()
        results = await connector.search("women tshirts", {}, "popularity", page=1)
        snapshot, variants = await connector.get_product("12345678")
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
from connectors.myntra import parser as myntra_parser
from connectors.myntra.robots_check import check_robots
from infrastructure.browser import BrowserFactory, page_html, wait_for_content
from infrastructure.id_generator import make_internal_id
from infrastructure.retry import with_retry, AbortRetryError, HTTPStatusError
from storage.html_archive import HtmlArchive

logger = logging.getLogger(__name__)

PLATFORM = "myntra"


class MyntraConnector(BaseConnector):
    """
    Myntra connector implementing BaseConnector.

    One instance is created per workflow run and shared across all products
    in that run. Not safe to share across concurrent runs.
    """

    def __init__(
        self,
        config: Any,
        browser_factory: BrowserFactory,
        rate_limiter: Any,           # RateLimiterRegistry
        archive: HtmlArchive,
        snapshot_date: date,
    ) -> None:
        super().__init__(config.platform_config(PLATFORM).__dict__)
        self._cfg         = config
        self._browser     = browser_factory
        self._rl          = rate_limiter
        self._archive     = archive
        self._snapshot_date = snapshot_date
        self._rl_config   = config.rate_limit_for(PLATFORM)
        self._platform_cfg = config.platform_config(PLATFORM)
        self._ranking_cfg  = config.ranking_config_for(PLATFORM)
        self._robots_checked = False

    # -----------------------------------------------------------------------
    # BaseConnector interface
    # -----------------------------------------------------------------------

    def check_robots(self) -> None:
        """
        Validate Myntra's robots.txt. Call once before the first request.
        Raises RobotsDisallowedError if any target path is blocked.
        """
        user_agent = getattr(self._platform_cfg, "user_agent", "")
        result = check_robots(user_agent)
        self._robots_checked = True
        logger.info(
            "Myntra robots.txt OK — checked %d paths at %s",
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
        Execute a search on Myntra and return ranked product results.

        Navigates to the search results page, waits for product cards to render,
        archives the raw HTML, and parses with parser.parse_search_results().

        Args:
            query:       Search query string (e.g. "women tshirts")
            filters:     Applied filters dict (stored on results for audit)
            sort_order:  Sort parameter (e.g. "popularity")
            page:        Page number, 1-indexed

        Returns:
            List of SearchResult dicts ordered by ranking_position.
            Empty list if no results or page failed to load.
        """
        self._assert_robots_checked()

        url = self._build_search_url(query, sort_order, page, category=filters.get("category", ""))
        products_per_page = self._ranking_cfg.products_per_page
        html = await self._fetch_page(
            url=url,
            wait_for=self._SEARCH_CONTENT_SELECTOR,
            label=f"search:{query!r}:p{page}",
        )
        if html is None:
            return []

        # Archive the raw search results page
        self._archive.save_search(
            platform=PLATFORM,
            snapshot_date=self._snapshot_date,
            query=query,
            page=page,
            html=html,
        )

        results = myntra_parser.parse_search_results(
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
        Fetch and parse a single Myntra product page.

        Args:
            platform_product_id: Myntra Style ID (numeric string)

        Returns:
            (ProductSnapshot, VariantSnapshot) tuple.

        Raises:
            ProductNotFoundError:    Style ID returns 404 / page not found.
            ProductUnavailableError: Page loaded but product unavailable.
        """
        self._assert_robots_checked()

        url = self._build_product_url(platform_product_id)
        internal_id = make_internal_id(PLATFORM, platform_product_id)

        html = await self._fetch_page(
            url=url,
            wait_for=self._PRODUCT_CONTENT_SELECTOR,
            label=f"product:{platform_product_id}",
            not_found_check=self._is_404_page,
        )

        if html is None:
            raise ProductUnavailableError(
                platform=PLATFORM,
                platform_product_id=platform_product_id,
                reason="Page failed to load after retries",
            )

        # Archive raw product HTML
        self._archive.save_product(
            platform=PLATFORM,
            snapshot_date=self._snapshot_date,
            internal_product_id=internal_id,
            html=html,
        )

        parsed = myntra_parser.parse_product_page(html)

        # Attach identity fields
        parsed["platform_product_id"] = platform_product_id
        parsed["product_url"] = url

        # Split into snapshot + variant
        snapshot, variants = self._split_parsed(parsed, platform_product_id)
        return snapshot, variants  # type: ignore[return-value]

    def platform_product_id_from_url(self, url: str) -> str:
        """Extract Myntra Style ID from a product URL."""
        style_id = myntra_parser.extract_style_id(url)
        if not style_id:
            raise ValueError(f"Cannot extract Style ID from URL: {url!r}")
        return style_id

    # -----------------------------------------------------------------------
    # URL builders
    # -----------------------------------------------------------------------

    # Myntra search URL pattern:
    # https://www.myntra.com/{category_slug}?rawQuery={encoded_query}&sort={sort}&p={page}
    # We use the query itself as the path segment (Myntra accepts this).

    def _build_search_url(
        self, query: str, sort_order: str, page: int, category: str = ""
    ) -> str:
        encoded_query = urllib.parse.quote_plus(query)
        base = self._platform_cfg.base_url
        # Myntra URLs use the category as the path segment:
        # https://www.myntra.com/tshirts?rawQuery=women+tshirts&sort=popularity
        path_part = category.lower() if category else (query.split()[0].lower() if query else "products")
        url = f"{base}/{path_part}?rawQuery={encoded_query}&sort={sort_order}"
        if page > 1:
            url += f"&p={page}"
        return url

    def _build_product_url(self, style_id: str) -> str:
        base = self._platform_cfg.base_url
        return f"{base}/{style_id}"

    # -----------------------------------------------------------------------
    # Page fetch with rate limiting, retry, and bot-detection handling
    # -----------------------------------------------------------------------

    # CSS selectors used to determine when a page has loaded
    _SEARCH_CONTENT_SELECTOR  = "li.product-base"
    _PRODUCT_CONTENT_SELECTOR = "h1.pdp-name, div.pdp-price-section"

    async def _fetch_page(
        self,
        url: str,
        wait_for: str,
        label: str,
        not_found_check: Any = None,
    ) -> str | None:
        """
        Fetch a URL and return HTML using curl_cffi (Chrome TLS impersonation).

        curl_cffi impersonates Chrome's exact TLS fingerprint, bypassing
        Akamai/Cloudflare JA3/JA4 bot detection that blocks Playwright.
        Myntra's search and product pages are server-rendered, so raw HTML
        is sufficient for parsing.

        Rate-limited and retried. Returns None on unrecoverable error.
        """
        import random
        from curl_cffi.requests import AsyncSession
        from curl_cffi import CurlHttpVersion

        rl_cfg = self._rl_config
        max_attempts = rl_cfg.max_retries + 1
        # curl_cffi impersonates Chrome TLS — UA must match or Akamai blocks.
        ua = (
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/124.0.0.0 Safari/537.36"
        )

        for attempt in range(max_attempts):
            try:
                async with self._rl.acquire(PLATFORM):
                    async with AsyncSession(impersonate="chrome124") as session:
                        resp = await session.get(
                            url,
                            http_version=CurlHttpVersion.V1_1,
                            headers={
                                "User-Agent": ua,
                                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
                                "Accept-Language": "en-IN,en;q=0.9",
                                "Accept-Encoding": "gzip, deflate, br",
                                "DNT": "1",
                                "Connection": "keep-alive",
                                "Upgrade-Insecure-Requests": "1",
                            },
                            timeout=rl_cfg.page_load_timeout_seconds,
                        )

                        status = resp.status_code

                        if status in rl_cfg.abort_on_status:
                            raise AbortRetryError(status_code=status, url=url)

                        if status in rl_cfg.retry_on_status:
                            raise HTTPStatusError(status, url=url, platform=PLATFORM)

                        html = resp.text

                        if not_found_check and not_found_check(html):
                            raise AbortRetryError(status_code=404, url=url)

                        logger.debug(
                            "_fetch_page(%r): OK on attempt %d/%d, status=%d, %d chars",
                            label, attempt + 1, max_attempts, status, len(html),
                        )
                        return html

            except AbortRetryError as exc:
                if exc.status_code == 404:
                    raise ProductNotFoundError(
                        platform=PLATFORM,
                        platform_product_id=label,
                    ) from exc
                logger.error("_fetch_page(%r): abort status %d", label, exc.status_code)
                return None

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
                "MyntraConnector.check_robots() must be called before "
                "search() or get_product(). Add it to your workflow startup."
            )

    @staticmethod
    def _is_404_page(html: str) -> bool:
        """
        Detect Myntra's soft-404 page (returns HTTP 200 but shows 'page not found').
        Update this if Myntra changes their error page copy.
        """
        lower = html.lower()
        return (
            "page not found" in lower or
            "oops! nothing here" in lower or
            "we couldn't find any results" in lower
        )

    @staticmethod
    def _split_parsed(
        parsed: dict[str, Any],
        platform_product_id: str,
    ) -> tuple[ProductSnapshot, VariantSnapshot]:
        """Split the flat parsed dict into snapshot + variant TypedDicts."""
        variant_keys = {"available_sizes", "available_colours", "out_of_stock_variants"}

        snapshot_data: dict[str, Any] = {
            k: v for k, v in parsed.items() if k not in variant_keys
        }
        variant_data: dict[str, Any] = {
            "platform_product_id": platform_product_id,
            "available_sizes":        parsed.get("available_sizes"),
            "available_colours":      parsed.get("available_colours"),
            "out_of_stock_variants":  parsed.get("out_of_stock_variants", []),
            "total_sku_count": (
                (parsed.get("available_sizes_count") or 0) *
                max(parsed.get("available_colours_count") or 1, 1)
            ) or None,
        }

        return snapshot_data, variant_data  # type: ignore[return-value]
