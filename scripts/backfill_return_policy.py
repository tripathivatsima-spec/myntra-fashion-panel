"""
Backfill return_policy for Wave 5 (snapshot_date=2026-11-21) by re-parsing
archived HTML files using the fixed parser v0.4.1.

Reads product pages from data/html_archive/myntra/2026-11/
Updates return_policy in weekly_snapshots where snapshot_date = 2026-11-21
and return_policy IS NULL.

Usage:
    python3 scripts/backfill_return_policy.py \
        --database-url "..." \
        [--dry-run]
"""

import gzip
import logging
import sys
from datetime import date
from pathlib import Path

import click
from sqlalchemy import create_engine, update
from sqlalchemy.orm import Session

sys.path.insert(0, str(Path(__file__).parent.parent))

from connectors.myntra.parser import parse_product_page, PARSER_VERSION
from models.weekly_snapshots import WeeklySnapshot

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
logger = logging.getLogger(__name__)

SNAPSHOT_DATE = date(2026, 11, 21)
ARCHIVE_DIR = Path(__file__).parent.parent / "data/html_archive/myntra/2026-11"


def _internal_id_from_path(p: Path) -> str:
    return p.name.replace(".html.gz", "")


@click.command()
@click.option("--database-url", required=True, envvar="DATABASE_URL")
@click.option("--dry-run", is_flag=True, default=False,
              help="Parse and report without writing to DB.")
def main(database_url: str, dry_run: bool):
    # Collect product archive files (SHA-256 hex filenames, not search__ files)
    product_files = [
        p for p in ARCHIVE_DIR.glob("*.html.gz")
        if not p.name.startswith("search__") and len(p.stem.replace(".html", "")) == 64
    ]
    logger.info("Found %d product page archives in %s", len(product_files), ARCHIVE_DIR)

    engine = create_engine(database_url)
    updated = 0
    skipped_no_policy = 0
    errors = 0

    with Session(engine) as session:
        for i, path in enumerate(product_files):
            internal_id = _internal_id_from_path(path)
            try:
                with gzip.open(path, "rt", encoding="utf-8") as fh:
                    html = fh.read()
                result = parse_product_page(html)
                return_policy = result.get("return_policy")

                if not return_policy:
                    skipped_no_policy += 1
                    continue

                if not dry_run:
                    session.execute(
                        update(WeeklySnapshot)
                        .where(
                            WeeklySnapshot.internal_product_id == internal_id,
                            WeeklySnapshot.snapshot_date == SNAPSHOT_DATE,
                        )
                        .values(
                            return_policy=return_policy,
                            parser_version=PARSER_VERSION,
                        )
                    )
                updated += 1

                if (i + 1) % 1000 == 0:
                    if not dry_run:
                        session.commit()
                    logger.info("[%d/%d] updated=%d skipped=%d errors=%d",
                                i + 1, len(product_files), updated, skipped_no_policy, errors)

            except Exception as exc:
                logger.warning("Error on %s: %s", internal_id[:16], exc)
                errors += 1

        if not dry_run:
            session.commit()

    mode = "DRY RUN — " if dry_run else ""
    print(f"\n{'='*60}")
    print(f"  {mode}Backfill complete")
    print(f"  Parser version  : {PARSER_VERSION}")
    print(f"  Snapshot date   : {SNAPSHOT_DATE}")
    print(f"  Updated rows    : {updated}")
    print(f"  No policy found : {skipped_no_policy}")
    print(f"  Errors          : {errors}")
    print(f"{'='*60}")


if __name__ == "__main__":
    main()
