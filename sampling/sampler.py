"""
sampling/sampler.py
--------------------
Panel selection logic: given all products observed in a stratum this month,
decide which become fixed slots and which become rotating slots.

Panel design (from sampling.yaml):
  - 80% fixed:    retained every month as long as active
  - 20% rotating: refreshed monthly with newly-discovered products

Selection rules per stratum:
  1. Retain all existing fixed products still seen this month (up to fixed_n slots).
  2. If fixed slots are under-filled (some fixed products delisted or absent),
     promote the top-ranked new products to fill fixed slots first.
  3. Fill rotating slots with top-ranked products NOT already in fixed slots.
  4. Products NOT selected this month remain in products_master but are not
     in the active panel for this cycle (panel_type stays as-is; panel_manager
     does not modify their status here).

Ranking tie-breaks:
  - Primary:   ranking_position (lower = better; from search results)
  - Secondary: average_rating descending (higher = better)
  - Tertiary:  rating_count descending

Usage:
    from sampling.sampler import select_panel_for_stratum, PanelSelection

    selection = select_panel_for_stratum(
        candidates=products_in_stratum,      # all products observed this month
        existing_fixed_ids=set_of_fixed_ids, # product_ids currently fixed
        target_size=10,
        fixed_n=8,
        rotating_n=2,
    )
    for p in selection.fixed:
        print(p["internal_product_id"], "→ fixed")
    for p in selection.rotating:
        print(p["internal_product_id"], "→ rotating")
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any

logger = logging.getLogger(__name__)

# Sentinel for missing ranking data — ranks unknowns last
_RANK_MAX = 999_999


@dataclass
class PanelSelection:
    """
    Result of select_panel_for_stratum for one stratum.

    Attributes:
        stratum_id:      The stratum this selection covers.
        fixed:           Products assigned to fixed slots.
        rotating:        Products assigned to rotating slots.
        not_selected:    Observed products that did not make the panel this month.
        promoted:        IDs promoted from rotating to fixed (to fill gaps).
        ejected:         IDs removed from rotating slots this month (replaced by new).
    """
    stratum_id: str
    fixed: list[dict[str, Any]] = field(default_factory=list)
    rotating: list[dict[str, Any]] = field(default_factory=list)
    not_selected: list[dict[str, Any]] = field(default_factory=list)
    promoted: list[str] = field(default_factory=list)
    ejected: list[str] = field(default_factory=list)

    @property
    def all_selected(self) -> list[dict[str, Any]]:
        return self.fixed + self.rotating

    @property
    def selected_ids(self) -> set[str]:
        return {p["internal_product_id"] for p in self.all_selected}

    def __repr__(self) -> str:
        return (
            f"<PanelSelection {self.stratum_id}: "
            f"fixed={len(self.fixed)} rotating={len(self.rotating)} "
            f"promoted={len(self.promoted)} ejected={len(self.ejected)}>"
        )


def select_panel_for_stratum(
    candidates: list[dict[str, Any]],
    existing_fixed_ids: set[str],
    existing_rotating_ids: set[str],
    target_size: int,
    fixed_n: int,
    rotating_n: int,
    stratum_id: str = "",
) -> PanelSelection:
    """
    Select fixed and rotating panel products for one stratum.

    Args:
        candidates:           All products observed this month in this stratum.
                              Each dict must have 'internal_product_id'.
        existing_fixed_ids:   Set of internal_product_ids currently fixed in panel.
        existing_rotating_ids: Set of internal_product_ids currently rotating.
        target_size:          Total products to select (fixed_n + rotating_n).
        fixed_n:              Maximum fixed slots.
        rotating_n:           Rotating slots to fill.
        stratum_id:           For logging only.

    Returns:
        PanelSelection with lists of fixed/rotating/not-selected products.
    """
    selection = PanelSelection(stratum_id=stratum_id)

    if not candidates:
        logger.warning(
            "select_panel_for_stratum(%r): no candidates — stratum will be empty",
            stratum_id,
        )
        return selection

    # Sort all candidates by ranking quality
    ranked = _rank_candidates(candidates)

    # Index by product_id for quick lookup
    by_id: dict[str, dict[str, Any]] = {
        p["internal_product_id"]: p for p in ranked
    }
    candidate_ids = set(by_id)

    # -----------------------------------------------------------------------
    # Step 1: Retain existing fixed products still observed this month
    # -----------------------------------------------------------------------
    retained_fixed_ids = existing_fixed_ids & candidate_ids
    if len(retained_fixed_ids) > fixed_n:
        # More fixed products than slots — keep the best-ranked ones
        ordered = [
            p["internal_product_id"] for p in ranked
            if p["internal_product_id"] in retained_fixed_ids
        ]
        retained_fixed_ids = set(ordered[:fixed_n])
    selection.fixed = [by_id[pid] for pid in retained_fixed_ids]

    # -----------------------------------------------------------------------
    # Step 2: Fill empty fixed slots with top-ranked new candidates
    # -----------------------------------------------------------------------
    fixed_gap = fixed_n - len(selection.fixed)
    if fixed_gap > 0:
        new_candidates = [
            p for p in ranked
            if p["internal_product_id"] not in retained_fixed_ids
        ]
        promoted_candidates = new_candidates[:fixed_gap]
        promoted_ids = [p["internal_product_id"] for p in promoted_candidates]

        # Track which of these were previously rotating (actual promotions)
        actually_promoted = [pid for pid in promoted_ids if pid in existing_rotating_ids]
        selection.promoted = actually_promoted

        selection.fixed.extend(promoted_candidates)

    fixed_ids = {p["internal_product_id"] for p in selection.fixed}

    # -----------------------------------------------------------------------
    # Step 3: Fill rotating slots with top-ranked non-fixed candidates
    # -----------------------------------------------------------------------
    non_fixed = [p for p in ranked if p["internal_product_id"] not in fixed_ids]
    selection.rotating = non_fixed[:rotating_n]

    rotating_ids = {p["internal_product_id"] for p in selection.rotating}

    # Track ejected rotating products (were rotating, no longer selected)
    selection.ejected = [
        pid for pid in existing_rotating_ids
        if pid in candidate_ids and pid not in rotating_ids and pid not in fixed_ids
    ]

    # -----------------------------------------------------------------------
    # Step 4: Everything else goes in not_selected
    # -----------------------------------------------------------------------
    selected_ids = fixed_ids | rotating_ids
    selection.not_selected = [
        p for p in ranked if p["internal_product_id"] not in selected_ids
    ]

    logger.info(
        "select_panel_for_stratum(%r): %d candidates → fixed=%d rotating=%d "
        "not_selected=%d promoted=%d ejected=%d",
        stratum_id, len(candidates),
        len(selection.fixed), len(selection.rotating),
        len(selection.not_selected), len(selection.promoted), len(selection.ejected),
    )
    return selection


def _rank_candidates(products: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """
    Sort products by panel desirability.

    Order (ascending = better):
      1. ranking_position (lower = appeared higher in search results)
      2. average_rating (higher = better, descending)
      3. rating_count (higher = more evidence, descending)
    """
    def sort_key(p: dict[str, Any]) -> tuple:
        rank  = p.get("ranking_position") or _RANK_MAX
        rating     = -(p.get("average_rating") or 0.0)
        rating_cnt = -(p.get("rating_count") or 0)
        return (rank, rating, rating_cnt)

    return sorted(products, key=sort_key)
