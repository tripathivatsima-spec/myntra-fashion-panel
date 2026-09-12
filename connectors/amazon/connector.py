"""
connectors/amazon/connector.py
--------------------------------
Amazon India connector — implements BaseConnector.

Architecture (dual-method):
  - Product data (pricing, ratings, availability, fulfilment):
      PA API 5.0 via PAAPIClient (authorised, compliant)
  - Search ranking position:
      PA API SearchItems response ordering (items returned in ranked order)
      HTML cross-validation available but not required by default

Prerequisites before first run:
  1. Register at https://affiliate-program.amazon.in/ (Amazon Associates India)
  2. Apply for PA API access in Associates dashboard
  3. Set environment variables (never in code):
       AMAZON_PA_API_ACCESS_KEY
       AMAZON_PA_API_SECRET_KEY
       AMAZON_PA_API_PARTNER_TAG

Usage (called by pipelines/discovery.py and pipelines/tracking.py):
    connector = AmazonConnector(
        config=cfg,
        browser_factory=browser,   # Used for robots check only
        rate_limiter=registry,
        archive=archive,
        snapshot_date=date.today().replace(day=1),
    )
    connector.check_robots()
    results = await connector.search("men tshirts india", {"category": "tshirts"}, "relevanceblender")
    snapshot, variants = await connector.get_product("B0CXK2PJ7F")
"""

from __future__ import annotations

import asyncio
import logging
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
from connectors.amazon import parser as amazon_parser
from connectors.amazon.pa_api import PAAPIClient, PAAPICredentialsError, PAAPIError
from connectors.amazon.robots_check import check_robots
from infrastructure.browser import BrowserFactory
from infrastructure.id_generator import make_internal_id
from storage.html_archive import HtmlArchive

logger = logging.getLogger(__name__)

PLATFORM = "amazon"

# PA API search index mapping: gender → Amazon search index name
_GENDER_TO_INDEX = {
    "women": "FashionWomen",
    "men":   "FashionMen",
    "kids":  "Kids",
    "":      "Fashion",
}

# PA API items per page (max 10 for free-tier; up to 10 per SearchItems call)
_ITEMS_PER_PAGE = 10

# Batch size for GetItems (PA API limit)
_GET_ITEMS_BATCH = 10


class AmazonConnector(BaseConnector):
    """
    Amazon India connector implementing BaseConnector.

    One instance per workflow run. PA API rate limit (1 req/s) is enforced
    by PAAPIClient internally — do not wrap calls in additional sleep loops.
    """

    def __init__(
        self,
        config: Any,
        browser_factory: BrowserFactory,   # For robots check
        rate_limiter: Any,                 # RateLimiterRegistry (unused — PA API self-limits)
        archive: HtmlArchive,
        snapshot_date: date,
        pa_client: PAAPIClient | None = None,
    ) -> None:
        super().__init__(config.platform_config(PLATFORM).__dict__)
        self._cfg           = config
        self._browser       = browser_factory
        self._rl            = rate_limiter
        self._archive       = archive
        self._snapshot_date = snapshot_date
        self._platform_cfg  = config.platform_config(PLATFORM)
        self._rl_config     = config.rate_limit_for(PLATFORM)
        self._robots_checked = False

        # PA API client — instantiated from env if not injected (for testing)
        self._pa: PAAPIClient | None = pa_client
        self._pa_available: bool | None = None  # lazily determined

    # -----------------------------------------------------------------------
    # BaseConnector interface
    # -----------------------------------------------------------------------

    def check_robots(self) -> None:
        """
        Validate Amazon India's robots.txt for browser-based paths.

        PA API calls bypass robots.txt entirely (authorised API traffic).
        This check only applies to the browser-based ranking cross-validation path.
        """
        user_agent = getattr(self._platform_cfg, "user_agent", "")
        result = check_robots(user_agent)
        self._robots_checked = True
        logger.info(
            "Amazon robots.txt OK — checked %d paths at %s",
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
        Search Amazon India via PA API SearchItems.

        Returns products in PA API result order, which corresponds to organic
        search ranking. Sponsored products are not flagged (PA API doesn't expose this).

        Args:
            query:      Search query (e.g. "men tshirts india").
            filters:    Applied filters dict (stored on results for audit).
                        Supports 'gender' key to select the right search index.
            sort_order: Sort parameter (mapped to PA API SortBy values).
            page:       Page number, 1-indexed (PA API max 10 pages).

        Returns:
            List of SearchResult dicts. Empty list on API error or no results.
        """
        self._assert_robots_checked()

        pa = self._get_pa_client()
        if pa is None:
            logger.warning(
                "Amazon PA API credentials not configured — "
                "search() returning empty. Set AMAZON_PA_API_ACCESS_KEY, "
                "AMAZON_PA_API_SECRET_KEY, AMAZON_PA_API_PARTNER_TAG."
            )
            return []

        gender = filters.get("gender", "")
        search_index = _GENDER_TO_INDEX.get(gender.lower(), "Fashion")
        pa_sort = _map_sort_order(sort_order)

        ranking_cfg = self._cfg.ranking_config_for(PLATFORM)
        products_per_page = getattr(ranking_cfg, "products_per_page", _ITEMS_PER_PAGE)

        logger.info(
            "PA API SearchItems: query=%r index=%s sort=%s page=%d",
            query, search_index, pa_sort, page,
        )

        try:
            response = await asyncio.to_thread(
                pa.search_items,
                keywords=query,
                search_index=search_index,
                sort_by=pa_sort,
                item_page=page,
                item_count=min(_ITEMS_PER_PAGE, products_per_page),
            )
        except PAAPICredentialsError as exc:
            logger.error("PA API credentials error: %s", exc)
            return []
        except PAAPIError as exc:
            logger.warning("PA API SearchItems failed (query=%r): %s", query, exc)
            return []

        results = amazon_parser.parse_search_response(
            response=response,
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
        Fetch full product data via PA API GetItems for a single ASIN.

        Args:
            platform_product_id: Amazon ASIN (10 characters).

        Returns:
            (ProductSnapshot, VariantSnapshot) tuple.

        Raises:
            ProductNotFoundError:    ASIN not accessible via PA API (delisted or invalid).
            ProductUnavailableError: PA API error not related to the ASIN itself.
        """
        self._assert_robots_checked()

        pa = self._get_pa_client()
        if pa is None:
            raise ProductUnavailableError(
                platform=PLATFORM,
                platform_product_id=platform_product_id,
                reason="PA API credentials not configured",
            )

        internal_id = make_internal_id(PLATFORM, platform_product_id)

        try:
            response = await asyncio.to_thread(
                pa.get_items,
                asins=[platform_product_id],
            )
        except PAAPICredentialsError as exc:
            raise ProductUnavailableError(
                platform=PLATFORM,
                platform_product_id=platform_product_id,
                reason=f"PA API credentials error: {exc}",
            ) from exc
        except PAAPIError as exc:
            if exc.status_code == 404:
                raise ProductNotFoundError(
                    platform=PLATFORM,
                    platform_product_id=platform_product_id,
                ) from exc
            raise ProductUnavailableError(
                platform=PLATFORM,
                platform_product_id=platform_product_id,
                reason=str(exc),
            ) from exc

        parsed = amazon_parser.parse_item_response(response, asin=platform_product_id)

        if parsed.get("_not_found"):
            raise ProductNotFoundError(
                platform=PLATFORM,
                platform_product_id=platform_product_id,
            )

        if not parsed:
            raise ProductUnavailableError(
                platform=PLATFORM,
                platform_product_id=platform_product_id,
                reason="PA API returned empty item data",
            )

        parsed["platform_product_id"] = platform_product_id
        parsed["product_url"] = parsed.get("product_url") or self._build_product_url(platform_product_id)

        # Archive is a no-op for PA API (no HTML to archive)
        snapshot, variants = self._split_parsed(parsed, platform_product_id)
        return snapshot, variants  # type: ignore[return-value]

    def platform_product_id_from_url(self, url: str) -> str:
        """Extract Amazon ASIN from a product URL."""
        asin = amazon_parser.extract_asin(url)
        if not asin:
            raise ValueError(f"Cannot extract ASIN from URL: {url!r}")
        return asin

    # -----------------------------------------------------------------------
    # URL builders
    # -----------------------------------------------------------------------

    def _build_product_url(self, asin: str) -> str:
        base = self._platform_cfg.base_url
        return f"{base}/dp/{asin}"

    # -----------------------------------------------------------------------
    # Helpers
    # -----------------------------------------------------------------------

    def _get_pa_client(self) -> PAAPIClient | None:
        """Lazily initialise PA API client. Returns None if credentials missing."""
        if self._pa is not None:
            return self._pa
        if self._pa_available is False:
            return None
        try:
            self._pa = PAAPIClient.from_env()
            self._pa_available = True
            logger.info("PA API client initialised (marketplace=amazon.in)")
            return self._pa
        except PAAPICredentialsError:
            self._pa_available = False
            return None

    def _assert_robots_checked(self) -> None:
        if not self._robots_checked:
            raise RuntimeError(
                "AmazonConnector.check_robots() must be called before "
                "search() or get_product(). Add it to your workflow startup."
            )

    @staticmethod
    def _split_parsed(
        parsed: dict[str, Any],
        platform_product_id: str,
    ) -> tuple[ProductSnapshot, VariantSnapshot]:
        """Split flat parsed dict into (ProductSnapshot, VariantSnapshot)."""
        variant_keys = {"available_sizes", "available_colours", "out_of_stock_variants"}

        snapshot_data = {k: v for k, v in parsed.items() if k not in variant_keys}
        variant_data: dict[str, Any] = {
            "platform_product_id":   platform_product_id,
            "available_sizes":       parsed.get("available_sizes"),
            "available_colours":     parsed.get("available_colours"),
            "out_of_stock_variants": parsed.get("out_of_stock_variants", []),
            "total_sku_count":       None,  # PA API doesn't expose SKU count
        }
        return snapshot_data, variant_data  # type: ignore[return-value]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _map_sort_order(sort_order: str) -> str:
    """
    Map internal sort_order strings to PA API SortBy values.

    PA API SortBy options for SearchItems:
        Relevance, Price:HighToLow, Price:LowToHigh, AvgCustomerReviews,
        NewestArrivals, Featured
    """
    _MAP = {
        "popularity":        "Relevance",
        "relevance":         "Relevance",
        "price_low_to_high": "Price:LowToHigh",
        "price_high_to_low": "Price:HighToLow",
        "rating":            "AvgCustomerReviews",
        "newest":            "NewestArrivals",
        "featured":          "Featured",
    }
    return _MAP.get(sort_order.lower(), "Relevance")
