"""
sampling/stratification.py
--------------------------
Stratum definitions, IDs, and target allocation for the panel.

A stratum is the finest unit of stratification:
    platform × gender_segment × category × price_tier

Month 1 (pilot):
    1 platform (myntra) × 3 genders × 4 categories × 3 price tiers = 36 strata
    10 products per stratum → 360 total

Month 2+:
    3 platforms × 3 genders × 4 categories × 3 price tiers = 108 strata
    20 products per stratum → 2,160 total

Usage:
    from sampling.stratification import Stratum, StratumPlan, build_strata_plan

    plan = build_strata_plan(cfg, active_platforms=["myntra"], month=1)
    for stratum in plan.strata:
        print(stratum.stratum_id, "→ target:", plan.target_size(stratum))
"""

from __future__ import annotations

import itertools
import logging
from dataclasses import dataclass
from typing import Any

logger = logging.getLogger(__name__)

# Canonical dimension values (must match enum values in models/products_master.py)
GENDERS     = ["women", "men", "kids"]
CATEGORIES  = ["tshirts", "shirts", "trousers", "ethnic_dresses"]
PRICE_TIERS = ["budget", "mid_range", "premium"]


@dataclass(frozen=True)
class Stratum:
    """
    One cell in the stratification grid.

    Immutable — safe to use as dict key or in sets.
    """
    platform:     str
    gender:       str
    category:     str
    price_tier:   str

    @property
    def stratum_id(self) -> str:
        """Human-readable stable key: 'myntra__women__tshirts__budget'."""
        return f"{self.platform}__{self.gender}__{self.category}__{self.price_tier}"

    @classmethod
    def from_id(cls, stratum_id: str) -> "Stratum":
        """Parse a stratum_id back into a Stratum. Raises ValueError if malformed."""
        parts = stratum_id.split("__")
        if len(parts) != 4:
            raise ValueError(f"Invalid stratum_id: {stratum_id!r}")
        return cls(platform=parts[0], gender=parts[1], category=parts[2], price_tier=parts[3])


@dataclass
class StratumPlan:
    """
    The full sampling plan for a given run: which strata exist and how large.

    Attributes:
        strata:                 All strata in this plan (sorted for determinism).
        sample_size_per_stratum: Target products per stratum.
        fixed_n:                Fixed slots per stratum (floor(target * fixed_share)).
        rotating_n:             Rotating slots per stratum (target - fixed_n).
        panel_fixed_share:      Configured fixed share (e.g. 0.80).
    """
    strata: list[Stratum]
    sample_size_per_stratum: int
    panel_fixed_share: float

    @property
    def fixed_n(self) -> int:
        return int(self.sample_size_per_stratum * self.panel_fixed_share)

    @property
    def rotating_n(self) -> int:
        return self.sample_size_per_stratum - self.fixed_n

    def target_size(self, stratum: Stratum) -> int:
        """All strata have the same target in this design."""
        return self.sample_size_per_stratum

    def expected_total(self) -> int:
        return len(self.strata) * self.sample_size_per_stratum

    def strata_for_platform(self, platform: str) -> list[Stratum]:
        return [s for s in self.strata if s.platform == platform]

    def strata_for_gender(self, gender: str) -> list[Stratum]:
        return [s for s in self.strata if s.gender == gender]

    def __repr__(self) -> str:
        return (
            f"<StratumPlan strata={len(self.strata)} "
            f"target_per_stratum={self.sample_size_per_stratum} "
            f"expected_total={self.expected_total()}>"
        )


def build_strata_plan(
    cfg: Any,
    active_platforms: list[str],
    month: int,
) -> StratumPlan:
    """
    Build the complete stratification plan for a given run.

    Args:
        cfg:              Config instance from ConfigLoader.load().
        active_platforms: Platform names active this month (e.g. ["myntra"]).
        month:            Run month (1 = pilot, 2+ = steady-state).

    Returns:
        StratumPlan with all strata and allocation parameters.
    """
    sampling_cfg = cfg.raw.get("sampling", {})
    panel_cfg = sampling_cfg.get("panel", {})
    fixed_share = float(panel_cfg.get("fixed_share", 0.80))

    if month == 1:
        month_cfg = sampling_cfg.get("month_1", {})
        sample_size = int(month_cfg.get("sample_size_per_stratum", 10))
    else:
        month_cfg = sampling_cfg.get("month_2_plus", {})
        sample_size = int(month_cfg.get("sample_size_per_stratum", 20))

    strata = [
        Stratum(platform=p, gender=g, category=c, price_tier=t)
        for p, g, c, t in itertools.product(active_platforms, GENDERS, CATEGORIES, PRICE_TIERS)
    ]
    # Sort for determinism across runs
    strata.sort(key=lambda s: s.stratum_id)

    plan = StratumPlan(
        strata=strata,
        sample_size_per_stratum=sample_size,
        panel_fixed_share=fixed_share,
    )

    logger.info(
        "Stratum plan built: %d strata × %d products = %d expected total "
        "(month=%d, platforms=%s)",
        len(strata), sample_size, plan.expected_total(), month, active_platforms,
    )
    return plan


def group_by_stratum(
    products: list[dict[str, Any]],
) -> dict[str, list[dict[str, Any]]]:
    """
    Group a flat list of product dicts by stratum_id.

    Each product dict must have keys: platform, gender_segment, category, price_tier.
    Products missing any key are skipped with a warning.

    Returns:
        Dict mapping stratum_id → list of product dicts in that stratum.
    """
    grouped: dict[str, list[dict[str, Any]]] = {}
    skipped = 0

    for p in products:
        try:
            s = Stratum(
                platform=p["platform"],
                gender=p["gender_segment"],
                category=p["category"],
                price_tier=p["price_tier"],
            )
            grouped.setdefault(s.stratum_id, []).append(p)
        except KeyError as exc:
            skipped += 1
            logger.debug("group_by_stratum: skipping product missing key %s", exc)

    if skipped:
        logger.warning("group_by_stratum: skipped %d products missing required keys", skipped)

    return grouped
