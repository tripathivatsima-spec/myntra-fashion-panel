"""
pipelines/tracking.py
----------------------
Myntra tracking workflow — runs after discovery every month.

What this does:
  1. Load all active + suspended panel products from products_master
  2. For each product, fetch the full product page via MyntraConnector.get_product()
  3. Merge the product detail into monthly_snapshots (preserving ranking fields
     written by discovery — ON CONFLICT only updates detail columns)
  4. Write variant data to product_variants (sizes, colours, OOS info)
  5. On HTTP 404:   append to delisted_products_log + set product_status='delisted'
  6. On unavailable: set product_status='suspended' (may return next month)
  7. Write a completed scraping_log entry

Relationship with discovery:
  - Discovery runs first: populates ranking_position, search_query, etc.
  - Tracking runs second: fills in average_rating, sizes, colours, delivery, etc.
    on the SAME monthly_snapshots row (via detail-only upsert).
  - For products NOT seen in discovery (missing from search results), tracking
    still fetches the product page. If the page returns 404 → signal delisting.
    If the page loads fine → product exists but ranked beyond the captured pages.

Rate limiting:
  The same MyntraConnector uses the same 10s/request token bucket as discovery.
  A full panel of ~360 products × 10s/product ≈ 60 minutes. Run overnight.

Usage (called by scripts/run_tracking.py):
    result = await run_tracking(
        platform="myntra",
        cfg=cfg,
        session=session,
        browser_factory=factory,
        rate_limiter=registry,
        archive=archive,
        snapshot_date=date.today().replace(day=1),
        dry_run=False,
        limit=None,     # None = all panel products
    )
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from typing import Any

from config.config_loader import Config
from connectors.base import ProductNotFoundError, ProductUnavailableError
from connectors.myntra.connector import MyntraConnector
from infrastructure.browser import BrowserFactory
from infrastructure.id_generator import make_internal_id
from infrastructure.rate_limiter import RateLimiterRegistry
from storage.html_archive import HtmlArchive
from storage.db import (
    get_active_panel,
    upsert_detail_snapshot,
    upsert_product_variant,
    log_delisting,
    mark_product_suspended,
    create_scraping_log,
    finalize_scraping_log,
)

logger = logging.getLogger(__name__)

PLATFORM = "myntra"


# ---------------------------------------------------------------------------
# Result dataclass
# ---------------------------------------------------------------------------

@dataclass
class TrackingResult:
    """Summary of a completed tracking run."""
    platform: str
    snapshot_date: date
    run_id: str | None

    products_attempted: int = 0
    products_succeeded: int = 0
    products_not_found: int = 0     # 404 → delisted
    products_unavailable: int = 0   # non-404 error page → suspended
    products_failed: int = 0        # unexpected errors

    errors: list[str] = field(default_factory=list)
    run_status: str = "completed"
    duration_seconds: float = 0.0

    @property
    def success_rate(self) -> float | None:
        if self.products_attempted == 0:
            return None
        return round(self.products_succeeded / self.products_attempted * 100, 1)


# ---------------------------------------------------------------------------
# Row builders
# ---------------------------------------------------------------------------

def _build_detail_snapshot_row(
    internal_product_id: str,
    snapshot: dict[str, Any],
    snapshot_date: date,
    scraper_version: str,
    parser_version: str,
) -> dict[str, Any]:
    """
    Build the monthly_snapshots upsert dict from a product page snapshot.

    Ranking fields (ranking_position, search_query, etc.) are included with
    None values so the INSERT works if there is no prior discovery row.
    The ON CONFLICT update clause in upsert_detail_snapshot() will only
    update detail columns, so if a discovery row already exists those
    None values are ignored.
    """
    return {
        # Identity — required for INSERT
        "internal_product_id": internal_product_id,
        "snapshot_date":       snapshot_date,
        # Tracking timestamp (will be updated on re-run)
        "scrape_timestamp":    datetime.now(tz=timezone.utc),
        "scraper_version":     scraper_version,
        "parser_version":      parser_version,
        # Pricing (from product page — more reliable than search card)
        "original_price":      snapshot.get("original_price"),
        "discounted_price":    snapshot.get("discounted_price"),
        "discount_percentage": snapshot.get("discount_percentage"),
        "shipping_fee":        snapshot.get("shipping_fee"),
        # Engagement
        "average_rating":      snapshot.get("average_rating"),
        "rating_count":        snapshot.get("rating_count"),
        "review_count":        snapshot.get("review_count"),
        # Seller
        "buy_box_seller":      snapshot.get("buy_box_seller"),
        "seller_count":        snapshot.get("seller_count"),
        "fulfilment_method":   snapshot.get("fulfilment_method", "unknown"),
        # Availability
        "stock_status":        snapshot.get("stock_status"),
        "available_sizes_count":    snapshot.get("available_sizes_count"),
        "available_colours_count":  snapshot.get("available_colours_count"),
        "out_of_stock_sizes_count": snapshot.get("out_of_stock_sizes_count"),
        # Logistics
        "delivery_time":          snapshot.get("delivery_time"),
        "estimated_delivery_date": snapshot.get("estimated_delivery_date"),
        "return_policy":          snapshot.get("return_policy"),
        # Metadata
        "image_count":         snapshot.get("image_count"),
        "fabric_composition":  snapshot.get("fabric_composition"),
        "country_of_origin":   snapshot.get("country_of_origin"),
        # seller_partner_id from product page buy-button order
        "seller_partner_id":   snapshot.get("seller_partner_id"),
        # Ranking fields — None here; preserved if discovery already wrote them
        "ranking_position":    None,
        "page_number":         None,
        "position_on_page":    None,
        "search_query":        None,
        "sort_order":          None,
        "applied_filters":     None,
        "sponsored_flag":      False,
        "bestseller_badge":    False,
    }


def _build_variant_row(
    internal_product_id: str,
    variants: dict[str, Any],
    snapshot_date: date,
    scraper_version: str,
    parser_version: str,
) -> dict[str, Any]:
    """Build the product_variants upsert dict from connector variant data."""
    return {
        "internal_product_id": internal_product_id,
        "snapshot_date":       snapshot_date,
        "scrape_timestamp":    datetime.now(tz=timezone.utc),
        "available_sizes":     variants.get("available_sizes"),
        "available_colours":   variants.get("available_colours"),
        "out_of_stock_variants": variants.get("out_of_stock_variants"),
        "total_sku_count":     variants.get("total_sku_count"),
        "scraper_version":     scraper_version,
        "parser_version":      parser_version,
    }


# ---------------------------------------------------------------------------
# Main workflow
# ---------------------------------------------------------------------------

async def run_tracking(
    platform: str,
    cfg: Config,
    session,                         # SQLAlchemy Session (or None if dry_run)
    browser_factory: BrowserFactory,
    rate_limiter: RateLimiterRegistry,
    archive: HtmlArchive,
    snapshot_date: date,
    *,
    dry_run: bool = False,
    limit: int | None = None,
) -> TrackingResult:
    """
    Execute the full Myntra tracking workflow.

    Args:
        platform:        Platform identifier ('myntra').
        cfg:             Validated Config bundle.
        session:         SQLAlchemy Session. Pass None to enable dry_run.
        browser_factory: BrowserFactory for Playwright contexts.
        rate_limiter:    RateLimiterRegistry for token-bucket rate limiting.
        archive:         HtmlArchive for raw page storage.
        snapshot_date:   First day of the observation month (YYYY-MM-01).
        dry_run:         If True, fetches pages and logs results — no DB writes.
        limit:           Process only this many products (for smoke testing).

    Returns:
        TrackingResult with run metrics.
    """
    if dry_run:
        logger.info("DRY RUN — no DB writes or HTML archiving")
    if session is None and not dry_run:
        raise ValueError("session must be provided unless dry_run=True")

    t_start = time.monotonic()
    result = TrackingResult(platform=platform, snapshot_date=snapshot_date, run_id=None)

    scraper_version = cfg.schema_version.scraper_version
    parser_version  = cfg.schema_version.parser_version

    # ------------------------------------------------------------------
    # 0. Create scraping log
    # ------------------------------------------------------------------
    log = None
    if not dry_run:
        config_snapshot = {
            "platform":        platform,
            "snapshot_date":   snapshot_date.isoformat(),
            "scraper_version": scraper_version,
            "parser_version":  parser_version,
        }
        log = create_scraping_log(
            session,
            platform=platform,
            workflow_type="tracking",
            scraper_version=scraper_version,
            parser_version=parser_version,
            config_snapshot=config_snapshot,
        )
        result.run_id = log.run_id
        session.commit()

    # ------------------------------------------------------------------
    # 1. Load active panel
    # ------------------------------------------------------------------
    if dry_run:
        # Dry run: still need panel list; use a read-only session or mock
        panel: dict[str, Any] = {}
        logger.warning(
            "Dry run: cannot read panel from DB without a session. "
            "Pass style IDs via --style-ids for targeted dry-run testing."
        )
    else:
        panel = get_active_panel(session, platform)
        logger.info(
            "Active panel: %d products (platform=%s)", len(panel), platform
        )

    if not panel:
        logger.warning("Panel is empty — nothing to track. Run discovery first.")
        result.run_status = "completed"
        result.duration_seconds = time.monotonic() - t_start
        if not dry_run and log:
            finalize_scraping_log(
                session, log,
                run_status="completed",
                request_count=0,
                products_attempted=0,
                products_succeeded=0,
                duration_seconds=int(result.duration_seconds),
            )
            session.commit()
        return result

    # Apply limit (for smoke tests)
    panel_items = list(panel.items())
    if limit:
        panel_items = panel_items[:limit]
        logger.info("Limit=%d applied — tracking %d/%d products", limit, len(panel_items), len(panel))

    # ------------------------------------------------------------------
    # 2. Initialise connector and check robots.txt
    # ------------------------------------------------------------------
    archive_impl = archive if not dry_run else _NullArchive()
    connector = MyntraConnector(
        config=cfg,
        browser_factory=browser_factory,
        rate_limiter=rate_limiter,
        archive=archive_impl,
        snapshot_date=snapshot_date,
    )
    try:
        connector.check_robots()
    except Exception as exc:
        msg = f"robots.txt check failed: {exc}"
        logger.error(msg)
        result.errors.append(msg)
        result.run_status = "failed"
        if not dry_run and log:
            finalize_scraping_log(
                session, log,
                run_status="failed",
                request_count=0,
                products_attempted=0,
                products_succeeded=0,
                duration_seconds=int(time.monotonic() - t_start),
                error_details=result.errors,
            )
            session.commit()
        return result

    # ------------------------------------------------------------------
    # 3. Fetch each product page
    # ------------------------------------------------------------------
    for style_id, pm_row in panel_items:
        internal_id = pm_row.internal_product_id if not dry_run else make_internal_id(platform, style_id)
        result.products_attempted += 1

        logger.info(
            "[%d/%d] Fetching product %s (style_id=%s)",
            result.products_attempted, len(panel_items),
            internal_id[:16], style_id,
        )

        try:
            snapshot, variants = await connector.get_product(style_id)

        except ProductNotFoundError:
            # 404 — product is gone. Log delisting.
            result.products_not_found += 1
            msg = f"ProductNotFound: style_id={style_id} internal_id={internal_id[:16]}"
            logger.warning(msg)
            result.errors.append(msg)

            if not dry_run:
                last_seen = getattr(pm_row, "last_seen_date", None) or snapshot_date
                log_delisting(
                    session,
                    internal_product_id=internal_id,
                    last_observed_date=last_seen,
                    delisting_date=snapshot_date,
                    detection_method="404_on_product_page",
                )
                session.commit()   # commit each delisting immediately
            continue

        except ProductUnavailableError as exc:
            # Product page loaded but product is unavailable (not a 404)
            result.products_unavailable += 1
            msg = f"ProductUnavailable: style_id={style_id} — {exc}"
            logger.warning(msg)
            result.errors.append(msg)

            if not dry_run:
                mark_product_suspended(session, internal_id)
                session.commit()
            continue

        except Exception as exc:
            # Unexpected error — log and continue; don't abort entire run
            result.products_failed += 1
            msg = (
                f"Unexpected error: style_id={style_id} "
                f"{type(exc).__name__}: {exc}"
            )
            logger.error(msg, exc_info=True)
            result.errors.append(msg)
            continue

        # ---- Success ------------------------------------------------
        if dry_run:
            _log_dry_run_product(style_id, snapshot, variants)
            result.products_succeeded += 1
            continue

        # Build and write snapshot detail row
        detail_row = _build_detail_snapshot_row(
            internal_product_id=internal_id,
            snapshot=snapshot,
            snapshot_date=snapshot_date,
            scraper_version=scraper_version,
            parser_version=parser_version,
        )
        upsert_detail_snapshot(session, detail_row)

        # Build and write variant row
        variant_row = _build_variant_row(
            internal_product_id=internal_id,
            variants=variants,
            snapshot_date=snapshot_date,
            scraper_version=scraper_version,
            parser_version=parser_version,
        )
        upsert_product_variant(session, variant_row)

        # Batch-commit every 10 products to limit transaction size
        if result.products_succeeded % 10 == 0:
            session.commit()
            logger.debug("Committed batch at %d products", result.products_succeeded)

        result.products_succeeded += 1
        logger.info(
            "  ✓ %s | ₹%s | %s | sizes=%d colours=%d",
            (snapshot.get("product_name") or "")[:35],
            f"{snapshot.get('discounted_price', '?'):,.0f}"
            if snapshot.get("discounted_price") else "?",
            snapshot.get("stock_status", "?"),
            snapshot.get("available_sizes_count") or 0,
            snapshot.get("available_colours_count") or 0,
        )

    # ------------------------------------------------------------------
    # 4. Final commit and status
    # ------------------------------------------------------------------
    if not dry_run:
        session.commit()

    total_failed = result.products_not_found + result.products_unavailable + result.products_failed
    total = result.products_attempted
    error_rate = total_failed / total if total > 0 else 0.0

    if total == 0 or result.products_succeeded == 0 and total_failed > 0:
        run_status = "failed"
    elif error_rate > 0.25:
        run_status = "partial"
    else:
        run_status = "completed"
    result.run_status = run_status

    duration = int(time.monotonic() - t_start)
    result.duration_seconds = duration

    if not dry_run and log:
        finalize_scraping_log(
            session, log,
            run_status=run_status,
            request_count=result.products_attempted,
            products_attempted=result.products_attempted,
            products_succeeded=result.products_succeeded,
            duration_seconds=duration,
            error_details=result.errors if result.errors else None,
        )
        session.commit()

    logger.info(
        "Tracking complete: platform=%s status=%s "
        "succeeded=%d not_found=%d unavailable=%d failed=%d duration=%ds",
        platform, run_status,
        result.products_succeeded,
        result.products_not_found,
        result.products_unavailable,
        result.products_failed,
        duration,
    )
    return result


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

class _NullArchive:
    """Drop-in for HtmlArchive that discards all HTML in dry-run mode."""
    def save_product(self, *a, **kw) -> None:
        pass
    def save_search(self, *a, **kw) -> None:
        pass


def _log_dry_run_product(
    style_id: str,
    snapshot: dict[str, Any],
    variants: dict[str, Any],
) -> None:
    """Print a single product's detail in dry-run mode."""
    name   = (snapshot.get("product_name") or "Unknown")[:45]
    price  = snapshot.get("discounted_price")
    mrp    = snapshot.get("original_price")
    rating = snapshot.get("average_rating")
    sizes  = variants.get("available_sizes") or []
    oos    = variants.get("out_of_stock_variants") or []
    fulfilment = snapshot.get("fulfilment_method", "?")

    price_str = f"₹{price:,.0f}" if price else "  —"
    mrp_str   = f"₹{mrp:,.0f}"   if mrp   else "  —"
    rating_str = f"{rating:.1f}★" if rating else "  —"

    print(
        f"  [{style_id}] {name}\n"
        f"    Price: {price_str} (MRP {mrp_str})  Rating: {rating_str}\n"
        f"    Sizes: {', '.join(sizes) or '—'}  OOS: {len(oos)}/{len(sizes)}\n"
        f"    Fulfilment: {fulfilment}  "
        f"Stock: {snapshot.get('stock_status', '?')}\n"
    )
