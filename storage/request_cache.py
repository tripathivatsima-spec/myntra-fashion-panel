"""
storage/request_cache.py
------------------------
SQLite-backed deduplication cache for within-run request tracking.

Prevents re-fetching product pages that were already scraped in the current
monthly run. The cache is keyed on (platform, internal_product_id, run_month)
so records from prior months never suppress a new collection cycle.

The cache is intentionally lightweight:
  - Single SQLite file per run (not shared across processes).
  - No ORM — raw sqlite3 for zero extra dependencies.
  - Cleared or ignored on the next monthly run (run_month key handles this).

Usage:
    from storage.request_cache import RequestCache

    cache = RequestCache()                      # default path: ./cache/requests.db
    cache = RequestCache("/tmp/run_cache.db")   # explicit path

    # Mark a product as fetched
    cache.mark_fetched("myntra", product_id, "2026-06")

    # Check before fetching
    if cache.already_fetched("myntra", product_id, "2026-06"):
        continue

    # Bulk check (returns set of already-fetched IDs)
    seen = cache.filter_unseen("myntra", product_ids, "2026-06")
    to_fetch = [pid for pid in product_ids if pid not in seen]

    # Cleanup (optional — call at end of run)
    cache.purge_old_months("2026-06")   # removes entries from prior months
"""

from __future__ import annotations

import logging
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

logger = logging.getLogger(__name__)

_DEFAULT_PATH = "./cache/requests.db"

_DDL = """
CREATE TABLE IF NOT EXISTS fetched_products (
    platform            TEXT NOT NULL,
    internal_product_id TEXT NOT NULL,
    run_month           TEXT NOT NULL,   -- YYYY-MM
    fetched_at          TEXT NOT NULL,   -- ISO 8601 UTC
    PRIMARY KEY (platform, internal_product_id, run_month)
);
CREATE INDEX IF NOT EXISTS idx_fp_platform_month
    ON fetched_products (platform, run_month);
"""


class RequestCache:
    """
    SQLite-backed dedup cache. One instance per workflow run.

    Thread-safety: SQLite with WAL mode handles concurrent reads well, but
    this cache is designed for single-process use. Do not share across workers.
    """

    def __init__(self, db_path: str | Path | None = None) -> None:
        """
        Args:
            db_path: Path to the SQLite database file.
                     Defaults to CACHE_DB_PATH env var, then ./cache/requests.db.
        """
        resolved = db_path or os.environ.get("CACHE_DB_PATH", _DEFAULT_PATH)
        self.db_path = Path(resolved)
        self._conn: sqlite3.Connection | None = None

    # -----------------------------------------------------------------------
    # Connection management
    # -----------------------------------------------------------------------

    def _get_conn(self) -> sqlite3.Connection:
        if self._conn is None:
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
            conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
            conn.execute("PRAGMA journal_mode=WAL")
            conn.executescript(_DDL)
            conn.commit()
            self._conn = conn
            logger.debug("RequestCache opened: %s", self.db_path)
        return self._conn

    def close(self) -> None:
        """Close the database connection. Safe to call multiple times."""
        if self._conn is not None:
            self._conn.close()
            self._conn = None

    def __enter__(self) -> "RequestCache":
        self._get_conn()
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    # -----------------------------------------------------------------------
    # Core interface
    # -----------------------------------------------------------------------

    def already_fetched(
        self,
        platform: str,
        internal_product_id: str,
        run_month: str,
    ) -> bool:
        """
        Return True if this product was already fetched in run_month.

        Args:
            platform:             e.g. "myntra"
            internal_product_id:  64-char hex ID from id_generator
            run_month:            "YYYY-MM" string

        Returns:
            True if a fetch record exists for this (platform, id, month).
        """
        conn = self._get_conn()
        cur = conn.execute(
            "SELECT 1 FROM fetched_products "
            "WHERE platform = ? AND internal_product_id = ? AND run_month = ?",
            (platform, internal_product_id, run_month),
        )
        return cur.fetchone() is not None

    def mark_fetched(
        self,
        platform: str,
        internal_product_id: str,
        run_month: str,
    ) -> None:
        """
        Record that a product page was successfully fetched.

        Idempotent — calling twice for the same key is safe (INSERT OR IGNORE).

        Args:
            platform:             e.g. "myntra"
            internal_product_id:  64-char hex ID
            run_month:            "YYYY-MM" string
        """
        fetched_at = datetime.now(timezone.utc).isoformat()
        conn = self._get_conn()
        conn.execute(
            "INSERT OR IGNORE INTO fetched_products "
            "(platform, internal_product_id, run_month, fetched_at) "
            "VALUES (?, ?, ?, ?)",
            (platform, internal_product_id, run_month, fetched_at),
        )
        conn.commit()

    def filter_unseen(
        self,
        platform: str,
        product_ids: list[str],
        run_month: str,
    ) -> set[str]:
        """
        Return the subset of product_ids that have already been fetched.

        Efficient for large lists — uses a single query with IN clause.

        Args:
            platform:    e.g. "myntra"
            product_ids: List of internal_product_id strings to check
            run_month:   "YYYY-MM" string

        Returns:
            Set of IDs that are already in the cache. Subtract from product_ids
            to get the list that still needs fetching.
        """
        if not product_ids:
            return set()

        conn = self._get_conn()
        placeholders = ",".join("?" * len(product_ids))
        cur = conn.execute(
            f"SELECT internal_product_id FROM fetched_products "
            f"WHERE platform = ? AND run_month = ? "
            f"AND internal_product_id IN ({placeholders})",
            [platform, run_month, *product_ids],
        )
        return {row[0] for row in cur.fetchall()}

    def count(self, platform: str, run_month: str) -> int:
        """Return the number of fetched products for a platform in a given month."""
        conn = self._get_conn()
        cur = conn.execute(
            "SELECT COUNT(*) FROM fetched_products "
            "WHERE platform = ? AND run_month = ?",
            (platform, run_month),
        )
        return cur.fetchone()[0]

    # -----------------------------------------------------------------------
    # Maintenance
    # -----------------------------------------------------------------------

    def purge_old_months(self, keep_month: str) -> int:
        """
        Delete cache entries from months other than keep_month.

        Call at the end of a run to keep the cache file small.

        Args:
            keep_month: "YYYY-MM" string — entries for this month are kept.

        Returns:
            Number of rows deleted.
        """
        conn = self._get_conn()
        cur = conn.execute(
            "DELETE FROM fetched_products WHERE run_month != ?",
            (keep_month,),
        )
        conn.commit()
        deleted = cur.rowcount
        if deleted:
            conn.execute("VACUUM")
            logger.info("RequestCache: purged %d old entries (kept %s)", deleted, keep_month)
        return deleted
