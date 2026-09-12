"""
storage/html_archive.py
------------------------
Gzip-compressed HTML archive for raw page snapshots.

Every product page and search results page fetched by a connector is
archived here before parsing. This serves two purposes:
  1. Audit trail — prove what data was on the page at collection time.
  2. Parser replay — re-parse historical HTML when the parser is updated,
     without re-fetching from the platform.

Path convention:
    {base_dir}/{platform}/{YYYY-MM}/{internal_product_id}.html.gz
    {base_dir}/{platform}/{YYYY-MM}/search__{query_slug}__{page}.html.gz

The base_dir is read from the ARCHIVE_BASE_PATH environment variable,
defaulting to ./archive if not set.

Usage:
    from storage.html_archive import HtmlArchive

    archive = HtmlArchive()                    # uses ARCHIVE_BASE_PATH env var
    archive = HtmlArchive("/custom/path")      # explicit path

    # Save
    path = archive.save_product(
        platform="myntra",
        snapshot_date="2026-01",
        internal_product_id="a3f2c1...",
        html="<html>...</html>",
    )

    # Load back
    html = archive.load(path)

    # Search results page
    path = archive.save_search(
        platform="myntra",
        snapshot_date="2026-01",
        query="women tshirts",
        page=1,
        html="<html>...</html>",
    )
"""

from __future__ import annotations

import gzip
import hashlib
import logging
import os
import re
from datetime import date
from pathlib import Path

logger = logging.getLogger(__name__)

_DEFAULT_BASE = "./archive"


class HtmlArchive:
    """
    Manages gzip-compressed HTML snapshots.

    Thread-safe for reading. For writing, each workflow run should use its own
    HtmlArchive instance (writes are atomic via write-then-rename).
    """

    def __init__(self, base_dir: str | Path | None = None) -> None:
        """
        Args:
            base_dir: Root directory for the archive.
                      Defaults to ARCHIVE_BASE_PATH env var, then ./archive.
        """
        resolved = base_dir or os.environ.get("ARCHIVE_BASE_PATH", _DEFAULT_BASE)
        self.base_dir = Path(resolved)

    # -----------------------------------------------------------------------
    # Public write methods
    # -----------------------------------------------------------------------

    def save_product(
        self,
        platform: str,
        snapshot_date: date | str,
        internal_product_id: str,
        html: str,
    ) -> Path:
        """
        Archive the HTML for a single product page.

        Args:
            platform:             e.g. "myntra"
            snapshot_date:        date or "YYYY-MM" string
            internal_product_id:  64-char hex ID
            html:                 Full page HTML string

        Returns:
            Path to the saved .html.gz file.
        """
        month = _to_month_str(snapshot_date)
        filename = f"{internal_product_id}.html.gz"
        path = self.base_dir / platform / month / filename
        self._write(path, html)
        return path

    def save_search(
        self,
        platform: str,
        snapshot_date: date | str,
        query: str,
        page: int,
        html: str,
    ) -> Path:
        """
        Archive the HTML for a search results page.

        Args:
            platform:       e.g. "myntra"
            snapshot_date:  date or "YYYY-MM" string
            query:          Search query string (will be slugified for filename)
            page:           Page number (1-indexed)
            html:           Full page HTML string

        Returns:
            Path to the saved .html.gz file.
        """
        month = _to_month_str(snapshot_date)
        slug = _slugify(query)
        filename = f"search__{slug}__p{page:02d}.html.gz"
        path = self.base_dir / platform / month / filename
        self._write(path, html)
        return path

    # -----------------------------------------------------------------------
    # Public read methods
    # -----------------------------------------------------------------------

    def load(self, path: Path | str) -> str:
        """
        Read and decompress an archived HTML file.

        Args:
            path: Path returned by save_product() or save_search().

        Returns:
            HTML string.

        Raises:
            FileNotFoundError: If the archive file does not exist.
        """
        p = Path(path)
        if not p.exists():
            raise FileNotFoundError(f"Archive file not found: {p}")
        with gzip.open(p, "rt", encoding="utf-8") as f:
            return f.read()

    def exists_product(
        self,
        platform: str,
        snapshot_date: date | str,
        internal_product_id: str,
    ) -> bool:
        """Return True if a product archive already exists for this snapshot."""
        month = _to_month_str(snapshot_date)
        path = self.base_dir / platform / month / f"{internal_product_id}.html.gz"
        return path.exists()

    def product_path(
        self,
        platform: str,
        snapshot_date: date | str,
        internal_product_id: str,
    ) -> Path:
        """Return the expected path for a product archive (may or may not exist)."""
        month = _to_month_str(snapshot_date)
        return self.base_dir / platform / month / f"{internal_product_id}.html.gz"

    def list_products(self, platform: str, snapshot_date: date | str) -> list[Path]:
        """List all product archive files for a platform + month."""
        month = _to_month_str(snapshot_date)
        directory = self.base_dir / platform / month
        if not directory.exists():
            return []
        return sorted(
            p for p in directory.glob("*.html.gz")
            if not p.stem.startswith("search__")
        )

    # -----------------------------------------------------------------------
    # Internal helpers
    # -----------------------------------------------------------------------

    def _write(self, path: Path, html: str) -> None:
        """Write HTML to a gzip file atomically (write to tmp, then rename)."""
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = path.with_suffix(".tmp.gz")
        try:
            with gzip.open(tmp_path, "wt", encoding="utf-8", compresslevel=6) as f:
                f.write(html)
            tmp_path.rename(path)
            logger.debug("Archived %d chars → %s", len(html), path)
        except Exception:
            if tmp_path.exists():
                tmp_path.unlink(missing_ok=True)
            raise


# ---------------------------------------------------------------------------
# Module-level helpers
# ---------------------------------------------------------------------------

def _to_month_str(d: date | str) -> str:
    """Convert a date or YYYY-MM string to YYYY-MM format."""
    if isinstance(d, date):
        return d.strftime("%Y-%m")
    # Validate the string looks like YYYY-MM
    if re.match(r"^\d{4}-\d{2}$", str(d)):
        return str(d)
    # Try parsing as ISO date
    try:
        return date.fromisoformat(str(d)).strftime("%Y-%m")
    except ValueError:
        raise ValueError(f"snapshot_date must be a date or YYYY-MM string, got: {d!r}")


def _slugify(text: str) -> str:
    """Convert a query string to a safe filename slug."""
    slug = text.lower().strip()
    slug = re.sub(r"[^\w\s-]", "", slug)
    slug = re.sub(r"[\s]+", "_", slug)
    slug = re.sub(r"-+", "-", slug)
    # Cap length to avoid filesystem issues
    if len(slug) > 80:
        slug = slug[:77] + "_" + hashlib.md5(slug.encode()).hexdigest()[:3]
    return slug
