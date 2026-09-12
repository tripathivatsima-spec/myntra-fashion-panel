"""
logging_framework/run_logger.py
--------------------------------
Structured per-run summary logger. Wraps a single pipeline run's lifecycle.

Tracks counters (products fetched, snapshots upserted, errors, skips) and
writes a summary JSON record to both the audit log and a human-readable
runs summary file at the end of the run.

This complements the PostgreSQL `scraping_logs` table — the DB record is the
source of truth for queries; this file is a fast human-readable audit trail
that survives DB failures.

Usage:
    from logging_framework.run_logger import RunLogger
    from logging_framework.audit_logger import AuditLogger

    audit = AuditLogger()
    run = RunLogger(run_id="abc123", platform="myntra", workflow="detail",
                    audit=audit)

    run.start()

    try:
        # ... do work ...
        run.inc("products_fetched")
        run.inc("snapshots_upserted")
        run.inc("errors")
    finally:
        run.finish(status="completed")   # or "failed", "partial"

    summary = run.summary()    # dict with all counters + timing

DB bridge (optional — wires RunLogger to the scraping_logs PostgreSQL table):
    from storage.db import create_scraping_log, finalize_scraping_log

    run.attach_db(session, create_fn=create_scraping_log, finalize_fn=finalize_scraping_log)
    run.start()       # now also writes a scraping_logs row
    run.finish(...)   # now also finalises the scraping_logs row
"""

from __future__ import annotations

import json
import logging
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

_DEFAULT_BASE = "./logs"

# Counter names tracked for all runs
_COUNTERS = (
    "products_fetched",
    "snapshots_upserted",
    "products_new",
    "products_reactivated",
    "products_delisted",
    "search_pages_scraped",
    "cache_hits",
    "errors",
    "retries",
    "robots_blocked",
)


class RunLogger:
    """
    Tracks one pipeline run from start to finish.

    Args:
        run_id:   Unique identifier for this run (UUID or timestamp string).
        platform: Platform being scraped, e.g. "myntra".
        workflow: Workflow type, e.g. "discovery", "detail", "panel_update".
        audit:    AuditLogger instance to write events to. If None, events are
                  only written to the runs summary file, not the audit log.
    """

    def __init__(
        self,
        run_id: str,
        platform: str,
        workflow: str,
        audit: Any | None = None,
        base_dir: str | Path | None = None,
    ) -> None:
        self.run_id = run_id
        self.platform = platform
        self.workflow = workflow
        self._audit = audit
        self._started_at: float | None = None
        self._finished_at: float | None = None
        self._status: str = "running"
        self._counters: dict[str, int] = {k: 0 for k in _COUNTERS}
        self._extra: dict[str, Any] = {}
        # DB bridge (set via attach_db)
        self._db_session: Any | None = None
        self._db_create_fn: Any | None = None
        self._db_finalize_fn: Any | None = None
        self._db_log_row: Any | None = None  # row returned by create_fn

        resolved = base_dir or os.environ.get("AUDIT_LOG_DIR", _DEFAULT_BASE)
        self._runs_file = Path(resolved) / "runs.jsonl"

    # -----------------------------------------------------------------------
    # DB bridge
    # -----------------------------------------------------------------------

    def attach_db(
        self,
        session: Any,
        create_fn: Any,
        finalize_fn: Any,
        scraper_version: str = "0.1.0",
        parser_version: str = "0.1.0",
    ) -> None:
        """
        Wire this RunLogger to the PostgreSQL scraping_logs table.

        When attached:
          - start() calls create_fn(session, ...) to open a scraping_logs row.
          - finish() calls finalize_fn(session, row, ...) to close it.

        Args:
            session:          SQLAlchemy Session.
            create_fn:        storage.db.create_scraping_log
            finalize_fn:      storage.db.finalize_scraping_log
            scraper_version:  Written to the scraping_logs row.
            parser_version:   Written to the scraping_logs row.
        """
        self._db_session = session
        self._db_create_fn = create_fn
        self._db_finalize_fn = finalize_fn
        self._db_scraper_version = scraper_version
        self._db_parser_version = parser_version

    # -----------------------------------------------------------------------
    # Lifecycle
    # -----------------------------------------------------------------------

    def start(self) -> None:
        """Record run start. Call once at the beginning of the pipeline."""
        self._started_at = time.monotonic()
        if self._audit:
            self._audit.run_started(
                run_id=self.run_id,
                platform=self.platform,
                workflow=self.workflow,
            )
        # Open scraping_logs row if DB is attached
        if self._db_session and self._db_create_fn:
            config_snapshot = {
                "platform": self.platform,
                "workflow": self.workflow,
                "scraper_version": getattr(self, "_db_scraper_version", "0.1.0"),
                "parser_version":  getattr(self, "_db_parser_version", "0.1.0"),
            }
            self._db_log_row = self._db_create_fn(
                self._db_session,
                platform=self.platform,
                workflow_type=self.workflow,
                scraper_version=getattr(self, "_db_scraper_version", "0.1.0"),
                parser_version=getattr(self, "_db_parser_version", "0.1.0"),
                config_snapshot=config_snapshot,
            )
            self._db_session.commit()
        logger.info("Run started: %s [%s/%s]", self.run_id, self.platform, self.workflow)

    def finish(self, status: str = "completed", **extra: Any) -> None:
        """
        Record run end and write summary.

        Args:
            status: "completed", "failed", or "partial".
            **extra: Additional fields to include in the summary.
        """
        self._finished_at = time.monotonic()
        self._status = status
        self._extra.update(extra)
        summary = self.summary()

        # Write to audit log
        if self._audit:
            self._audit.run_finished(
                run_id=self.run_id,
                platform=self.platform,
                status=status,
                products_fetched=self._counters["products_fetched"],
                errors=self._counters["errors"],
                duration_seconds=summary["duration_seconds"],
                **extra,
            )

        # Finalise scraping_logs row if DB is attached
        if self._db_session and self._db_finalize_fn and self._db_log_row:
            try:
                self._db_finalize_fn(
                    self._db_session,
                    self._db_log_row,
                    run_status=status,
                    request_count=self._counters.get("products_fetched", 0),
                    products_attempted=self._counters.get("products_fetched", 0),
                    products_succeeded=self._counters.get("snapshots_upserted", 0),
                    duration_seconds=int(summary["duration_seconds"]),
                    error_details=list(self._extra.get("errors", [])) or None,
                )
                self._db_session.commit()
            except Exception as exc:
                logger.error("Failed to finalise scraping_logs row: %s", exc)

        # Append to runs.jsonl
        self._write_summary(summary)

        logger.info(
            "Run finished: %s [%s] status=%s fetched=%d errors=%d duration=%.1fs",
            self.run_id, self.platform, status,
            self._counters["products_fetched"],
            self._counters["errors"],
            summary["duration_seconds"],
        )

    # -----------------------------------------------------------------------
    # Counter helpers
    # -----------------------------------------------------------------------

    def inc(self, counter: str, amount: int = 1) -> None:
        """
        Increment a named counter.

        Standard counters: products_fetched, snapshots_upserted, products_new,
        products_reactivated, products_delisted, search_pages_scraped,
        cache_hits, errors, retries, robots_blocked.

        Unknown counter names are accepted — they're stored as-is.
        """
        self._counters[counter] = self._counters.get(counter, 0) + amount

    def set(self, counter: str, value: int) -> None:
        """Set a counter to an explicit value (e.g. panel_size at run start)."""
        self._counters[counter] = value

    # -----------------------------------------------------------------------
    # Summary
    # -----------------------------------------------------------------------

    def summary(self) -> dict[str, Any]:
        """Return the current run state as a plain dict."""
        now = time.monotonic()
        started = self._started_at or now
        finished = self._finished_at or now

        return {
            "run_id": self.run_id,
            "platform": self.platform,
            "workflow": self.workflow,
            "status": self._status,
            "started_at": datetime.now(timezone.utc).isoformat(),
            "duration_seconds": round(finished - started, 2),
            **self._counters,
            **self._extra,
        }

    # -----------------------------------------------------------------------
    # Internal
    # -----------------------------------------------------------------------

    def _write_summary(self, summary: dict[str, Any]) -> None:
        self._runs_file.parent.mkdir(parents=True, exist_ok=True)
        line = json.dumps(summary, ensure_ascii=False, default=str) + "\n"
        with self._runs_file.open("a", encoding="utf-8") as f:
            f.write(line)
