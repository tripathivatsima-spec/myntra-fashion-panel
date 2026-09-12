"""
logging_framework/alert_handler.py
------------------------------------
Threshold-based alert handler for pipeline health monitoring.

Raises alerts when key metrics exceed configured thresholds. Alerts are
written to the audit log and to a dedicated alerts.jsonl file. In a
production setup, the alerts file can be tailed by a monitoring agent
(Datadog, Grafana Loki, etc.) to trigger notifications.

Currently supported alert channels:
  - File (always active): appends to logs/alerts.jsonl
  - Stdout (optional): prints a WARNING line for immediate visibility

Alert levels:
  - WARNING: metric is elevated but run can continue
  - CRITICAL: metric indicates the run should be aborted or investigated

Threshold configuration (defaults, can be overridden in config):
  - error_rate > 0.25  (25%)  → CRITICAL   [matches circuit breaker in rate_limits.yaml]
  - error_rate > 0.10  (10%)  → WARNING
  - products_fetched == 0 at run end → CRITICAL (no data collected)
  - robots_blocked > 0 → CRITICAL (compliance violation)

Usage:
    from logging_framework.alert_handler import AlertHandler
    from logging_framework.audit_logger import AuditLogger

    audit = AuditLogger()
    alerts = AlertHandler(audit=audit)

    # Check error rate mid-run
    alerts.check_error_rate(errors=5, total=20, platform="myntra", run_id="abc")

    # Check at run end
    alerts.check_empty_run(products_fetched=0, platform="myntra", run_id="abc")
    alerts.check_robots_blocked(count=1, platform="myntra", run_id="abc")
"""

from __future__ import annotations

import json
import logging
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

_DEFAULT_BASE = "./logs"


class AlertHandler:
    """
    Evaluates pipeline metrics against thresholds and records alerts.

    One AlertHandler instance can be shared across the whole pipeline run.
    It is intentionally stateless — callers pass current metric values each
    time, so the handler can be called repeatedly without double-counting.
    """

    def __init__(
        self,
        audit: Any | None = None,
        base_dir: str | Path | None = None,
        error_rate_warning: float = 0.10,
        error_rate_critical: float = 0.25,
        print_to_stdout: bool = True,
    ) -> None:
        """
        Args:
            audit:                 AuditLogger to co-log alerts to. Optional.
            base_dir:              Root directory for alerts.jsonl.
                                   Defaults to AUDIT_LOG_DIR env var, then ./logs.
            error_rate_warning:    Error rate threshold for WARNING level (0–1).
            error_rate_critical:   Error rate threshold for CRITICAL level (0–1).
            print_to_stdout:       Also print alerts to stdout as WARNING lines.
        """
        resolved = base_dir or os.environ.get("AUDIT_LOG_DIR", _DEFAULT_BASE)
        self._alerts_file = Path(resolved) / "alerts.jsonl"
        self._audit = audit
        self._error_rate_warning = error_rate_warning
        self._error_rate_critical = error_rate_critical
        self._print_to_stdout = print_to_stdout

    # -----------------------------------------------------------------------
    # Threshold checks
    # -----------------------------------------------------------------------

    def check_error_rate(
        self,
        errors: int,
        total: int,
        platform: str,
        run_id: str,
        **kw: Any,
    ) -> str | None:
        """
        Check whether the error rate exceeds thresholds.

        Args:
            errors:   Number of fetch errors so far.
            total:    Total requests attempted so far.
            platform: Platform name for context.
            run_id:   Run identifier.

        Returns:
            Alert level fired ("WARNING", "CRITICAL") or None.
        """
        if total == 0:
            return None

        rate = errors / total
        if rate >= self._error_rate_critical:
            return self._fire(
                level="CRITICAL",
                code="HIGH_ERROR_RATE",
                message=f"Error rate {rate:.0%} ≥ {self._error_rate_critical:.0%} threshold — consider aborting run",
                platform=platform,
                run_id=run_id,
                error_rate=round(rate, 4),
                errors=errors,
                total=total,
                **kw,
            )
        if rate >= self._error_rate_warning:
            return self._fire(
                level="WARNING",
                code="ELEVATED_ERROR_RATE",
                message=f"Error rate {rate:.0%} ≥ {self._error_rate_warning:.0%} threshold",
                platform=platform,
                run_id=run_id,
                error_rate=round(rate, 4),
                errors=errors,
                total=total,
                **kw,
            )
        return None

    def check_empty_run(
        self,
        products_fetched: int,
        platform: str,
        run_id: str,
        **kw: Any,
    ) -> str | None:
        """
        Alert if a completed run collected zero products.

        A zero-product run usually indicates a broken parser, an IP block,
        or a major site change. Should never happen in normal operation.
        """
        if products_fetched == 0:
            return self._fire(
                level="CRITICAL",
                code="EMPTY_RUN",
                message="Run completed with zero products fetched — parser or access issue",
                platform=platform,
                run_id=run_id,
                products_fetched=0,
                **kw,
            )
        return None

    def check_robots_blocked(
        self,
        count: int,
        platform: str,
        run_id: str,
        blocked_paths: list[str] | None = None,
        **kw: Any,
    ) -> str | None:
        """
        Alert if robots.txt blocked any target paths.

        Any robots.txt block is a CRITICAL compliance issue that must stop
        the run immediately.
        """
        if count > 0:
            return self._fire(
                level="CRITICAL",
                code="ROBOTS_BLOCKED",
                message=f"robots.txt blocked {count} target path(s) — run aborted for compliance",
                platform=platform,
                run_id=run_id,
                blocked_count=count,
                blocked_paths=blocked_paths or [],
                **kw,
            )
        return None

    def check_panel_shrinkage(
        self,
        current_size: int,
        expected_size: int,
        platform: str,
        run_id: str,
        shrinkage_warning_pct: float = 0.10,
        **kw: Any,
    ) -> str | None:
        """
        Alert if the active panel has shrunk significantly vs. expected size.

        Excessive delisting may indicate IP blocking causing false 404s, or
        a genuine market shift that warrants investigation.
        """
        if expected_size == 0:
            return None
        shrinkage = (expected_size - current_size) / expected_size
        if shrinkage >= shrinkage_warning_pct:
            return self._fire(
                level="WARNING",
                code="PANEL_SHRINKAGE",
                message=f"Panel shrank {shrinkage:.0%} (expected {expected_size}, got {current_size})",
                platform=platform,
                run_id=run_id,
                current_size=current_size,
                expected_size=expected_size,
                shrinkage_pct=round(shrinkage, 4),
                **kw,
            )
        return None

    # -----------------------------------------------------------------------
    # Internal
    # -----------------------------------------------------------------------

    def _fire(self, level: str, code: str, message: str, **fields: Any) -> str:
        record = {
            "ts": datetime.now(timezone.utc).isoformat(),
            "level": level,
            "code": code,
            "message": message,
            **fields,
        }

        # Write to alerts.jsonl
        self._alerts_file.parent.mkdir(parents=True, exist_ok=True)
        line = json.dumps(record, ensure_ascii=False, default=str) + "\n"
        with self._alerts_file.open("a", encoding="utf-8") as f:
            f.write(line)

        # Co-log to audit trail
        if self._audit:
            self._audit.log("alert", **record)

        # Python logging
        log_fn = logger.critical if level == "CRITICAL" else logger.warning
        log_fn("[%s] %s — %s", level, code, message)

        # Stdout for immediate visibility during runs
        if self._print_to_stdout:
            print(f"\n[ALERT {level}] {code}: {message}")

        return level
