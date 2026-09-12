"""
tests/unit/test_flipkart_connector.py
Unit tests for FlipkartConnector and flipkart.parser.

No live network, no Playwright, no DB.
_fetch_page is patched to return fixture HTML directly.
"""

from __future__ import annotations

import asyncio
from datetime import date
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

FIXTURES = Path(__file__).parent.parent / "fixtures"


def _read_fixture(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


# ---------------------------------------------------------------------------
# Test helpers
# ---------------------------------------------------------------------------

def _make_config():
    cfg = MagicMock()

    platform_cfg = SimpleNamespace(
        platform="flipkart",
        base_url="https://www.flipkart.com",
        user_agent="FashionEcomResearchBot/1.0",
    )
    cfg.platform_config.return_value = platform_cfg

    rl = MagicMock()
    rl.max_retries = 2
    rl.backoff_base = 2.0
    rl.backoff_max_seconds = 5
    rl.backoff_jitter = False
    rl.retry_on_status = [429, 503]
    rl.abort_on_status = [404, 403, 410]
    rl.page_load_timeout_seconds = 30
    cfg.rate_limit_for.return_value = rl

    ranking = MagicMock()
    ranking.products_per_page = 20
    cfg.ranking_config_for.return_value = ranking

    cfg.schema_version.scraper_version = "0.1.0"
    cfg.schema_version.parser_version = "0.1.0"

    return cfg


def _make_rate_limiter():
    limiter = MagicMock()
    acquired = AsyncMock()
    acquired.__aenter__ = AsyncMock(return_value=None)
    acquired.__aexit__ = AsyncMock(return_value=False)
    limiter.acquire.return_value = acquired
    return limiter


def _make_archive():
    archive = MagicMock()
    archive.save_product = MagicMock()
    archive.save_search = MagicMock()
    return archive


def _make_connector(html: str, status: int = 200):
    """
    Return a wired FlipkartConnector with _fetch_page mocked to return
    `html` directly. No Playwright, no network.
    """
    from connectors.flipkart.connector import FlipkartConnector
    from connectors.base import ProductNotFoundError

    cfg     = _make_config()
    archive = _make_archive()

    connector = FlipkartConnector(
        config=cfg,
        browser_factory=MagicMock(),
        rate_limiter=_make_rate_limiter(),
        archive=archive,
        snapshot_date=date(2026, 6, 1),
    )
    connector._robots_checked = True

    async def _mock_fetch_page(url, wait_for, label, not_found_check=None):
        abort_statuses = cfg.rate_limit_for.return_value.abort_on_status
        if status in abort_statuses:
            if status == 404:
                raise ProductNotFoundError(platform="flipkart", platform_product_id=label)
            return None
        if not_found_check and not_found_check(html):
            raise ProductNotFoundError(platform="flipkart", platform_product_id=label)
        return html if status == 200 else None

    connector._fetch_page = _mock_fetch_page
    return connector, archive


# ---------------------------------------------------------------------------
# Parser unit tests — search results
# ---------------------------------------------------------------------------

class TestFlipkartParserSearch:

    def test_parse_returns_list(self):
        from connectors.flipkart.parser import parse_search_results
        html = _read_fixture("flipkart_search.html")
        results = parse_search_results(html, "men tshirts", "popularity", {}, 1, 20)
        assert isinstance(results, list)

    def test_parse_finds_three_products(self):
        from connectors.flipkart.parser import parse_search_results
        html = _read_fixture("flipkart_search.html")
        results = parse_search_results(html, "men tshirts", "popularity", {}, 1, 20)
        assert len(results) == 3

    def test_product_id_extracted(self):
        from connectors.flipkart.parser import parse_search_results
        html = _read_fixture("flipkart_search.html")
        results = parse_search_results(html, "men tshirts", "popularity", {}, 1, 20)
        assert results[0]["platform_product_id"] == "itm1abc123def456"
        assert results[1]["platform_product_id"] == "itm2bbb456ghi789"
        assert results[2]["platform_product_id"] == "itm3ccc789jkl012"

    def test_discounted_price_parsed(self):
        from connectors.flipkart.parser import parse_search_results
        html = _read_fixture("flipkart_search.html")
        results = parse_search_results(html, "men tshirts", "popularity", {}, 1, 20)
        assert results[0]["discounted_price"] == pytest.approx(599.0)
        assert results[1]["discounted_price"] == pytest.approx(799.0)

    def test_original_price_parsed(self):
        from connectors.flipkart.parser import parse_search_results
        html = _read_fixture("flipkart_search.html")
        results = parse_search_results(html, "men tshirts", "popularity", {}, 1, 20)
        assert results[0]["original_price"] == pytest.approx(1199.0)

    def test_discount_percentage_parsed(self):
        from connectors.flipkart.parser import parse_search_results
        html = _read_fixture("flipkart_search.html")
        results = parse_search_results(html, "men tshirts", "popularity", {}, 1, 20)
        assert results[0]["discount_percentage"] == pytest.approx(50.0)
        assert results[2]["discount_percentage"] == pytest.approx(44.0)

    def test_ranking_positions_start_at_one(self):
        from connectors.flipkart.parser import parse_search_results
        html = _read_fixture("flipkart_search.html")
        results = parse_search_results(html, "men tshirts", "popularity", {}, 1, 20)
        assert results[0]["ranking_position"] == 1
        assert results[1]["ranking_position"] == 2
        assert results[2]["ranking_position"] == 3

    def test_page_2_offsets_ranking(self):
        from connectors.flipkart.parser import parse_search_results
        html = _read_fixture("flipkart_search.html")
        results = parse_search_results(html, "men tshirts", "popularity", {}, 2, 20)
        assert results[0]["ranking_position"] == 21

    def test_sponsored_flag_detected(self):
        from connectors.flipkart.parser import parse_search_results
        html = _read_fixture("flipkart_search.html")
        results = parse_search_results(html, "men tshirts", "popularity", {}, 1, 20)
        assert results[0]["sponsored_flag"] is True
        assert results[1]["sponsored_flag"] is False

    def test_product_url_absolute(self):
        from connectors.flipkart.parser import parse_search_results
        html = _read_fixture("flipkart_search.html")
        results = parse_search_results(html, "men tshirts", "popularity", {}, 1, 20)
        assert results[0]["product_url"].startswith("https://www.flipkart.com/")

    def test_filters_stored_on_results(self):
        from connectors.flipkart.parser import parse_search_results
        html = _read_fixture("flipkart_search.html")
        filters = {"gender": "men", "category": "tshirts"}
        results = parse_search_results(html, "men tshirts", "popularity", filters, 1, 20)
        for r in results:
            assert r["applied_filters"] == filters

    def test_empty_html_returns_empty_list(self):
        from connectors.flipkart.parser import parse_search_results
        results = parse_search_results(
            "<html><body></body></html>", "test", "popularity", {}, 1, 20
        )
        assert results == []

    def test_s1q9rs_link_variant_parsed(self):
        """Product card using a.s1Q9rs link class is parsed correctly."""
        from connectors.flipkart.parser import parse_search_results
        html = _read_fixture("flipkart_search.html")
        results = parse_search_results(html, "men tshirts", "popularity", {}, 1, 20)
        assert results[2]["platform_product_id"] == "itm3ccc789jkl012"


# ---------------------------------------------------------------------------
# Parser unit tests — product detail
# ---------------------------------------------------------------------------

class TestFlipkartParserProduct:

    def test_parse_returns_dict(self):
        from connectors.flipkart.parser import parse_product_page
        html = _read_fixture("flipkart_product.html")
        result = parse_product_page(html)
        assert isinstance(result, dict)
        assert result  # non-empty

    def test_product_name_extracted(self):
        from connectors.flipkart.parser import parse_product_page
        html = _read_fixture("flipkart_product.html")
        result = parse_product_page(html)
        assert "Roadster" in result["product_name"]
        assert "T-Shirt" in result["product_name"]

    def test_brand_extracted(self):
        from connectors.flipkart.parser import parse_product_page
        html = _read_fixture("flipkart_product.html")
        result = parse_product_page(html)
        assert result["brand"] == "Roadster"

    def test_prices_extracted(self):
        from connectors.flipkart.parser import parse_product_page
        html = _read_fixture("flipkart_product.html")
        result = parse_product_page(html)
        assert result["discounted_price"] == pytest.approx(599.0)
        assert result["original_price"] == pytest.approx(1199.0)
        assert result["discount_percentage"] == pytest.approx(50.0)

    def test_rating_extracted(self):
        from connectors.flipkart.parser import parse_product_page
        html = _read_fixture("flipkart_product.html")
        result = parse_product_page(html)
        assert result["average_rating"] == pytest.approx(4.3)

    def test_rating_count_extracted(self):
        from connectors.flipkart.parser import parse_product_page
        html = _read_fixture("flipkart_product.html")
        result = parse_product_page(html)
        assert result["rating_count"] == 2341
        assert result["review_count"] == 186

    def test_sizes_extracted(self):
        from connectors.flipkart.parser import parse_product_page
        html = _read_fixture("flipkart_product.html")
        result = parse_product_page(html)
        assert "S" in result["available_sizes"]
        assert "M" in result["available_sizes"]
        assert "L" in result["available_sizes"]
        assert "XXL" in result["available_sizes"]
        assert "XL" not in result["available_sizes"]  # OOS

    def test_oos_variants_captured(self):
        from connectors.flipkart.parser import parse_product_page
        html = _read_fixture("flipkart_product.html")
        result = parse_product_page(html)
        oos_sizes = [v["size"] for v in result["out_of_stock_variants"]]
        assert "XL" in oos_sizes

    def test_colours_extracted(self):
        from connectors.flipkart.parser import parse_product_page
        html = _read_fixture("flipkart_product.html")
        result = parse_product_page(html)
        assert result["available_colours"] is not None
        assert "Dark Blue" in result["available_colours"]
        assert "White" in result["available_colours"]
        assert "Black" in result["available_colours"]

    def test_flipkart_assured_maps_to_platform_fulfilled(self):
        from connectors.flipkart.parser import parse_product_page
        html = _read_fixture("flipkart_product.html")
        result = parse_product_page(html)
        assert result["fulfilment_method"] == "platform_fulfilled"

    def test_seller_name_extracted(self):
        from connectors.flipkart.parser import parse_product_page
        html = _read_fixture("flipkart_product.html")
        result = parse_product_page(html)
        assert result["buy_box_seller"] is not None

    def test_image_count(self):
        from connectors.flipkart.parser import parse_product_page
        html = _read_fixture("flipkart_product.html")
        result = parse_product_page(html)
        assert result["image_count"] == 4

    def test_stock_status_in_stock(self):
        from connectors.flipkart.parser import parse_product_page
        html = _read_fixture("flipkart_product.html")
        result = parse_product_page(html)
        assert result["stock_status"] == "in_stock"

    def test_stock_status_oos_detected(self):
        from connectors.flipkart.parser import parse_product_page
        html = _read_fixture("flipkart_product.html").replace(
            '<div class="_30jeq3 _16Jk6d">',
            '<div class="_1dVbu9">Currently out of stock</div><div class="_30jeq3 _16Jk6d">',
        )
        result = parse_product_page(html)
        assert result["stock_status"] == "out_of_stock"

    def test_homepage_redirect_returns_empty(self):
        """Flipkart serves homepage on bot detection — parser returns empty dict."""
        from connectors.flipkart.parser import parse_product_page
        html = """<html><head><title>Buy Products Online at Best Price in India - All Categories | Flipkart.com</title></head><body></body></html>"""
        result = parse_product_page(html)
        assert result == {}


# ---------------------------------------------------------------------------
# Product ID extraction
# ---------------------------------------------------------------------------

class TestExtractProductId:

    def test_standard_url(self):
        from connectors.flipkart.parser import extract_product_id
        url = "/roadster-men-solid-t-shirt/p/itm1abc123def456/buy"
        assert extract_product_id(url) == "itm1abc123def456"

    def test_full_url(self):
        from connectors.flipkart.parser import extract_product_id
        url = "https://www.flipkart.com/roadster/p/itm2bbb456ghi789"
        assert extract_product_id(url) == "itm2bbb456ghi789"

    def test_url_with_query_string(self):
        from connectors.flipkart.parser import extract_product_id
        url = "https://www.flipkart.com/tshirt/p/itmXYZ123?pid=itmXYZ123"
        assert extract_product_id(url) == "itmXYZ123"

    def test_no_product_id_returns_none(self):
        from connectors.flipkart.parser import extract_product_id
        assert extract_product_id("/clothing/tshirts/pr?sid=clo,ash,axe") is None

    def test_non_itm_id_ignored(self):
        from connectors.flipkart.parser import extract_product_id
        assert extract_product_id("/product/p/ABC12345") is None


# ---------------------------------------------------------------------------
# Connector — search() tests
# ---------------------------------------------------------------------------

class TestFlipkartConnectorSearch:

    def test_search_returns_list(self):
        html = _read_fixture("flipkart_search.html")
        connector, _ = _make_connector(html)
        results = asyncio.run(
            connector.search("men tshirts", {"gender": "men", "category": "tshirts"}, "popularity")
        )
        assert isinstance(results, list)

    def test_search_finds_three_products(self):
        html = _read_fixture("flipkart_search.html")
        connector, _ = _make_connector(html)
        results = asyncio.run(
            connector.search("men tshirts", {"gender": "men", "category": "tshirts"}, "popularity")
        )
        assert len(results) == 3

    def test_search_result_has_required_fields(self):
        html = _read_fixture("flipkart_search.html")
        connector, _ = _make_connector(html)
        results = asyncio.run(
            connector.search("men tshirts", {"gender": "men", "category": "tshirts"}, "popularity")
        )
        r = results[0]
        assert "platform_product_id" in r
        assert "ranking_position" in r
        assert "discounted_price" in r
        assert "product_url" in r

    def test_search_archives_html(self):
        html = _read_fixture("flipkart_search.html")
        connector, archive = _make_connector(html)
        asyncio.run(
            connector.search("men tshirts", {"gender": "men", "category": "tshirts"}, "popularity")
        )
        archive.save_search.assert_called_once()
        kw = archive.save_search.call_args.kwargs
        assert kw["platform"] == "flipkart"
        assert kw["page"] == 1

    def test_search_empty_on_no_cards(self):
        connector, _ = _make_connector("<html><body><div>empty</div></body></html>")
        results = asyncio.run(
            connector.search("men tshirts", {"gender": "men", "category": "tshirts"}, "popularity")
        )
        assert results == []

    def test_search_returns_none_on_fetch_failure(self):
        connector, _ = _make_connector("", status=403)
        results = asyncio.run(
            connector.search("men tshirts", {"gender": "men", "category": "tshirts"}, "popularity")
        )
        assert results == []


# ---------------------------------------------------------------------------
# Connector — get_product() tests
# ---------------------------------------------------------------------------

class TestFlipkartConnectorGetProduct:

    def test_get_product_returns_snapshot_and_variants(self):
        html = _read_fixture("flipkart_product.html")
        connector, _ = _make_connector(html)
        snapshot, variants = asyncio.run(connector.get_product("itm1abc123def456"))
        assert isinstance(snapshot, dict)
        assert isinstance(variants, dict)

    def test_snapshot_has_core_fields(self):
        html = _read_fixture("flipkart_product.html")
        connector, _ = _make_connector(html)
        snapshot, _ = asyncio.run(connector.get_product("itm1abc123def456"))
        assert snapshot["discounted_price"] == pytest.approx(599.0)
        assert snapshot["original_price"] == pytest.approx(1199.0)
        assert snapshot["average_rating"] == pytest.approx(4.3)
        assert snapshot["platform_product_id"] == "itm1abc123def456"

    def test_product_url_attached(self):
        html = _read_fixture("flipkart_product.html")
        connector, _ = _make_connector(html)
        snapshot, _ = asyncio.run(connector.get_product("itm1abc123def456"))
        assert "itm1abc123def456" in snapshot["product_url"]

    def test_variants_has_sizes(self):
        html = _read_fixture("flipkart_product.html")
        connector, _ = _make_connector(html)
        _, variants = asyncio.run(connector.get_product("itm1abc123def456"))
        assert variants["available_sizes"] is not None
        assert "S" in variants["available_sizes"]
        assert "M" in variants["available_sizes"]

    def test_variants_has_colours(self):
        html = _read_fixture("flipkart_product.html")
        connector, _ = _make_connector(html)
        _, variants = asyncio.run(connector.get_product("itm1abc123def456"))
        assert variants["available_colours"] is not None
        assert "Dark Blue" in variants["available_colours"]

    def test_oos_variants_in_variants(self):
        html = _read_fixture("flipkart_product.html")
        connector, _ = _make_connector(html)
        _, variants = asyncio.run(connector.get_product("itm1abc123def456"))
        oos = [v["size"] for v in variants["out_of_stock_variants"]]
        assert "XL" in oos

    def test_total_sku_count_computed(self):
        html = _read_fixture("flipkart_product.html")
        connector, _ = _make_connector(html)
        _, variants = asyncio.run(connector.get_product("itm1abc123def456"))
        # 5 sizes (XS,S,M,L,XXL without OOS XL) × 3 colours = 15
        assert variants["total_sku_count"] == 15

    def test_flipkart_assured_fulfilment(self):
        html = _read_fixture("flipkart_product.html")
        connector, _ = _make_connector(html)
        snapshot, _ = asyncio.run(connector.get_product("itm1abc123def456"))
        assert snapshot["fulfilment_method"] == "platform_fulfilled"

    def test_get_product_archives_html(self):
        html = _read_fixture("flipkart_product.html")
        connector, archive = _make_connector(html)
        asyncio.run(connector.get_product("itm1abc123def456"))
        archive.save_product.assert_called_once()
        kw = archive.save_product.call_args.kwargs
        assert kw["platform"] == "flipkart"
        assert len(kw["internal_product_id"]) == 64  # SHA-256 hex

    def test_get_product_404_raises_product_not_found(self):
        from connectors.base import ProductNotFoundError
        connector, _ = _make_connector("<html/>", status=404)
        with pytest.raises(ProductNotFoundError):
            asyncio.run(connector.get_product("itm9999notfound"))

    def test_homepage_redirect_raises_product_not_found(self):
        """Homepage redirect (bot detection) triggers _is_404_page → ProductNotFoundError."""
        from connectors.base import ProductNotFoundError
        homepage_html = (
            "<html><head><title>Buy Products Online at Best Price in India "
            "- All Categories | Flipkart.com</title></head><body></body></html>"
        )
        connector, _ = _make_connector(homepage_html)
        with pytest.raises(ProductNotFoundError):
            asyncio.run(connector.get_product("itm1abc123def456"))

    def test_empty_parse_raises_product_unavailable(self):
        """Valid page shell but parser extracts nothing → ProductUnavailableError."""
        from connectors.base import ProductUnavailableError
        # HTML with no 404 indicators and no parseable product data
        bare_html = "<html><head><title>Flipkart</title></head><body><div>loading</div></body></html>"
        connector, _ = _make_connector(bare_html)
        with pytest.raises(ProductUnavailableError):
            asyncio.run(connector.get_product("itm1abc123def456"))


# ---------------------------------------------------------------------------
# Robots check guard
# ---------------------------------------------------------------------------

class TestRobotsCheckGuard:

    def test_search_without_robots_check_raises(self):
        connector, _ = _make_connector("<html/>")
        connector._robots_checked = False
        with pytest.raises(RuntimeError, match="check_robots"):
            asyncio.run(
                connector.search("men tshirts", {"gender": "men", "category": "tshirts"}, "popularity")
            )

    def test_get_product_without_robots_check_raises(self):
        connector, _ = _make_connector("<html/>")
        connector._robots_checked = False
        with pytest.raises(RuntimeError, match="check_robots"):
            asyncio.run(connector.get_product("itm1abc123def456"))


# ---------------------------------------------------------------------------
# URL builder tests
# ---------------------------------------------------------------------------

class TestFlipkartUrlBuilders:

    def _connector(self):
        c, _ = _make_connector("")
        return c

    def test_search_url_men_tshirts(self):
        c = self._connector()
        url = c._build_search_url("men", "tshirts")
        assert "flipkart.com" in url
        assert "sid" in url
        assert "search?" not in url   # not using /search?

    def test_search_url_women_kurtas(self):
        c = self._connector()
        url = c._build_search_url("women", "kurtas")
        assert "flipkart.com" in url

    def test_search_url_unknown_category_uses_fallback(self):
        c = self._connector()
        url = c._build_search_url("men", "socks")
        assert "flipkart.com" in url
        assert "sid" in url

    def test_product_url_contains_product_id(self):
        c = self._connector()
        url = c._build_product_url("itm1abc123def456")
        assert "itm1abc123def456" in url
        assert url.startswith("https://www.flipkart.com/")

    def test_platform_product_id_from_url(self):
        c = self._connector()
        pid = c.platform_product_id_from_url(
            "https://www.flipkart.com/roadster/p/itm1abc123def456/buy"
        )
        assert pid == "itm1abc123def456"

    def test_platform_product_id_from_invalid_url_raises(self):
        c = self._connector()
        with pytest.raises(ValueError):
            c.platform_product_id_from_url("https://www.flipkart.com/clothing/tshirts")


# ---------------------------------------------------------------------------
# is_404_page detection
# ---------------------------------------------------------------------------

class TestSoft404Detection:

    def test_homepage_title_detected(self):
        from connectors.flipkart.connector import FlipkartConnector
        html = "<html><head><title>Buy Products Online at Best Price in India - All Categories | Flipkart.com</title></head></html>"
        assert FlipkartConnector._is_404_page(html)

    def test_page_not_found_text_detected(self):
        from connectors.flipkart.connector import FlipkartConnector
        assert FlipkartConnector._is_404_page("<html>page not found</html>")

    def test_normal_product_page_not_404(self):
        from connectors.flipkart.connector import FlipkartConnector
        html = _read_fixture("flipkart_product.html")
        assert not FlipkartConnector._is_404_page(html)


# ---------------------------------------------------------------------------
# _split_parsed helper
# ---------------------------------------------------------------------------

class TestSplitParsed:

    def test_variant_keys_separated(self):
        from connectors.flipkart.connector import FlipkartConnector
        parsed = {
            "product_name": "Test Shirt",
            "discounted_price": 599.0,
            "available_sizes": ["S", "M", "L"],
            "available_colours": ["Red", "Blue"],
            "out_of_stock_variants": [{"size": "L", "colour": None}],
        }
        snapshot, variants = FlipkartConnector._split_parsed(parsed, "itm1abc")
        assert "available_sizes" not in snapshot
        assert "available_colours" not in snapshot
        assert variants["available_sizes"] == ["S", "M", "L"]
        assert variants["available_colours"] == ["Red", "Blue"]

    def test_total_sku_count_sizes_times_colours(self):
        from connectors.flipkart.connector import FlipkartConnector
        parsed = {
            "available_sizes": ["S", "M", "L"],
            "available_colours": ["Red", "Blue"],
            "out_of_stock_variants": [],
        }
        _, variants = FlipkartConnector._split_parsed(parsed, "itm1abc")
        assert variants["total_sku_count"] == 6  # 3 × 2

    def test_total_sku_count_no_colours_defaults_to_sizes(self):
        from connectors.flipkart.connector import FlipkartConnector
        parsed = {
            "available_sizes": ["S", "M"],
            "available_colours": None,
            "out_of_stock_variants": [],
        }
        _, variants = FlipkartConnector._split_parsed(parsed, "itm1abc")
        assert variants["total_sku_count"] == 2  # 2 × 1
