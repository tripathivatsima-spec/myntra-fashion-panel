"""
tests/unit/test_myntra_parser.py
Tests for connectors/myntra/parser.py using HTML fixtures.
No network, no browser, no DB required.
"""

import pytest
from pathlib import Path

FIXTURES = Path(__file__).parent.parent / "fixtures"


def read_fixture(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


# ---------------------------------------------------------------------------
# Style ID extraction
# ---------------------------------------------------------------------------

class TestExtractStyleId:

    def test_standard_buy_url(self):
        from connectors.myntra.parser import extract_style_id
        assert extract_style_id("/tshirts/levis/name/12345678/buy") == "12345678"

    def test_full_url(self):
        from connectors.myntra.parser import extract_style_id
        assert extract_style_id(
            "https://www.myntra.com/tshirts/levis/name/87654321/buy"
        ) == "87654321"

    def test_no_buy_suffix(self):
        from connectors.myntra.parser import extract_style_id
        assert extract_style_id("/kurtas/brand/name/11223344") == "11223344"

    def test_no_id_returns_none(self):
        from connectors.myntra.parser import extract_style_id
        assert extract_style_id("/tshirts/no-id-here") is None

    def test_empty_string_returns_none(self):
        from connectors.myntra.parser import extract_style_id
        assert extract_style_id("") is None


# ---------------------------------------------------------------------------
# Search results parser
# ---------------------------------------------------------------------------

class TestParseSearchResults:

    @pytest.fixture(scope="class")
    def results(self):
        from connectors.myntra.parser import parse_search_results
        html = read_fixture("myntra_search.html")
        return parse_search_results(
            html=html,
            query="women tshirts",
            sort_order="popularity",
            applied_filters={"gender": "women"},
            page=1,
            products_per_page=20,
        )

    def test_returns_three_valid_products(self, results):
        # 4 cards in fixture; 1 has no style_id → should be skipped
        assert len(results) == 3

    def test_style_ids_extracted(self, results):
        ids = [r["platform_product_id"] for r in results]
        assert "12345678" in ids
        assert "87654321" in ids
        assert "11223344" in ids

    def test_ranking_positions_sequential(self, results):
        positions = [r["ranking_position"] for r in results]
        assert positions == [1, 2, 3]

    def test_page_and_position_on_page(self, results):
        for i, r in enumerate(results, start=1):
            assert r["page_number"] == 1
            assert r["position_on_page"] == i

    def test_search_metadata_stored(self, results):
        for r in results:
            assert r["search_query"] == "women tshirts"
            assert r["sort_order"] == "popularity"
            assert r["applied_filters"] == {"gender": "women"}

    def test_sponsored_flag_first_product(self, results):
        first = next(r for r in results if r["platform_product_id"] == "12345678")
        assert first["sponsored_flag"] is True

    def test_not_sponsored_second_product(self, results):
        second = next(r for r in results if r["platform_product_id"] == "87654321")
        assert second["sponsored_flag"] is False

    def test_pla_slot_defaults_false_in_css_path(self, results):
        # CSS fallback path has no productMetaData — pla_slot should be absent (CSS path
        # does not produce this field). Only the JSON path (_parse_myx_product) emits it.
        for r in results:
            assert r.get("pla_slot") is None or r.get("pla_slot") is False

    def test_discounted_price_parsed(self, results):
        first = next(r for r in results if r["platform_product_id"] == "12345678")
        assert first["discounted_price"] == pytest.approx(599.0)

    def test_original_price_parsed(self, results):
        first = next(r for r in results if r["platform_product_id"] == "12345678")
        assert first["original_price"] == pytest.approx(999.0)

    def test_price_with_comma_parsed(self, results):
        # "Rs. 1,199" should parse to 1199.0
        second = next(r for r in results if r["platform_product_id"] == "87654321")
        assert second["discounted_price"] == pytest.approx(1199.0)

    def test_discount_percentage_parsed(self, results):
        first = next(r for r in results if r["platform_product_id"] == "12345678")
        assert first["discount_percentage"] == pytest.approx(40.0)

    def test_no_discount_returns_none(self, results):
        third = next(r for r in results if r["platform_product_id"] == "11223344")
        assert third["discount_percentage"] is None

    def test_brand_name_extracted(self, results):
        first = next(r for r in results if r["platform_product_id"] == "12345678")
        assert first["brand"] is not None
        assert "H" in first["brand"]

    def test_product_url_formed(self, results):
        for r in results:
            assert r["product_url"].startswith("https://www.myntra.com/")

    def test_empty_html_returns_empty_list(self):
        from connectors.myntra.parser import parse_search_results
        results = parse_search_results("<html><body></body></html>", "q", "p", {}, 1, 20)
        assert results == []


# ---------------------------------------------------------------------------
# JSON path sponsorship / pla_slot tests
# ---------------------------------------------------------------------------

class TestSponsorshipJsonPath:
    """
    Tests for sponsored_flag and pla_slot extraction from window.__myx JSON.
    Uses _parse_myx_product directly (the JSON primary path) rather than the
    CSS fallback, because real Myntra pages always supply window.__myx.
    """

    def _call(self, product_dict: dict) -> dict:
        from connectors.myntra.parser import _parse_myx_product
        return _parse_myx_product(
            p=product_dict,
            position_on_page=1,
            page=1,
            products_per_page=50,
            query="women tshirts",
            sort_order="popularity",
            applied_filters={"gender": "women"},
        )

    def _base_product(self) -> dict:
        return {
            "productId": "99887766",
            "productName": "Test Brand Women T-Shirt",
            "brand": "Test Brand",
            "mrp": 999,
            "price": 599,
            "landingPageUrl": "/tshirts/test/99887766/buy",
            "isPLA": False,
            "adId": "",
            "productMetaData": {
                "plaSlot": False,
                "plaSlotType": "",
                "plaRank": 0,
                "adSource": "",
                "adsMeta": None,
            },
        }

    def test_organic_product_no_flags(self):
        p = self._base_product()
        result = self._call(p)
        assert result["sponsored_flag"] is False
        assert result["pla_slot"] is False

    def test_isPLA_true_sets_sponsored_flag(self):
        p = self._base_product()
        p["isPLA"] = True
        result = self._call(p)
        assert result["sponsored_flag"] is True
        assert result["pla_slot"] is False

    def test_nonempty_adId_sets_sponsored_flag(self):
        p = self._base_product()
        p["adId"] = "ad_12345"
        result = self._call(p)
        assert result["sponsored_flag"] is True
        assert result["pla_slot"] is False

    def test_pla_slot_true_sets_pla_slot(self):
        """plaSlot=True without isPLA=True: slot promotion, not a paid ad."""
        p = self._base_product()
        p["productMetaData"]["plaSlot"] = True
        result = self._call(p)
        assert result["pla_slot"] is True
        assert result["sponsored_flag"] is False  # not a paid ad

    def test_pla_slot_and_isPLA_both_set(self):
        """Both flags set: paid ad in a PLA slot."""
        p = self._base_product()
        p["isPLA"] = True
        p["productMetaData"]["plaSlot"] = True
        result = self._call(p)
        assert result["sponsored_flag"] is True
        assert result["pla_slot"] is True

    def test_missing_productMetaData_does_not_crash(self):
        p = self._base_product()
        del p["productMetaData"]
        result = self._call(p)
        assert result["pla_slot"] is False
        assert result["sponsored_flag"] is False

    def test_null_productMetaData_does_not_crash(self):
        p = self._base_product()
        p["productMetaData"] = None
        result = self._call(p)
        assert result["pla_slot"] is False


# ---------------------------------------------------------------------------
# Ranking position calculation — page 2
# ---------------------------------------------------------------------------

class TestRankingPositionPage2:

    def test_page2_positions_offset(self):
        from connectors.myntra.parser import parse_search_results
        html = read_fixture("myntra_search.html")
        results = parse_search_results(
            html=html,
            query="women tshirts",
            sort_order="popularity",
            applied_filters={},
            page=2,
            products_per_page=20,
        )
        positions = [r["ranking_position"] for r in results]
        # Page 2, positions 1-3 → absolute positions 21, 22, 23
        assert positions == [21, 22, 23]

    def test_custom_products_per_page(self):
        from connectors.myntra.parser import parse_search_results
        html = read_fixture("myntra_search.html")
        results = parse_search_results(
            html=html,
            query="q",
            sort_order="p",
            applied_filters={},
            page=3,
            products_per_page=24,
        )
        # Page 3, ppp=24 → absolute start = 48+1 = 49
        assert results[0]["ranking_position"] == 49


# ---------------------------------------------------------------------------
# Product page parser
# ---------------------------------------------------------------------------

class TestParseProductPage:

    @pytest.fixture(scope="class")
    def product(self):
        from connectors.myntra.parser import parse_product_page
        html = read_fixture("myntra_product.html")
        return parse_product_page(html)

    def test_product_name_extracted(self, product):
        assert product["product_name"] is not None
        assert "Levi" in product["product_name"]

    def test_brand_extracted_from_name(self, product):
        assert product["brand"] == "Levi's"

    def test_discounted_price(self, product):
        assert product["discounted_price"] == pytest.approx(2099.0)

    def test_original_price(self, product):
        assert product["original_price"] == pytest.approx(2999.0)

    def test_discount_percentage(self, product):
        assert product["discount_percentage"] == pytest.approx(30.0)

    def test_average_rating(self, product):
        assert product["average_rating"] == pytest.approx(4.3)

    def test_rating_count(self, product):
        assert product["rating_count"] == 2847

    def test_review_count(self, product):
        assert product["review_count"] == 312

    def test_available_sizes(self, product):
        assert product["available_sizes"] == ["XS", "S", "M", "L", "XL", "XXL"]
        assert product["available_sizes_count"] == 6

    def test_out_of_stock_sizes(self, product):
        oos = product["out_of_stock_variants"]
        oos_sizes = [v["size"] for v in oos]
        assert "XL" in oos_sizes
        assert "XXL" in oos_sizes
        assert "XS" not in oos_sizes

    def test_available_colours(self, product):
        assert product["available_colours_count"] == 3
        assert "Dark Blue" in product["available_colours"]

    def test_stock_status_in_stock(self, product):
        # Not all sizes OOS → in_stock
        assert product["stock_status"] == "in_stock"

    def test_delivery_time(self, product):
        assert product["delivery_time"] is not None
        assert "Thu" in product["delivery_time"] or "Delivery" in product["delivery_time"]

    def test_return_policy(self, product):
        assert product["return_policy"] is not None
        assert "30" in product["return_policy"]

    def test_myntra_assured_is_platform_fulfilled(self, product):
        assert product["fulfilment_method"] == "platform_fulfilled"
        assert product["buy_box_seller"] == "Myntra"

    def test_image_count(self, product):
        assert product["image_count"] == 5

    def test_fabric_extracted(self, product):
        assert product["fabric_composition"] is not None
        assert "Cotton" in product["fabric_composition"]

    def test_country_of_origin(self, product):
        assert product["country_of_origin"] == "India"

    def test_sponsored_flag_false(self, product):
        assert product["sponsored_flag"] is False


# ---------------------------------------------------------------------------
# Price / count parsing edge cases
# ---------------------------------------------------------------------------

class TestParsers:

    def test_parse_inr_with_comma(self):
        from connectors.myntra.parser import _parse_inr
        assert _parse_inr("Rs. 1,299") == pytest.approx(1299.0)

    def test_parse_inr_rupee_symbol(self):
        from connectors.myntra.parser import _parse_inr
        assert _parse_inr("₹2,499") == pytest.approx(2499.0)

    def test_parse_inr_plain(self):
        from connectors.myntra.parser import _parse_inr
        assert _parse_inr("599") == pytest.approx(599.0)

    def test_parse_inr_empty(self):
        from connectors.myntra.parser import _parse_inr
        assert _parse_inr("") is None

    def test_count_1k(self):
        from bs4 import BeautifulSoup
        from connectors.myntra.parser import _extract_count
        soup = BeautifulSoup('<span class="x">(1.2K)</span>', "lxml")
        assert _extract_count(soup, "span.x") == 1200

    def test_count_plain(self):
        from bs4 import BeautifulSoup
        from connectors.myntra.parser import _extract_count
        soup = BeautifulSoup('<span class="x">2,847 Ratings</span>', "lxml")
        assert _extract_count(soup, "span.x") == 2847

    def test_brand_extraction_womens_item(self):
        from connectors.myntra.parser import _extract_brand_from_name
        assert _extract_brand_from_name("H&M Women Pink T-Shirt") == "H&M"

    def test_brand_extraction_mens_item(self):
        from connectors.myntra.parser import _extract_brand_from_name
        assert _extract_brand_from_name("Levi's Men 511 Slim Fit Jeans") == "Levi's"

    def test_brand_extraction_fallback(self):
        from connectors.myntra.parser import _extract_brand_from_name
        assert _extract_brand_from_name("Nike Classic Tee") == "Nike"

    def test_brand_extraction_none_input(self):
        from connectors.myntra.parser import _extract_brand_from_name
        assert _extract_brand_from_name(None) is None
