"""
infrastructure/retry.py
-----------------------
Exponential backoff retry decorator for async connector calls.

Uses tenacity under the hood (already in pyproject.toml) but wraps it in a
clean interface so connector code never imports tenacity directly. This means
the retry strategy can be reconfigured centrally without touching connectors.

Two interfaces:
  1. `with_retry(rl_config)` — decorator factory, applied at call site.
  2. `RetryContext` — async context manager for manual retry loops.

Both respect the retry_on_status / abort_on_status lists from rate_limits.yaml
and surface HTTP status codes through a standard `HTTPStatusError` exception.

Usage (decorator):
    from infrastructure.retry import with_retry

    @with_retry(rate_limit_config)
    async def fetch_page(url: str) -> str:
        ...

Usage (context manager — for code that can't use decorators):
    from infrastructure.retry import RetryContext

    async with RetryContext(rate_limit_config) as attempt:
        html = await page.goto(url)
"""

from __future__ import annotations

import asyncio
import functools
import logging
import random
from typing import Any, Awaitable, Callable, TypeVar

logger = logging.getLogger(__name__)

F = TypeVar("F", bound=Callable[..., Awaitable[Any]])


# ---------------------------------------------------------------------------
# Custom exceptions
# ---------------------------------------------------------------------------

class HTTPStatusError(Exception):
    """Raised when an HTTP response has a non-2xx status code."""
    def __init__(self, status_code: int, url: str = "", platform: str = "") -> None:
        super().__init__(f"HTTP {status_code} for {url!r} [{platform}]")
        self.status_code = status_code
        self.url = url
        self.platform = platform


class MaxRetriesExceeded(Exception):
    """Raised when all retry attempts are exhausted."""
    def __init__(self, attempts: int, last_exc: Exception) -> None:
        super().__init__(
            f"Failed after {attempts} attempts. Last error: {last_exc}"
        )
        self.attempts = attempts
        self.last_exc = last_exc


class AbortRetryError(Exception):
    """
    Raised to signal that retry should NOT be attempted.
    Used for abort_on_status codes (404, 403, 410).
    Connectors catch this and convert to ProductNotFoundError etc.
    """
    def __init__(self, status_code: int, url: str = "") -> None:
        super().__init__(f"Abort (no retry): HTTP {status_code} for {url!r}")
        self.status_code = status_code
        self.url = url


# ---------------------------------------------------------------------------
# Core retry logic (no tenacity dependency — pure asyncio)
# Tenacity adds value for complex retry trees; for this use case a tight
# custom loop is clearer and has zero hidden behaviour.
# ---------------------------------------------------------------------------

class _RetryConfig:
    """Validated retry parameters extracted from a rate limit config entry."""

    def __init__(self, rl: Any) -> None:
        self.max_retries: int = rl.max_retries
        self.backoff_base: float = rl.backoff_base
        self.backoff_max: float = float(rl.backoff_max_seconds)
        self.backoff_jitter: bool = rl.backoff_jitter
        self.retry_on: frozenset[int] = frozenset(rl.retry_on_status)
        self.abort_on: frozenset[int] = frozenset(rl.abort_on_status)

    def delay_for(self, attempt: int) -> float:
        """Compute wait time for a given attempt number (0-indexed)."""
        base_delay = min(self.backoff_base ** attempt, self.backoff_max)
        if self.backoff_jitter:
            # Full jitter: uniform(0, base_delay)
            return random.uniform(0, base_delay)
        return base_delay

    def should_retry(self, exc: Exception) -> bool:
        """Return True if this exception warrants a retry."""
        if isinstance(exc, AbortRetryError):
            return False
        if isinstance(exc, HTTPStatusError):
            if exc.status_code in self.abort_on:
                return False
            return exc.status_code in self.retry_on
        # Network errors, timeouts, playwright errors → always retry
        return True


async def _execute_with_retry(
    fn: Callable[..., Awaitable[Any]],
    args: tuple[Any, ...],
    kwargs: dict[str, Any],
    cfg: _RetryConfig,
    label: str = "",
) -> Any:
    """Execute `fn(*args, **kwargs)` with retry logic from `cfg`."""
    last_exc: Exception | None = None

    for attempt in range(cfg.max_retries + 1):
        try:
            return await fn(*args, **kwargs)

        except AbortRetryError:
            # No retry — propagate immediately
            raise

        except Exception as exc:
            last_exc = exc

            if not cfg.should_retry(exc):
                logger.warning(
                    "retry: non-retryable error on %s attempt %d/%d: %s",
                    label, attempt + 1, cfg.max_retries + 1, exc,
                )
                raise

            if attempt == cfg.max_retries:
                break

            delay = cfg.delay_for(attempt)
            logger.warning(
                "retry: attempt %d/%d failed for %s — retrying in %.1fs. Error: %s",
                attempt + 1, cfg.max_retries + 1, label, delay, exc,
            )
            await asyncio.sleep(delay)

    raise MaxRetriesExceeded(attempts=cfg.max_retries + 1, last_exc=last_exc)  # type: ignore[arg-type]


# ---------------------------------------------------------------------------
# Public interface 1: decorator factory
# ---------------------------------------------------------------------------

def with_retry(rate_limit_config: Any, label: str = "") -> Callable[[F], F]:
    """
    Decorator factory. Apply to async functions that make network requests.

    Args:
        rate_limit_config: A `RateLimitEntry` from ConfigLoader (the object
                           returned by `cfg.rate_limit_for(platform)`).
        label:             Human-readable name for log messages, e.g. "myntra.search".

    Returns:
        Decorated async function with retry behaviour.

    Example:
        rl = cfg.rate_limit_for("myntra")

        @with_retry(rl, label="myntra.get_product")
        async def _fetch(url: str) -> str:
            ...
    """
    retry_cfg = _RetryConfig(rate_limit_config)

    def decorator(fn: F) -> F:
        fn_label = label or fn.__qualname__

        @functools.wraps(fn)
        async def wrapper(*args: Any, **kwargs: Any) -> Any:
            return await _execute_with_retry(fn, args, kwargs, retry_cfg, fn_label)

        return wrapper  # type: ignore[return-value]

    return decorator


# ---------------------------------------------------------------------------
# Public interface 2: context manager for inline retry loops
# ---------------------------------------------------------------------------

class RetryContext:
    """
    Async context manager for retry loops where the decorator pattern
    is inconvenient (e.g. when you need to check intermediate state).

    Usage:
        ctx = RetryContext(rate_limit_config, label="myntra.search")
        async for attempt in ctx:
            try:
                result = await do_something()
                ctx.succeed(result)
                break
            except SomeError as e:
                ctx.fail(e)   # will retry or raise MaxRetriesExceeded

        result = ctx.result
    """

    def __init__(self, rate_limit_config: Any, label: str = "") -> None:
        self._cfg = _RetryConfig(rate_limit_config)
        self._label = label
        self._attempt = 0
        self._result: Any = None
        self._last_exc: Exception | None = None
        self._succeeded = False

    def succeed(self, result: Any = None) -> None:
        self._result = result
        self._succeeded = True

    def fail(self, exc: Exception) -> None:
        self._last_exc = exc

    @property
    def result(self) -> Any:
        return self._result

    def __aiter__(self) -> "RetryContext":
        return self

    async def __anext__(self) -> int:
        if self._succeeded:
            raise StopAsyncIteration

        if self._attempt > 0:
            # We're here because fail() was called
            exc = self._last_exc
            if exc is None or not self._cfg.should_retry(exc):
                raise exc or StopAsyncIteration  # type: ignore[misc]
            if self._attempt > self._cfg.max_retries:
                raise MaxRetriesExceeded(self._attempt, exc)
            delay = self._cfg.delay_for(self._attempt - 1)
            logger.warning(
                "retry: attempt %d/%d for %s — retrying in %.1fs",
                self._attempt, self._cfg.max_retries + 1, self._label, delay,
            )
            await asyncio.sleep(delay)

        current = self._attempt
        self._attempt += 1
        return current
