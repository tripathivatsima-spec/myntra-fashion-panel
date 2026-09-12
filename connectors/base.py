"""
connectors/base.py
------------------
Abstract base class that every platform connector must implement.

Design principles:
- All platform-specific logic lives in subclasses. Nothing platform-specific here.
- The interface is intentionally minimal: search() and get_product() are the
  only required methods. Connectors may add helper methods internally.
- Both methods accept and return typed dicts (TypedDicts) defined below.
  This avoids dataclass proliferation while keeping field names explicit.
- Connectors are stateless across calls. The caller (workflow) manages
  rate limiting, retries, caching, and HTML archiving by wrapping calls
  through infrastructure modules.
"""

from __future__ import annotations

import abc
from typing import Any

from typing_extensions import TypedDict, NotRequired


# ---------------------------------------------------------------------------
# Shared TypedDicts — these are the contract between connectors and workflows
# ---------------------------------------------------------------------------

class SearchResult(TypedDict):
    """One product listing as it appears in a search results page."""
    platform_product_id: str          # Native ID (Style ID / ASIN / Product ID)
    product_name: str
    brand: NotRequired[str]
    ranking_position: int             # 1-indexed absolute position across all pages
    page_number: int
    position_on_page: int
    search_query: str
    sort_order: str
    applied_filters: dict[str, Any]
    original_price: float | None
    discounted_price: float | None
    discount_percentage: float | None
    sponsored_flag: bool
    bestseller_badge: bool
    product_url: str                  # For archiving only — not used as identifier
    raw_html_path: NotRequired[str]   # Path to gzipped HTML archive, if saved


class ProductSnapshot(TypedDict):
    """
    All time-varying fields for one product family, as of one scrape.
    Maps 1:1 to the monthly_snapshots table.
    Fields marked NotRequired may not be available on all platforms.
    """
    platform_product_id: str
    product_name: str
    brand: NotRequired[str]

    # Pricing
    original_price: float | None
    discounted_price: float | None
    discount_percentage: float | None
    shipping_fee: NotRequired[float | None]

    # Consumer engagement
    average_rating: float | None
    rating_count: int | None
    review_count: NotRequired[int | None]

    # Seller & fulfilment
    buy_box_seller: NotRequired[str | None]
    seller_count: NotRequired[int | None]
    fulfilment_method: NotRequired[str]   # 'platform_fulfilled' | 'seller_fulfilled' | 'unknown'

    # Availability
    stock_status: str | None             # 'in_stock' | 'out_of_stock' | 'limited'
    available_sizes_count: int | None
    available_colours_count: int | None

    # Logistics
    delivery_time: NotRequired[str | None]
    estimated_delivery_date: NotRequired[str | None]
    return_policy: NotRequired[str | None]

    # Badges
    sponsored_flag: NotRequired[bool]
    bestseller_badge: NotRequired[bool]

    # Detail metadata
    image_count: NotRequired[int | None]
    fabric_composition: NotRequired[str | None]
    country_of_origin: NotRequired[str | None]

    # Raw archive
    product_url: str
    raw_html_path: NotRequired[str]


class VariantSnapshot(TypedDict):
    """Variant-level data for one product family, as of one scrape."""
    platform_product_id: str
    available_sizes: list[str]
    available_colours: list[str]
    out_of_stock_variants: list[dict[str, str]]
    total_sku_count: int | None


# ---------------------------------------------------------------------------
# Abstract connector
# ---------------------------------------------------------------------------

class BaseConnector(abc.ABC):
    """
    Every platform connector must subclass this and implement:
      - search()
      - get_product()
      - check_robots()

    Connectors must NOT:
      - Implement their own rate limiting (handled by infrastructure.rate_limiter)
      - Implement their own retry logic (handled by infrastructure.retry)
      - Store state between calls (workflows are stateless per run)
      - Hard-code any configuration (read from config/ via ConfigLoader)
    """

    def __init__(self, config: dict[str, Any]) -> None:
        """
        Args:
            config: Platform-specific config dict, loaded from
                    config/platforms/{platform}.yaml by the caller.
        """
        self.config = config
        self.platform: str = config["platform"]  # must match platform_name enum

    @abc.abstractmethod
    def check_robots(self) -> None:
        """
        Fetch and parse the platform's robots.txt.
        Raises RobotsDisallowedError if any target path is disallowed.
        Must be called once at the start of each workflow run.
        """
        ...

    @abc.abstractmethod
    def search(
        self,
        query: str,
        filters: dict[str, Any],
        sort_order: str,
        page: int = 1,
    ) -> list[SearchResult]:
        """
        Execute a product search and return ranked results.

        Args:
            query:      Search string (from config/ranking.yaml)
            filters:    Applied filters dict (from config/ranking.yaml)
            sort_order: Sort parameter string (from config/ranking.yaml)
            page:       Page number (1-indexed)

        Returns:
            List of SearchResult dicts, ordered by ranking_position.
            ranking_position is absolute (accounts for page offset).
        """
        ...

    @abc.abstractmethod
    def get_product(self, platform_product_id: str) -> tuple[ProductSnapshot, VariantSnapshot]:
        """
        Fetch a single product page and return structured snapshot + variant data.

        Args:
            platform_product_id: Native platform identifier
                (Myntra: Style ID, Amazon: Parent ASIN, Flipkart: Product ID)

        Returns:
            Tuple of (ProductSnapshot, VariantSnapshot)

        Raises:
            ProductNotFoundError: If the product page returns 404 or equivalent.
            ProductUnavailableError: If the product is temporarily unavailable.
        """
        ...

    def platform_product_id_from_url(self, url: str) -> str:
        """
        Optional helper: extract native ID from a product URL.
        Default implementation raises NotImplementedError.
        Override in subclass if useful.
        """
        raise NotImplementedError(
            f"{self.__class__.__name__} does not implement platform_product_id_from_url"
        )


# ---------------------------------------------------------------------------
# Custom exceptions
# ---------------------------------------------------------------------------

class RobotsDisallowedError(Exception):
    """Raised when robots.txt disallows a target path. Aborts the run."""
    def __init__(self, platform: str, path: str) -> None:
        super().__init__(
            f"[{platform}] robots.txt disallows path: {path}. "
            "Review compliance docs before proceeding."
        )
        self.platform = platform
        self.path = path


class ProductNotFoundError(Exception):
    """Raised when a product page returns 404 or equivalent (delisting signal)."""
    def __init__(self, platform: str, platform_product_id: str) -> None:
        super().__init__(f"[{platform}] Product not found: {platform_product_id}")
        self.platform = platform
        self.platform_product_id = platform_product_id


class ProductUnavailableError(Exception):
    """Raised when a product is temporarily unavailable (not a delisting signal)."""
    def __init__(self, platform: str, platform_product_id: str, reason: str = "") -> None:
        super().__init__(
            f"[{platform}] Product temporarily unavailable: {platform_product_id}. {reason}"
        )
        self.platform = platform
        self.platform_product_id = platform_product_id


class ConnectorConfigError(Exception):
    """Raised when the connector config is missing required keys."""
    pass
