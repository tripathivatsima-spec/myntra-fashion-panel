"""
tests/unit/test_discovery_pipeline.py
--------------------------------------
Unit tests for _build_ranking_snapshot_row() in pipelines/discovery.py.
No DB, no network, no browser required.
"""

from __future__ import annotations

from datetime import date

from pipelines.discovery import _build_ranking_snapshot_row


SNAPSHOT = date(2026, 9, 1)
SCRAPER_V = "0.1.0"
PARSER_V = "0.3.0"


def _base_result(**overrides) -> dict:
    base = {
        "platform_product_id": "12345678",
        "ranking_position": 5,
        "page_number": 1,
        "position_on_page": 5,
        "search_query": "women tshirts",
        "sort_order": "popularity",
        "applied_filters": {"gender": "women"},
        "sponsored_flag": False,
        "pla_slot": False,
        "original_price": 999.0,
        "discounted_price": 599.0,
        "discount_percentage": 40.0,
    }
    base.update(overrides)
    return base


class TestBuildRankingSnapshotRow:

    def _call(self, sr: dict) -> dict:
        return _build_ranking_snapshot_row(
            search_result=sr,
            snapshot_date=SNAPSHOT,
            scraper_version=SCRAPER_V,
            parser_version=PARSER_V,
            gender="women",
            category="tshirts",
        )

    def test_pla_slot_false_passthrough(self):
        row = self._call(_base_result(pla_slot=False))
        assert row["pla_slot"] is False

    def test_pla_slot_true_passthrough(self):
        row = self._call(_base_result(pla_slot=True))
        assert row["pla_slot"] is True

    def test_pla_slot_missing_defaults_false(self):
        sr = _base_result()
        del sr["pla_slot"]
        row = self._call(sr)
        assert row["pla_slot"] is False

    def test_pla_slot_independent_of_sponsored_flag(self):
        row = self._call(_base_result(pla_slot=True, sponsored_flag=False))
        assert row["pla_slot"] is True
        assert row["sponsored_flag"] is False

    def test_both_flags_set(self):
        row = self._call(_base_result(pla_slot=True, sponsored_flag=True))
        assert row["pla_slot"] is True
        assert row["sponsored_flag"] is True

    def test_sponsored_flag_false_passthrough(self):
        row = self._call(_base_result(sponsored_flag=False))
        assert row["sponsored_flag"] is False

    def test_sponsored_flag_true_passthrough(self):
        row = self._call(_base_result(sponsored_flag=True))
        assert row["sponsored_flag"] is True

    def test_required_identity_fields_present(self):
        row = self._call(_base_result())
        assert "internal_product_id" in row
        assert row["snapshot_date"] == SNAPSHOT
        assert row["scraper_version"] == SCRAPER_V
        assert row["parser_version"] == PARSER_V

    def test_applied_filters_merged_with_context(self):
        row = self._call(_base_result(applied_filters={}))
        assert row["applied_filters"]["gender"] == "women"
        assert row["applied_filters"]["category"] == "tshirts"
