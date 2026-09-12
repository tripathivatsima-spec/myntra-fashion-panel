"""
pipelines/change_detector.py
-----------------------------
Month-over-month change detection for tracked panel products.

Compares consecutive monthly_snapshots rows to identify meaningful changes
in pricing, stock, ranking, and availability. Produces a structured list of
ChangeEvent objects which feed into the alert_handler and audit log.

Change types detected:
  PRICE_DROP      — discounted_price fell by ≥ threshold %
  PRICE_INCREASE  — discounted_price rose by ≥ threshold %
  MRP_CHANGE      — original_price (MRP) changed
  STOCK_CHANGE    — stock_status changed (in_stock ↔ out_of_stock)
  RATING_CHANGE   — average_rating shifted by ≥ threshold points
  RANK_IMPROVEMENT  — ranking_position improved by ≥ threshold positions
  RANK_DECLINE      — ranking_position worsened by ≥ threshold positions
  DELISTED        — product confirmed delisted (404 on product page)
  REACTIVATED     — product back after suspension/delisting
  NEW_IN_PANEL    — product appears in panel for the first time

Default thresholds (all configurable):
  price_change_pct_threshold:  5.0   (5%)
  rating_change_threshold:     0.3   (0.3 stars)
  rank_change_threshold:       10    (10 positions)

Usage:
    from pipelines.change_detector import run_change_detection, ChangeReport

    report = run_change_detection(
        session=session,
        platform="myntra",
        current_month="2026-02",
        previous_month="2026-01",
        cfg=cfg,
    )
    for event in report.events:
        print(event)
    print(f"{len(report.events)} changes detected")
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import date
from enum import Enum
from typing import Any

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Change types
# ---------------------------------------------------------------------------

class ChangeType(str, Enum):
    PRICE_DROP       = "price_drop"
    PRICE_INCREASE   = "price_increase"
    MRP_CHANGE       = "mrp_change"
    STOCK_CHANGE     = "stock_change"
    RATING_CHANGE    = "rating_change"
    RANK_IMPROVEMENT = "rank_improvement"
    RANK_DECLINE     = "rank_decline"
    DELISTED         = "delisted"
    REACTIVATED      = "reactivated"
    NEW_IN_PANEL     = "new_in_panel"


class ChangeSeverity(str, Enum):
    INFO     = "info"     # Small changes — logged but not alerted
    WARNING  = "warning"  # Significant changes — worth reviewing
    CRITICAL = "critical" # Potential data quality issues or compliance events


# Severity mapping per change type (can be overridden by magnitude)
_DEFAULT_SEVERITY: dict[ChangeType, ChangeSeverity] = {
    ChangeType.PRICE_DROP:       ChangeSeverity.INFO,
    ChangeType.PRICE_INCREASE:   ChangeSeverity.INFO,
    ChangeType.MRP_CHANGE:       ChangeSeverity.INFO,
    ChangeType.STOCK_CHANGE:     ChangeSeverity.WARNING,
    ChangeType.RATING_CHANGE:    ChangeSeverity.INFO,
    ChangeType.RANK_IMPROVEMENT: ChangeSeverity.INFO,
    ChangeType.RANK_DECLINE:     ChangeSeverity.INFO,
    ChangeType.DELISTED:         ChangeSeverity.WARNING,
    ChangeType.REACTIVATED:      ChangeSeverity.INFO,
    ChangeType.NEW_IN_PANEL:     ChangeSeverity.INFO,
}


# ---------------------------------------------------------------------------
# ChangeEvent
# ---------------------------------------------------------------------------

@dataclass
class ChangeEvent:
    """
    One detected change for one product between two consecutive months.

    Attributes:
        internal_product_id: Stable product identifier.
        platform_product_id: Platform's native ID (e.g. Myntra Style ID).
        product_name:        Product name at time of detection.
        platform:            Platform name.
        change_type:         What changed (ChangeType enum).
        severity:            Alert severity.
        current_month:       The month being evaluated (YYYY-MM).
        previous_month:      The comparison baseline (YYYY-MM).
        old_value:           Value in previous_month (numeric or str).
        new_value:           Value in current_month.
        pct_change:          Percentage change (for numeric fields), or None.
        abs_change:          Absolute change (for numeric fields), or None.
        context:             Free-form metadata dict for additional details.
    """
    internal_product_id: str
    platform_product_id: str
    product_name: str
    platform: str
    change_type: ChangeType
    severity: ChangeSeverity
    current_month: str
    previous_month: str
    old_value: Any
    new_value: Any
    pct_change: float | None = None
    abs_change: float | None = None
    context: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "internal_product_id": self.internal_product_id,
            "platform_product_id": self.platform_product_id,
            "product_name":        self.product_name,
            "platform":            self.platform,
            "change_type":         self.change_type.value,
            "severity":            self.severity.value,
            "current_month":       self.current_month,
            "previous_month":      self.previous_month,
            "old_value":           self.old_value,
            "new_value":           self.new_value,
            "pct_change":          round(self.pct_change, 2) if self.pct_change is not None else None,
            "abs_change":          round(self.abs_change, 2) if self.abs_change is not None else None,
            "context":             self.context,
        }

    def __repr__(self) -> str:
        return (
            f"<ChangeEvent {self.change_type.value} "
            f"pid={self.platform_product_id} "
            f"{self.previous_month}→{self.current_month}: "
            f"{self.old_value!r}→{self.new_value!r}>"
        )


# ---------------------------------------------------------------------------
# ChangeReport
# ---------------------------------------------------------------------------

@dataclass
class ChangeReport:
    """
    Summary of all changes detected between two months.

    Attributes:
        platform:        Platform name.
        current_month:   YYYY-MM string.
        previous_month:  YYYY-MM string.
        products_compared: Number of products with data in both months.
        events:          All detected ChangeEvents.
        new_in_panel:    Products with data only in current_month.
        delisted:        Products confirmed delisted this month.
    """
    platform: str
    current_month: str
    previous_month: str
    products_compared: int = 0
    events: list[ChangeEvent] = field(default_factory=list)
    new_in_panel: list[str] = field(default_factory=list)
    delisted: list[str] = field(default_factory=list)

    def events_by_type(self, change_type: ChangeType) -> list[ChangeEvent]:
        return [e for e in self.events if e.change_type == change_type]

    def events_by_severity(self, severity: ChangeSeverity) -> list[ChangeEvent]:
        return [e for e in self.events if e.severity == severity]

    @property
    def price_drops(self) -> list[ChangeEvent]:
        return self.events_by_type(ChangeType.PRICE_DROP)

    @property
    def price_increases(self) -> list[ChangeEvent]:
        return self.events_by_type(ChangeType.PRICE_INCREASE)

    @property
    def stock_changes(self) -> list[ChangeEvent]:
        return self.events_by_type(ChangeType.STOCK_CHANGE)

    @property
    def delistings(self) -> list[ChangeEvent]:
        return self.events_by_type(ChangeType.DELISTED)

    def summary(self) -> dict[str, Any]:
        by_type: dict[str, int] = {}
        for e in self.events:
            by_type[e.change_type.value] = by_type.get(e.change_type.value, 0) + 1
        return {
            "platform":           self.platform,
            "current_month":      self.current_month,
            "previous_month":     self.previous_month,
            "products_compared":  self.products_compared,
            "total_events":       len(self.events),
            "new_in_panel":       len(self.new_in_panel),
            "delisted":           len(self.delisted),
            "by_type":            by_type,
        }

    def __repr__(self) -> str:
        return (
            f"<ChangeReport {self.platform} {self.previous_month}→{self.current_month}: "
            f"{len(self.events)} events, {self.products_compared} products compared>"
        )


# ---------------------------------------------------------------------------
# Default thresholds
# ---------------------------------------------------------------------------

_DEFAULT_THRESHOLDS = {
    "price_change_pct_threshold": 5.0,     # 5% price move triggers an event
    "mrp_change_pct_threshold":   1.0,     # 1% MRP move (MRP rarely changes)
    "rating_change_threshold":    0.3,     # 0.3 stars
    "rank_change_threshold":      10,      # 10 positions
    "large_price_drop_pct":       20.0,    # ≥20% drop → WARNING severity
    "large_price_increase_pct":   20.0,    # ≥20% increase → WARNING severity
}


# ---------------------------------------------------------------------------
# Pure-function core: detect changes between two snapshot dicts
# ---------------------------------------------------------------------------

def detect_changes(
    current_snapshots: dict[str, dict[str, Any]],
    previous_snapshots: dict[str, dict[str, Any]],
    product_meta: dict[str, dict[str, Any]],
    platform: str,
    current_month: str,
    previous_month: str,
    thresholds: dict[str, Any] | None = None,
) -> ChangeReport:
    """
    Detect month-over-month changes across all products.

    This is a pure function — no DB calls, no side effects. Input dicts are
    keyed by internal_product_id. Use run_change_detection() for the DB-backed
    version.

    Args:
        current_snapshots:  {internal_product_id: snapshot_row_dict} for current month.
        previous_snapshots: {internal_product_id: snapshot_row_dict} for previous month.
        product_meta:       {internal_product_id: {platform_product_id, product_name, ...}}
        platform:           Platform name for the report.
        current_month:      YYYY-MM string.
        previous_month:     YYYY-MM string.
        thresholds:         Override default detection thresholds.

    Returns:
        ChangeReport with all detected events.
    """
    t = {**_DEFAULT_THRESHOLDS, **(thresholds or {})}
    report = ChangeReport(
        platform=platform,
        current_month=current_month,
        previous_month=previous_month,
    )

    all_ids = set(current_snapshots) | set(previous_snapshots)

    for pid in all_ids:
        meta = product_meta.get(pid, {})
        name = meta.get("product_name", "Unknown")
        ppid = meta.get("platform_product_id", pid[:12])

        curr = current_snapshots.get(pid)
        prev = previous_snapshots.get(pid)

        def make_event(
            change_type: ChangeType,
            old_value: Any,
            new_value: Any,
            pct_change: float | None = None,
            abs_change: float | None = None,
            severity: ChangeSeverity | None = None,
            **context: Any,
        ) -> ChangeEvent:
            sev = severity or _DEFAULT_SEVERITY[change_type]
            return ChangeEvent(
                internal_product_id=pid,
                platform_product_id=ppid,
                product_name=name,
                platform=platform,
                change_type=change_type,
                severity=sev,
                current_month=current_month,
                previous_month=previous_month,
                old_value=old_value,
                new_value=new_value,
                pct_change=pct_change,
                abs_change=abs_change,
                context=context,
            )

        # --- Product only in current month (new) ---
        if curr is not None and prev is None:
            report.new_in_panel.append(pid)
            report.events.append(make_event(ChangeType.NEW_IN_PANEL, None, None))
            continue

        # --- Product only in previous month (missing this month) ---
        if curr is None and prev is not None:
            # Delisting is handled by tracking.py via 404 detection.
            # Here we note it disappeared from snapshots as a secondary signal.
            report.delisted.append(pid)
            report.events.append(make_event(
                ChangeType.DELISTED,
                old_value=prev.get("stock_status"),
                new_value=None,
                severity=ChangeSeverity.WARNING,
            ))
            continue

        # --- Product in both months ---
        report.products_compared += 1

        # Price changes
        prev_price = _f(prev.get("discounted_price") or prev.get("original_price"))
        curr_price = _f(curr.get("discounted_price") or curr.get("original_price"))
        if prev_price and curr_price:
            pct = (curr_price - prev_price) / prev_price * 100
            abs_diff = curr_price - prev_price
            if abs(pct) >= t["price_change_pct_threshold"]:
                ct = ChangeType.PRICE_DROP if pct < 0 else ChangeType.PRICE_INCREASE
                sev = (
                    ChangeSeverity.WARNING
                    if abs(pct) >= (t["large_price_drop_pct"] if pct < 0 else t["large_price_increase_pct"])
                    else ChangeSeverity.INFO
                )
                report.events.append(make_event(
                    ct,
                    old_value=prev_price,
                    new_value=curr_price,
                    pct_change=pct,
                    abs_change=abs_diff,
                    severity=sev,
                    prev_month=previous_month,
                ))

        # MRP (original_price) changes
        prev_mrp = _f(prev.get("original_price"))
        curr_mrp = _f(curr.get("original_price"))
        if prev_mrp and curr_mrp and prev_mrp != curr_mrp:
            pct = (curr_mrp - prev_mrp) / prev_mrp * 100
            if abs(pct) >= t["mrp_change_pct_threshold"]:
                report.events.append(make_event(
                    ChangeType.MRP_CHANGE,
                    old_value=prev_mrp,
                    new_value=curr_mrp,
                    pct_change=pct,
                    abs_change=curr_mrp - prev_mrp,
                ))

        # Stock status changes
        prev_stock = prev.get("stock_status")
        curr_stock = curr.get("stock_status")
        if prev_stock and curr_stock and prev_stock != curr_stock:
            report.events.append(make_event(
                ChangeType.STOCK_CHANGE,
                old_value=prev_stock,
                new_value=curr_stock,
                severity=ChangeSeverity.WARNING,
            ))

        # Rating changes
        prev_rating = _f(prev.get("average_rating"))
        curr_rating = _f(curr.get("average_rating"))
        if prev_rating is not None and curr_rating is not None:
            diff = curr_rating - prev_rating
            if abs(diff) >= t["rating_change_threshold"]:
                report.events.append(make_event(
                    ChangeType.RATING_CHANGE,
                    old_value=prev_rating,
                    new_value=curr_rating,
                    abs_change=diff,
                ))

        # Ranking changes
        prev_rank = prev.get("ranking_position")
        curr_rank = curr.get("ranking_position")
        if prev_rank is not None and curr_rank is not None:
            rank_diff = curr_rank - prev_rank  # positive = worse rank
            if abs(rank_diff) >= t["rank_change_threshold"]:
                ct = ChangeType.RANK_IMPROVEMENT if rank_diff < 0 else ChangeType.RANK_DECLINE
                report.events.append(make_event(
                    ct,
                    old_value=prev_rank,
                    new_value=curr_rank,
                    abs_change=rank_diff,
                ))

    logger.info(
        "detect_changes: %d products compared, %d events, %d new, %d delisted "
        "(%s → %s)",
        report.products_compared, len(report.events),
        len(report.new_in_panel), len(report.delisted),
        previous_month, current_month,
    )
    return report


# ---------------------------------------------------------------------------
# DB-backed orchestrator
# ---------------------------------------------------------------------------

def run_change_detection(
    session: Any,
    platform: str,
    current_month: str,
    previous_month: str,
    cfg: Any | None = None,
    *,
    write_to_audit: bool = True,
) -> ChangeReport:
    """
    Run full change detection against the DB for a given month pair.

    Loads monthly_snapshots for both months, builds product metadata from
    products_master, calls detect_changes(), and optionally writes a summary
    to the audit log.

    Args:
        session:        SQLAlchemy Session (read-only — no writes).
        platform:       Platform to analyse (e.g. "myntra").
        current_month:  YYYY-MM string of the month to evaluate.
        previous_month: YYYY-MM string of the baseline comparison month.
        cfg:            Config instance (used for threshold overrides).
        write_to_audit: If True, appends a summary entry to the audit log.

    Returns:
        ChangeReport with all detected events.
    """
    thresholds = None
    if cfg is not None:
        thresholds = cfg.raw.get("change_detection", {}).get("thresholds")

    # Load snapshots for both months
    curr_snaps = _load_snapshots(session, platform, current_month)
    prev_snaps = _load_snapshots(session, platform, previous_month)

    # Load product metadata
    meta = _load_product_meta(session, platform)

    report = detect_changes(
        current_snapshots=curr_snaps,
        previous_snapshots=prev_snaps,
        product_meta=meta,
        platform=platform,
        current_month=current_month,
        previous_month=previous_month,
        thresholds=thresholds,
    )

    if write_to_audit:
        _write_audit_summary(report)

    return report


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _f(val: Any) -> float | None:
    """Safely convert to float, returns None on failure."""
    try:
        return float(val) if val is not None else None
    except (TypeError, ValueError):
        return None


def _load_snapshots(
    session: Any,
    platform: str,
    month: str,
) -> dict[str, dict[str, Any]]:
    """
    Load all monthly_snapshots rows for a platform and month.
    Returns {internal_product_id: row_dict}.

    month is YYYY-MM; snapshot_date is the first of that month.
    """
    from models.monthly_snapshots import MonthlySnapshot
    from models.products_master import ProductsMaster

    try:
        year, mo = int(month[:4]), int(month[5:7])
        snap_date = date(year, mo, 1)
    except (ValueError, IndexError) as exc:
        raise ValueError(f"Invalid month format {month!r} — expected YYYY-MM") from exc

    rows = (
        session.query(MonthlySnapshot)
        .join(
            ProductsMaster,
            MonthlySnapshot.internal_product_id == ProductsMaster.internal_product_id,
        )
        .filter(
            ProductsMaster.platform == platform,
            MonthlySnapshot.snapshot_date == snap_date,
        )
        .all()
    )

    return {
        r.internal_product_id: {
            "discounted_price":    float(r.discounted_price) if r.discounted_price else None,
            "original_price":      float(r.original_price) if r.original_price else None,
            "discount_percentage": float(r.discount_percentage) if r.discount_percentage else None,
            "average_rating":      float(r.average_rating) if r.average_rating else None,
            "rating_count":        r.rating_count,
            "stock_status":        str(r.stock_status.value) if hasattr(r.stock_status, "value") else r.stock_status,
            "ranking_position":    r.ranking_position,
            "fulfilment_method":   str(r.fulfilment_method.value) if hasattr(r.fulfilment_method, "value") else r.fulfilment_method,
        }
        for r in rows
    }


def _load_product_meta(
    session: Any,
    platform: str,
) -> dict[str, dict[str, Any]]:
    """Load {internal_product_id: {name, ppid}} for all platform products."""
    from models.products_master import ProductsMaster

    rows = (
        session.query(
            ProductsMaster.internal_product_id,
            ProductsMaster.platform_product_id,
            ProductsMaster.product_name,
            ProductsMaster.brand,
        )
        .filter(ProductsMaster.platform == platform)
        .all()
    )
    return {
        r.internal_product_id: {
            "platform_product_id": r.platform_product_id,
            "product_name":        r.product_name,
            "brand":               r.brand,
        }
        for r in rows
    }


def _write_audit_summary(report: ChangeReport) -> None:
    """Write a one-line summary to the audit log if audit logger is available."""
    try:
        from logging_framework.audit_logger import AuditLogger
        audit = AuditLogger()
        audit.log({
            "event":          "change_detection_complete",
            "platform":       report.platform,
            "current_month":  report.current_month,
            "previous_month": report.previous_month,
            **report.summary(),
        })
    except Exception as exc:
        logger.debug("Could not write audit summary: %s", exc)
