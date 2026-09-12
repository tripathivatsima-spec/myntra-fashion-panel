"""
tests/unit/test_myntra_connector.py
Integration tests for MyntraConnector using HTML fixtures and mocked Playwright.

No live network, no DB, no robots.txt fetch required.
All Playwright and robots.txt calls are mocked.
"""

from __future__ import annotations

import asyncio
from datetime import date
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch, PropertyMock

import pytest

FIXTURES = Path(__file__).parent.parent / "fixtures"


def _read_fixture(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


# ---------------------------------------------------------------------------
# Helpers to build a minimal mock Config
# ---------------------------------------------------------------------------

def _make_config():
    """Build a mock Config with all fields MyntraConnector accesses."""
    cfg = MagicMock()

    # platform config — MyntraConnector passes platform_config().__dict__ to
    # BaseConnector.__init__, which expects a dict with a "platform" key.
    # SimpleNamespace stores everything as instance attrs, so __dict__ works.
    platform_cfg = SimpleNamespace(
        platform="myntra",
        base_url="https://www.myntra.com",
        user_agent="FashionEcomResearchBot/1.0",
    )
    cfg.platform_config.return_value = platform_cfg

    # rate limit config
    rl = MagicMock()
    rl.max_retries = 2
    rl.backoff_base = 2.0
    rl.backoff_max_seconds = 5
    rl.backoff_jitter = False
    rl.retry_on_status = [429, 503]
    rl.abort_on_status = [404, 403, 410]
    rl.page_load_timeout_seconds = 30
    cfg.rate_limit_for.return_value = rl

    # ranking config
    ranking = MagicMock()
    ranking.products_per_page = 20
    cfg.ranking_config_for.return_value = ranking

    # schema version
    cfg.schema_version.scraper_version = "0.1.0"
    cfg.schema_version.parser_version = "0.1.0"

    return cfg


def _make_rate_limiter():
    """No-op async context manager rate limiter."""
    limiter = MagicMock()
    acquired = AsyncMock()
    acquired.__aenter__ = AsyncMock(return_value=None)
    acquired.__aexit__ = AsyncMock(return_value=False)
    limiter.acquire.return_value = acquired
    return limiter


def _make_browser_factory():
    """No-op BrowserFactory stub — _fetch_page no longer uses Playwright."""
    return MagicMock()


def _make_archive():
    archive = MagicMock()
    archive.save_product = MagicMock()
    archive.save_search = MagicMock()
    return archive


def _make_connector(html: str, status: int = 200):
    """
    Return a fully wired MyntraConnector with _fetch_page mocked to return
    `html` directly. _fetch_page now uses curl_cffi internally, but tests
    bypass it entirely by patching at the method level — no network calls.
    For status!=200 abort codes, returns None (simulates fetch failure).
    """
    from connectors.myntra.connector import MyntraConnector
    from infrastructure.retry import AbortRetryError
    from connectors.base import ProductNotFoundError

    cfg = _make_config()
    rl = _make_rate_limiter()
    archive = _make_archive()

    connector = MyntraConnector(
        config=cfg,
        browser_factory=_make_browser_factory(),
        rate_limiter=rl,
        archive=archive,
        snapshot_date=date(2026, 6, 1),
    )
    connector._robots_checked = True

    # Patch _fetch_page to return fixture HTML without any network call
    async def _mock_fetch_page(url, wait_for, label, not_found_check=None):
        abort_statuses = cfg.rate_limit_for.return_value.abort_on_status
        if status in abort_statuses:
            if status == 404:
                raise ProductNotFoundError(platform="myntra", platform_product_id=label)
            return None
        if not_found_check and not_found_check(html):
            raise ProductNotFoundError(platform="myntra", platform_product_id=label)
        return html if status == 200 else None

    connector._fetch_page = _mock_fetch_page
    return connector, archive


# ---------------------------------------------------------------------------
# search() tests
# ---------------------------------------------------------------------------

class TestMyntraConnectorSearch:

    def test_search_returns_list_of_results(self):
        html = _read_fixture("myntra_search.html")
        connector, _ = _make_connector(html)

        results = asyncio.run(
            connector.search("women tshirts", {}, "popularity", page=1)
        )
        assert isinstance(results, list)
        assert len(results) == 3

    def test_search_result_has_required_fields(self):
        html = _read_fixture("myntra_search.html")
        connector, _ = _make_connector(html)

        results = asyncio.run(
            connector.search("women tshirts", {}, "popularity", page=1)
        )
        r = results[0]
        assert "platform_product_id" in r
        assert "ranking_position" in r
        assert "search_query" in r
        assert "sort_order" in r
        assert "discounted_price" in r

    def test_search_ranking_positions_start_at_one(self):
        html = _read_fixture("myntra_search.html")
        connector, _ = _make_connector(html)

        results = asyncio.run(
            connector.search("women tshirts", {}, "popularity", page=1)
        )
        assert results[0]["ranking_position"] == 1

    def test_search_archives_html(self):
        html = _read_fixture("myntra_search.html")
        connector, archive = _make_connector(html)

        asyncio.run(connector.search("women tshirts", {}, "popularity", page=1))
        archive.save_search.assert_called_once()
        call_kwargs = archive.save_search.call_args.kwargs
        assert call_kwargs["platform"] == "myntra"
        assert call_kwargs["query"] == "women tshirts"
        assert call_kwargs["page"] == 1

    def test_search_page_2_offsets_positions(self):
        html = _read_fixture("myntra_search.html")
        connector, _ = _make_connector(html)

        results = asyncio.run(
            connector.search("women tshirts", {}, "popularity", page=2)
        )
        assert results[0]["ranking_position"] == 21

    def test_search_returns_empty_on_no_content(self):
        connector, _ = _make_connector("<html><body></body></html>")
        results = asyncio.run(
            connector.search("women tshirts", {}, "popularity", page=1)
        )
        assert results == []

    def test_search_passes_filters_to_results(self):
        html = _read_fixture("myntra_search.html")
        connector, _ = _make_connector(html)
        filters = {"gender": "women", "price": "0-1000"}

        results = asyncio.run(
            connector.search("women tshirts", filters, "popularity", page=1)
        )
        for r in results:
            assert r["applied_filters"] == filters


# ---------------------------------------------------------------------------
# get_product() tests
# ---------------------------------------------------------------------------

class TestMyntraConnectorGetProduct:

    def test_get_product_returns_snapshot_and_variants(self):
        html = _read_fixture("myntra_product.html")
        connector, _ = _make_connector(html)

        snapshot, variants = asyncio.run(connector.get_product("12345678"))
        assert isinstance(snapshot, dict)
        assert isinstance(variants, dict)

    def test_snapshot_has_core_fields(self):
        html = _read_fixture("myntra_product.html")
        connector, _ = _make_connector(html)

        snapshot, _ = asyncio.run(connector.get_product("12345678"))
        assert snapshot["discounted_price"] == pytest.approx(2099.0)
        assert snapshot["original_price"] == pytest.approx(2999.0)
        assert snapshot["average_rating"] == pytest.approx(4.3)
        assert snapshot["platform_product_id"] == "12345678"
        assert snapshot["product_url"] == "https://www.myntra.com/12345678"

    def test_variants_has_size_list(self):
        html = _read_fixture("myntra_product.html")
        connector, _ = _make_connector(html)

        _, variants = asyncio.run(connector.get_product("12345678"))
        assert variants["available_sizes"] == ["XS", "S", "M", "L", "XL", "XXL"]
        assert variants["available_colours"] is not None
        assert "Dark Blue" in variants["available_colours"]

    def test_oos_variants_captured(self):
        html = _read_fixture("myntra_product.html")
        connector, _ = _make_connector(html)

        _, variants = asyncio.run(connector.get_product("12345678"))
        oos_sizes = [v["size"] for v in variants["out_of_stock_variants"]]
        assert "XL" in oos_sizes
        assert "XS" not in oos_sizes

    def test_total_sku_count_computed(self):
        html = _read_fixture("myntra_product.html")
        connector, _ = _make_connector(html)

        _, variants = asyncio.run(connector.get_product("12345678"))
        # 6 sizes × 3 colours = 18
        assert variants["total_sku_count"] == 18

    def test_get_product_archives_html(self):
        html = _read_fixture("myntra_product.html")
        connector, archive = _make_connector(html)

        asyncio.run(connector.get_product("12345678"))
        archive.save_product.assert_called_once()
        call_kwargs = archive.save_product.call_args.kwargs
        assert call_kwargs["platform"] == "myntra"
        assert len(call_kwargs["internal_product_id"]) == 64  # SHA-256 hex

    def test_get_product_404_raises_product_not_found(self):
        from connectors.base import ProductNotFoundError
        connector, _ = _make_connector("<html/>", status=404)

        with pytest.raises(ProductNotFoundError):
            asyncio.run(connector.get_product("99999999"))

    def test_get_product_soft_404_raises_product_not_found(self):
        """HTTP 200 with 'page not found' text should raise ProductNotFoundError."""
        from connectors.base import ProductNotFoundError
        html = "<html><body><h1>Oops! Nothing here</h1></body></html>"
        connector, _ = _make_connector(html)

        with pytest.raises(ProductNotFoundError):
            asyncio.run(connector.get_product("99999999"))

    def test_get_product_myntra_assured_fulfilment(self):
        html = _read_fixture("myntra_product.html")
        connector, _ = _make_connector(html)

        snapshot, _ = asyncio.run(connector.get_product("12345678"))
        assert snapshot["fulfilment_method"] == "platform_fulfilled"
        assert snapshot["buy_box_seller"] == "Myntra"


# ---------------------------------------------------------------------------
# Robots check guard
# ---------------------------------------------------------------------------

class TestRobotsCheckGuard:

    def test_search_without_robots_check_raises(self):
        html = _read_fixture("myntra_search.html")
        connector, _ = _make_connector(html)
        connector._robots_checked = False  # reset the bypass

        with pytest.raises(RuntimeError, match="check_robots"):
            asyncio.run(connector.search("women tshirts", {}, "popularity", page=1))

    def test_get_product_without_robots_check_raises(self):
        html = _read_fixture("myntra_product.html")
        connector, _ = _make_connector(html)
        connector._robots_checked = False

        with pytest.raises(RuntimeError, match="check_robots"):
            asyncio.run(connector.get_product("12345678"))


# ---------------------------------------------------------------------------
# URL builder tests
# ---------------------------------------------------------------------------

class TestMyntraUrlBuilders:

    def _connector(self):
        connector, _ = _make_connector("")
        return connector

    def test_search_url_includes_query(self):
        connector = self._connector()
        url = connector._build_search_url("women tshirts", "popularity", 1)
        assert "women" in url
        assert "popularity" in url

    def test_search_url_no_page_param_for_page_1(self):
        connector = self._connector()
        url = connector._build_search_url("women tshirts", "popularity", 1)
        assert "&p=" not in url

    def test_search_url_has_page_param_for_page_2(self):
        connector = self._connector()
        url = connector._build_search_url("women tshirts", "popularity", 2)
        assert "&p=2" in url

    def test_product_url_contains_style_id(self):
        connector = self._connector()
        url = connector._build_product_url("12345678")
        assert "12345678" in url
        assert url.startswith("https://www.myntra.com/")


# ---------------------------------------------------------------------------
# is_404_page detection
# ---------------------------------------------------------------------------

class TestSoft404Detection:

    def test_page_not_found_text(self):
        from connectors.myntra.connector import MyntraConnector
        assert MyntraConnector._is_404_page("<html>page not found</html>")

    def test_oops_nothing_here(self):
        from connectors.myntra.connector import MyntraConnector
        assert MyntraConnector._is_404_page("<html>Oops! Nothing here</html>")

    def test_normal_page_not_404(self):
        from connectors.myntra.connector import MyntraConnector
        html = _read_fixture("myntra_product.html")
        assert not MyntraConnector._is_404_page(html)


# ---------------------------------------------------------------------------
# _split_parsed — variant/snapshot separation
# ---------------------------------------------------------------------------

class TestSplitParsed:

    def test_variant_keys_in_variants_not_snapshot(self):
        from connectors.myntra.connector import MyntraConnector
        parsed = {
            "product_name": "Test Shirt",
            "discounted_price": 599.0,
            "available_sizes": ["S", "M", "L"],
            "available_colours": ["Red", "Blue"],
            "out_of_stock_variants": [{"size": "L"}],
            "available_sizes_count": 3,
            "available_colours_count": 2,
        }
        snapshot, variants = MyntraConnector._split_parsed(parsed, "12345678")
        assert "available_sizes" not in snapshot
        assert "available_colours" not in snapshot
        assert variants["available_sizes"] == ["S", "M", "L"]
        assert variants["available_colours"] == ["Red", "Blue"]

    def test_total_sku_count_sizes_times_colours(self):
        from connectors.myntra.connector import MyntraConnector
        parsed = {
            "available_sizes": ["S", "M", "L"],
            "available_sizes_count": 3,
            "available_colours": ["Red", "Blue"],
            "available_colours_count": 2,
            "out_of_stock_variants": [],
        }
        _, variants = MyntraConnector._split_parsed(parsed, "12345678")
        assert variants["total_sku_count"] == 6  # 3 sizes × 2 colours

    def test_total_sku_count_no_colours_defaults_to_sizes(self):
        from connectors.myntra.connector import MyntraConnector
        parsed = {
            "available_sizes": ["S", "M"],
            "available_sizes_count": 2,
            "available_colours": None,
            "available_colours_count": None,
            "out_of_stock_variants": [],
        }
        _, variants = MyntraConnector._split_parsed(parsed, "12345678")
        assert variants["total_sku_count"] == 2  # 2 sizes × 1 (default)
