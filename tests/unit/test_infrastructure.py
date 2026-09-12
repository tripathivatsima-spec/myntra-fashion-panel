"""
tests/unit/test_infrastructure.py
Tests for rate_limiter, retry, and html_archive.
No network, no DB, no live platform access required.
"""

import asyncio
import gzip
import time
from datetime import date
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest


# ---------------------------------------------------------------------------
# Rate limiter tests
# ---------------------------------------------------------------------------

class TestDomainRateLimiter:

    def _make_limiter(self, min_delay=0.0, capacity=10, refill_rate=100.0):
        from infrastructure.rate_limiter import DomainRateLimiter
        return DomainRateLimiter(
            capacity=capacity,
            refill_rate=refill_rate,
            min_delay_seconds=min_delay,
            jitter_factor=0.0,   # no jitter in tests
            domain="test",
        )

    def test_acquire_completes(self):
        limiter = self._make_limiter()
        async def run():
            async with limiter:
                pass
        asyncio.run(run())

    def test_multiple_acquires_within_capacity(self):
        limiter = self._make_limiter(capacity=5)
        async def run():
            for _ in range(5):
                async with limiter:
                    pass
        asyncio.run(run())

    def test_min_delay_enforced(self):
        limiter = self._make_limiter(min_delay=0.1, capacity=100, refill_rate=1000.0)
        async def run():
            t0 = time.monotonic()
            for _ in range(3):
                async with limiter:
                    pass
            return time.monotonic() - t0
        elapsed = asyncio.run(run())
        # 3 requests with 0.1s min_delay → at least 0.2s between them
        assert elapsed >= 0.18, f"Expected ≥0.18s, got {elapsed:.3f}s"

    def test_token_bucket_limits_burst(self):
        """With capacity=2 and slow refill, 3rd request must wait for token."""
        limiter = self._make_limiter(capacity=2, refill_rate=0.5, min_delay=0.0)
        async def run():
            t0 = time.monotonic()
            for _ in range(3):
                async with limiter:
                    pass
            return time.monotonic() - t0
        elapsed = asyncio.run(run())
        # 3rd token needs 2s to refill at 0.5/s
        assert elapsed >= 1.8, f"Expected ≥1.8s for token refill, got {elapsed:.3f}s"


class TestRateLimiterRegistry:

    def test_from_config_builds_limiters(self):
        from infrastructure.rate_limiter import RateLimiterRegistry

        # Mock config
        cfg = MagicMock()
        rl_myntra = MagicMock(
            bucket_capacity=3, refill_rate=0.1,
            min_delay_seconds=10.0, jitter_factor=0.2,
        )
        cfg.rate_limits.platforms = {"myntra": rl_myntra}

        registry = RateLimiterRegistry.from_config(cfg)
        assert "myntra" in registry

    def test_unknown_platform_raises(self):
        from infrastructure.rate_limiter import RateLimiterRegistry
        registry = RateLimiterRegistry.for_testing(["myntra"])
        with pytest.raises(KeyError, match="flipkart"):
            registry.acquire("flipkart")

    def test_for_testing_no_wait(self):
        from infrastructure.rate_limiter import RateLimiterRegistry
        registry = RateLimiterRegistry.for_testing(["myntra", "amazon"])
        async def run():
            t0 = time.monotonic()
            for _ in range(10):
                async with registry.acquire("myntra"):
                    pass
            return time.monotonic() - t0
        elapsed = asyncio.run(run())
        assert elapsed < 0.5, f"for_testing should be near-instant, got {elapsed:.3f}s"


# ---------------------------------------------------------------------------
# Retry tests
# ---------------------------------------------------------------------------

class TestWithRetryDecorator:

    def _make_rl(self, max_retries=3, retry_on=(429, 503), abort_on=(404, 403)):
        rl = MagicMock()
        rl.max_retries = max_retries
        rl.backoff_base = 2.0
        rl.backoff_max_seconds = 0   # zero → instant backoff in tests
        rl.backoff_jitter = False
        rl.retry_on_status = list(retry_on)
        rl.abort_on_status = list(abort_on)
        return rl

    def test_success_on_first_attempt(self):
        from infrastructure.retry import with_retry

        rl = self._make_rl()
        call_count = 0

        @with_retry(rl)
        async def fn():
            nonlocal call_count
            call_count += 1
            return "ok"

        result = asyncio.run(fn())
        assert result == "ok"
        assert call_count == 1

    def test_retries_on_retryable_status(self):
        from infrastructure.retry import with_retry, HTTPStatusError

        rl = self._make_rl(max_retries=2)
        attempts = []

        @with_retry(rl)
        async def fn():
            attempts.append(1)
            if len(attempts) < 3:
                raise HTTPStatusError(503)
            return "ok"

        result = asyncio.run(fn())
        assert result == "ok"
        assert len(attempts) == 3

    def test_raises_after_max_retries(self):
        from infrastructure.retry import with_retry, HTTPStatusError, MaxRetriesExceeded

        rl = self._make_rl(max_retries=2)

        @with_retry(rl)
        async def fn():
            raise HTTPStatusError(503)

        with pytest.raises(MaxRetriesExceeded) as exc_info:
            asyncio.run(fn())
        assert exc_info.value.attempts == 3  # max_retries=2 → 3 total attempts

    def test_abort_status_not_retried(self):
        from infrastructure.retry import with_retry, AbortRetryError

        rl = self._make_rl(max_retries=5)
        call_count = 0

        @with_retry(rl)
        async def fn():
            nonlocal call_count
            call_count += 1
            raise AbortRetryError(404)

        with pytest.raises(AbortRetryError):
            asyncio.run(fn())
        assert call_count == 1, "404 should not be retried"

    def test_non_http_error_is_retried(self):
        from infrastructure.retry import with_retry, MaxRetriesExceeded

        rl = self._make_rl(max_retries=2)
        attempts = []

        @with_retry(rl)
        async def fn():
            attempts.append(1)
            raise ConnectionError("Network timeout")

        with pytest.raises(MaxRetriesExceeded):
            asyncio.run(fn())
        assert len(attempts) == 3


# ---------------------------------------------------------------------------
# HTML Archive tests
# ---------------------------------------------------------------------------

class TestHtmlArchive:

    @pytest.fixture
    def archive(self, tmp_path):
        from storage.html_archive import HtmlArchive
        return HtmlArchive(base_dir=tmp_path)

    def test_save_and_load_product(self, archive):
        html = "<html><body>Test product page</body></html>"
        path = archive.save_product(
            platform="myntra",
            snapshot_date="2026-01",
            internal_product_id="a" * 64,
            html=html,
        )
        assert path.exists()
        assert path.suffix == ".gz"
        loaded = archive.load(path)
        assert loaded == html

    def test_save_and_load_search(self, archive):
        html = "<html><body>Search results</body></html>"
        path = archive.save_search(
            platform="myntra",
            snapshot_date="2026-01",
            query="women tshirts",
            page=1,
            html=html,
        )
        assert path.exists()
        assert "search__" in path.name
        assert "p01" in path.name
        loaded = archive.load(path)
        assert loaded == html

    def test_file_is_actually_gzipped(self, archive):
        """Verify gzip magic bytes — not stored as plain text."""
        path = archive.save_product(
            platform="myntra",
            snapshot_date=date(2026, 1, 1),
            internal_product_id="b" * 64,
            html="<html/>",
        )
        with open(path, "rb") as f:
            magic = f.read(2)
        assert magic == b"\x1f\x8b", "File must start with gzip magic bytes"

    def test_path_convention(self, archive, tmp_path):
        path = archive.save_product("myntra", "2026-01", "c" * 64, "<html/>")
        # Expected: {base}/myntra/2026-01/{id}.html.gz
        assert path.parent.name == "2026-01"
        assert path.parent.parent.name == "myntra"

    def test_exists_product_true_after_save(self, archive):
        pid = "d" * 64
        assert not archive.exists_product("myntra", "2026-01", pid)
        archive.save_product("myntra", "2026-01", pid, "<html/>")
        assert archive.exists_product("myntra", "2026-01", pid)

    def test_load_missing_raises(self, archive):
        from pathlib import Path
        with pytest.raises(FileNotFoundError):
            archive.load(Path("/nonexistent/path.html.gz"))

    def test_date_object_accepted(self, archive):
        path = archive.save_product(
            platform="myntra",
            snapshot_date=date(2026, 3, 15),
            internal_product_id="e" * 64,
            html="<html/>",
        )
        assert "2026-03" in str(path)

    def test_list_products(self, archive):
        for i in range(3):
            archive.save_product("myntra", "2026-01", str(i) * 64, "<html/>")
        archive.save_search("myntra", "2026-01", "women tshirts", 1, "<html/>")
        products = archive.list_products("myntra", "2026-01")
        assert len(products) == 3   # search file excluded

    def test_large_html_roundtrip(self, archive):
        """Verify compression handles realistic HTML sizes."""
        large_html = "<html>" + "x" * 500_000 + "</html>"
        path = archive.save_product("myntra", "2026-01", "f" * 64, large_html)
        # Compressed file should be much smaller than raw
        assert path.stat().st_size < len(large_html.encode()) // 5
        loaded = archive.load(path)
        assert loaded == large_html


class TestSlugify:

    def test_basic(self):
        from storage.html_archive import _slugify
        assert _slugify("women tshirts") == "women_tshirts"

    def test_special_chars_removed(self):
        from storage.html_archive import _slugify
        result = _slugify("women's t-shirts & tops!")
        assert "&" not in result
        assert "!" not in result

    def test_long_query_capped(self):
        from storage.html_archive import _slugify
        long_query = "a " * 60
        result = _slugify(long_query)
        assert len(result) <= 84   # 80 + 4 for hash suffix
