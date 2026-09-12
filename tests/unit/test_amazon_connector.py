"""
tests/unit/test_amazon_connector.py
-------------------------------------
Unit tests for the Amazon connector and PA API parser.

No live network, no real PA API credentials required.
PA API responses are mocked with realistic fixture dicts.
"""

from __future__ import annotations

import asyncio
from datetime import date
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest


# ---------------------------------------------------------------------------
# Fixture PA API responses
# ---------------------------------------------------------------------------

def _pa_search_response(n_items: int = 3, total_result_count: int = 100) -> dict:
    """Build a realistic PA API SearchItems response."""
    items = []
    for i in range(1, n_items + 1):
        asin = f"B0TEST{i:04d}"
        items.append({
            "ASIN": asin,
            "DetailPageURL": f"https://www.amazon.in/dp/{asin}",
            "ItemInfo": {
                "Title": {"DisplayValue": f"Test T-Shirt {i}"},
                "ByLineInfo": {
                    "Brand": {"DisplayValue": f"Brand{i}"},
                },
            },
            "Offers": {
                "Listings": [{
                    "Price": {"Amount": 599.0 + i * 100},
                    "SavingBasis": {"Amount": 799.0 + i * 100},
                    "IsBuyBoxWinner": True,
                    "MerchantInfo": {"Id": "SELLERABC", "Name": f"Seller{i}"},
                    "Availability": {"Message": "In Stock"},
                    "DeliveryInfo": {"IsAmazonFulfilled": False},
                }],
                "Summaries": [{"OfferCount": i + 2}],
            },
            "CustomerReviews": {
                "StarRating": {"Value": 4.0 + i * 0.1},
                "Count": {"Value": 100 + i * 50},
            },
        })
    return {
        "SearchResult": {
            "TotalResultCount": total_result_count,
            "Items": items,
        }
    }


def _pa_get_items_response(asin: str, not_found: bool = False) -> dict:
    """Build a realistic PA API GetItems response for a single ASIN."""
    if not_found:
        return {
            "ItemsResult": {
                "Errors": [{
                    "ItemId": asin,
                    "Code": "ItemNotAccessible",
                    "Message": "Item not accessible to the associate.",
                }]
            }
        }
    return {
        "ItemsResult": {
            "Items": [{
                "ASIN": asin,
                "ParentASIN": asin,
                "DetailPageURL": f"https://www.amazon.in/dp/{asin}",
                "ItemInfo": {
                    "Title": {"DisplayValue": "H&M Men Slim-Fit T-Shirt"},
                    "ByLineInfo": {"Brand": {"DisplayValue": "H&M"}},
                    "Features": {"DisplayValues": [
                        "Fabric: 100% Cotton",
                        "Country of Origin: Bangladesh",
                        "Slim fit",
                    ]},
                },
                "Offers": {
                    "Listings": [{
                        "Price": {"Amount": 799.0},
                        "SavingBasis": {"Amount": 999.0},
                        "IsBuyBoxWinner": True,
                        "MerchantInfo": {"Id": "ATVPDKIKX0DER", "Name": "Amazon"},
                        "Availability": {"Message": "In Stock"},
                        "DeliveryInfo": {"IsAmazonFulfilled": True},
                    }],
                    "Summaries": [{"OfferCount": 3}],
                },
                "CustomerReviews": {
                    "StarRating": {"Value": 4.3},
                    "Count": {"Value": 1247},
                },
            }]
        }
    }


# ---------------------------------------------------------------------------
# Config / connector helpers
# ---------------------------------------------------------------------------

def _make_config():
    cfg = MagicMock()
    platform_cfg = SimpleNamespace(
        platform="amazon",
        base_url="https://www.amazon.in",
        user_agent="FashionEcomResearchBot/1.0",
    )
    cfg.platform_config.return_value = platform_cfg

    rl = MagicMock()
    rl.max_retries = 2
    rl.page_load_timeout_seconds = 30
    cfg.rate_limit_for.return_value = rl

    ranking = MagicMock()
    ranking.products_per_page = 10
    cfg.ranking_config_for.return_value = ranking

    cfg.schema_version.scraper_version = "0.1.0"
    cfg.schema_version.parser_version = "0.1.0"
    return cfg


def _make_pa_client(search_response=None, get_items_response=None):
    """Build a mock PAAPIClient."""
    from connectors.amazon.pa_api import PAAPIClient
    client = MagicMock(spec=PAAPIClient)
    if search_response is not None:
        client.search_items.return_value = search_response
    if get_items_response is not None:
        client.get_items.return_value = get_items_response
    return client


def _make_connector(pa_client=None):
    from connectors.amazon.connector import AmazonConnector
    cfg = _make_config()
    connector = AmazonConnector(
        config=cfg,
        browser_factory=MagicMock(),
        rate_limiter=MagicMock(),
        archive=MagicMock(),
        snapshot_date=date(2026, 6, 1),
        pa_client=pa_client,
    )
    connector._robots_checked = True
    return connector


# ===========================================================================
# PA API parser tests (no network)
# ===========================================================================

class TestParseSearchResponse:

    def test_returns_correct_count(self):
        from connectors.amazon.parser import parse_search_response
        resp = _pa_search_response(3)
        results = parse_search_response(resp, "men tshirts", "popularity", {}, 1, 10)
        assert len(results) == 3

    def test_first_item_is_rank_1(self):
        from connectors.amazon.parser import parse_search_response
        resp = _pa_search_response(3)
        results = parse_search_response(resp, "men tshirts", "popularity", {}, 1, 10)
        assert results[0]["ranking_position"] == 1

    def test_page_2_offsets_rank(self):
        from connectors.amazon.parser import parse_search_response
        resp = _pa_search_response(3)
        results = parse_search_response(resp, "men tshirts", "popularity", {}, page=2, products_per_page=10)
        assert results[0]["ranking_position"] == 11
        assert results[0]["page_number"] == 2

    def test_result_has_required_fields(self):
        from connectors.amazon.parser import parse_search_response
        resp = _pa_search_response(1)
        r = parse_search_response(resp, "q", "s", {}, 1, 10)[0]
        for field in ["platform_product_id", "product_name", "brand",
                      "ranking_position", "discounted_price", "original_price",
                      "sponsored_flag", "bestseller_badge", "product_url"]:
            assert field in r, f"Missing field: {field}"

    def test_price_extracted(self):
        from connectors.amazon.parser import parse_search_response
        resp = _pa_search_response(1)
        r = parse_search_response(resp, "q", "s", {}, 1, 10)[0]
        assert r["discounted_price"] == 699.0   # 599 + 1*100
        assert r["original_price"] == 899.0     # 799 + 1*100

    def test_discount_pct_computed(self):
        from connectors.amazon.parser import parse_search_response
        resp = _pa_search_response(1)
        r = parse_search_response(resp, "q", "s", {}, 1, 10)[0]
        # (899 - 699) / 899 * 100 ≈ 22.2%
        assert r["discount_percentage"] is not None
        assert 20 < r["discount_percentage"] < 25

    def test_empty_items_returns_empty_list(self):
        from connectors.amazon.parser import parse_search_response
        resp = {"SearchResult": {"Items": []}}
        results = parse_search_response(resp, "q", "s", {}, 1, 10)
        assert results == []

    def test_malformed_response_returns_empty_list(self):
        from connectors.amazon.parser import parse_search_response
        results = parse_search_response({}, "q", "s", {}, 1, 10)
        assert results == []

    def test_asin_extracted(self):
        from connectors.amazon.parser import parse_search_response
        resp = _pa_search_response(1)
        r = parse_search_response(resp, "q", "s", {}, 1, 10)[0]
        assert r["platform_product_id"] == "B0TEST0001"


class TestParseItemResponse:

    def test_basic_fields_extracted(self):
        from connectors.amazon.parser import parse_item_response
        resp = _pa_get_items_response("B0TESTABCD")
        result = parse_item_response(resp, "B0TESTABCD")
        assert result["product_name"] == "H&M Men Slim-Fit T-Shirt"
        assert result["brand"] == "H&M"
        assert result["discounted_price"] == 799.0
        assert result["original_price"] == 999.0

    def test_fulfilment_amazon(self):
        from connectors.amazon.parser import parse_item_response
        resp = _pa_get_items_response("B0TESTABCD")
        result = parse_item_response(resp, "B0TESTABCD")
        assert result["fulfilment_method"] == "platform_fulfilled"
        assert result["buy_box_seller"] == "Amazon"

    def test_rating_extracted(self):
        from connectors.amazon.parser import parse_item_response
        resp = _pa_get_items_response("B0TESTABCD")
        result = parse_item_response(resp, "B0TESTABCD")
        assert result["average_rating"] == 4.3
        assert result["rating_count"] == 1247

    def test_stock_in_stock(self):
        from connectors.amazon.parser import parse_item_response
        resp = _pa_get_items_response("B0TESTABCD")
        result = parse_item_response(resp, "B0TESTABCD")
        assert result["stock_status"] == "in_stock"

    def test_not_found_sets_flag(self):
        from connectors.amazon.parser import parse_item_response
        resp = _pa_get_items_response("BNOTFOUND0", not_found=True)
        result = parse_item_response(resp, "BNOTFOUND0")
        assert result.get("_not_found") is True

    def test_fabric_extracted_from_features(self):
        from connectors.amazon.parser import parse_item_response
        resp = _pa_get_items_response("B0TESTABCD")
        result = parse_item_response(resp, "B0TESTABCD")
        assert result["fabric_composition"] is not None
        assert "Cotton" in result["fabric_composition"]

    def test_country_of_origin_extracted(self):
        from connectors.amazon.parser import parse_item_response
        resp = _pa_get_items_response("B0TESTABCD")
        result = parse_item_response(resp, "B0TESTABCD")
        assert result["country_of_origin"] is not None
        assert "Bangladesh" in result["country_of_origin"]

    def test_empty_response_returns_empty_dict(self):
        from connectors.amazon.parser import parse_item_response
        result = parse_item_response({}, "B0TESTABCD")
        assert result == {}

    def test_discount_pct_computed(self):
        from connectors.amazon.parser import parse_item_response
        resp = _pa_get_items_response("B0TESTABCD")
        result = parse_item_response(resp, "B0TESTABCD")
        # (999 - 799) / 999 * 100 ≈ 20%
        assert result["discount_percentage"] is not None
        assert 18 < result["discount_percentage"] < 22


class TestExtractAsin:

    def test_from_dp_url(self):
        from connectors.amazon.parser import extract_asin
        url = "https://www.amazon.in/dp/B0CXK2PJ7F/ref=sr_1_1"
        assert extract_asin(url) == "B0CXK2PJ7F"

    def test_from_long_url(self):
        from connectors.amazon.parser import extract_asin
        url = "https://www.amazon.in/H-M-T-Shirt/dp/B09G8F7PJL?th=1&psc=1"
        assert extract_asin(url) == "B09G8F7PJL"

    def test_bare_asin(self):
        from connectors.amazon.parser import extract_asin
        assert extract_asin("B0CXK2PJ7F") == "B0CXK2PJ7F"

    def test_invalid_returns_none(self):
        from connectors.amazon.parser import extract_asin
        assert extract_asin("https://www.amazon.in/s?k=tshirts") is None


# ===========================================================================
# AmazonConnector tests
# ===========================================================================

class TestAmazonConnectorSearch:

    def test_search_returns_results(self):
        pa = _make_pa_client(search_response=_pa_search_response(3))
        connector = _make_connector(pa)
        results = asyncio.run(connector.search("men tshirts", {}, "popularity"))
        assert len(results) == 3

    def test_search_returns_empty_without_credentials(self):
        connector = _make_connector(pa_client=None)
        # No PA client — _get_pa_client returns None
        connector._pa = None
        connector._pa_available = False
        results = asyncio.run(connector.search("men tshirts", {}, "popularity"))
        assert results == []

    def test_search_passes_gender_to_search_index(self):
        pa = _make_pa_client(search_response=_pa_search_response(1))
        connector = _make_connector(pa)
        asyncio.run(connector.search("women tshirts", {"gender": "women"}, "popularity"))
        call_kwargs = pa.search_items.call_args.kwargs
        assert call_kwargs["search_index"] == "FashionWomen"

    def test_search_maps_sort_order(self):
        pa = _make_pa_client(search_response=_pa_search_response(1))
        connector = _make_connector(pa)
        asyncio.run(connector.search("q", {}, "popularity"))
        call_kwargs = pa.search_items.call_args.kwargs
        assert call_kwargs["sort_by"] == "Relevance"

    def test_search_requires_robots_check(self):
        pa = _make_pa_client(search_response=_pa_search_response(1))
        connector = _make_connector(pa)
        connector._robots_checked = False
        with pytest.raises(RuntimeError, match="check_robots"):
            asyncio.run(connector.search("q", {}, "popularity"))

    def test_search_handles_api_error_gracefully(self):
        from connectors.amazon.pa_api import PAAPIError
        pa = _make_pa_client()
        pa.search_items.side_effect = PAAPIError("Rate limited", status_code=429)
        connector = _make_connector(pa)
        results = asyncio.run(connector.search("q", {}, "popularity"))
        assert results == []

    def test_search_page_2(self):
        pa = _make_pa_client(search_response=_pa_search_response(3))
        connector = _make_connector(pa)
        results = asyncio.run(connector.search("q", {}, "popularity", page=2))
        assert results[0]["ranking_position"] == 11
        assert results[0]["page_number"] == 2


class TestAmazonConnectorGetProduct:

    def test_get_product_returns_snapshot(self):
        asin = "B0TESTABCD"
        pa = _make_pa_client(get_items_response=_pa_get_items_response(asin))
        connector = _make_connector(pa)
        snapshot, variants = asyncio.run(connector.get_product(asin))
        assert snapshot["product_name"] == "H&M Men Slim-Fit T-Shirt"
        assert snapshot["discounted_price"] == 799.0

    def test_get_product_raises_not_found(self):
        from connectors.base import ProductNotFoundError
        asin = "BNOTFOUND0"
        pa = _make_pa_client(get_items_response=_pa_get_items_response(asin, not_found=True))
        connector = _make_connector(pa)
        with pytest.raises(ProductNotFoundError):
            asyncio.run(connector.get_product(asin))

    def test_get_product_variant_has_correct_fields(self):
        asin = "B0TESTABCD"
        pa = _make_pa_client(get_items_response=_pa_get_items_response(asin))
        connector = _make_connector(pa)
        _, variants = asyncio.run(connector.get_product(asin))
        assert "platform_product_id" in variants
        assert variants["platform_product_id"] == asin

    def test_get_product_fulfilment_amazon(self):
        asin = "B0TESTABCD"
        pa = _make_pa_client(get_items_response=_pa_get_items_response(asin))
        connector = _make_connector(pa)
        snapshot, _ = asyncio.run(connector.get_product(asin))
        assert snapshot["fulfilment_method"] == "platform_fulfilled"

    def test_get_product_without_credentials_raises_unavailable(self):
        from connectors.base import ProductUnavailableError
        connector = _make_connector(pa_client=None)
        connector._pa = None
        connector._pa_available = False
        with pytest.raises(ProductUnavailableError):
            asyncio.run(connector.get_product("B0TESTABCD"))

    def test_get_product_sets_product_url(self):
        asin = "B0TESTABCD"
        pa = _make_pa_client(get_items_response=_pa_get_items_response(asin))
        connector = _make_connector(pa)
        snapshot, _ = asyncio.run(connector.get_product(asin))
        assert "amazon.in" in snapshot["product_url"]
        assert asin in snapshot["product_url"]


class TestSortOrderMapping:

    def test_popularity_maps_to_relevance(self):
        from connectors.amazon.connector import _map_sort_order
        assert _map_sort_order("popularity") == "Relevance"

    def test_price_low_maps_correctly(self):
        from connectors.amazon.connector import _map_sort_order
        assert _map_sort_order("price_low_to_high") == "Price:LowToHigh"

    def test_unknown_defaults_to_relevance(self):
        from connectors.amazon.connector import _map_sort_order
        assert _map_sort_order("unknown_sort") == "Relevance"


class TestPAAPICredentials:

    def test_from_env_raises_if_missing(self, monkeypatch):
        from connectors.amazon.pa_api import PAAPIClient, PAAPICredentialsError
        monkeypatch.delenv("AMAZON_PA_API_ACCESS_KEY", raising=False)
        monkeypatch.delenv("AMAZON_PA_API_SECRET_KEY", raising=False)
        monkeypatch.delenv("AMAZON_PA_API_PARTNER_TAG", raising=False)
        with pytest.raises(PAAPICredentialsError, match="Missing PA API"):
            PAAPIClient.from_env()

    def test_partial_credentials_raises(self, monkeypatch):
        from connectors.amazon.pa_api import PAAPIClient, PAAPICredentialsError
        monkeypatch.setenv("AMAZON_PA_API_ACCESS_KEY", "AKID")
        monkeypatch.delenv("AMAZON_PA_API_SECRET_KEY", raising=False)
        monkeypatch.delenv("AMAZON_PA_API_PARTNER_TAG", raising=False)
        with pytest.raises(PAAPICredentialsError):
            PAAPIClient.from_env()

    def test_constructor_raises_on_empty_strings(self):
        from connectors.amazon.pa_api import PAAPIClient, PAAPICredentialsError
        with pytest.raises(PAAPICredentialsError):
            PAAPIClient(access_key="", secret_key="", partner_tag="")


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
