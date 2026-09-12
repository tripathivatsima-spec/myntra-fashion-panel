#!/usr/bin/env python3
"""
scripts/init_db.py
------------------
One-time database initialisation script.

Creates all PostgreSQL ENUM types and tables defined in models/.
Safe to re-run — uses CREATE TYPE IF NOT EXISTS and checkfirst=True.

Usage:
    export DATABASE_URL=postgresql://user:pass@localhost:5432/fashion_panel
    python scripts/init_db.py

    # Or with a custom DB URL:
    python scripts/init_db.py --database-url postgresql://...

    # Preview SQL without running it:
    python scripts/init_db.py --dry-run

Notes:
  - Must be run BEFORE the first discovery or tracking workflow.
  - Does not run Alembic migrations — use Alembic for schema changes after
    initial creation (see docs/alembic_workflow.md).
  - All ENUM types are created before tables because the models use
    create_type=False (avoids SQLAlchemy emitting duplicate CREATE TYPE).
"""

from __future__ import annotations

import logging
import os
import sys
from pathlib import Path

# Ensure project root is on sys.path when run directly
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import click
from sqlalchemy import text

from models.base import Base, engine_factory

# Import all models to register them with Base.metadata
import models  # noqa: F401 — side-effect: populates Base.metadata

logger = logging.getLogger(__name__)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)-8s %(name)s — %(message)s",
    datefmt="%Y-%m-%dT%H:%M:%S",
)


# ---------------------------------------------------------------------------
# ENUM definitions
# All ENUMs used by the ORM models (create_type=False means SQLAlchemy won't
# auto-emit CREATE TYPE; we create them here with IF NOT EXISTS).
# ---------------------------------------------------------------------------

_ENUM_DEFINITIONS: list[tuple[str, list[str]]] = [
    ("platform_name",      ["myntra", "amazon", "flipkart"]),
    ("gender_segment",     ["women", "men", "kids"]),
    ("product_category",   ["tshirts", "shirts", "trousers", "ethnic_dresses"]),
    ("price_tier",         ["budget", "mid_range", "premium"]),
    ("product_status",     ["active", "delisted", "suspended"]),
    ("fulfilment_method",  ["platform_fulfilled", "seller_fulfilled", "unknown"]),
    ("workflow_type",      ["discovery", "tracking"]),
    ("run_status",         ["running", "completed", "partial", "failed"]),
]


def _create_enum_types(conn, dry_run: bool = False) -> None:
    """Create all ENUM types with IF NOT EXISTS."""
    for type_name, values in _ENUM_DEFINITIONS:
        values_sql = ", ".join(f"'{v}'" for v in values)
        sql = f"CREATE TYPE IF NOT EXISTS {type_name} AS ENUM ({values_sql});"
        if dry_run:
            print(f"  [DRY RUN] {sql}")
        else:
            conn.execute(text(sql))
            logger.info("ENUM type ready: %s", type_name)


def _drop_enum_types(conn) -> None:
    """Drop all managed ENUM types (used by --reset)."""
    for type_name, _ in reversed(_ENUM_DEFINITIONS):
        conn.execute(text(f"DROP TYPE IF EXISTS {type_name} CASCADE;"))
        logger.info("Dropped ENUM type: %s", type_name)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

@click.command()
@click.option(
    "--database-url", "-d",
    default=None,
    envvar="DATABASE_URL",
    help="PostgreSQL connection string. Defaults to $DATABASE_URL.",
)
@click.option(
    "--dry-run",
    is_flag=True,
    default=False,
    help="Print SQL that would be executed without running it.",
)
@click.option(
    "--reset",
    is_flag=True,
    default=False,
    help=(
        "DROP all tables and ENUM types, then recreate from scratch. "
        "WARNING: destroys all data. Requires --confirm-reset."
    ),
)
@click.option(
    "--confirm-reset",
    is_flag=True,
    default=False,
    help="Required safety flag when using --reset.",
)
def main(
    database_url: str | None,
    dry_run: bool,
    reset: bool,
    confirm_reset: bool,
) -> None:
    """
    Initialise the fashion panel PostgreSQL database.

    Creates ENUM types + tables. Safe to re-run on an existing database.
    """
    if dry_run:
        click.echo("DRY RUN — SQL will be printed but NOT executed.\n")

    # ---- Resolve DB URL ---------------------------------------------------
    url = database_url or os.environ.get("DATABASE_URL")
    if not url:
        click.echo(
            "ERROR: No database URL. Set DATABASE_URL or pass --database-url.",
            err=True,
        )
        sys.exit(1)

    # Mask password in log output
    safe_url = _mask_password(url)
    click.echo(f"Connecting to: {safe_url}")

    if dry_run:
        click.echo("\n--- ENUM types ---")
        _create_enum_types(conn=None, dry_run=True)
        click.echo("\n--- Tables ---")
        click.echo("  [DRY RUN] Base.metadata.create_all() would run here")
        click.echo("\nDone (dry run).")
        return

    # ---- Connect & initialise ---------------------------------------------
    engine = engine_factory(url)

    with engine.begin() as conn:

        if reset:
            if not confirm_reset:
                click.echo(
                    "ERROR: --reset requires --confirm-reset to prevent accidental data loss.",
                    err=True,
                )
                sys.exit(1)
            click.echo("RESET: dropping all tables and ENUM types...")
            # Drop tables first (foreign key constraints prevent dropping types first)
            Base.metadata.drop_all(engine)
            _drop_enum_types(conn)
            click.echo("Reset complete.")

        # Create ENUM types (IF NOT EXISTS — safe for re-runs)
        click.echo("Creating ENUM types...")
        _create_enum_types(conn, dry_run=False)

    # Create tables (uses checkfirst=True implicitly — CREATE TABLE IF NOT EXISTS)
    click.echo("Creating tables...")
    Base.metadata.create_all(engine, checkfirst=True)

    click.echo("\nDatabase initialised successfully.")
    click.echo("Tables created:")
    for table_name in sorted(Base.metadata.tables.keys()):
        click.echo(f"  ✓ {table_name}")


def _mask_password(url: str) -> str:
    """Replace password in URL with ***."""
    import re
    return re.sub(r"://([^:]+):([^@]+)@", r"://\1:***@", url)


if __name__ == "__main__":
    main()
