"""
sampling/price_tier.py
----------------------
Price-tier classifier for panel stratification.

Assigns each product to one of three tiers:
    budget | mid_range | premium

Two modes:
  1. Dynamic (default): percentile-based on observed prices in the same
     platform × category cell. Requires ≥ min_products_for_dynamic_thresholds
     prices with valid values.
  2. Fallback: static INR thresholds from price_tiers.yaml, used when the
     cell is too small for reliable percentiles.

Usage:
    from sampling.price_tier import PriceTierClassifier

    clf = PriceTierClassifier(cfg)

    # Single product with full cell context:
    tier = clf.classify(price=699.0, category="tshirts", cell_prices=[399, 699, 1299, ...])

    # Classify a list of (product_id, price) pairs in one call:
    tiers = clf.classify_cell(prices={"pid1": 399.0, "pid2": 1299.0}, category="tshirts")
    # → {"pid1": "budget", "pid2": "premium"}
"""

from __future__ import annotations

import logging
import statistics
from typing import Any

logger = logging.getLogger(__name__)

_TIER_BUDGET    = "budget"
_TIER_MID       = "mid_range"
_TIER_PREMIUM   = "premium"


class PriceTierClassifier:
    """
    Classify prices into budget / mid_range / premium tiers.

    One instance is created per run and shared. Thread-safe (no mutable state
    after __init__).
    """

    def __init__(self, cfg: Any) -> None:
        """
        Args:
            cfg: Config instance from ConfigLoader.load().
        """
        pt = cfg.raw.get("price_tiers", {})
        defaults = pt.get("defaults", {})

        self._budget_pct: float = float(defaults.get("budget_percentile", 33)) / 100
        self._mid_pct: float    = float(defaults.get("mid_range_percentile", 66)) / 100
        self._min_for_dynamic: int = int(defaults.get("min_products_for_dynamic_thresholds", 30))

        # Fallback static thresholds keyed by category
        self._fallback: dict[str, dict[str, float]] = {
            cat: {
                "budget_max": float(vals.get("budget_max_inr", 499)),
                "mid_max":    float(vals.get("mid_range_max_inr", 1199)),
            }
            for cat, vals in pt.get("global_fallback_thresholds", {}).items()
        }

        # Default fallback for unknown categories
        self._default_fallback = {"budget_max": 599.0, "mid_max": 1499.0}

    # -----------------------------------------------------------------------
    # Public API
    # -----------------------------------------------------------------------

    def classify(
        self,
        price: float | None,
        category: str,
        cell_prices: list[float] | None = None,
    ) -> str:
        """
        Classify a single price into a tier.

        Args:
            price:       The price to classify (discounted_price preferred).
            category:    Product category (e.g. "tshirts").
            cell_prices: All valid prices in the same platform × category cell.
                         If provided and len ≥ min_products_for_dynamic_thresholds,
                         percentile thresholds are used. Otherwise falls back to
                         static INR thresholds.

        Returns:
            "budget" | "mid_range" | "premium"
        """
        if price is None or price <= 0:
            return _TIER_MID  # Assign unknown prices to mid — least disruptive

        if cell_prices and len(cell_prices) >= self._min_for_dynamic:
            return self._classify_percentile(price, cell_prices)

        return self._classify_fallback(price, category)

    def classify_cell(
        self,
        prices: dict[str, float | None],
        category: str,
    ) -> dict[str, str]:
        """
        Classify all prices in a cell simultaneously.

        Uses dynamic percentile thresholds if enough valid prices exist;
        otherwise falls back to static INR thresholds.

        Args:
            prices: Mapping of product_id → price (None = unknown).
            category: Product category for fallback thresholds.

        Returns:
            Mapping of product_id → tier string.
        """
        valid_prices = [p for p in prices.values() if p is not None and p > 0]

        if len(valid_prices) >= self._min_for_dynamic:
            budget_cut, mid_cut = self._percentile_cuts(valid_prices)
            return {
                pid: self._tier_from_cuts(price, budget_cut, mid_cut)
                for pid, price in prices.items()
            }

        return {
            pid: self._classify_fallback(price, category)
            for pid, price in prices.items()
        }

    # -----------------------------------------------------------------------
    # Internal helpers
    # -----------------------------------------------------------------------

    def _classify_percentile(self, price: float, cell_prices: list[float]) -> str:
        budget_cut, mid_cut = self._percentile_cuts(cell_prices)
        return self._tier_from_cuts(price, budget_cut, mid_cut)

    def _classify_fallback(self, price: float | None, category: str) -> str:
        if price is None or price <= 0:
            return _TIER_MID
        thresholds = self._fallback.get(category, self._default_fallback)
        if price <= thresholds["budget_max"]:
            return _TIER_BUDGET
        if price <= thresholds["mid_max"]:
            return _TIER_MID
        return _TIER_PREMIUM

    def _percentile_cuts(self, prices: list[float]) -> tuple[float, float]:
        """Return (budget_cutoff, mid_cutoff) using percentile thresholds."""
        sorted_prices = sorted(prices)
        n = len(sorted_prices)
        budget_cut = sorted_prices[max(0, int(self._budget_pct * n) - 1)]
        mid_cut    = sorted_prices[max(0, int(self._mid_pct * n) - 1)]
        return budget_cut, mid_cut

    @staticmethod
    def _tier_from_cuts(price: float | None, budget_cut: float, mid_cut: float) -> str:
        if price is None or price <= 0:
            return _TIER_MID
        if price <= budget_cut:
            return _TIER_BUDGET
        if price <= mid_cut:
            return _TIER_MID
        return _TIER_PREMIUM
