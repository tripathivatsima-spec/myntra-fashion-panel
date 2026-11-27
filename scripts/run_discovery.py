#!/usr/bin/env python3
"""
scripts/run_discovery.py
------------------------
CLI entry point for the Myntra discovery workflow.

Wires together: config → DB session → Playwright browser → rate limiter
→ HTML archive → pipelines/discovery.run_discovery()

Usage:
    # Month 1 pilot — Myntra only
    export DATABASE_URL=postgresql://user:pass@localhost:5432/fashion_panel
    python scripts/run_discovery.py

    # Smoke test against live Myntra (no DB writes, 1 page per query)
    python scripts/run_discovery.py --dry-run --max-pages 1

    # Explicit month / config path
    python scripts/run_discovery.py --month 1 --config-dir /path/to/config

    # Verbose logging for debugging
    python scripts/run_discovery.py --log-level DEBUG --dry-run --max-pages 1

Exit codes:
    0 — run_status == 'completed'
    1 — run_status == 'partial' (some errors but some data written)
    2 — run_status == 'failed' (nothing written or robots blocked)
    3 — configuration or startup error (bad config, no DB connection, etc.)
"""

from __future__ import annotations

import asyncio
import logging
import os
import sys
from datetime import date
from pathlib import Path

# Project root on sys.path when run directly
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import click

from config.config_loader import ConfigLoader
from logging_framework.setup import configure_logging
from infrastructure.browser import BrowserFactory
from infrastructure.rate_limiter import RateLimiterRegistry
from storage.html_archive import HtmlArchive
from storage.db import make_session_factory, get_session
from pipelines.discovery import run_discovery, DiscoveryResult


# ---------------------------------------------------------------------------
# Logging setup
# ---------------------------------------------------------------------------

def _configure_logging(level: str) -> None:
    configure_logging(level=level, human=True)


# ---------------------------------------------------------------------------
# Snapshot date helper
# ---------------------------------------------------------------------------

def _snapshot_date(month_offset: int = 0) -> date:
    """
    Return the first day of the current month (or a previous month).

    Args:
        month_offset: 0 = current month, -1 = previous month, etc.
                      Always non-positive.
    """
    today = date.today()
    # Shift back by month_offset months
    month = today.month + month_offset
    year  = today.year
    while month <= 0:
        month += 12
        year  -= 1
    while month > 12:
        month -= 12
        year  += 1
    return today.replace(year=year, month=month, day=1)


# ---------------------------------------------------------------------------
# Async core
# ---------------------------------------------------------------------------

async def _run_async(
    platform: str,
    cfg,
    database_url: str | None,
    snapshot_date_val: date,
    dry_run: bool,
    max_pages: int | None,
    archive_base: str | None,
) -> DiscoveryResult:
    """
    Async wrapper: creates all long-lived resources and calls run_discovery().
    """
    logger = logging.getLogger(__name__)

    # ---- HTML archive -------------------------------------------------------
    archive_path = Path(archive_base) if archive_base else Path("data/html_archive")
    archive = HtmlArchive(base_dir=archive_path)
    logger.info("HTML archive: %s", archive_path.resolve())

    # ---- Rate limiter -------------------------------------------------------
    rate_limiter = RateLimiterRegistry.from_config(cfg)
    logger.info("Rate limiter initialised for platform: %s", platform)

    # ---- Browser factory + discovery ----------------------------------------
    async with BrowserFactory.create(cfg) as browser_factory:
        logger.info("Playwright browser ready (headless)")

        if dry_run:
            # No DB session needed
            result = await run_discovery(
                platform=platform,
                cfg=cfg,
                session=None,
                browser_factory=browser_factory,
                rate_limiter=rate_limiter,
                archive=archive,
                snapshot_date=snapshot_date_val,
                dry_run=True,
                max_pages=max_pages,
            )
        else:
            session_factory, _ = make_session_factory(database_url)
            with get_session(session_factory) as session:
                result = await run_discovery(
                    platform=platform,
                    cfg=cfg,
                    session=session,
                    browser_factory=browser_factory,
                    rate_limiter=rate_limiter,
                    archive=archive,
                    snapshot_date=snapshot_date_val,
                    dry_run=False,
                    max_pages=max_pages,
                )

    return result


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

@click.command()
@click.option(
    "--platform",
    default="myntra",
    show_default=True,
    help="Platform to run discovery for (Month 1: only 'myntra' is active).",
)
@click.option(
    "--month", "-m",
    default=1,
    type=int,
    show_default=True,
    help="Study month number (used to determine active platforms).",
)
@click.option(
    "--snapshot-date",
    default=None,
    help=(
        "Override snapshot date (YYYY-MM-DD, must be the 1st of a month). "
        "Defaults to the first day of the current month."
    ),
)
@click.option(
    "--dry-run",
    is_flag=True,
    default=False,
    help="Fetch live pages and print results — no DB writes, no HTML archiving.",
)
@click.option(
    "--max-pages",
    default=None,
    type=int,
    help="Override pages_to_capture from config (e.g. --max-pages 1 for smoke test).",
)
@click.option(
    "--config-dir",
    default=None,
    type=click.Path(exists=True, file_okay=False),
    help="Path to config/ directory. Defaults to the project config/ directory.",
)
@click.option(
    "--archive-dir",
    default=None,
    type=click.Path(),
    help="Base path for HTML archive. Defaults to data/html_archive/.",
)
@click.option(
    "--database-url",
    default=None,
    envvar="DATABASE_URL",
    help="PostgreSQL connection string. Defaults to $DATABASE_URL.",
)
@click.option(
    "--log-level",
    default="INFO",
    type=click.Choice(["DEBUG", "INFO", "WARNING", "ERROR"], case_sensitive=False),
    show_default=True,
    help="Logging verbosity.",
)
def main(
    platform: str,
    month: int,
    snapshot_date: str | None,
    dry_run: bool,
    max_pages: int | None,
    config_dir: str | None,
    archive_dir: str | None,
    database_url: str | None,
    log_level: str,
) -> None:
    """
    Run the Myntra discovery workflow.

    Searches all category × gender queries, discovers new products,
    and writes ranking snapshots to the database.

    Run with --dry-run --max-pages 1 first to validate that Myntra's HTML
    structure matches the parser selectors before a full production run.
    """
    _configure_logging(log_level)
    logger = logging.getLogger(__name__)

    # ---- Validate and resolve snapshot date ---------------------------------
    if snapshot_date:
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
    else:
        sd = _snapshot_date()

    logger.info("Snapshot date: %s", sd)

    # ---- Database URL required unless dry-run --------------------------------
    if not dry_run and not (database_url or os.environ.get("DATABASE_URL")):
        click.echo(
            "ERROR: DATABASE_URL is required unless --dry-run is set.\n"
            "  Set it with: export DATABASE_URL=postgresql://user:pass@host:5432/dbname",
            err=True,
        )
        sys.exit(3)

    # ---- Load config ---------------------------------------------------------
    try:
        cfg = ConfigLoader.load(config_dir)
        logger.info(
            "Config loaded: scraper_version=%s parser_version=%s",
            cfg.schema_version.scraper_version,
            cfg.schema_version.parser_version,
        )
    except Exception as exc:
        click.echo(f"ERROR loading config: {exc}", err=True)
        sys.exit(3)

    # ---- Validate platform is active for this month -------------------------
    active = cfg.active_platforms(month)
    if platform not in active:
        click.echo(
            f"ERROR: platform {platform!r} is not active in month {month}. "
            f"Active: {active}",
            err=True,
        )
        sys.exit(3)

    # ---- Banner -------------------------------------------------------------
    mode = "DRY RUN (no DB writes)" if dry_run else "PRODUCTION"
    click.echo(
        f"\n{'='*60}\n"
        f"  Fashion Panel — Discovery Workflow\n"
        f"  Platform : {platform}\n"
        f"  Month    : {month}\n"
        f"  Snapshot : {sd}\n"
        f"  Mode     : {mode}\n"
        f"{'='*60}\n"
    )

    # ---- Run ----------------------------------------------------------------
    try:
        result: DiscoveryResult = asyncio.run(
            _run_async(
                platform=platform,
                cfg=cfg,
                database_url=database_url,
                snapshot_date_val=sd,
                dry_run=dry_run,
                max_pages=max_pages,
                archive_base=archive_dir,
            )
        )
    except KeyboardInterrupt:
        click.echo("\nInterrupted by user.", err=True)
        sys.exit(3)
    except Exception as exc:
        logger.exception("Unhandled error during discovery: %s", exc)
        sys.exit(3)

    # ---- Result summary -----------------------------------------------------
    click.echo(
        f"\n{'='*60}\n"
        f"  Run complete\n"
        f"  Status         : {result.run_status}\n"
        f"  Products found : {result.products_observed}\n"
        f"  New            : {result.products_new}\n"
        f"  Existing       : {result.products_existing}\n"
        f"  Reactivated    : {result.products_reactivated}\n"
        f"  Missing        : {result.products_missing}\n"
        f"  Errors         : {len(result.errors)}\n"
        f"  Duration       : {result.duration_seconds:.0f}s\n"
        f"{'='*60}\n"
    )

    if result.errors:
        click.echo("Errors encountered:")
        for err in result.errors[:20]:
            click.echo(f"  • {err}")
        if len(result.errors) > 20:
            click.echo(f"  ... and {len(result.errors) - 20} more (see log)")

    # ---- Exit code ----------------------------------------------------------
    exit_codes = {"completed": 0, "partial": 1, "failed": 2}
    sys.exit(exit_codes.get(result.run_status, 2))


if __name__ == "__main__":
    main()
