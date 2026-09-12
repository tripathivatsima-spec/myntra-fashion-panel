"""
scripts/check_compliance.py
-----------------------------
Fetches and audits robots.txt for all platforms. Prints a diff against the
last recorded state and updates docs/compliance/robots_txt_policy.md with
the current fetch timestamp.

This script never modifies connector code or aborts a run — it is an
audit tool only. Run it manually before each monthly collection cycle.

Usage:
    python -m scripts.check_compliance                  # all platforms
    python -m scripts.check_compliance --platform myntra
    python -m scripts.check_compliance --verbose

Exit codes:
    0  All target paths allowed on all checked platforms
    1  One or more target paths are disallowed (review required)
    2  One or more robots.txt files could not be fetched (review required)
"""

from __future__ import annotations

import argparse
import io
import sys
import urllib.robotparser
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

try:
    from rich.console import Console
    from rich.table import Table
    from rich import box
    _RICH = True
except ImportError:
    _RICH = False

ROOT = Path(__file__).resolve().parent.parent

# ---------------------------------------------------------------------------
# Platform definitions
# ---------------------------------------------------------------------------

PLATFORMS = {
    "myntra": {
        "robots_url":  "https://www.myntra.com/robots.txt",
        "base_url":    "https://www.myntra.com",
        "user_agent":  "FashionEcomResearchBot/1.0 (+mailto:vatsima@socioven.com; academic research; conservative rate limits)",
        "target_paths": [
            "/",
            "/tshirts",
            "/shirts",
            "/trousers",
            "/kurtas",
        ],
        "compliance_notes": ROOT / "connectors" / "myntra" / "COMPLIANCE_NOTES.md",
    },
    "amazon": {
        "robots_url":  "https://www.amazon.in/robots.txt",
        "base_url":    "https://www.amazon.in",
        "user_agent":  "FashionEcomResearchBot/1.0 (+mailto:vatsima@socioven.com; academic research; conservative rate limits)",
        "target_paths": [
            "/s",
        ],
        "note": "PA API calls bypass robots.txt — only browser-based ranking capture is checked here.",
        "compliance_notes": ROOT / "connectors" / "amazon" / "COMPLIANCE_NOTES.md",
    },
    "flipkart": {
        "robots_url":  "https://www.flipkart.com/robots.txt",
        "base_url":    "https://www.flipkart.com",
        "user_agent":  "FashionEcomResearchBot/1.0 (+mailto:vatsima@socioven.com; academic research; conservative rate limits)",
        "target_paths": [
            "/search",
            "/tshirts",
            "/shirts",
            "/trousers",
            "/kurtas",
        ],
        "compliance_notes": ROOT / "connectors" / "flipkart" / "COMPLIANCE_NOTES.md",
    },
}

POLICY_DOC = ROOT / "docs" / "compliance" / "robots_txt_policy.md"
FETCH_TIMEOUT_SECONDS = 15


# ---------------------------------------------------------------------------
# Core audit logic
# ---------------------------------------------------------------------------

def audit_platform(name: str, cfg: dict, verbose: bool = False) -> dict:
    """
    Fetch robots.txt for one platform and check all target paths.

    Returns:
        {
            "platform":      str,
            "robots_url":    str,
            "fetched_ok":    bool,
            "fetched_at":    str (ISO),
            "paths":         [{path, allowed_ua, allowed_star, allowed}],
            "all_allowed":   bool,
            "blocked_paths": [str],
            "note":          str | None,
        }
    """
    robots_url = cfg["robots_url"]
    base_url   = cfg["base_url"]
    user_agent = cfg["user_agent"]
    paths      = cfg["target_paths"]
    note       = cfg.get("note")

    rp = urllib.robotparser.RobotFileParser()
    rp.set_url(robots_url)

    fetched_ok = False
    try:
        req = urllib.request.Request(robots_url, headers={"User-Agent": user_agent})
        with urllib.request.urlopen(req, timeout=FETCH_TIMEOUT_SECONDS) as resp:
            content = resp.read().decode("utf-8", errors="replace")
        rp.parse(content.splitlines())
        fetched_ok = True
    except Exception as exc:
        if verbose:
            print(f"  [WARN] Could not fetch {robots_url}: {exc}")

    fetched_at = datetime.now(timezone.utc).isoformat()
    path_results = []

    for path in paths:
        full_url = f"{base_url}{path}"
        if not fetched_ok:
            allowed_ua = allowed_star = allowed = False
        else:
            allowed_ua   = rp.can_fetch(user_agent, full_url)
            allowed_star = rp.can_fetch("*", full_url)
            allowed      = allowed_ua and allowed_star

        path_results.append({
            "path":         path,
            "allowed_ua":   allowed_ua if fetched_ok else None,
            "allowed_star": allowed_star if fetched_ok else None,
            "allowed":      allowed,
        })

    blocked = [r["path"] for r in path_results if not r["allowed"]]

    return {
        "platform":      name,
        "robots_url":    robots_url,
        "fetched_ok":    fetched_ok,
        "fetched_at":    fetched_at,
        "paths":         path_results,
        "all_allowed":   len(blocked) == 0,
        "blocked_paths": blocked,
        "note":          note,
    }


# ---------------------------------------------------------------------------
# Output helpers
# ---------------------------------------------------------------------------

def _status_icon(ok: bool | None) -> str:
    if ok is None:
        return "?"
    return "✓" if ok else "✗"


def print_results_plain(results: list[dict]) -> None:
    for r in results:
        fetch_status = "OK" if r["fetched_ok"] else "FETCH FAILED"
        overall = "ALL ALLOWED" if r["all_allowed"] else f"BLOCKED: {r['blocked_paths']}"
        print(f"\n[{r['platform'].upper()}]  {r['robots_url']}")
        print(f"  Fetched : {r['fetched_at']}  ({fetch_status})")
        print(f"  Result  : {overall}")
        if r.get("note"):
            print(f"  Note    : {r['note']}")
        for p in r["paths"]:
            icon = _status_icon(p["allowed"])
            ua   = _status_icon(p["allowed_ua"])
            star = _status_icon(p["allowed_star"])
            print(f"    {icon}  {p['path']:<30}  ua={ua}  *={star}")


def print_results_rich(results: list[dict], console: "Console") -> None:
    for r in results:
        fetch_ok_str = "[green]OK[/green]" if r["fetched_ok"] else "[red]FETCH FAILED[/red]"
        overall_str  = "[green]ALL ALLOWED[/green]" if r["all_allowed"] else f"[red]BLOCKED: {r['blocked_paths']}[/red]"

        console.print(f"\n[bold]{r['platform'].upper()}[/bold]  [dim]{r['robots_url']}[/dim]")
        console.print(f"  Fetched : {r['fetched_at']}  ({fetch_ok_str})")
        console.print(f"  Result  : {overall_str}")
        if r.get("note"):
            console.print(f"  [yellow]Note[/yellow]    : {r['note']}")

        table = Table(box=box.SIMPLE, show_header=True, header_style="bold")
        table.add_column("Path", style="cyan")
        table.add_column("Researcher UA", justify="center")
        table.add_column("Wildcard (*)", justify="center")
        table.add_column("Access", justify="center")

        for p in r["paths"]:
            ua_str   = "[green]✓[/green]" if p["allowed_ua"]   else ("[red]✗[/red]" if p["allowed_ua"] is not None else "?")
            star_str = "[green]✓[/green]" if p["allowed_star"] else ("[red]✗[/red]" if p["allowed_star"] is not None else "?")
            ok_str   = "[green]ALLOWED[/green]" if p["allowed"] else "[red]BLOCKED[/red]"
            table.add_row(p["path"], ua_str, star_str, ok_str)

        console.print(table)


def update_policy_doc_timestamps(results: list[dict]) -> None:
    """
    Append a timestamped audit entry to robots_txt_policy.md.
    Does not overwrite existing content — appends to the bottom.
    """
    POLICY_DOC.parent.mkdir(parents=True, exist_ok=True)

    lines = [
        f"\n---\n",
        f"## Automated Audit — {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}\n\n",
        "| Platform | Fetched | Target Paths | Result |\n",
        "|---|---|---|---|\n",
    ]
    for r in results:
        fetch = "✓" if r["fetched_ok"] else "FAILED"
        paths = ", ".join(p["path"] for p in r["paths"])
        result_str = "All allowed" if r["all_allowed"] else f"BLOCKED: {', '.join(r['blocked_paths'])}"
        lines.append(f"| {r['platform']} | {fetch} | {paths} | {result_str} |\n")

    with POLICY_DOC.open("a", encoding="utf-8") as f:
        f.writelines(lines)

    print(f"\nAudit entry appended to: {POLICY_DOC.relative_to(ROOT)}")


# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(
        description="Audit robots.txt compliance for all scraping platforms.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument(
        "--platform",
        choices=list(PLATFORMS.keys()),
        help="Audit a single platform only (default: all)",
    )
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="Print extra detail (fetch errors, raw parser state)",
    )
    parser.add_argument(
        "--no-update-docs",
        action="store_true",
        help="Skip appending audit entry to docs/compliance/robots_txt_policy.md",
    )
    args = parser.parse_args()

    platforms_to_check = (
        {args.platform: PLATFORMS[args.platform]}
        if args.platform
        else PLATFORMS
    )

    results = []
    for name, cfg in platforms_to_check.items():
        print(f"Checking {name}...", end=" ", flush=True)
        r = audit_platform(name, cfg, verbose=args.verbose)
        results.append(r)
        status = "OK" if r["all_allowed"] else ("FETCH FAILED" if not r["fetched_ok"] else "BLOCKED")
        print(status)

    if _RICH:
        console = Console()
        print_results_rich(results, console)
    else:
        print_results_plain(results)

    if not args.no_update_docs:
        update_policy_doc_timestamps(results)

    # Exit code
    fetch_failures = [r for r in results if not r["fetched_ok"]]
    blocked        = [r for r in results if not r["all_allowed"]]

    if fetch_failures:
        print(f"\n⚠  {len(fetch_failures)} platform(s) could not be fetched. Manual review required.")
        sys.exit(2)
    if blocked:
        print(f"\n✗  {len(blocked)} platform(s) have blocked paths. Do not proceed without compliance review.")
        sys.exit(1)

    print(f"\n✓  All {len(results)} platform(s) passed robots.txt check.")
    sys.exit(0)


if __name__ == "__main__":
    main()
