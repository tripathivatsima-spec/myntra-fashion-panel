# Myntra — Compliance Notes

**Platform:** Myntra (myntra.com)
**Connector version:** 0.1.0
**Last ToS reviewed:** [REQUIRED — fill in date before first run]
**Reviewed by:** [REQUIRED]
**Researcher sign-off:** VT (2026-06-17) — approved conservative rate limiting approach

---

## Access Method

Browser automation (Playwright). No official public API available.

User-agent declared in `config/platforms/myntra.yaml`.

---

## robots.txt Status

Last fetched: **2026-06-17** (via `curl` with browser UA; file served successfully)
Source: https://www.myntra.com/robots.txt

### Global rule
```
User-agent: *
Allow: /
```
All paths are **allowed by default**. The file contains hundreds of Disallow entries, but every
one is a highly specific spam/NSFW/competitor query pattern. None of the target paths appear
in any Disallow rule.

### Target path audit (2026-06-17)

| Path | Rule matched | Status |
|---|---|---|
| `/` | `Allow: /` (global) | ✅ ALLOWED |
| `/tshirts` | No disallow match | ✅ ALLOWED |
| `/shirts` | No disallow match | ✅ ALLOWED |
| `/trousers` | No disallow match | ✅ ALLOWED |
| `/kurtas` | No disallow match | ✅ ALLOWED |

Notable disallow patterns (not affecting our targets):
- `*/name/` — product name sub-paths
- `*/filters*` — filter query strings
- `*/brand/*`, `*/designer/*` — brand/designer landing pages
- `*/premium/*` — premium section
- `/user/*` — user account pages
- `/zara/*` — specific brand page
- Hundreds of spam/NSFW query string patterns

**Conclusion:** robots.txt presents no barrier to the research scraper's target paths.
Re-validate before each monthly run (run `python3 -m scripts.check_compliance --platform myntra`).

---

## Terms of Service — Key Clauses

[REQUIRED — Read https://www.myntra.com/privacypolicy and the Terms of Use before first run.
Summarise clauses relevant to: automated access, data collection, commercial use restrictions.]

Clause references:
- Automated access: [fill in]
- Data scraping / crawling: [fill in]
- Data redistribution: [fill in]

---

## Risk Assessment

| Risk | Level | Mitigation |
|---|---|---|
| ToS automated access prohibition | Unknown — review required | Academic use; conservative rates; no commercial redistribution |
| IP blocking | Medium | Conservative rate limits; randomised delays |
| Page structure changes breaking parser | High (inevitable) | Parser versioning; HTML archive for replay |
| robots.txt path changes | Medium | Validated on every run startup |

---

## Rate Limit Configuration

Configured in `config/rate_limits.yaml`:
- Requests per minute: 6 (one per ~10 seconds)
- Minimum delay between requests: 10 seconds
- Jitter: ±20% randomised
- Backoff on 429/503: exponential, base 2x, max 5 retries

Do not override these values in connector code.

---

## Data Scope

Only publicly visible data collected:
- Product listing information visible to anonymous users
- No login, no account required
- No PII collected
- No prices behind paywalls or membership tiers

---

## Academic Use Statement

This data is collected for academic research on fashion e-commerce market dynamics in India.
The dataset will not be commercially redistributed. Collection is limited to publicly available
product information. If Myntra requests cessation of data collection, the connector will be
immediately disabled.

Contact: vatsima@socioven.com
