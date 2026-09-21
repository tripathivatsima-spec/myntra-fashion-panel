"""
storage/db.py
-------------
Database session management and core upsert helpers.

All DB writes in this pipeline go through this module — connectors and pipelines
never import SQLAlchemy directly. This keeps the DB interaction surface small
and testable.

Usage:
    from storage.db import make_session_factory, get_session, upsert_product_master

    session_factory, engine = make_session_factory()

    with get_session(session_factory) as session:
        upsert_product_master(session, {...})
"""

from __future__ import annotations

import logging
from contextlib import contextmanager
from datetime import date, datetime, timezone
from typing import Any, Generator

from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session, sessionmaker

from models.base import Base, engine_factory
from models.products_master import ProductsMaster, ProductStatus
from models.monthly_snapshots import MonthlySnapshot
from models.product_variants import ProductVariant
from models.delisted_products_log import DelistedProductsLog
from models.scraping_logs import ScrapingLog, WorkflowType, RunStatus

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Engine / session factory
# ---------------------------------------------------------------------------

def make_session_factory(database_url: str | None = None):
    """
    Build and return (session_factory, engine).

    Uses engine_factory() from models.base, which reads DATABASE_URL from env
    if no URL is explicitly passed.

    Returns:
        (sessionmaker, Engine) tuple
    """
    engine = engine_factory(database_url)
    factory = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    return factory, engine


@contextmanager
def get_session(session_factory) -> Generator[Session, None, None]:
    """
    Context manager yielding a SQLAlchemy Session.

    Commits on clean exit, rolls back on any exception, always closes.

    Usage:
        with get_session(factory) as session:
            session.add(obj)
        # commit happens here
    """
    session: Session = session_factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


# ---------------------------------------------------------------------------
# Panel queries
# ---------------------------------------------------------------------------

def get_active_panel(
    session: Session,
    platform: str,
) -> dict[str, ProductsMaster]:
    """
    Return all active + suspended products for a platform.

    Keyed by platform_product_id so callers can O(1)-look up whether a
    newly observed style ID is already in the panel.

    Suspended products are included because they may reappear — if they do,
    we update their status back to active rather than inserting a duplicate.
    """
    rows = session.execute(
        select(ProductsMaster).where(
            ProductsMaster.platform == platform,
            ProductsMaster.product_status.in_([
                ProductStatus.ACTIVE,
                ProductStatus.SUSPENDED,
            ])
        )
    ).scalars().all()
    return {row.platform_product_id: row for row in rows}


# ---------------------------------------------------------------------------
# Product master upserts
# ---------------------------------------------------------------------------

def upsert_product_master(session: Session, data: dict[str, Any]) -> bool:
    """
    Insert a new product row. No-op (skip) if already present.

    The internal_product_id is a SHA-256 hash computed offline; collision is
    effectively impossible. We use ON CONFLICT DO NOTHING rather than a
    pre-flight SELECT to keep this race-condition-safe and single-round-trip.

    Args:
        session: Active SQLAlchemy session (not committed yet).
        data:    Dict of ProductsMaster column values.

    Returns:
        True if a new row was inserted; False if skipped (already exists).
    """
    stmt = pg_insert(ProductsMaster).values(**data)
    stmt = stmt.on_conflict_do_nothing(index_elements=["internal_product_id"])
    result = session.execute(stmt)
    inserted = result.rowcount == 1
    if inserted:
        logger.debug(
            "upsert_product_master: new product %s (%s)",
            data.get("platform_product_id"), data.get("product_name", "")[:40],
        )
    return inserted


def mark_product_active(
    session: Session,
    internal_product_id: str,
    seen_date: date,
) -> None:
    """
    Reset a previously-suspended product to active and update last_seen_date.
    Called when a suspended product reappears in search results.
    """
    session.execute(
        update(ProductsMaster)
        .where(ProductsMaster.internal_product_id == internal_product_id)
        .values(
            product_status=ProductStatus.ACTIVE,
            last_seen_date=seen_date,
        )
    )


def bulk_update_last_seen(
    session: Session,
    internal_product_ids: list[str],
    seen_date: date,
) -> None:
    """
    Batch-update last_seen_date for existing products observed in this run.
    Also resets status to ACTIVE in case any were previously SUSPENDED.

    Uses a single UPDATE ... WHERE id IN (...) to minimise round-trips.
    """
    if not internal_product_ids:
        return
    session.execute(
        update(ProductsMaster)
        .where(ProductsMaster.internal_product_id.in_(internal_product_ids))
        .values(
            last_seen_date=seen_date,
            product_status=ProductStatus.ACTIVE,
        )
    )
    logger.debug(
        "bulk_update_last_seen: updated %d products to last_seen=%s",
        len(internal_product_ids), seen_date,
    )


# ---------------------------------------------------------------------------
# Snapshot upserts
# ---------------------------------------------------------------------------

def upsert_ranking_snapshot(session: Session, data: dict[str, Any]) -> None:
    """
    Insert or update a monthly_snapshots row (ranking fields only).

    Discovery writes ranking data (position, price from search card, etc.).
    Tracking later adds product detail fields (sizes, colours, rating, etc.)
    to the same row via a second upsert.

    On conflict (same product + snapshot_date from a re-run in the same month),
    all fields are overwritten. The Python layer deduplicates to one row per
    product per run (keeping best ranking), so a re-run reflects the latest
    observed state.

    Args:
        session: Active SQLAlchemy session.
        data:    Dict of MonthlySnapshot column values.
    """
    stmt = pg_insert(MonthlySnapshot).values(**data)
    update_cols = {
        col: stmt.excluded[col]
        for col in data
        if col not in ("internal_product_id", "snapshot_date")
    }
    stmt = stmt.on_conflict_do_update(
        index_elements=["internal_product_id", "snapshot_date"],
        set_=update_cols,
    )
    session.execute(stmt)


# ---------------------------------------------------------------------------
# Scraping log lifecycle
# ---------------------------------------------------------------------------

def create_scraping_log(
    session: Session,
    *,
    platform: str,
    workflow_type: str,
    scraper_version: str,
    parser_version: str,
    config_snapshot: dict[str, Any],
) -> ScrapingLog:
    """
    Insert a RUNNING scraping_log entry at workflow start.

    flush() is called so that the server-side run_id UUID and id PK are
    populated before returning — callers need run_id to stamp snapshot rows.

    Returns:
        The newly-created ScrapingLog ORM instance (attached to session).
    """
    log = ScrapingLog(
        platform=platform,
        workflow_type=WorkflowType(workflow_type),
        scraper_version=scraper_version,
        parser_version=parser_version,
        run_status=RunStatus.RUNNING,
        config_snapshot=config_snapshot,
        request_count=0,
        products_attempted=0,
        products_succeeded=0,
    )
    session.add(log)
    session.flush()  # populate log.id and server-side run_id
    logger.info(
        "Scraping log created: platform=%s workflow=%s id=%s run_id=%s",
        platform, workflow_type, log.id, log.run_id,
    )
    return log


# ---------------------------------------------------------------------------
# Tracking-specific snapshot helpers
# ---------------------------------------------------------------------------

# The columns tracking writes (product detail).
# Explicitly listed so that ON CONFLICT DO UPDATE never touches ranking fields
# that discovery already populated (ranking_position, search_query, etc.).
_TRACKING_SNAPSHOT_FIELDS: frozenset[str] = frozenset({
    "scrape_timestamp",
    "scraper_version",
    "parser_version",
    "original_price",
    "discounted_price",
    "discount_percentage",
    "shipping_fee",
    "average_rating",
    "rating_count",
    "review_count",
    "buy_box_seller",
    "seller_count",
    "seller_partner_id",
    "fulfilment_method",
    "stock_status",
    "available_sizes_count",
    "available_colours_count",
    "out_of_stock_sizes_count",
    "bestseller_badge",
    "delivery_time",
    "estimated_delivery_date",
    "return_policy",
    "image_count",
    "fabric_composition",
    "country_of_origin",
})


def upsert_detail_snapshot(session: Session, data: dict[str, Any]) -> None:
    """
    Insert or update a monthly_snapshots row with product-detail fields only.

    Called by the tracking workflow after fetching the full product page.

    On conflict (same product + snapshot_date, meaning discovery already ran):
        - Only _TRACKING_SNAPSHOT_FIELDS are updated.
        - Ranking fields (ranking_position, search_query, etc.) are untouched.

    On no prior row (product was in panel but not observed in search):
        - INSERT with ranking fields set to None and detail fields populated.

    Args:
        session: Active SQLAlchemy session.
        data:    Must include 'internal_product_id' and 'snapshot_date' plus
                 any subset of _TRACKING_SNAPSHOT_FIELDS.
    """
    stmt = pg_insert(MonthlySnapshot).values(**data)
    update_cols = {
        col: stmt.excluded[col]
        for col in data
        if col in _TRACKING_SNAPSHOT_FIELDS
    }
    stmt = stmt.on_conflict_do_update(
        index_elements=["internal_product_id", "snapshot_date"],
        set_=update_cols,
    )
    session.execute(stmt)


def upsert_product_variant(session: Session, data: dict[str, Any]) -> None:
    """
    Insert or update a product_variants row.

    Each product gets at most one variant row per snapshot_date
    (enforced by uq_variant_snapshot). A re-run in the same month
    overwrites the previous variant data.

    Args:
        session: Active SQLAlchemy session.
        data:    Must include 'internal_product_id' and 'snapshot_date'.
    """
    stmt = pg_insert(ProductVariant).values(**data)
    update_cols = {
        col: stmt.excluded[col]
        for col in data
        if col not in ("internal_product_id", "snapshot_date")
    }
    stmt = stmt.on_conflict_do_update(
        constraint="uq_variant_snapshot",
        set_=update_cols,
    )
    session.execute(stmt)


def log_delisting(
    session: Session,
    internal_product_id: str,
    last_observed_date: date,
    delisting_date: date,
    detection_method: str,
    notes: str | None = None,
) -> None:
    """
    Append a row to delisted_products_log and mark the product as delisted.

    Idempotent: if the product is already delisted, the log row is appended
    but the status update is a no-op (still sets delisted — safe).

    Args:
        internal_product_id: SHA-256 product ID.
        last_observed_date:  Last date the product was confirmed present
                             (typically last_seen_date from products_master).
        delisting_date:      Date we confirmed it is gone (today / snapshot_date).
        detection_method:    'not_found_in_search' | '404_on_product_page' | 'manual'
        notes:               Optional researcher notes.
    """
    delisting_month = delisting_date.strftime("%Y-%m")

    log_row = DelistedProductsLog(
        internal_product_id=internal_product_id,
        last_observed_date=last_observed_date,
        delisting_date=delisting_date,
        delisting_month=delisting_month,
        detection_method=detection_method,
        notes=notes,
    )
    session.add(log_row)

    session.execute(
        update(ProductsMaster)
        .where(ProductsMaster.internal_product_id == internal_product_id)
        .values(product_status=ProductStatus.DELISTED)
    )
    logger.info(
        "log_delisting: %s → delisted (method=%s last_seen=%s)",
        internal_product_id[:16], detection_method, last_observed_date,
    )


def mark_product_suspended(
    session: Session,
    internal_product_id: str,
) -> None:
    """
    Mark a product as SUSPENDED (temporarily unavailable; may return).

    Used when the product page returns a non-404 unavailability signal —
    e.g., all variants OOS but the product shell still exists.
    """
    session.execute(
        update(ProductsMaster)
        .where(ProductsMaster.internal_product_id == internal_product_id)
        .values(product_status=ProductStatus.SUSPENDED)
    )


def finalize_scraping_log(
    session: Session,
    log: ScrapingLog,
    *,
    run_status: str,
    request_count: int,
    products_attempted: int,
    products_succeeded: int,
    duration_seconds: int,
    error_details: list[str] | None = None,
) -> None:
    """
    Update a scraping_log at workflow completion.

    Args:
        session:             Active session (same one that created the log).
        log:                 The ScrapingLog instance returned by create_scraping_log.
        run_status:          'completed' | 'partial' | 'failed'
        request_count:       Total HTTP/page requests made.
        products_attempted:  Products we tried to scrape.
        products_succeeded:  Products successfully scraped.
        duration_seconds:    Wall-clock seconds for the entire run.
        error_details:       List of error strings (None = clean run).
    """
    success_rate = (
        round(products_succeeded / products_attempted * 100, 2)
        if products_attempted > 0 else None
    )
    log.run_status = RunStatus(run_status)
    log.request_count = request_count
    log.products_attempted = products_attempted
    log.products_succeeded = products_succeeded
    log.success_rate = success_rate
    log.error_details = {"errors": error_details} if error_details else None
    log.duration_seconds = duration_seconds
    log.completed_at = datetime.now(tz=timezone.utc)
    logger.info(
        "Scraping log finalised: id=%s status=%s success_rate=%.1f%% duration=%ds",
        log.id,
        run_status,
        success_rate or 0.0,
        duration_seconds,
    )
