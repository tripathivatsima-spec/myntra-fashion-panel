"""
pipelines/discovery.py
-----------------------
Myntra discovery workflow — Month 1 pilot.

What this does (runs once per month):
  1. Check robots.txt
  2. For every category × gender × query in categories.yaml:
       - Fetch `pages_to_capture` pages of search results
       - Accumulate all observed (style_id → search_result) pairs
  3. Deduplicate: for each style_id keep the search result with the lowest
     (best) ranking_position across all queries in this run
  4. Diff against the current active panel in products_master
  5. Insert newly-discovered products into products_master
  6. Upsert a monthly_snapshots row (ranking fields) for every observed product
  7. Update last_seen_date for products already in the panel
  8. Log products in the panel that were NOT seen this cycle (missing signal)
  9. Write a completed scraping_log entry

Design constraints:
  - No product is ever deleted from products_master (append-only panel)
  - A single search query failure does NOT abort the run; errors are collected
    and the run is marked 'partial' if the error rate exceeds the threshold
  - Dry-run mode skips all DB writes (for smoke-testing against live Myntra)
  - snapshot_date is always the first day of the current month

Usage (called by scripts/run_discovery.py):
    result = await run_discovery(
        platform="myntra",
        cfg=cfg,
        session=session,
        browser_factory=factory,
        rate_limiter=registry,
        archive=archive,
        snapshot_date=date.today().replace(day=1),
        dry_run=False,
        max_pages=None,   # None = use config value
    )
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from typing import Any

from config.config_loader import Config
from connectors.myntra.connector import MyntraConnector
from infrastructure.browser import BrowserFactory
from infrastructure.id_generator import make_internal_id
from infrastructure.rate_limiter import RateLimiterRegistry
from storage.html_archive import HtmlArchive
from storage.db import (
    get_active_panel,
    upsert_product_master,
    mark_product_active,
    bulk_update_last_seen,
    upsert_ranking_snapshot,
    create_scraping_log,
    finalize_scraping_log,
)

logger = logging.getLogger(__name__)

PLATFORM = "myntra"

# Products absent from search results for this many consecutive months
# before being flagged as SUSPENDED. Delisting logic is in pipelines/tracking.py.
MISSING_MONTHS_THRESHOLD = 2


# ---------------------------------------------------------------------------
# Result dataclass
# ---------------------------------------------------------------------------

@dataclass
class DiscoveryResult:
    """
    Summary of a completed discovery run.
    Returned by run_discovery() and logged by the CLI.
    """
    platform: str
    snapshot_date: date
    run_id: str | None

    # Search phase
    total_queries_attempted: int = 0
    total_pages_attempted: int = 0
    total_pages_succeeded: int = 0
    total_pages_empty: int = 0

    # Products
    products_observed: int = 0    # unique style IDs seen in any search result
    products_new: int = 0         # inserted into products_master
    products_existing: int = 0    # already in panel, last_seen_date updated
    products_reactivated: int = 0 # previously suspended; now active again
    products_missing: int = 0     # in panel but not seen in this cycle

    # Quality
    errors: list[str] = field(default_factory=list)
    run_status: str = "completed"  # 'completed' | 'partial' | 'failed'
    duration_seconds: float = 0.0


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _classify_price_tier(
    price: float | None,
    category: str,
    cfg: Config,
) -> str | None:
    """
    Assign a price tier using global fallback thresholds from price_tiers.yaml.

    The dynamic (percentile-based) classification requires a populated
    monthly_snapshots table and is computed separately by the sampling engine.
    At discovery time, we use static INR thresholds as an initial assignment.

    Returns:
        'budget' | 'mid_range' | 'premium' | None (if price is unknown)
    """
    if price is None:
        return None
    thresholds = cfg.price_tiers.global_fallback_thresholds.get(category)
    if thresholds is None:
        logger.warning("No price tier thresholds for category %r; skipping", category)
        return None
    if price <= thresholds.budget_max_inr:
        return "budget"
    elif price <= thresholds.mid_range_max_inr:
        return "mid_range"
    else:
        return "premium"


def _build_product_master_row(
    search_result: dict[str, Any],
    gender: str,
    category: str,
    price_tier: str | None,
    snapshot_date: date,
    cfg: Config,
    platform: str = PLATFORM,
) -> dict[str, Any]:
    """
    Build the dict for upsert_product_master() from a search result.

    Fields we have from the search card:
        platform_product_id, product_name, brand, discounted_price,
        original_price, product_url

    Fields we compute here:
        internal_product_id, platform, gender_segment, category,
        price_tier, stratum_id, first_seen_date, entry_month,
        cohort_year, panel_type, product_status, last_seen_date
    """
    style_id = search_result["platform_product_id"]
    internal_id = make_internal_id(platform, style_id)
    entry_month = snapshot_date.strftime("%Y-%m")
    cohort_year = snapshot_date.year

    stratum_id: str | None = None
    if price_tier is not None:
        stratum_id = cfg.stratum_id(platform, gender, category, price_tier)

    return {
        "internal_product_id": internal_id,
        "platform":            platform,
        "platform_product_id": style_id,
        "product_name":        search_result.get("product_name") or "Unknown",
        "brand":               search_result.get("brand"),
        "gender_segment":      gender,
        "category":            category,
        "price_tier":          price_tier,
        "stratum_id":          stratum_id,
        "first_seen_date":     snapshot_date,
        "last_seen_date":      snapshot_date,
        "entry_month":         entry_month,
        "cohort_year":         cohort_year,
        "product_status":      "active",
        "panel_type":          "fixed",  # all Month-1 products start as fixed
        "product_url":         search_result.get("product_url"),
    }


def _build_ranking_snapshot_row(
    search_result: dict[str, Any],
    snapshot_date: date,
    scraper_version: str,
    parser_version: str,
    gender: str,
    category: str,
    platform: str = PLATFORM,
) -> dict[str, Any]:
    """
    Build the dict for upsert_ranking_snapshot() from a search result.

    Only ranking and pricing fields are populated here. Product detail fields
    (sizes, colours, ratings, fulfilment) are added by the tracking workflow.
    """
    style_id = search_result["platform_product_id"]
    internal_id = make_internal_id(platform, style_id)

    # Merge search-level filters with the gender/category context so the
    # monthly_snapshots row is fully self-describing.
    applied_filters = dict(search_result.get("applied_filters") or {})
    applied_filters.setdefault("gender", gender)
    applied_filters.setdefault("category", category)

    return {
        "internal_product_id": internal_id,
        "snapshot_date":       snapshot_date,
        "scrape_timestamp":    datetime.now(tz=timezone.utc),
        "scraper_version":     scraper_version,
        "parser_version":      parser_version,
        # Ranking
        "ranking_position":    search_result.get("ranking_position"),
        "page_number":         search_result.get("page_number"),
        "position_on_page":    search_result.get("position_on_page"),
        "search_query":        search_result.get("search_query"),
        "sort_order":          search_result.get("sort_order"),
        "applied_filters":     applied_filters,
        "sponsored_flag":      search_result.get("sponsored_flag", False),
        "pla_slot":            search_result.get("pla_slot", False),
        "bestseller_badge":    search_result.get("bestseller_badge", False),
        "badge_text":          search_result.get("badge_text"),
        # Pricing (from search card)
        "original_price":      search_result.get("original_price"),
        "discounted_price":    search_result.get("discounted_price"),
        "discount_percentage": search_result.get("discount_percentage"),
        # Ratings & seller — also available in search card JSON
        "average_rating":      search_result.get("average_rating"),
        "rating_count":        search_result.get("rating_count"),
        "seller_partner_id":   search_result.get("seller_partner_id"),
        # Colour & listing metadata from search card
        "primary_colour":      search_result.get("primary_colour"),
        "catalogue_date":      search_result.get("catalogue_date"),
        "is_new_style":        search_result.get("is_new_style", False),
        # Tracking workflow fills in the rest; leave as None for now
        "fulfilment_method":   "unknown",
    }


# ---------------------------------------------------------------------------
# Main workflow
# ---------------------------------------------------------------------------

async def run_discovery(
    platform: str,
    cfg: Config,
    session,                     # SQLAlchemy Session (or None if dry_run)
    browser_factory: BrowserFactory,
    rate_limiter: RateLimiterRegistry,
    archive: HtmlArchive,
    snapshot_date: date,
    *,
    dry_run: bool = False,
    max_pages: int | None = None,
) -> DiscoveryResult:
    """
    Execute the full Myntra discovery workflow.

    Args:
        platform:        Platform identifier (currently always 'myntra').
        cfg:             Validated Config bundle.
        session:         SQLAlchemy Session. Callers should wrap in get_session().
                         Pass None to enable dry_run (no DB writes).
        browser_factory: BrowserFactory to create Playwright contexts.
        rate_limiter:    RateLimiterRegistry for token-bucket rate limiting.
        archive:         HtmlArchive for raw page storage.
        snapshot_date:   First day of the observation month (YYYY-MM-01).
        dry_run:         If True, search results are printed but nothing is
                         written to the DB or HTML archive.
        max_pages:       Override pages_to_capture from config (for testing).

    Returns:
        DiscoveryResult with run metrics.
    """
    if dry_run:
        logger.info("DRY RUN — no DB writes or HTML archiving will occur")
    if session is None and not dry_run:
        raise ValueError("session must be provided unless dry_run=True")

    t_start = time.monotonic()
    result = DiscoveryResult(platform=platform, snapshot_date=snapshot_date, run_id=None)

    scraper_version = cfg.schema_version.scraper_version
    parser_version  = cfg.schema_version.parser_version
    ranking_cfg = cfg.ranking_config_for(platform)
    pages_to_capture = max_pages or ranking_cfg.pages_to_capture
    sort_order = ranking_cfg.sort_order

    # ------------------------------------------------------------------
    # 0. Create scraping log (marks run as RUNNING)
    # ------------------------------------------------------------------
    log = None
    if not dry_run:
        config_snapshot = {
            "platform":         platform,
            "snapshot_date":    snapshot_date.isoformat(),
            "scraper_version":  scraper_version,
            "parser_version":   parser_version,
            "pages_to_capture": pages_to_capture,
            "sort_order":       sort_order,
        }
        log = create_scraping_log(
            session,
            platform=platform,
            workflow_type="discovery",
            scraper_version=scraper_version,
            parser_version=parser_version,
            config_snapshot=config_snapshot,
        )
        result.run_id = log.run_id
        session.commit()   # flush run_id to DB before long-running scrape

    # ------------------------------------------------------------------
    # 1. Initialise connector and check robots.txt
    # ------------------------------------------------------------------
    connector = MyntraConnector(
        config=cfg,
        browser_factory=browser_factory,
        rate_limiter=rate_limiter,
        archive=archive if not dry_run else _NullArchive(),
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
    # 2. Search phase — collect all observed products
    #    best_observed[style_id] = {**search_result, "gender": ..., "category": ...}
    # ------------------------------------------------------------------
    best_observed: dict[str, dict[str, Any]] = {}

    categories   = [c.id for c in cfg.categories.categories]
    genders      = [g.id for g in cfg.categories.gender_segments]

    for category in categories:
        for gender in genders:
            try:
                queries = cfg.search_queries_for(platform, category, gender)
            except KeyError:
                logger.debug(
                    "No queries defined for %s/%s/%s — skipping",
                    platform, category, gender,
                )
                continue

            filters = {"gender": gender, "category": category}

            for query in queries:
                result.total_queries_attempted += 1
                logger.info(
                    "Searching: category=%s gender=%s query=%r pages=1..%d",
                    category, gender, query, pages_to_capture,
                )

                for page in range(1, pages_to_capture + 1):
                    result.total_pages_attempted += 1
                    try:
                        page_results = await connector.search(
                            query=query,
                            filters=filters,
                            sort_order=sort_order,
                            page=page,
                        )
                    except Exception as exc:
                        msg = (
                            f"search({query!r}, page={page}) failed: "
                            f"{type(exc).__name__}: {exc}"
                        )
                        logger.warning(msg)
                        result.errors.append(msg)
                        # Don't break the page loop — try next page
                        continue

                    if not page_results:
                        result.total_pages_empty += 1
                        logger.info(
                            "  page %d returned 0 results — "
                            "stopping page loop for this query",
                            page,
                        )
                        break   # No products on page N → no point fetching N+1

                    result.total_pages_succeeded += 1
                    logger.info(
                        "  page %d: %d products found",
                        page, len(page_results),
                    )

                    for sr in page_results:
                        style_id = sr["platform_product_id"]
                        existing = best_observed.get(style_id)
                        rank = sr.get("ranking_position", 9999)

                        if existing is None or rank < existing.get("ranking_position", 9999):
                            best_observed[style_id] = {
                                **sr,
                                "_gender":   gender,
                                "_category": category,
                            }

    result.products_observed = len(best_observed)
    logger.info(
        "Search phase complete: %d unique products across %d/%d pages",
        result.products_observed,
        result.total_pages_succeeded,
        result.total_pages_attempted,
    )

    if dry_run:
        _print_dry_run_summary(best_observed, result)
        result.run_status = "completed"
        result.duration_seconds = time.monotonic() - t_start
        return result

    # ------------------------------------------------------------------
    # 3. Diff observed products vs. current panel
    # ------------------------------------------------------------------
    panel: dict[str, Any] = get_active_panel(session, platform)
    observed_style_ids = set(best_observed.keys())
    panel_style_ids    = set(panel.keys())

    new_style_ids      = observed_style_ids - panel_style_ids
    seen_style_ids     = observed_style_ids & panel_style_ids
    missing_style_ids  = panel_style_ids - observed_style_ids

    logger.info(
        "Diff: new=%d seen=%d missing=%d",
        len(new_style_ids), len(seen_style_ids), len(missing_style_ids),
    )

    # ------------------------------------------------------------------
    # 4. Insert new products into products_master
    # ------------------------------------------------------------------
    for style_id in new_style_ids:
        sr = best_observed[style_id]
        gender   = sr["_gender"]
        category = sr["_category"]
        price    = sr.get("discounted_price") or sr.get("original_price")
        tier     = _classify_price_tier(price, category, cfg)

        row = _build_product_master_row(
            search_result=sr,
            gender=gender,
            category=category,
            price_tier=tier,
            snapshot_date=snapshot_date,
            cfg=cfg,
        )
        inserted = upsert_product_master(session, row)
        if inserted:
            result.products_new += 1

    # ------------------------------------------------------------------
    # 5. Reactivate suspended products that reappeared
    # ------------------------------------------------------------------
    for style_id in seen_style_ids:
        existing = panel[style_id]
        if existing.product_status.value == "suspended":
            mark_product_active(session, existing.internal_product_id, snapshot_date)
            result.products_reactivated += 1

    result.products_existing = len(seen_style_ids) - result.products_reactivated

    # ------------------------------------------------------------------
    # 6. Upsert ranking snapshots for ALL observed products
    # ------------------------------------------------------------------
    for style_id, sr in best_observed.items():
        gender   = sr["_gender"]
        category = sr["_category"]

        snap_row = _build_ranking_snapshot_row(
            search_result=sr,
            snapshot_date=snapshot_date,
            scraper_version=scraper_version,
            parser_version=parser_version,
            gender=gender,
            category=category,
        )
        upsert_ranking_snapshot(session, snap_row)

    # ------------------------------------------------------------------
    # 7. Update last_seen_date for products already in panel
    # ------------------------------------------------------------------
    seen_internal_ids = [
        make_internal_id(platform, sid)
        for sid in (seen_style_ids | new_style_ids)   # new + existing all "seen"
    ]
    bulk_update_last_seen(session, seen_internal_ids, snapshot_date)

    # ------------------------------------------------------------------
    # 8. Log products missing from this cycle
    # ------------------------------------------------------------------
    result.products_missing = len(missing_style_ids)
    if missing_style_ids:
        logger.warning(
            "%d panel products were NOT seen in any search result this cycle. "
            "Missing style IDs: %s%s",
            len(missing_style_ids),
            ", ".join(sorted(missing_style_ids)[:10]),
            " ..." if len(missing_style_ids) > 10 else "",
        )
        # Note: suspension / delisting logic runs in pipelines/tracking.py
        # after consecutive-miss counts are evaluated.

    # ------------------------------------------------------------------
    # 9. Determine overall run status
    # ------------------------------------------------------------------
    attempted = result.total_pages_attempted
    failed    = attempted - result.total_pages_succeeded - result.total_pages_empty
    error_rate = failed / attempted if attempted > 0 else 0.0

    if result.products_observed == 0 and result.products_missing == 0:
        run_status = "failed"
    elif error_rate > 0.25:
        run_status = "partial"
    else:
        run_status = "completed"
    result.run_status = run_status

    # ------------------------------------------------------------------
    # 10. Finalise scraping log
    # ------------------------------------------------------------------
    duration = int(time.monotonic() - t_start)
    result.duration_seconds = duration

    if log:
        finalize_scraping_log(
            session, log,
            run_status=run_status,
            request_count=result.total_pages_attempted,
            products_attempted=result.products_observed,
            products_succeeded=result.products_new + result.products_existing + result.products_reactivated,
            duration_seconds=duration,
            error_details=result.errors if result.errors else None,
        )
        session.commit()

    logger.info(
        "Discovery complete: platform=%s status=%s "
        "new=%d existing=%d reactivated=%d missing=%d errors=%d duration=%ds",
        platform, run_status,
        result.products_new, result.products_existing,
        result.products_reactivated, result.products_missing,
        len(result.errors), duration,
    )
    return result


# ---------------------------------------------------------------------------
# Dry-run helpers
# ---------------------------------------------------------------------------

class _NullArchive:
    """Drop-in for HtmlArchive that discards all HTML in dry-run mode."""

    def save_product(self, *args, **kwargs) -> None:
        pass

    def save_search(self, *args, **kwargs) -> None:
        pass


def _print_dry_run_summary(
    best_observed: dict[str, dict],
    result: DiscoveryResult,
) -> None:
    """Print a human-readable summary to stdout (dry-run only)."""
    print(f"\n{'='*60}")
    print(f"DRY RUN — {result.platform.upper()} DISCOVERY")
    print(f"Snapshot date : {result.snapshot_date}")
    print(f"Pages fetched : {result.total_pages_succeeded}/{result.total_pages_attempted}")
    print(f"Unique products: {result.products_observed}")
    print(f"{'='*60}")

    if not best_observed:
        print("  (no products found)")
        return

    print(f"\n{'RANK':>5}  {'STYLE ID':>10}  {'PRICE':>8}  {'NAME':<40}")
    print("-" * 70)
    for sr in sorted(best_observed.values(), key=lambda r: r.get("ranking_position", 9999))[:30]:
        rank  = sr.get("ranking_position", "?")
        sid   = sr.get("platform_product_id", "?")
        price = sr.get("discounted_price")
        name  = (sr.get("product_name") or "")[:40]
        price_str = f"₹{price:,.0f}" if price else "  —"
        print(f"{rank:>5}  {sid:>10}  {price_str:>8}  {name}")

    if len(best_observed) > 30:
        print(f"  ... and {len(best_observed) - 30} more")
    print()
