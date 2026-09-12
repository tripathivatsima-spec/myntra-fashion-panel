"""
connectors/amazon/robots_check.py
-----------------------------------
Validates Amazon India's robots.txt before any browser-based access.

NOTE: Amazon's Product Advertising API (PA API) does not require robots.txt
compliance checks — it is an authorised API. This module only applies to the
browser-based search ranking capture workflow, which requires explicit
researcher sign-off (documented in COMPLIANCE_NOTES.md).

Falls back to a conservative "blocked" assumption if robots.txt cannot be
fetched, to err on the side of compliance.
"""

from __future__ import annotations

import logging
import urllib.robotparser
from datetime import datetime, timezone

from connectors.base import RobotsDisallowedError

logger = logging.getLogger(__name__)

ROBOTS_URL = "https://www.amazon.in/robots.txt"
FETCH_TIMEOUT_SECONDS = 15

# Paths the browser-based ranking connector needs to access.
# PA API calls bypass this check entirely — they are authorised API traffic.
TARGET_PATHS = [
    "/s",       # Search results: /s?k={query}&sort=...
]


def check_robots(user_agent: str) -> dict:
    """
    Fetch and parse Amazon India's robots.txt. Validate TARGET_PATHS.

    Only relevant for the browser-based search ranking workflow.
    PA API calls do not go through this check.

    Args:
        user_agent: The user-agent string the browser will use.

    Returns:
        Dict with keys:
            fetched_at    : ISO timestamp of the fetch
            robots_url    : URL fetched
            fetched_ok    : Whether robots.txt was successfully retrieved
            allowed       : True if all TARGET_PATHS are allowed
            checked_paths : list of {path, allowed} dicts

    Raises:
        RobotsDisallowedError: If any target path is disallowed.
    """
    rp = urllib.robotparser.RobotFileParser()
    rp.set_url(ROBOTS_URL)

    try:
        logger.info("Fetching robots.txt from %s", ROBOTS_URL)
        req = urllib.request.Request(ROBOTS_URL, headers={"User-Agent": user_agent})
        with urllib.request.urlopen(req, timeout=FETCH_TIMEOUT_SECONDS) as resp:
            content = resp.read().decode("utf-8", errors="replace")
        rp.parse(content.splitlines())
        fetched_ok = True
    except Exception as exc:
        logger.error(
            "Could not fetch robots.txt from %s: %s. "
            "Assuming all paths blocked (conservative compliance).",
            ROBOTS_URL, exc,
        )
        fetched_ok = False

    fetched_at = datetime.now(timezone.utc).isoformat()
    path_results = []

    for path in TARGET_PATHS:
        if not fetched_ok:
            allowed = False
        else:
            allowed_ua   = rp.can_fetch(user_agent, f"https://www.amazon.in{path}")
            allowed_star = rp.can_fetch("*", f"https://www.amazon.in{path}")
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
            platform="amazon",
            path=blocked_paths[0],
        )

    logger.info(
        "Amazon robots.txt check passed — all %d browser target paths allowed",
        len(TARGET_PATHS),
    )

    return {
        "fetched_at":    fetched_at,
        "robots_url":    ROBOTS_URL,
        "fetched_ok":    fetched_ok,
        "allowed":       True,
        "checked_paths": path_results,
    }
