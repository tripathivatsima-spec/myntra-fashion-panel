"""
infrastructure/rate_limiter.py
-------------------------------
Async token-bucket rate limiter, one bucket per domain.

How it works:
  - Each domain has a bucket of `capacity` tokens.
  - Tokens refill continuously at `refill_rate` per second.
  - Each request consumes one token. If the bucket is empty, the caller
    awaits until one refills.
  - On top of the bucket, a hard `min_delay_seconds` floor is enforced
    between consecutive requests, with configurable jitter.

This gives two-layer protection:
  1. Burst control  — the token bucket prevents rapid-fire requests.
  2. Spacing floor  — the minimum delay prevents a slow drip that still
     hits the server faster than intended.

Usage:
    from infrastructure.rate_limiter import RateLimiterRegistry
    from config.config_loader import ConfigLoader

    cfg     = ConfigLoader.load()
    limiter = RateLimiterRegistry.from_config(cfg)

    async with limiter.acquire("myntra"):
        html = await page.content()

The `async with` pattern is the only supported interface — it ensures
`release` is always called even on exception.
"""

from __future__ import annotations

import asyncio
import random
import time
import logging

from dataclasses import dataclass, field

logger = logging.getLogger(__name__)


@dataclass
class _BucketState:
    """Internal state for one domain's token bucket."""
    capacity: float
    refill_rate: float          # tokens per second
    min_delay: float            # seconds
    jitter_factor: float        # fraction of min_delay applied as ±jitter

    tokens: float = field(init=False)
    last_refill_time: float = field(init=False)
    last_request_time: float = field(init=False)
    lock: asyncio.Lock = field(init=False)

    def __post_init__(self) -> None:
        self.tokens = self.capacity
        self.last_refill_time = time.monotonic()
        self.last_request_time = 0.0
        self.lock = asyncio.Lock()

    def _refill(self) -> None:
        """Add tokens based on elapsed time since last refill."""
        now = time.monotonic()
        elapsed = now - self.last_refill_time
        self.tokens = min(self.capacity, self.tokens + elapsed * self.refill_rate)
        self.last_refill_time = now

    def _jittered_delay(self) -> float:
        """Return min_delay ± jitter."""
        jitter = self.min_delay * self.jitter_factor * (random.random() * 2 - 1)
        return max(0.0, self.min_delay + jitter)

    async def acquire(self) -> None:
        """
        Wait until:
          1. A token is available (token bucket), AND
          2. Enough time has elapsed since the last request (min_delay floor).
        Consumes one token.
        """
        async with self.lock:
            # --- Token bucket wait ---
            while True:
                self._refill()
                if self.tokens >= 1.0:
                    break
                # Time until next token is available
                wait = (1.0 - self.tokens) / self.refill_rate
                logger.debug("Rate limiter: bucket empty, waiting %.1fs", wait)
                await asyncio.sleep(wait)

            # --- Minimum delay floor ---
            now = time.monotonic()
            since_last = now - self.last_request_time
            required_delay = self._jittered_delay()
            if since_last < required_delay:
                sleep_for = required_delay - since_last
                logger.debug("Rate limiter: min_delay floor, sleeping %.1fs", sleep_for)
                await asyncio.sleep(sleep_for)

            # Consume one token and record request time
            self.tokens -= 1.0
            self.last_request_time = time.monotonic()


class DomainRateLimiter:
    """
    Rate limiter for a single domain. Use via `async with limiter:`.

    Example:
        limiter = DomainRateLimiter(capacity=3, refill_rate=0.1,
                                     min_delay=10.0, jitter_factor=0.2)
        async with limiter:
            await fetch(url)
    """

    def __init__(
        self,
        capacity: int,
        refill_rate: float,
        min_delay_seconds: float,
        jitter_factor: float = 0.20,
        domain: str = "unknown",
    ) -> None:
        self._domain = domain
        self._state = _BucketState(
            capacity=float(capacity),
            refill_rate=refill_rate,
            min_delay=min_delay_seconds,
            jitter_factor=jitter_factor,
        )

    async def __aenter__(self) -> "DomainRateLimiter":
        logger.debug("Rate limiter: acquiring slot for %s", self._domain)
        await self._state.acquire()
        return self

    async def __aexit__(self, *_: object) -> None:
        pass  # Nothing to release — the token is already consumed on acquire

    @property
    def domain(self) -> str:
        return self._domain


class RateLimiterRegistry:
    """
    Registry of per-domain rate limiters. Constructed once per workflow run
    and passed to connectors.

    Usage:
        registry = RateLimiterRegistry.from_config(cfg)
        async with registry.acquire("myntra"):
            ...
    """

    def __init__(self, limiters: dict[str, DomainRateLimiter]) -> None:
        self._limiters = limiters

    @classmethod
    def from_config(cls, cfg: object) -> "RateLimiterRegistry":
        """
        Build a registry from a validated Config object.

        Args:
            cfg: Config instance returned by ConfigLoader.load().
        """
        limiters: dict[str, DomainRateLimiter] = {}
        for platform, rl in cfg.rate_limits.platforms.items():
            limiters[platform] = DomainRateLimiter(
                capacity=rl.bucket_capacity,
                refill_rate=rl.refill_rate,
                min_delay_seconds=rl.min_delay_seconds,
                jitter_factor=rl.jitter_factor,
                domain=platform,
            )
        return cls(limiters)

    @classmethod
    def for_testing(
        cls,
        platforms: list[str],
        min_delay: float = 0.0,
        capacity: int = 100,
    ) -> "RateLimiterRegistry":
        """
        Build a no-wait registry for use in tests.
        Never use in production — bypasses all rate limiting.
        """
        limiters = {
            p: DomainRateLimiter(
                capacity=capacity,
                refill_rate=1000.0,
                min_delay_seconds=min_delay,
                jitter_factor=0.0,
                domain=p,
            )
            for p in platforms
        }
        return cls(limiters)

    def acquire(self, platform: str) -> DomainRateLimiter:
        """
        Return the rate limiter for a platform. Use as `async with`.

        Raises:
            KeyError: If no limiter is configured for the platform.
        """
        try:
            return self._limiters[platform]
        except KeyError:
            raise KeyError(
                f"No rate limiter configured for platform: {platform!r}. "
                "Add it to config/rate_limits.yaml."
            )

    def __contains__(self, platform: str) -> bool:
        return platform in self._limiters
