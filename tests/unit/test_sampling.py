"""
tests/unit/test_sampling.py
----------------------------
Unit tests for the Phase 6 sampling engine:
  - PriceTierClassifier (sampling/price_tier.py)
  - Stratum, StratumPlan, build_strata_plan (sampling/stratification.py)
  - select_panel_for_stratum (sampling/sampler.py)
"""

from __future__ import annotations

import sys
import types
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch


# ---------------------------------------------------------------------------
# Minimal config stub — avoids loading real YAML files
# ---------------------------------------------------------------------------

def _make_cfg():
    return SimpleNamespace(raw={
        "price_tiers": {
            "defaults": {
                "budget_percentile": 33,
                "mid_range_percentile": 66,
                "min_products_for_dynamic_thresholds": 5,
            },
            "global_fallback_thresholds": {
                "tshirts": {"budget_max_inr": 499, "mid_range_max_inr": 1199},
                "shirts":  {"budget_max_inr": 699, "mid_range_max_inr": 1799},
            },
        },
        "sampling": {
            "panel": {"fixed_share": 0.80},
            "month_1": {"sample_size_per_stratum": 10},
            "month_2_plus": {"sample_size_per_stratum": 20},
        },
    })


def _make_product(pid, rank=10, rating=4.0, rating_count=100,
                  disc_price=699.0, platform="myntra",
                  gender="women", category="tshirts", price_tier="budget"):
    return {
        "internal_product_id": pid,
        "platform": platform,
        "platform_product_id": pid,
        "gender_segment": gender,
        "category": category,
        "price_tier": price_tier,
        "ranking_position": rank,
        "average_rating": rating,
        "rating_count": rating_count,
        "discounted_price": disc_price,
        "original_price": disc_price,
    }


# ===========================================================================
# PriceTierClassifier tests
# ===========================================================================

class TestPriceTierClassifier(unittest.TestCase):

    def setUp(self):
        from sampling.price_tier import PriceTierClassifier
        self.clf = PriceTierClassifier(_make_cfg())

    # Fallback thresholds (insufficient cell size)

    def test_fallback_budget(self):
        self.assertEqual(self.clf.classify(399.0, "tshirts"), "budget")

    def test_fallback_mid_range(self):
        self.assertEqual(self.clf.classify(699.0, "tshirts"), "mid_range")

    def test_fallback_premium(self):
        self.assertEqual(self.clf.classify(1599.0, "tshirts"), "premium")

    def test_fallback_at_budget_boundary(self):
        self.assertEqual(self.clf.classify(499.0, "tshirts"), "budget")

    def test_fallback_just_above_budget_boundary(self):
        self.assertEqual(self.clf.classify(500.0, "tshirts"), "mid_range")

    def test_fallback_at_mid_boundary(self):
        self.assertEqual(self.clf.classify(1199.0, "tshirts"), "mid_range")

    def test_fallback_just_above_mid_boundary(self):
        self.assertEqual(self.clf.classify(1200.0, "tshirts"), "premium")

    def test_fallback_unknown_category_uses_default(self):
        tier = self.clf.classify(300.0, "jeans")
        self.assertIn(tier, ["budget", "mid_range", "premium"])

    def test_none_price_returns_mid(self):
        self.assertEqual(self.clf.classify(None, "tshirts"), "mid_range")

    def test_zero_price_returns_mid(self):
        self.assertEqual(self.clf.classify(0.0, "tshirts"), "mid_range")

    # Dynamic percentile thresholds (cell_prices provided)

    def test_percentile_budget(self):
        cell = [100, 200, 300, 400, 500, 600, 700, 800, 900, 1000]
        # 33rd pctile → index 3 → 400; 66th → index 6 → 700
        tier = self.clf.classify(100.0, "tshirts", cell_prices=cell)
        self.assertEqual(tier, "budget")

    def test_percentile_mid(self):
        cell = [100, 200, 300, 400, 500, 600, 700, 800, 900, 1000]
        tier = self.clf.classify(500.0, "tshirts", cell_prices=cell)
        self.assertEqual(tier, "mid_range")

    def test_percentile_premium(self):
        cell = [100, 200, 300, 400, 500, 600, 700, 800, 900, 1000]
        tier = self.clf.classify(900.0, "tshirts", cell_prices=cell)
        self.assertEqual(tier, "premium")

    def test_falls_back_when_cell_too_small(self):
        # Only 3 prices — below min_products_for_dynamic_thresholds (5)
        cell = [100, 500, 1500]
        tier = self.clf.classify(99.0, "tshirts", cell_prices=cell)
        # Should use fallback (99 < 499 → budget)
        self.assertEqual(tier, "budget")

    # classify_cell

    def test_classify_cell_dynamic(self):
        prices = {f"p{i}": float(i * 100) for i in range(1, 11)}  # 10 products
        result = self.clf.classify_cell(prices, "tshirts")
        self.assertEqual(len(result), 10)
        self.assertIn(result["p1"], ["budget"])
        self.assertIn(result["p10"], ["premium"])

    def test_classify_cell_fallback_small(self):
        prices = {"a": 100.0, "b": 700.0, "c": 1500.0}
        result = self.clf.classify_cell(prices, "tshirts")
        self.assertEqual(result["a"], "budget")
        self.assertEqual(result["b"], "mid_range")
        self.assertEqual(result["c"], "premium")

    def test_classify_cell_handles_none(self):
        prices = {"a": None, "b": 700.0}
        result = self.clf.classify_cell(prices, "tshirts")
        self.assertEqual(result["a"], "mid_range")  # None → mid


# ===========================================================================
# Stratum and StratumPlan tests
# ===========================================================================

class TestStratification(unittest.TestCase):

    def test_stratum_id_format(self):
        from sampling.stratification import Stratum
        s = Stratum(platform="myntra", gender="women", category="tshirts", price_tier="budget")
        self.assertEqual(s.stratum_id, "myntra__women__tshirts__budget")

    def test_stratum_from_id(self):
        from sampling.stratification import Stratum
        s = Stratum.from_id("myntra__men__shirts__premium")
        self.assertEqual(s.platform, "myntra")
        self.assertEqual(s.gender, "men")
        self.assertEqual(s.category, "shirts")
        self.assertEqual(s.price_tier, "premium")

    def test_stratum_from_id_invalid(self):
        from sampling.stratification import Stratum
        with self.assertRaises(ValueError):
            Stratum.from_id("myntra__women")

    def test_stratum_hashable(self):
        from sampling.stratification import Stratum
        s1 = Stratum(platform="myntra", gender="women", category="tshirts", price_tier="budget")
        s2 = Stratum(platform="myntra", gender="women", category="tshirts", price_tier="budget")
        self.assertEqual(s1, s2)
        self.assertEqual(hash(s1), hash(s2))
        self.assertIn(s1, {s2})

    def test_build_strata_plan_month1(self):
        from sampling.stratification import build_strata_plan
        cfg = _make_cfg()
        plan = build_strata_plan(cfg, active_platforms=["myntra"], month=1)
        # 1 platform × 3 genders × 4 categories × 3 price tiers = 36
        self.assertEqual(len(plan.strata), 36)
        self.assertEqual(plan.sample_size_per_stratum, 10)
        self.assertEqual(plan.expected_total(), 360)

    def test_build_strata_plan_month2(self):
        from sampling.stratification import build_strata_plan
        cfg = _make_cfg()
        plan = build_strata_plan(cfg, active_platforms=["myntra", "amazon", "flipkart"], month=2)
        # 3 platforms × 3 genders × 4 categories × 3 price tiers = 108
        self.assertEqual(len(plan.strata), 108)
        self.assertEqual(plan.sample_size_per_stratum, 20)
        self.assertEqual(plan.expected_total(), 2160)

    def test_strata_sorted_deterministically(self):
        from sampling.stratification import build_strata_plan
        cfg = _make_cfg()
        plan1 = build_strata_plan(cfg, active_platforms=["myntra"], month=1)
        plan2 = build_strata_plan(cfg, active_platforms=["myntra"], month=1)
        self.assertEqual([s.stratum_id for s in plan1.strata],
                         [s.stratum_id for s in plan2.strata])

    def test_fixed_rotating_allocation(self):
        from sampling.stratification import build_strata_plan
        cfg = _make_cfg()
        plan = build_strata_plan(cfg, active_platforms=["myntra"], month=1)
        # 80% of 10 = 8 fixed, 2 rotating
        self.assertEqual(plan.fixed_n, 8)
        self.assertEqual(plan.rotating_n, 2)

    def test_group_by_stratum(self):
        from sampling.stratification import group_by_stratum
        products = [
            _make_product("p1", gender="women", category="tshirts", price_tier="budget"),
            _make_product("p2", gender="women", category="tshirts", price_tier="budget"),
            _make_product("p3", gender="men", category="shirts", price_tier="premium"),
        ]
        grouped = group_by_stratum(products)
        self.assertIn("myntra__women__tshirts__budget", grouped)
        self.assertEqual(len(grouped["myntra__women__tshirts__budget"]), 2)
        self.assertEqual(len(grouped["myntra__men__shirts__premium"]), 1)

    def test_group_by_stratum_skips_missing_keys(self):
        from sampling.stratification import group_by_stratum
        products = [
            {"internal_product_id": "p1"},  # missing required keys
            _make_product("p2"),
        ]
        grouped = group_by_stratum(products)
        # p1 should be skipped, p2 should be in a stratum
        total = sum(len(v) for v in grouped.values())
        self.assertEqual(total, 1)


# ===========================================================================
# Sampler tests
# ===========================================================================

class TestSampler(unittest.TestCase):

    def _run(self, n_candidates=15, existing_fixed=None, existing_rotating=None,
             target_size=10, fixed_n=8, rotating_n=2):
        from sampling.sampler import select_panel_for_stratum
        candidates = [
            _make_product(f"p{i}", rank=i)
            for i in range(1, n_candidates + 1)
        ]
        return select_panel_for_stratum(
            candidates=candidates,
            existing_fixed_ids=existing_fixed or set(),
            existing_rotating_ids=existing_rotating or set(),
            target_size=target_size,
            fixed_n=fixed_n,
            rotating_n=rotating_n,
            stratum_id="myntra__women__tshirts__budget",
        )

    def test_basic_selection_count(self):
        sel = self._run(15)
        self.assertEqual(len(sel.fixed), 8)
        self.assertEqual(len(sel.rotating), 2)
        self.assertEqual(len(sel.not_selected), 5)

    def test_no_candidates_returns_empty(self):
        from sampling.sampler import select_panel_for_stratum
        sel = select_panel_for_stratum(
            candidates=[],
            existing_fixed_ids=set(),
            existing_rotating_ids=set(),
            target_size=10,
            fixed_n=8,
            rotating_n=2,
        )
        self.assertEqual(len(sel.fixed), 0)
        self.assertEqual(len(sel.rotating), 0)

    def test_existing_fixed_are_retained(self):
        from sampling.sampler import select_panel_for_stratum
        candidates = [_make_product(f"p{i}", rank=i) for i in range(1, 16)]
        # p10..p14 are existing fixed (high rank = low priority, but should be retained)
        existing_fixed = {f"p{i}" for i in range(10, 15)}
        sel = select_panel_for_stratum(
            candidates=candidates,
            existing_fixed_ids=existing_fixed,
            existing_rotating_ids=set(),
            target_size=10,
            fixed_n=8,
            rotating_n=2,
        )
        retained = {p["internal_product_id"] for p in sel.fixed}
        # All 5 existing fixed should be retained (we have 8 fixed slots)
        for pid in existing_fixed:
            self.assertIn(pid, retained)

    def test_fixed_gap_filled_by_best_ranked_new(self):
        from sampling.sampler import select_panel_for_stratum
        candidates = [_make_product(f"p{i}", rank=i) for i in range(1, 16)]
        # Only 2 existing fixed products remain
        existing_fixed = {"p1", "p2"}
        sel = select_panel_for_stratum(
            candidates=candidates,
            existing_fixed_ids=existing_fixed,
            existing_rotating_ids=set(),
            target_size=10,
            fixed_n=8,
            rotating_n=2,
        )
        # Should promote 6 new products to fill fixed slots
        self.assertEqual(len(sel.fixed), 8)
        fixed_ids = {p["internal_product_id"] for p in sel.fixed}
        # New promotions should be top-ranked non-fixed
        self.assertIn("p3", fixed_ids)
        self.assertIn("p4", fixed_ids)

    def test_rotating_products_are_not_in_fixed(self):
        sel = self._run(15)
        fixed_ids = {p["internal_product_id"] for p in sel.fixed}
        rotating_ids = {p["internal_product_id"] for p in sel.rotating}
        self.assertEqual(len(fixed_ids & rotating_ids), 0)

    def test_not_selected_disjoint_from_selected(self):
        sel = self._run(15)
        selected = {p["internal_product_id"] for p in sel.all_selected}
        not_selected = {p["internal_product_id"] for p in sel.not_selected}
        self.assertEqual(len(selected & not_selected), 0)

    def test_all_products_accounted_for(self):
        n = 15
        sel = self._run(n)
        total = len(sel.fixed) + len(sel.rotating) + len(sel.not_selected)
        self.assertEqual(total, n)

    def test_ranking_respected(self):
        from sampling.sampler import select_panel_for_stratum
        candidates = [_make_product(f"p{i}", rank=i) for i in range(1, 16)]
        sel = select_panel_for_stratum(
            candidates=candidates,
            existing_fixed_ids=set(),
            existing_rotating_ids=set(),
            target_size=10,
            fixed_n=8,
            rotating_n=2,
        )
        fixed_ids = {p["internal_product_id"] for p in sel.fixed}
        # p1-p8 should be fixed (best ranked, no existing fixed to retain)
        self.assertIn("p1", fixed_ids)
        self.assertIn("p8", fixed_ids)
        self.assertNotIn("p9", fixed_ids)

    def test_fewer_candidates_than_target(self):
        from sampling.sampler import select_panel_for_stratum
        candidates = [_make_product(f"p{i}", rank=i) for i in range(1, 6)]
        sel = select_panel_for_stratum(
            candidates=candidates,
            existing_fixed_ids=set(),
            existing_rotating_ids=set(),
            target_size=10,
            fixed_n=8,
            rotating_n=2,
        )
        # Only 5 candidates — all go into fixed (fixed fills first)
        self.assertEqual(len(sel.fixed) + len(sel.rotating), 5)

    def test_ejected_tracking(self):
        from sampling.sampler import select_panel_for_stratum
        candidates = [_make_product(f"p{i}", rank=i) for i in range(1, 16)]
        # p13 and p14 were rotating — p13 stays top-2 among non-fixed, p14 falls off
        existing_rotating = {"p13", "p14"}  # rank 13 and 14
        sel = select_panel_for_stratum(
            candidates=candidates,
            existing_fixed_ids=set(),
            existing_rotating_ids=existing_rotating,
            target_size=10,
            fixed_n=8,
            rotating_n=2,
        )
        # rotating slots go to p9 and p10 (rank 9 and 10); p13 and p14 ejected
        self.assertIn("p13", sel.ejected)
        self.assertIn("p14", sel.ejected)

    def test_promoted_tracking(self):
        from sampling.sampler import select_panel_for_stratum
        candidates = [_make_product(f"p{i}", rank=i) for i in range(1, 16)]
        # p5 was rotating — should be promoted to fixed since fixed slots are empty
        existing_rotating = {"p5"}
        sel = select_panel_for_stratum(
            candidates=candidates,
            existing_fixed_ids=set(),
            existing_rotating_ids=existing_rotating,
            target_size=10,
            fixed_n=8,
            rotating_n=2,
        )
        self.assertIn("p5", sel.promoted)

    def test_selected_ids_property(self):
        sel = self._run(15)
        self.assertEqual(sel.selected_ids, {p["internal_product_id"] for p in sel.all_selected})

    def test_rating_tiebreak(self):
        from sampling.sampler import select_panel_for_stratum
        # Two products with same rank — higher rating should win
        p1 = _make_product("p1", rank=1, rating=3.0, rating_count=50)
        p2 = _make_product("p2", rank=1, rating=4.5, rating_count=50)
        sel = select_panel_for_stratum(
            candidates=[p1, p2],
            existing_fixed_ids=set(),
            existing_rotating_ids=set(),
            target_size=1,
            fixed_n=1,
            rotating_n=0,
        )
        self.assertEqual(sel.fixed[0]["internal_product_id"], "p2")


if __name__ == "__main__":
    unittest.main()
