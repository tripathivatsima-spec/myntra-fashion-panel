"""
connectors/myntra/robots_check.py
----------------------------------
Validates Myntra's robots.txt before any scraping begins.

Called once at the start of each workflow run. If any target path is
disallowed, raises RobotsDisallowedError and aborts the run entirely.

Uses Python's stdlib urllib.robotparser — no extra dependencies.
Falls back to a conservative "blocked" assumption if robots.txt
cannot be fetched (network error, timeout), to err on the side of compliance.
"""

from __future__ import annotations

import logging
import urllib.request
import urllib.robotparser
from datetime import datetime, timezone
from typing import Any

from connectors.base import RobotsDisallowedError

logger = logging.getLogger(__name__)

ROBOTS_URL = "https://www.myntra.com/robots.txt"
FETCH_TIMEOUT_SECONDS = 15

# Myntra's server silently drops connections from bot UAs.
# We try with a standard browser UA first (just reading robots.txt, not scraping).
_BROWSER_UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/124.0.0.0 Safari/537.36"
)

# Paths the connector needs to access.
# If any of these are disallowed, the run aborts.
TARGET_PATHS = [
    "/",               # Search results (e.g. /tshirts?rawQuery=...)
    "/tshirts",
    "/shirts",
    "/trousers",
    "/kurtas",
]


def check_robots(user_agent: str) -> dict:
    """
    Fetch and parse Myntra's robots.txt. Validate all TARGET_PATHS.

    Args:
        user_agent: The user-agent string the scraper will use.
                    Must match exactly what Playwright sends.

    Returns:
        Dict with keys:
            fetched_at  : ISO timestamp of the fetch
            robots_url  : URL fetched
            allowed     : True if all paths are allowed
            checked_paths: list of {path, allowed} dicts

    Raises:
        RobotsDisallowedError: If any target path is disallowed.
    """
    rp = urllib.robotparser.RobotFileParser()
    rp.set_url(ROBOTS_URL)

    fetched_ok = False
    # Try browser UA first — Myntra drops bot UA connections at the TCP level.
    for ua_attempt in (_BROWSER_UA, user_agent):
        try:
            logger.info("Fetching robots.txt from %s (ua=%s…)", ROBOTS_URL, ua_attempt[:40])
            req = urllib.request.Request(ROBOTS_URL, headers={"User-Agent": ua_attempt})
            with urllib.request.urlopen(req, timeout=FETCH_TIMEOUT_SECONDS) as resp:
                content = resp.read().decode("utf-8", errors="replace")
            rp.parse(content.splitlines())
            fetched_ok = True
            break
        except Exception as exc:
            logger.warning("robots.txt fetch failed (ua=%s…): %s", ua_attempt[:40], exc)

    if not fetched_ok:
        logger.error(
            "Could not fetch robots.txt from %s after two UA attempts. "
            "Assuming all paths blocked (conservative compliance).",
            ROBOTS_URL,
        )

    fetched_at = datetime.now(timezone.utc).isoformat()
    path_results = []

    for path in TARGET_PATHS:
        if not fetched_ok:
            allowed = False
        else:
            # Check against both our specific user-agent and the wildcard (*)
            allowed_ua = rp.can_fetch(user_agent, f"https://www.myntra.com{path}")
            allowed_star = rp.can_fetch("*", f"https://www.myntra.com{path}")
            allowed = allowed_ua and allowed_star

        path_results.append({"path": path, "allowed": allowed})

        if not allowed:
            logger.warning(
                "robots.txt DISALLOWS path %s for user-agent %r",
                path, user_agent,
            )

    blocked_paths = [r["path"] for r in path_results if not r["allowed"]]
    if blocked_paths:
        raise RobotsDisallowedError(
            platform="myntra",
            path=blocked_paths[0],
        )

    logger.info(
        "robots.txt check passed — all %d target paths allowed",
        len(TARGET_PATHS),
    )

    return {
        "fetched_at": fetched_at,
        "robots_url": ROBOTS_URL,
        "fetched_ok": fetched_ok,
        "allowed": True,
        "checked_paths": path_results,
    }
