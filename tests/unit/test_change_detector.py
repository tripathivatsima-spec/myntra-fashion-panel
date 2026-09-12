"""
tests/unit/test_change_detector.py
------------------------------------
Unit tests for pipelines/change_detector.py.

Tests the pure-function core (detect_changes) only — no DB or filesystem.
"""

from __future__ import annotations

import unittest

from pipelines.change_detector import (
    ChangeEvent,
    ChangeReport,
    ChangeType,
    ChangeSeverity,
    detect_changes,
)

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

_PLATFORM = "myntra"
_CURR_MONTH = "2026-02"
_PREV_MONTH = "2026-01"

def _snap(
    price=999.0,
    mrp=1199.0,
    rating=4.2,
    rating_count=500,
    stock="in_stock",
    rank=5,
    pct_disc=16.7,
):
    return {
        "discounted_price":    price,
        "original_price":      mrp,
        "discount_percentage": pct_disc,
        "average_rating":      rating,
        "rating_count":        rating_count,
        "stock_status":        stock,
        "ranking_position":    rank,
        "fulfilment_method":   "seller_fulfilled",
    }

def _meta(name="Test Product", ppid="12345678"):
    return {"platform_product_id": ppid, "product_name": name, "brand": "TestBrand"}

def _run(
    current: dict | None = None,
    previous: dict | None = None,
    pid: str = "pid1",
    thresholds: dict | None = None,
) -> ChangeReport:
    curr_snaps = {pid: current} if current is not None else {}
    prev_snaps = {pid: previous} if previous is not None else {}
    meta = {pid: _meta()}
    return detect_changes(
        current_snapshots=curr_snaps,
        previous_snapshots=prev_snaps,
        product_meta=meta,
        platform=_PLATFORM,
        current_month=_CURR_MONTH,
        previous_month=_PREV_MONTH,
        thresholds=thresholds,
    )


# ===========================================================================
class TestDetectChangesNoChange(unittest.TestCase):

    def test_identical_snapshots_no_events(self):
        snap = _snap()
        report = _run(current=snap, previous=snap)
        self.assertEqual(report.products_compared, 1)
        self.assertEqual(len(report.events), 0)

    def test_small_price_change_no_event(self):
        # 3% change < default 5% threshold
        prev = _snap(price=1000.0)
        curr = _snap(price=1030.0)
        report = _run(current=curr, previous=prev)
        price_events = [e for e in report.events if e.change_type in (
            ChangeType.PRICE_DROP, ChangeType.PRICE_INCREASE)]
        self.assertEqual(len(price_events), 0)

    def test_small_rating_change_no_event(self):
        # 0.2 change < default 0.3 threshold
        prev = _snap(rating=4.0)
        curr = _snap(rating=4.2)
        report = _run(current=curr, previous=prev)
        rating_events = [e for e in report.events if e.change_type == ChangeType.RATING_CHANGE]
        self.assertEqual(len(rating_events), 0)

    def test_small_rank_change_no_event(self):
        # 5 positions < default 10 threshold
        prev = _snap(rank=10)
        curr = _snap(rank=15)
        report = _run(current=curr, previous=prev)
        rank_events = [e for e in report.events if e.change_type in (
            ChangeType.RANK_IMPROVEMENT, ChangeType.RANK_DECLINE)]
        self.assertEqual(len(rank_events), 0)


# ===========================================================================
class TestPriceChanges(unittest.TestCase):

    def test_price_drop_detected(self):
        prev = _snap(price=1000.0)
        curr = _snap(price=900.0)  # 10% drop
        report = _run(current=curr, previous=prev)
        drops = [e for e in report.events if e.change_type == ChangeType.PRICE_DROP]
        self.assertEqual(len(drops), 1)
        self.assertAlmostEqual(drops[0].pct_change, -10.0, places=1)
        self.assertAlmostEqual(drops[0].abs_change, -100.0, places=1)
        self.assertEqual(drops[0].old_value, 1000.0)
        self.assertEqual(drops[0].new_value, 900.0)

    def test_price_increase_detected(self):
        prev = _snap(price=900.0)
        curr = _snap(price=1000.0)  # ~11% increase
        report = _run(current=curr, previous=prev)
        increases = [e for e in report.events if e.change_type == ChangeType.PRICE_INCREASE]
        self.assertEqual(len(increases), 1)

    def test_large_price_drop_is_warning(self):
        prev = _snap(price=1000.0)
        curr = _snap(price=700.0)  # 30% drop → WARNING
        report = _run(current=curr, previous=prev)
        drops = [e for e in report.events if e.change_type == ChangeType.PRICE_DROP]
        self.assertEqual(drops[0].severity, ChangeSeverity.WARNING)

    def test_small_price_drop_is_info(self):
        prev = _snap(price=1000.0)
        curr = _snap(price=930.0)  # 7% drop → INFO (< 20%)
        report = _run(current=curr, previous=prev)
        drops = [e for e in report.events if e.change_type == ChangeType.PRICE_DROP]
        self.assertEqual(drops[0].severity, ChangeSeverity.INFO)

    def test_custom_price_threshold(self):
        prev = _snap(price=1000.0)
        curr = _snap(price=980.0)  # 2% drop
        # Default 5% threshold — no event
        report = _run(current=curr, previous=prev)
        self.assertEqual(len([e for e in report.events if "price" in e.change_type.value]), 0)
        # Custom 1% threshold — event fires
        report2 = _run(current=curr, previous=prev, thresholds={"price_change_pct_threshold": 1.0})
        self.assertEqual(len([e for e in report2.events if "price" in e.change_type.value]), 1)

    def test_price_from_mrp_fallback(self):
        # discounted_price is None — should fall back to original_price
        prev = {"discounted_price": None, "original_price": 1000.0,
                "discount_percentage": None, "average_rating": None,
                "rating_count": None, "stock_status": "in_stock",
                "ranking_position": None, "fulfilment_method": None}
        curr = {"discounted_price": None, "original_price": 800.0,
                "discount_percentage": None, "average_rating": None,
                "rating_count": None, "stock_status": "in_stock",
                "ranking_position": None, "fulfilment_method": None}
        report = _run(current=curr, previous=prev)
        drops = [e for e in report.events if e.change_type == ChangeType.PRICE_DROP]
        self.assertEqual(len(drops), 1)

    def test_mrp_change_detected(self):
        prev = _snap(mrp=1199.0)
        curr = _snap(mrp=1299.0)  # MRP increased
        report = _run(current=curr, previous=prev)
        mrp_events = [e for e in report.events if e.change_type == ChangeType.MRP_CHANGE]
        self.assertEqual(len(mrp_events), 1)

    def test_no_event_when_price_is_none(self):
        prev = _snap(price=None)
        curr = _snap(price=None)
        report = _run(current=curr, previous=prev)
        price_events = [e for e in report.events if "price" in e.change_type.value]
        self.assertEqual(len(price_events), 0)


# ===========================================================================
class TestStockChanges(unittest.TestCase):

    def test_stock_change_in_to_out(self):
        prev = _snap(stock="in_stock")
        curr = _snap(stock="out_of_stock")
        report = _run(current=curr, previous=prev)
        stock_events = [e for e in report.events if e.change_type == ChangeType.STOCK_CHANGE]
        self.assertEqual(len(stock_events), 1)
        self.assertEqual(stock_events[0].old_value, "in_stock")
        self.assertEqual(stock_events[0].new_value, "out_of_stock")
        self.assertEqual(stock_events[0].severity, ChangeSeverity.WARNING)

    def test_stock_change_out_to_in(self):
        prev = _snap(stock="out_of_stock")
        curr = _snap(stock="in_stock")
        report = _run(current=curr, previous=prev)
        stock_events = [e for e in report.events if e.change_type == ChangeType.STOCK_CHANGE]
        self.assertEqual(len(stock_events), 1)

    def test_no_event_same_stock(self):
        snap = _snap(stock="in_stock")
        report = _run(current=snap, previous=snap)
        stock_events = [e for e in report.events if e.change_type == ChangeType.STOCK_CHANGE]
        self.assertEqual(len(stock_events), 0)


# ===========================================================================
class TestRatingChanges(unittest.TestCase):

    def test_rating_drop_detected(self):
        prev = _snap(rating=4.5)
        curr = _snap(rating=4.0)  # 0.5 drop > 0.3 threshold
        report = _run(current=curr, previous=prev)
        rating_events = [e for e in report.events if e.change_type == ChangeType.RATING_CHANGE]
        self.assertEqual(len(rating_events), 1)
        self.assertAlmostEqual(rating_events[0].abs_change, -0.5, places=2)

    def test_rating_increase_detected(self):
        prev = _snap(rating=3.9)
        curr = _snap(rating=4.3)
        report = _run(current=curr, previous=prev)
        rating_events = [e for e in report.events if e.change_type == ChangeType.RATING_CHANGE]
        self.assertEqual(len(rating_events), 1)

    def test_no_rating_event_when_none(self):
        prev = _snap(rating=None)
        curr = _snap(rating=None)
        report = _run(current=curr, previous=prev)
        rating_events = [e for e in report.events if e.change_type == ChangeType.RATING_CHANGE]
        self.assertEqual(len(rating_events), 0)


# ===========================================================================
class TestRankingChanges(unittest.TestCase):

    def test_rank_improvement(self):
        prev = _snap(rank=50)
        curr = _snap(rank=30)  # improved 20 positions
        report = _run(current=curr, previous=prev)
        improv = [e for e in report.events if e.change_type == ChangeType.RANK_IMPROVEMENT]
        self.assertEqual(len(improv), 1)
        self.assertEqual(improv[0].abs_change, -20)

    def test_rank_decline(self):
        prev = _snap(rank=10)
        curr = _snap(rank=35)  # declined 25 positions
        report = _run(current=curr, previous=prev)
        declines = [e for e in report.events if e.change_type == ChangeType.RANK_DECLINE]
        self.assertEqual(len(declines), 1)
        self.assertEqual(declines[0].abs_change, 25)

    def test_no_rank_event_when_none(self):
        prev = _snap(rank=None)
        curr = _snap(rank=None)
        report = _run(current=curr, previous=prev)
        rank_events = [e for e in report.events if e.change_type in (
            ChangeType.RANK_IMPROVEMENT, ChangeType.RANK_DECLINE)]
        self.assertEqual(len(rank_events), 0)


# ===========================================================================
class TestLifecycleEvents(unittest.TestCase):

    def test_new_product_in_current(self):
        report = _run(current=_snap(), previous=None)
        self.assertIn("pid1", report.new_in_panel)
        new_events = [e for e in report.events if e.change_type == ChangeType.NEW_IN_PANEL]
        self.assertEqual(len(new_events), 1)
        # new product should NOT also appear in products_compared
        self.assertEqual(report.products_compared, 0)

    def test_product_missing_from_current(self):
        report = _run(current=None, previous=_snap())
        self.assertIn("pid1", report.delisted)
        del_events = [e for e in report.events if e.change_type == ChangeType.DELISTED]
        self.assertEqual(len(del_events), 1)
        self.assertEqual(del_events[0].severity, ChangeSeverity.WARNING)
        self.assertEqual(report.products_compared, 0)

    def test_both_absent_no_event(self):
        report = _run(current=None, previous=None)
        self.assertEqual(len(report.events), 0)


# ===========================================================================
class TestMultipleProducts(unittest.TestCase):

    def test_multiple_products_independent(self):
        curr = {
            "p1": _snap(price=900.0),   # 10% drop from 1000
            "p2": _snap(stock="out_of_stock"),
            "p3": _snap(),              # no change
        }
        prev = {
            "p1": _snap(price=1000.0),
            "p2": _snap(stock="in_stock"),
            "p3": _snap(),
        }
        meta = {
            "p1": _meta("Product 1", "111"),
            "p2": _meta("Product 2", "222"),
            "p3": _meta("Product 3", "333"),
        }
        report = detect_changes(
            current_snapshots=curr,
            previous_snapshots=prev,
            product_meta=meta,
            platform=_PLATFORM,
            current_month=_CURR_MONTH,
            previous_month=_PREV_MONTH,
        )
        self.assertEqual(report.products_compared, 3)
        self.assertEqual(len([e for e in report.events if e.change_type == ChangeType.PRICE_DROP]), 1)
        self.assertEqual(len([e for e in report.events if e.change_type == ChangeType.STOCK_CHANGE]), 1)
        self.assertEqual(len(report.events), 2)

    def test_report_summary(self):
        curr = {"p1": _snap(price=800.0), "p2": _snap()}
        prev = {"p1": _snap(price=1000.0), "p2": _snap(), "p3": _snap()}
        meta = {k: _meta() for k in ["p1", "p2", "p3"]}
        report = detect_changes(
            current_snapshots=curr,
            previous_snapshots=prev,
            product_meta=meta,
            platform=_PLATFORM,
            current_month=_CURR_MONTH,
            previous_month=_PREV_MONTH,
        )
        summary = report.summary()
        self.assertEqual(summary["products_compared"], 2)
        self.assertEqual(summary["delisted"], 1)
        self.assertIn("price_drop", summary["by_type"])

    def test_events_by_type_filter(self):
        curr = {"p1": _snap(price=800.0), "p2": _snap(stock="out_of_stock")}
        prev = {"p1": _snap(price=1000.0), "p2": _snap(stock="in_stock")}
        meta = {"p1": _meta(), "p2": _meta()}
        report = detect_changes(
            current_snapshots=curr,
            previous_snapshots=prev,
            product_meta=meta,
            platform=_PLATFORM,
            current_month=_CURR_MONTH,
            previous_month=_PREV_MONTH,
        )
        self.assertEqual(len(report.price_drops), 1)
        self.assertEqual(len(report.stock_changes), 1)
        self.assertEqual(len(report.delistings), 0)


# ===========================================================================
class TestChangeEventSerialisation(unittest.TestCase):

    def test_to_dict_roundtrip(self):
        report = _run(current=_snap(price=900.0), previous=_snap(price=1000.0))
        drops = [e for e in report.events if e.change_type == ChangeType.PRICE_DROP]
        self.assertEqual(len(drops), 1)
        d = drops[0].to_dict()
        self.assertEqual(d["change_type"], "price_drop")
        self.assertEqual(d["platform"], _PLATFORM)
        self.assertEqual(d["old_value"], 1000.0)
        self.assertEqual(d["new_value"], 900.0)
        self.assertAlmostEqual(d["pct_change"], -10.0, places=0)

    def test_report_repr(self):
        report = _run()
        self.assertIn("myntra", repr(report))


if __name__ == "__main__":
    unittest.main()
