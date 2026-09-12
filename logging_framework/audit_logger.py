"""
logging_framework/audit_logger.py
----------------------------------
Append-only JSON-L audit log for all scraping events.

Every significant action (product fetched, snapshot upserted, product delisted,
run started/finished, robots.txt checked) is written as one JSON line to a
rotating daily log file. This log is the authoritative audit trail — it proves
what the pipeline did and when, independent of the PostgreSQL database.

Design principles:
  - Append-only: records are never modified or deleted.
  - One JSON object per line (JSON-L / NDJSON format).
  - UTC timestamps only.
  - Each record has a mandatory `event` field and `ts` (ISO 8601) field.
  - All other fields are event-specific.

Path convention:
    {base_dir}/audit/{YYYY-MM-DD}.jsonl

Usage:
    from logging_framework.audit_logger import AuditLogger

    audit = AuditLogger()                       # default: ./logs/audit/
    audit = AuditLogger("/var/log/fashion-ecom")

    audit.log("run_started", run_id="abc123", platform="myntra")
    audit.log("product_fetched", platform="myntra", product_id="...", url="...")
    audit.log("snapshot_upserted", platform="myntra", product_id="...", run_month="2026-06")
    audit.log("product_delisted", platform="myntra", product_id="...", last_seen="2026-05")
    audit.log("robots_checked", platform="myntra", result="allowed")
    audit.log("run_finished", run_id="abc123", platform="myntra",
              products_fetched=120, errors=2, duration_seconds=432.1)
"""

from __future__ import annotations

import json
import logging
import os
import threading
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

_DEFAULT_BASE = "./logs"


class AuditLogger:
    """
    Append-only JSON-L audit logger. Thread-safe via a per-file lock.

    One AuditLogger instance can be shared across the whole pipeline run.
    """

    def __init__(self, base_dir: str | Path | None = None) -> None:
        """
        Args:
            base_dir: Root directory for log files.
                      Defaults to AUDIT_LOG_DIR env var, then ./logs.
        """
        resolved = base_dir or os.environ.get("AUDIT_LOG_DIR", _DEFAULT_BASE)
        self.base_dir = Path(resolved) / "audit"
        self._lock = threading.Lock()
        self._current_date: date | None = None
        self._file: Any = None  # open file handle for current day

    # -----------------------------------------------------------------------
    # Public interface
    # -----------------------------------------------------------------------

    def log(self, event: str, **fields: Any) -> None:
        """
        Write one audit record.

        Args:
            event:   Short snake_case event name, e.g. "product_fetched".
            **fields: Arbitrary key-value pairs merged into the record.
                      `ts` and `event` are set automatically; do not pass them.
        """
        record = {
            "ts": datetime.now(timezone.utc).isoformat(),
            "event": event,
            **fields,
        }
        line = json.dumps(record, ensure_ascii=False, default=str) + "\n"

        with self._lock:
            self._ensure_file_open()
            self._file.write(line)
            self._file.flush()

    def close(self) -> None:
        """Flush and close the current log file. Safe to call multiple times."""
        with self._lock:
            if self._file is not None:
                self._file.flush()
                self._file.close()
                self._file = None
                self._current_date = None

    def __enter__(self) -> "AuditLogger":
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    # -----------------------------------------------------------------------
    # Convenience wrappers for common events
    # -----------------------------------------------------------------------

    def run_started(self, run_id: str, platform: str, workflow: str, **kw: Any) -> None:
        self.log("run_started", run_id=run_id, platform=platform, workflow=workflow, **kw)

    def run_finished(
        self,
        run_id: str,
        platform: str,
        status: str,
        products_fetched: int = 0,
        errors: int = 0,
        duration_seconds: float = 0.0,
        **kw: Any,
    ) -> None:
        self.log(
            "run_finished",
            run_id=run_id,
            platform=platform,
            status=status,
            products_fetched=products_fetched,
            errors=errors,
            duration_seconds=round(duration_seconds, 2),
            **kw,
        )

    def product_fetched(
        self, platform: str, product_id: str, url: str, status_code: int = 200, **kw: Any
    ) -> None:
        self.log(
            "product_fetched",
            platform=platform,
            product_id=product_id,
            url=url,
            status_code=status_code,
            **kw,
        )

    def snapshot_upserted(
        self, platform: str, product_id: str, run_month: str, **kw: Any
    ) -> None:
        self.log(
            "snapshot_upserted",
            platform=platform,
            product_id=product_id,
            run_month=run_month,
            **kw,
        )

    def product_delisted(
        self, platform: str, product_id: str, last_seen_month: str, **kw: Any
    ) -> None:
        self.log(
            "product_delisted",
            platform=platform,
            product_id=product_id,
            last_seen_month=last_seen_month,
            **kw,
        )

    def robots_checked(self, platform: str, result: str, **kw: Any) -> None:
        self.log("robots_checked", platform=platform, result=result, **kw)

    def fetch_error(
        self, platform: str, url: str, error: str, attempt: int = 1, **kw: Any
    ) -> None:
        self.log(
            "fetch_error",
            platform=platform,
            url=url,
            error=error,
            attempt=attempt,
            **kw,
        )

    # -----------------------------------------------------------------------
    # Internal helpers
    # -----------------------------------------------------------------------

    def _ensure_file_open(self) -> None:
        """Open or rotate the log file if the date has changed. Must hold self._lock."""
        today = date.today()
        if self._current_date == today and self._file is not None:
            return

        if self._file is not None:
            self._file.close()

        self.base_dir.mkdir(parents=True, exist_ok=True)
        log_path = self.base_dir / f"{today.isoformat()}.jsonl"
        self._file = open(log_path, "a", encoding="utf-8")  # noqa: SIM115
        self._current_date = today
        logger.debug("AuditLogger: writing to %s", log_path)
