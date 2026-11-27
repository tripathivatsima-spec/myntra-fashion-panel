#!/usr/bin/env python3
"""
scripts/run_tracking.py
-----------------------
CLI entry point for the Myntra tracking workflow.

Runs AFTER run_discovery.py for the same snapshot month. Fetches full
product pages for every active panel product, adding detail fields to the
same weekly_snapshots rows that discovery populated with ranking data.

Usage:
    # Full run (all active panel products)
    export DATABASE_URL=postgresql://user:pass@localhost:5432/fashion_panel
    python scripts/run_tracking.py

    # Smoke test — fetch first 5 products, no DB writes
    python scripts/run_tracking.py --dry-run --limit 5

    # Specific style IDs only (targeted re-scrape or debugging)
    python scripts/run_tracking.py --style-ids 12345678,87654321

    # Verbose debug logging
    python scripts/run_tracking.py --dry-run --limit 3 --log-level DEBUG

Exit codes:
    0 — completed
    1 — partial (>25% error rate but some data written)
    2 — failed (0 successes or robots blocked)
    3 — startup error (config, DB, etc.)
"""

from __future__ import annotations

import asyncio
import logging
import os
import sys
from datetime import date
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import click

from config.config_loader import ConfigLoader
from infrastructure.browser import BrowserFactory
from infrastructure.rate_limiter import RateLimiterRegistry
from infrastructure.id_generator import make_internal_id
from storage.html_archive import HtmlArchive
from storage.db import make_session_factory, get_session
from pipelines.tracking import run_tracking, TrackingResult
from logging_framework.setup import configure_logging


def _configure_logging(level: str) -> None:
    configure_logging(level=level, human=True)
    for lib in ("playwright", "asyncio", "urllib3", "httpx"):
        logging.getLogger(lib).setLevel(logging.WARNING)


def _first_of_month(snapshot_override: str | None) -> date:
    if snapshot_override:
        sd = date.fromisoformat(snapshot_override)
        if sd.weekday() != 4:  # 4 = Friday
            import warnings
            warnings.warn(f"snapshot_date {sd} is not a Friday — confirm intentional.")
        return sd
    today = date.today()
    # Default to the most recent Friday
    days_since_friday = (today.weekday() - 4) % 7
    return today - __import__('datetime').timedelta(days=days_since_friday)


async def _run_async(
    platform: str,
    cfg,
    database_url: str | None,
    snapshot_date: date,
    dry_run: bool,
    limit: int | None,
    style_ids: list[str] | None,
    archive_base: str | None,
) -> TrackingResult:
    logger = logging.getLogger(__name__)

    archive = HtmlArchive(Path(archive_base) if archive_base else Path("data/html_archive"))
    rate_limiter = RateLimiterRegistry.from_config(cfg)

    async with BrowserFactory.create(cfg) as browser_factory:
        if dry_run:
            # Targeted dry-run: build a fake panel from style IDs if provided
            if style_ids:
                from models.products_master import ProductsMaster, ProductStatus, PlatformName
                fake_panel: dict = {}
                for sid in style_ids:
                    # Minimal stub so run_tracking can iterate
                    stub = type("PM", (), {
                        "platform_product_id": sid,
                        "internal_product_id": make_internal_id(platform, sid),
                        "last_seen_date": snapshot_date,
                        "product_status": type("S", (), {"value": "active"})(),
                    })()
                    fake_panel[sid] = stub

                # Patch get_active_panel for this dry run
                import pipelines.tracking as _t
                _orig = _t.get_active_panel
                _t.get_active_panel = lambda *a, **kw: fake_panel

            result = await run_tracking(
                platform=platform,
                cfg=cfg,
                session=None,
                browser_factory=browser_factory,
                rate_limiter=rate_limiter,
                archive=archive,
                snapshot_date=snapshot_date,
                dry_run=True,
                limit=limit,
            )

            if style_ids:
                _t.get_active_panel = _orig   # restore

        else:
            session_factory, _ = make_session_factory(database_url)
            with get_session(session_factory) as session:
                result = await run_tracking(
                    platform=platform,
                    cfg=cfg,
                    session=session,
                    browser_factory=browser_factory,
                    rate_limiter=rate_limiter,
                    archive=archive,
                    snapshot_date=snapshot_date,
                    dry_run=False,
                    limit=limit,
                )

    return result


@click.command()
@click.option("--platform", default="myntra", show_default=True)
@click.option("--snapshot-date", default=None,
              help="First day of month to track (YYYY-MM-DD). Defaults to current month.")
@click.option("--dry-run", is_flag=True, default=False,
              help="Fetch pages and print results — no DB writes.")
@click.option("--limit", default=None, type=int,
              help="Process only N products (for smoke tests).")
@click.option("--style-ids", default=None,
              help="Comma-separated style IDs to track (overrides full panel). "
                   "Useful with --dry-run for targeted testing.")
@click.option("--config-dir", default=None, type=click.Path(exists=True, file_okay=False))
@click.option("--archive-dir", default=None, type=click.Path())
@click.option("--database-url", default=None, envvar="DATABASE_URL")
@click.option("--log-level", default="INFO",
              type=click.Choice(["DEBUG", "INFO", "WARNING", "ERROR"], case_sensitive=False),
              show_default=True)
def main(
    platform, snapshot_date, dry_run, limit, style_ids,
    config_dir, archive_dir, database_url, log_level,
) -> None:
    """
    Run the Myntra tracking workflow.

    Fetches full product pages for all active panel products and writes detail
    fields (ratings, sizes, delivery, etc.) to weekly_snapshots.

    Run AFTER run_discovery.py for the same snapshot month.
    """
    _configure_logging(log_level)
    logger = logging.getLogger(__name__)

    # ---- Resolve snapshot date -------------------------------------------
    try:
        sd = _first_of_month(snapshot_date)
    except ValueError as exc:
        click.echo(f"ERROR: {exc}", err=True)
        sys.exit(3)

    # ---- Parse style IDs ------------------------------------------------
    ids_list: list[str] | None = None
    if style_ids:
        ids_list = [s.strip() for s in style_ids.split(",") if s.strip()]
        click.echo(f"Style IDs filter: {ids_list}")

    # ---- DB required unless dry-run -------------------------------------
    if not dry_run and not (database_url or os.environ.get("DATABASE_URL")):
        click.echo("ERROR: DATABASE_URL required unless --dry-run.", err=True)
        sys.exit(3)

    # ---- Load config ----------------------------------------------------
    try:
        cfg = ConfigLoader.load(config_dir)
    except Exception as exc:
        click.echo(f"ERROR loading config: {exc}", err=True)
        sys.exit(3)

    # ---- Banner ---------------------------------------------------------
    mode = "DRY RUN" if dry_run else "PRODUCTION"
    click.echo(
        f"\n{'='*60}\n"
        f"  Fashion Panel — Tracking Workflow\n"
        f"  Platform : {platform}\n"
        f"  Snapshot : {sd}\n"
        f"  Mode     : {mode}\n"
        + (f"  Limit    : {limit}\n" if limit else "")
        + (f"  Style IDs: {ids_list}\n" if ids_list else "")
        + f"{'='*60}\n"
    )

    # ---- Run ------------------------------------------------------------
    try:
        result: TrackingResult = asyncio.run(
            _run_async(
                platform=platform,
                cfg=cfg,
                database_url=database_url,
                snapshot_date=sd,
                dry_run=dry_run,
                limit=limit,
                style_ids=ids_list,
                archive_base=archive_dir,
            )
        )
    except KeyboardInterrupt:
        click.echo("\nInterrupted.", err=True)
        sys.exit(3)
    except Exception as exc:
        logger.exception("Unhandled error: %s", exc)
        sys.exit(3)

    # ---- Summary --------------------------------------------------------
    click.echo(
        f"\n{'='*60}\n"
        f"  Run complete\n"
        f"  Status       : {result.run_status}\n"
        f"  Succeeded    : {result.products_succeeded}\n"
        f"  Not found    : {result.products_not_found}  (→ delisted)\n"
        f"  Unavailable  : {result.products_unavailable}  (→ suspended)\n"
        f"  Failed       : {result.products_failed}  (errors)\n"
        f"  Success rate : {result.success_rate or 0:.1f}%\n"
        f"  Duration     : {result.duration_seconds:.0f}s\n"
        f"{'='*60}\n"
    )

    if result.errors:
        click.echo("Errors:")
        for err in result.errors[:20]:
            click.echo(f"  • {err}")
        if len(result.errors) > 20:
            click.echo(f"  ... and {len(result.errors) - 20} more (see log)")

    sys.exit({"completed": 0, "partial": 1, "failed": 2}.get(result.run_status, 2))


if __name__ == "__main__":
    main()
