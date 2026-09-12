"""
pipelines/panel_manager.py
--------------------------
Monthly panel management workflow.

Runs AFTER run_discovery() has populated products_master for the month.
For each stratum in the sampling plan:
  1. Pull all active products in that stratum from products_master
  2. Pull current panel assignments (fixed/rotating)
  3. Run select_panel_for_stratum()
  4. Write panel_type and stratum_id back to products_master

Also classifies price tiers for any product where price_tier is NULL,
using prices from monthly_snapshots (current month).

This is idempotent — running it twice for the same month produces the
same result.

Usage (called by scripts/run_panel_manager.py or post-discovery):
    result = run_panel_manager(
        platform="myntra",
        cfg=cfg,
        session=session,
        snapshot_date=date.today().replace(day=1),
        month=1,
        dry_run=False,
    )
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from datetime import date
from typing import Any

from sampling.price_tier import PriceTierClassifier
from sampling.stratification import Stratum, StratumPlan, build_strata_plan, group_by_stratum
from sampling.sampler import select_panel_for_stratum, PanelSelection

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Result dataclass
# ---------------------------------------------------------------------------

@dataclass
class PanelManagerResult:
    """Summary of a panel management run."""
    platform: str
    snapshot_date: date
    month: int
    dry_run: bool

    strata_processed:   int = 0
    products_classified: int = 0   # Price tier assigned
    products_promoted:  int = 0    # Rotating → fixed
    products_ejected:   int = 0    # Removed from rotating
    products_fixed:     int = 0    # Total in fixed slots
    products_rotating:  int = 0    # Total in rotating slots
    strata_under_target: list[str] = field(default_factory=list)
    errors:             int = 0
    duration_seconds:   float = 0.0


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------

def run_panel_manager(
    platform: str,
    cfg: Any,
    session: Any,              # SQLAlchemy Session or None if dry_run
    snapshot_date: date,
    month: int,
    *,
    dry_run: bool = False,
) -> PanelManagerResult:
    """
    Execute the monthly panel management workflow.

    Args:
        platform:      Platform to manage (e.g. "myntra").
        cfg:           Config instance.
        session:       SQLAlchemy Session. Pass None when dry_run=True.
        snapshot_date: First day of the month being managed (YYYY-MM-01).
        month:         Run month number (1 = pilot).
        dry_run:       If True, compute assignments but skip DB writes.

    Returns:
        PanelManagerResult with run metrics.
    """
    t0 = time.monotonic()
    result = PanelManagerResult(
        platform=platform,
        snapshot_date=snapshot_date,
        month=month,
        dry_run=dry_run,
    )

    logger.info(
        "Panel manager starting: platform=%s snapshot=%s month=%d dry_run=%s",
        platform, snapshot_date, month, dry_run,
    )

    # Build stratification plan
    plan = build_strata_plan(cfg, active_platforms=[platform], month=month)

    # Load all active products with prices for this platform
    if dry_run or session is None:
        logger.info("DRY RUN — skipping DB reads/writes")
        result.strata_processed = len(plan.strata)
        result.duration_seconds = time.monotonic() - t0
        return result

    products = _load_products_with_prices(session, platform, snapshot_date)
    logger.info("Loaded %d products for panel management", len(products))

    # Classify price tiers for products without one
    clf = PriceTierClassifier(cfg)
    classified = _classify_price_tiers(products, clf, session)
    result.products_classified = classified

    # Reload products after classification (price_tier now set)
    products = _load_products_with_prices(session, platform, snapshot_date)

    # Group by stratum
    grouped = group_by_stratum(products)

    # Load current panel assignments
    panel_assignments = _load_panel_assignments(session, platform)

    # Process each stratum
    for stratum in plan.strata:
        try:
            sel = _process_stratum(
                stratum=stratum,
                plan=plan,
                candidates=grouped.get(stratum.stratum_id, []),
                panel_assignments=panel_assignments,
                session=session,
                dry_run=dry_run,
            )
            result.strata_processed += 1
            result.products_fixed    += len(sel.fixed)
            result.products_rotating += len(sel.rotating)
            result.products_promoted += len(sel.promoted)
            result.products_ejected  += len(sel.ejected)

            if len(sel.all_selected) < plan.target_size(stratum):
                result.strata_under_target.append(stratum.stratum_id)

        except Exception as exc:
            result.errors += 1
            logger.error(
                "panel_manager: error processing stratum %r: %s",
                stratum.stratum_id, exc, exc_info=True,
            )

    result.duration_seconds = time.monotonic() - t0

    logger.info(
        "Panel manager complete: strata=%d fixed=%d rotating=%d "
        "promoted=%d ejected=%d under_target=%d errors=%d (%.1fs)",
        result.strata_processed, result.products_fixed, result.products_rotating,
        result.products_promoted, result.products_ejected,
        len(result.strata_under_target), result.errors, result.duration_seconds,
    )
    return result


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _process_stratum(
    stratum: Stratum,
    plan: StratumPlan,
    candidates: list[dict[str, Any]],
    panel_assignments: dict[str, str],  # internal_product_id → panel_type
    session: Any,
    dry_run: bool,
) -> PanelSelection:
    """Run sampler for one stratum and write results."""
    existing_fixed    = {pid for pid, pt in panel_assignments.items() if pt == "fixed"}
    existing_rotating = {pid for pid, pt in panel_assignments.items() if pt == "rotating"}

    # Filter to candidates only in this stratum (already grouped by caller)
    sel = select_panel_for_stratum(
        candidates=candidates,
        existing_fixed_ids=existing_fixed,
        existing_rotating_ids=existing_rotating,
        target_size=plan.target_size(stratum),
        fixed_n=plan.fixed_n,
        rotating_n=plan.rotating_n,
        stratum_id=stratum.stratum_id,
    )

    if not dry_run and session is not None:
        _write_panel_assignments(session, sel, stratum)

    return sel


def _write_panel_assignments(
    session: Any,
    sel: PanelSelection,
    stratum: Stratum,
) -> None:
    """Write panel_type and stratum_id back to products_master."""
    from models.products_master import ProductsMaster

    for p in sel.fixed:
        pid = p["internal_product_id"]
        row = session.get(ProductsMaster, pid)
        if row:
            row.panel_type = "fixed"
            row.stratum_id = stratum.stratum_id

    for p in sel.rotating:
        pid = p["internal_product_id"]
        row = session.get(ProductsMaster, pid)
        if row:
            row.panel_type = "rotating"
            row.stratum_id = stratum.stratum_id

    session.flush()


def _load_products_with_prices(
    session: Any,
    platform: str,
    snapshot_date: date,
) -> list[dict[str, Any]]:
    """
    Load all active products for a platform, joined with their latest prices
    from monthly_snapshots for the given snapshot_date.
    """
    from models.products_master import ProductsMaster, ProductStatus
    from models.monthly_snapshots import MonthlySnapshot

    snapshot_month = snapshot_date.strftime("%Y-%m")

    rows = (
        session.query(
            ProductsMaster.internal_product_id,
            ProductsMaster.platform,
            ProductsMaster.platform_product_id,
            ProductsMaster.product_name,
            ProductsMaster.brand,
            ProductsMaster.gender_segment.label("gender_segment"),
            ProductsMaster.category.label("category"),
            ProductsMaster.price_tier.label("price_tier"),
            ProductsMaster.panel_type,
            ProductsMaster.stratum_id,
            MonthlySnapshot.discounted_price,
            MonthlySnapshot.original_price,
            MonthlySnapshot.ranking_position,
            MonthlySnapshot.average_rating,
            MonthlySnapshot.rating_count,
        )
        .outerjoin(
            MonthlySnapshot,
            (MonthlySnapshot.internal_product_id == ProductsMaster.internal_product_id)
            & (MonthlySnapshot.snapshot_month == snapshot_month),
        )
        .filter(
            ProductsMaster.platform == platform,
            ProductsMaster.product_status == ProductStatus.ACTIVE,
        )
        .all()
    )

    return [
        {
            "internal_product_id": r.internal_product_id,
            "platform":            str(r.platform.value if hasattr(r.platform, "value") else r.platform),
            "platform_product_id": r.platform_product_id,
            "product_name":        r.product_name,
            "brand":               r.brand,
            "gender_segment":      str(r.gender_segment.value if hasattr(r.gender_segment, "value") else r.gender_segment),
            "category":            str(r.category.value if hasattr(r.category, "value") else r.category),
            "price_tier":          str(r.price_tier.value if r.price_tier and hasattr(r.price_tier, "value") else r.price_tier) if r.price_tier else None,
            "panel_type":          r.panel_type,
            "stratum_id":          r.stratum_id,
            "discounted_price":    float(r.discounted_price) if r.discounted_price is not None else None,
            "original_price":      float(r.original_price) if r.original_price is not None else None,
            "ranking_position":    r.ranking_position,
            "average_rating":      float(r.average_rating) if r.average_rating is not None else None,
            "rating_count":        r.rating_count,
        }
        for r in rows
    ]


def _load_panel_assignments(
    session: Any,
    platform: str,
) -> dict[str, str]:
    """Return {internal_product_id: panel_type} for all active products."""
    from models.products_master import ProductsMaster, ProductStatus

    rows = (
        session.query(
            ProductsMaster.internal_product_id,
            ProductsMaster.panel_type,
        )
        .filter(
            ProductsMaster.platform == platform,
            ProductsMaster.product_status == ProductStatus.ACTIVE,
        )
        .all()
    )
    return {r.internal_product_id: r.panel_type for r in rows}


def _classify_price_tiers(
    products: list[dict[str, Any]],
    clf: PriceTierClassifier,
    session: Any,
) -> int:
    """
    Assign price_tier to products that have price data but no tier yet.
    Returns count of products classified.
    """
    from models.products_master import ProductsMaster

    # Group by category for dynamic threshold calculation
    by_category: dict[str, list[dict[str, Any]]] = {}
    for p in products:
        by_category.setdefault(p["category"], []).append(p)

    classified = 0

    for category, cat_products in by_category.items():
        # Collect valid prices for dynamic threshold calculation
        cell_prices = [
            p["discounted_price"] or p["original_price"]
            for p in cat_products
            if (p["discounted_price"] or p["original_price"]) is not None
        ]

        for p in cat_products:
            if p["price_tier"] is not None:
                continue  # Already classified

            price = p["discounted_price"] or p["original_price"]
            tier = clf.classify(price=price, category=category, cell_prices=cell_prices or None)

            row = session.get(ProductsMaster, p["internal_product_id"])
            if row:
                row.price_tier = tier
                classified += 1

    if classified:
        session.flush()
        logger.info("Classified price tiers for %d products", classified)

    return classified
