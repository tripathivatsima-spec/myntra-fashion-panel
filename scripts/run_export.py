#!/usr/bin/env python3
"""
scripts/run_export.py
---------------------
Export a weekly panel snapshot to CSV.

Must be run AFTER both run_discovery.py and run_tracking.py have completed
for the target snapshot date. The script refuses to export if either
workflow is missing or has a non-'completed' status in scraping_logs.

Reads from: weekly_snapshots, products_master, product_variants
Writes to:  data/exports/panel_{YYYYMMDD}.csv
            data/exports/panel_{YYYYMMDD}_manifest.json

The database is opened read-only (no INSERT, UPDATE, or DELETE).

Usage:
    export DATABASE_URL=postgresql://user:pass@localhost:5432/fashion_panel
    python scripts/run_export.py --snapshot-date 2026-10-01

    # Dry run: show what would be exported without writing files
    python scripts/run_export.py --snapshot-date 2026-10-01 --dry-run

    # Explicit output directory
    python scripts/run_export.py --snapshot-date 2026-10-01 --output-dir /tmp/exports

Exit codes:
    0  — Export written successfully (or dry-run completed)
    1  — Sequencing guard failed: discovery or tracking not completed
    2  — Export file already exists (use --overwrite to replace)
    3  — Startup error: config, DB connection, bad arguments, etc.
"""

from __future__ import annotations

import csv
import json
import logging
import os
import sys
from datetime import date, datetime, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import click
from sqlalchemy import select
from sqlalchemy.orm import Session

from logging_framework.setup import configure_logging
from models.scraping_logs import ScrapingLog, WorkflowType, RunStatus
from models.weekly_snapshots import WeeklySnapshot
from models.products_master import ProductsMaster
from models.product_variants import ProductVariant
from storage.db import make_session_factory, get_session

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Historical boundary
# ---------------------------------------------------------------------------
# Waves 1–2 (June 2026, July 2026) were recovered via retrospective HTML
# re-parsing, not the normal pipeline. Their authoritative datasets are:
#   data/exports/panel_202606_backfilled.csv  (+ _backfill_provenance.csv)
#   data/exports/panel_202607_backfilled.csv  (+ _backfill_provenance.csv)
# Those files include ranking_position_corrected, panel_type_reconstructed,
# and full field-level provenance that the database does not hold.
# Exporting June/July from the database would produce inferior data
# (wrong ranking positions, null tracking fields) and risk overwriting
# or silently conflicting with the validated backfill outputs.
#
# This script is therefore restricted to snapshot_date >= 2026-08-01.
# Do not lower this boundary without first migrating the June/July
# backfilled values (including ranking corrections) into weekly_snapshots.
#
# pla_slot is included in _EXPORT_COLUMNS below (added 2026-09-16).
# DB migration applied 2026-09-16; ORM updated same day (commit d5068a9).
# Wave 3 (August) rows have pla_slot=False (parser v0.1.0, column backfilled
# with DEFAULT FALSE). Wave 4+ (September onward) rows have live values from
# parser v0.3.0 via productMetaData.plaSlot.
DB_EXPORT_MIN_DATE = date(2026, 8, 1)

# CSV column order: master fields first, then ranking, then detail
_EXPORT_COLUMNS = [
    # Identity
    "internal_product_id",
    "platform",
    "platform_product_id",
    "product_name",
    "brand",
    "gender_segment",
    "category",
    "price_tier",
    "stratum_id",
    "panel_type",
    "product_status",
    "first_seen_date",
    "entry_month",
    "cohort_year",
    "last_seen_date",
    "snapshot_date",
    "scrape_timestamp",
    "scraper_version",
    "parser_version",
    # Ranking (from discovery)
    "ranking_position",
    "page_number",
    "position_on_page",
    "search_query",
    "sort_order",
    "applied_filters",
    "sponsored_flag",
    "pla_slot",
    "bestseller_badge",
    "badge_text",
    # Pricing
    "original_price",
    "discounted_price",
    "discount_percentage",
    "shipping_fee",
    # Engagement (from tracking)
    "average_rating",
    "rating_count",
    "review_count",
    # Seller
    "buy_box_seller",
    "seller_count",
    "fulfilment_method",
    # Availability
    "stock_status",
    "available_sizes_count",
    "available_colours_count",
    "out_of_stock_sizes_count",
    # Variants (denormalised from product_variants)
    "available_sizes",
    "available_colours",
    "total_sku_count",
    # Logistics
    "delivery_time",
    "return_policy",
    # Detail metadata
    "image_count",
    "fabric_composition",
    "country_of_origin",
    "primary_colour",
    "catalogue_date",
    "is_new_style",
    "brand_taxonomy_tier",
    "appeared_in_search",  # derived: ranking_position IS NOT NULL and != 9999
]


# ---------------------------------------------------------------------------
# Sequencing guard
# ---------------------------------------------------------------------------

class SequencingError(Exception):
    """Raised when discovery or tracking has not completed for the target month."""


def check_sequencing(
    session: Session,
    platform: str,
    snapshot_date: date,
) -> dict[str, ScrapingLog]:
    """
    Verify that both discovery and tracking have run_status='completed'
    for the given platform and snapshot month.

    Returns:
        {workflow_type: ScrapingLog} for both workflows if both completed.

    Raises:
        SequencingError with a descriptive message if either is missing or
        has a non-'completed' status.
    """
    # Snapshot date window: midnight on snapshot_date to midnight 3 days later.
    # 3-day window handles cases where a Friday scrape runs into Saturday/Sunday UTC
    # (e.g. discovery starts Fri 23:00 IST = Sat 17:30 UTC, tracking ends Sun UTC).
    from datetime import timedelta
    window_start = datetime(snapshot_date.year, snapshot_date.month, snapshot_date.day, tzinfo=timezone.utc)
    window_end   = window_start + timedelta(days=3)

    rows = session.execute(
        select(ScrapingLog)
        .where(
            ScrapingLog.platform == platform,
            ScrapingLog.scrape_timestamp >= window_start,
            ScrapingLog.scrape_timestamp < window_end,
        )
        .order_by(ScrapingLog.scrape_timestamp.asc())
    ).scalars().all()

    # Group by workflow type; keep only completed ones
    completed: dict[str, ScrapingLog] = {}
    all_statuses: dict[str, list[str]] = {"discovery": [], "tracking": []}

    for row in rows:
        wf = row.workflow_type.value
        if wf in all_statuses:
            all_statuses[wf].append(row.run_status.value)
            if row.run_status == RunStatus.COMPLETED:
                # Keep the most recent completed run
                completed[wf] = row

    problems = []
    for wf in ("discovery", "tracking"):
        statuses = all_statuses[wf]
        if not statuses:
            problems.append(
                f"  {wf}: NO RUN FOUND for {snapshot_date.strftime('%Y-%m')}"
            )
        elif wf not in completed:
            problems.append(
                f"  {wf}: found runs with statuses {statuses!r} — none 'completed'"
            )

    if problems:
        raise SequencingError(
            f"Export refused: prerequisite workflows not satisfied for "
            f"platform={platform!r}, month={snapshot_date.strftime('%Y-%m')}:\n"
            + "\n".join(problems)
            + "\n\nRun scripts/run_discovery.py and scripts/run_tracking.py first."
        )

    return completed


# ---------------------------------------------------------------------------
# Data query
# ---------------------------------------------------------------------------

def query_export_rows(
    session: Session,
    platform: str,
    snapshot_date: date,
) -> list[dict]:
    """
    Join weekly_snapshots + products_master + product_variants for the given
    platform and snapshot date. Returns a list of flat dicts, one per product.

    Read-only: only SELECT statements are executed.
    """
    # Fetch snapshots with master
    snap_rows = session.execute(
        select(WeeklySnapshot, ProductsMaster)
        .join(
            ProductsMaster,
            WeeklySnapshot.internal_product_id == ProductsMaster.internal_product_id,
        )
        .where(
            WeeklySnapshot.snapshot_date == snapshot_date,
            ProductsMaster.platform == platform,
        )
        .order_by(WeeklySnapshot.ranking_position.asc().nulls_last())
    ).all()

    if not snap_rows:
        return []

    # Fetch variants for the same snapshot date and platform products
    variant_map: dict[str, ProductVariant] = {}
    variant_rows = session.execute(
        select(ProductVariant)
        .join(
            ProductsMaster,
            ProductVariant.internal_product_id == ProductsMaster.internal_product_id,
        )
        .where(
            ProductVariant.snapshot_date == snapshot_date,
            ProductsMaster.platform == platform,
        )
    ).scalars().all()
    for v in variant_rows:
        variant_map[v.internal_product_id] = v

    records = []
    for snap, master in snap_rows:
        variant = variant_map.get(snap.internal_product_id)

        appeared = (
            snap.ranking_position is not None
            and snap.ranking_position != 9999
        )

        row: dict = {
            # Master fields
            "internal_product_id":     master.internal_product_id,
            "platform":                master.platform.value if hasattr(master.platform, "value") else master.platform,
            "platform_product_id":     master.platform_product_id,
            "product_name":            master.product_name,
            "brand":                   master.brand,
            "gender_segment":          master.gender_segment.value if hasattr(master.gender_segment, "value") else master.gender_segment,
            "category":                master.category.value if hasattr(master.category, "value") else master.category,
            "price_tier":              master.price_tier.value if master.price_tier and hasattr(master.price_tier, "value") else master.price_tier,
            "stratum_id":              master.stratum_id,
            "panel_type":              master.panel_type,
            "product_status":          master.product_status.value if hasattr(master.product_status, "value") else master.product_status,
            "first_seen_date":         master.first_seen_date.isoformat() if master.first_seen_date else None,
            "entry_month":             master.entry_month,
            "cohort_year":             master.cohort_year,
            "last_seen_date":          master.last_seen_date.isoformat() if master.last_seen_date else None,
            # Snapshot fields
            "snapshot_date":           snap.snapshot_date.isoformat(),
            "scrape_timestamp":        snap.scrape_timestamp.isoformat() if snap.scrape_timestamp else None,
            "scraper_version":         snap.scraper_version,
            "parser_version":          snap.parser_version,
            "ranking_position":        snap.ranking_position,
            "page_number":             snap.page_number,
            "position_on_page":        snap.position_on_page,
            "search_query":            snap.search_query,
            "sort_order":              snap.sort_order,
            "applied_filters":         json.dumps(snap.applied_filters) if snap.applied_filters else None,
            "sponsored_flag":          snap.sponsored_flag,
            "pla_slot":                snap.pla_slot,
            "bestseller_badge":        snap.bestseller_badge,
            "badge_text":              snap.badge_text,
            "original_price":          snap.original_price,
            "discounted_price":        snap.discounted_price,
            "discount_percentage":     snap.discount_percentage,
            "shipping_fee":            snap.shipping_fee,
            "average_rating":          snap.average_rating,
            "rating_count":            snap.rating_count,
            "review_count":            snap.review_count,
            "buy_box_seller":          snap.buy_box_seller,
            "seller_count":            snap.seller_count,
            "fulfilment_method":       snap.fulfilment_method.value if hasattr(snap.fulfilment_method, "value") else snap.fulfilment_method,
            "stock_status":            snap.stock_status,
            "available_sizes_count":   snap.available_sizes_count,
            "available_colours_count": snap.available_colours_count,
            "out_of_stock_sizes_count": snap.out_of_stock_sizes_count,
            "delivery_time":           snap.delivery_time,
            "return_policy":           snap.return_policy,
            "image_count":             snap.image_count,
            "fabric_composition":      snap.fabric_composition,
            "country_of_origin":       snap.country_of_origin,
            "primary_colour":          snap.primary_colour,
            "catalogue_date":          snap.catalogue_date,
            "is_new_style":            snap.is_new_style,
            "brand_taxonomy_tier":     snap.brand_taxonomy_tier,
            "appeared_in_search":      appeared,
            # Variant fields (None if tracking didn't run for this product)
            "available_sizes":         json.dumps(variant.available_sizes) if variant and variant.available_sizes else None,
            "available_colours":       json.dumps(variant.available_colours) if variant and variant.available_colours else None,
            "total_sku_count":         variant.total_sku_count if variant else None,
        }
        records.append(row)

    return records


# ---------------------------------------------------------------------------
# Writers
# ---------------------------------------------------------------------------

def write_csv(records: list[dict], path: Path) -> None:
    """Write records to CSV at path, using _EXPORT_COLUMNS as column order."""
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=_EXPORT_COLUMNS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(records)


def write_manifest(
    path: Path,
    *,
    platform: str,
    snapshot_date: date,
    export_timestamp: str,
    row_count: int,
    csv_path: str,
    discovery_run_id: str,
    tracking_run_id: str,
    discovery_completed_at: str | None,
    tracking_completed_at: str | None,
    discovery_products_succeeded: int,
    tracking_products_succeeded: int,
) -> None:
    manifest = {
        "platform":                     platform,
        "snapshot_week":                snapshot_date.strftime("%Y-W%W"),
        "snapshot_date":                snapshot_date.isoformat(),
        "export_timestamp":             export_timestamp,
        "row_count":                    row_count,
        "csv_file":                     csv_path,
        "discovery_run_id":             discovery_run_id,
        "discovery_completed_at":       discovery_completed_at,
        "discovery_products_succeeded": discovery_products_succeeded,
        "tracking_run_id":              tracking_run_id,
        "tracking_completed_at":        tracking_completed_at,
        "tracking_products_succeeded":  tracking_products_succeeded,
    }
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, indent=2)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

@click.command()
@click.option(
    "--snapshot-date", required=True,
    help="First day of the observation month to export (YYYY-MM-DD).",
)
@click.option(
    "--platform", default="myntra", show_default=True,
    help="Platform to export.",
)
@click.option(
    "--output-dir", default=None,
    type=click.Path(),
    help="Directory for output files. Defaults to data/exports/ relative to project root.",
)
@click.option(
    "--overwrite", is_flag=True, default=False,
    help="Overwrite an existing export file. Default: refuse if file exists.",
)
@click.option(
    "--dry-run", is_flag=True, default=False,
    help="Check prerequisites and query data, but do not write any files.",
)
@click.option(
    "--database-url", default=None, envvar="DATABASE_URL",
    help="PostgreSQL connection string. Defaults to $DATABASE_URL.",
)
@click.option(
    "--log-level", default="INFO",
    type=click.Choice(["DEBUG", "INFO", "WARNING", "ERROR"], case_sensitive=False),
    show_default=True,
)
def main(
    snapshot_date: str,
    platform: str,
    output_dir: str | None,
    overwrite: bool,
    dry_run: bool,
    database_url: str | None,
    log_level: str,
) -> None:
    """
    Export a completed monthly panel snapshot to CSV.

    Both discovery and tracking must have run_status='completed' in
    scraping_logs for the requested snapshot month. The script refuses
    to export if either prerequisite is unsatisfied.
    """
    configure_logging(level=log_level, human=True)
    logger = logging.getLogger(__name__)

    # ---- Parse and validate snapshot_date ----------------------------------
    try:
        sd = date.fromisoformat(snapshot_date)
    except ValueError:
        click.echo(f"ERROR: --snapshot-date must be YYYY-MM-DD, got {snapshot_date!r}", err=True)
        sys.exit(3)
    if sd.weekday() != 4:  # 4 = Friday
        click.echo(
            f"WARNING: --snapshot-date {sd} is not a Friday. "
            f"Scraping runs every Friday — confirm this date is intentional.",
            err=True,
        )

    # ---- Historical boundary ------------------------------------------------
    if sd < DB_EXPORT_MIN_DATE:
        click.echo(
            f"\nERROR: Cannot export {sd.strftime('%Y-%m')} from the database.\n"
            f"\n"
            f"  Waves 1–2 (June 2026 and July 2026) were recovered via retrospective\n"
            f"  HTML re-parsing and are NOT in the database in their corrected form.\n"
            f"  Their authoritative research datasets are the validated backfill files:\n"
            f"\n"
            f"    data/exports/panel_202606_backfilled.csv\n"
            f"    data/exports/panel_202607_backfilled.csv\n"
            f"\n"
            f"  Those files contain:\n"
            f"    - ranking_position_corrected (pages 2–5 fixed; 928 June / 930 July obs)\n"
            f"    - recovered tracking fields (ratings, stock, sizes, colours, image_count)\n"
            f"    - panel_type_reconstructed and full field-level provenance records\n"
            f"\n"
            f"  Regenerating these months from the database would produce inferior data\n"
            f"  (wrong ranking positions, null tracking fields) and must not be done.\n"
            f"\n"
            f"  This script exports database-driven waves only: August 2026 onward.\n"
            f"  See docs/june_july_backfill_audit.md §8 for the ranking correction details.",
            err=True,
        )
        sys.exit(3)

    # ---- DB required --------------------------------------------------------
    db_url = database_url or os.environ.get("DATABASE_URL")
    if not db_url:
        click.echo(
            "ERROR: DATABASE_URL is required.\n"
            "  Set it with: export DATABASE_URL=postgresql://user:pass@host/dbname",
            err=True,
        )
        sys.exit(3)

    # ---- Resolve output paths -----------------------------------------------
    date_str = sd.strftime("%Y%m%d")
    if output_dir:
        out_dir = Path(output_dir)
    else:
        out_dir = PROJECT_ROOT / "data" / "exports"
    out_dir.mkdir(parents=True, exist_ok=True)

    csv_path      = out_dir / f"panel_{date_str}.csv"
    manifest_path = out_dir / f"panel_{date_str}_manifest.json"

    # ---- Refuse if export already exists (unless --overwrite) ---------------
    if not dry_run and csv_path.exists() and not overwrite:
        click.echo(
            f"ERROR: Export file already exists: {csv_path}\n"
            f"  Use --overwrite to replace it, or choose a different --output-dir.",
            err=True,
        )
        sys.exit(2)

    # ---- Banner -------------------------------------------------------------
    mode = "DRY RUN (no files written)" if dry_run else "PRODUCTION"
    click.echo(
        f"\n{'='*60}\n"
        f"  Fashion Panel — Export Workflow\n"
        f"  Platform      : {platform}\n"
        f"  Snapshot month: {sd.strftime('%Y-%m')}\n"
        f"  Output CSV    : {csv_path}\n"
        f"  Mode          : {mode}\n"
        f"{'='*60}\n"
    )

    # ---- Open DB session (read-only pattern: no writes occur) ---------------
    try:
        session_factory, _ = make_session_factory(db_url)
    except Exception as exc:
        click.echo(f"ERROR connecting to database: {exc}", err=True)
        sys.exit(3)

    with get_session(session_factory) as session:

        # ---- Sequencing guard -----------------------------------------------
        click.echo("Checking sequencing prerequisites...")
        try:
            completed_logs = check_sequencing(session, platform, sd)
        except SequencingError as exc:
            click.echo(f"\n{exc}", err=True)
            sys.exit(1)

        disc_log = completed_logs["discovery"]
        track_log = completed_logs["tracking"]

        click.echo(
            f"  discovery : completed  run_id={disc_log.run_id}  "
            f"products={disc_log.products_succeeded}\n"
            f"  tracking  : completed  run_id={track_log.run_id}  "
            f"products={track_log.products_succeeded}"
        )

        # ---- Query export data ----------------------------------------------
        click.echo("\nQuerying export data...")
        records = query_export_rows(session, platform, sd)
        click.echo(f"  {len(records)} rows ready for export")

        if not records:
            click.echo(
                "WARNING: No rows found in weekly_snapshots for "
                f"platform={platform!r}, snapshot_date={sd}. "
                "Verify that the correct snapshot_date was passed.",
                err=True,
            )

        # Capture log attributes before session closes
        disc_run_id               = disc_log.run_id
        disc_completed_at         = disc_log.completed_at
        disc_products_succeeded   = disc_log.products_succeeded
        track_run_id              = track_log.run_id
        track_completed_at        = track_log.completed_at
        track_products_succeeded  = track_log.products_succeeded

    # ---- Write files (skipped in dry-run) -----------------------------------
    export_ts = datetime.now(tz=timezone.utc).isoformat()

    if dry_run:
        click.echo(
            f"\nDRY RUN — files NOT written.\n"
            f"  Would write: {csv_path} ({len(records)} rows)\n"
            f"  Would write: {manifest_path}"
        )
    else:
        click.echo(f"\nWriting {csv_path}...")
        write_csv(records, csv_path)
        click.echo(f"Writing {manifest_path}...")
        write_manifest(
            manifest_path,
            platform=platform,
            snapshot_date=sd,
            export_timestamp=export_ts,
            row_count=len(records),
            csv_path=str(csv_path),
            discovery_run_id=disc_run_id,
            tracking_run_id=track_run_id,
            discovery_completed_at=(
                disc_completed_at.isoformat() if disc_completed_at else None
            ),
            tracking_completed_at=(
                track_completed_at.isoformat() if track_completed_at else None
            ),
            discovery_products_succeeded=disc_products_succeeded,
            tracking_products_succeeded=track_products_succeeded,
        )
        click.echo(
            f"\n{'='*60}\n"
            f"  Export complete\n"
            f"  Rows         : {len(records)}\n"
            f"  CSV          : {csv_path}\n"
            f"  Manifest     : {manifest_path}\n"
            f"  Timestamp    : {export_ts}\n"
            f"{'='*60}\n"
        )

    sys.exit(0)


if __name__ == "__main__":
    main()
