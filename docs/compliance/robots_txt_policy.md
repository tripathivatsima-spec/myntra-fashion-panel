# robots.txt Policy — Fashion E-Commerce Panel Pipeline

**Status:** Pending automated validation (run `scripts/check_compliance.py` to fetch current files)
**Last manually reviewed:** 2026-06-17
**Researcher sign-off:** VT

---

## Policy

Before any scraping run, `connectors/{platform}/robots_check.py` fetches and parses the platform's
`robots.txt`. If any target path is disallowed for `*` or for common bot user-agents, the connector
raises `RobotsDisallowedError` and aborts. The run is logged as `failed` in `scraping_logs`.

The research scraper uses the user-agent string:
```
FashionEcomResearchBot/1.0 (+mailto:vatsima@socioven.com; academic research; conservative rate limits)
```

This user-agent is declared in `config/platforms/{platform}.yaml` and must be kept consistent
with the contact email in this document.

---

## Per-Platform Findings

### Myntra (myntra.com)

**robots.txt last fetched:** 2026-06-17 ✅ (file served successfully)
**Global rule:** `User-agent: * / Allow: /` — all paths allowed by default

| Path | Status | Notes |
|---|---|---|
| `/tshirts` | ✅ **ALLOWED** | No disallow match |
| `/shirts` | ✅ **ALLOWED** | No disallow match |
| `/trousers` | ✅ **ALLOWED** | No disallow match |
| `/kurtas` | ✅ **ALLOWED** | No disallow match |
| `/` (search results) | ✅ **ALLOWED** | Covered by global `Allow: /` |

Notable disallows (not affecting targets): `*/name/`, `*/filters*`, `*/brand/*`, `*/designer/*`,
`*/premium/*`, `/user/*`, `/zara/*`, and ~400 spam/NSFW query patterns.

**Access method:** Playwright (browser automation)
**Compliance rationale:** robots.txt permits target paths. Conservative rate limiting applied. Academic use; no commercial redistribution.
**ToS last reviewed:** [REQUIRED — fill in before first run]
**Key ToS clauses to review:** Section on automated access / scraping / data extraction.

---

### Amazon India (amazon.in)

**robots.txt last fetched:** 2026-06-17 ✅ (file served successfully)

| Path | Status | Notes |
|---|---|---|
| `/s` (search) | ✅ **ALLOWED** | Both wildcard `*` and researcher UA allowed |
| `/dp/*` (product) | Not checked — PA API used | PA API is authorised access; robots.txt irrelevant |

**Primary access method:** Product Advertising API (PA API 5.0)
**Fallback for ranking only:** Playwright-based search capture on `/s` (confirmed allowed by robots.txt)
**Compliance rationale:** PA API preferred for product data. `/s` is permitted by robots.txt for browser ranking capture. Conservative rate limits enforced. Academic use.
**PA API affiliate account required:** Yes — register at https://affiliate-program.amazon.in/
**ToS last reviewed:** [REQUIRED — fill in before first run]

---

### Flipkart (flipkart.com)

**robots.txt last fetched:** 2026-06-17 ✅ (via Playwright — curl/urllib blocked by reCAPTCHA; real browser succeeds)

| Path | Status | Rule matched | Notes |
|---|---|---|---|
| `/tshirts` | ✅ **ALLOWED** | None | Category pages not restricted |
| `/shirts` | ✅ **ALLOWED** | None | Category pages not restricted |
| `/trousers` | ✅ **ALLOWED** | None | Category pages not restricted |
| `/kurtas` | ✅ **ALLOWED** | None | Category pages not restricted |
| `/search?q=...` | ❌ **DISALLOWED** | `Disallow: /search?` | Any search query string blocked |
| `/search?...&sort=...` | ❌ **DISALLOWED** | `Disallow: *sort=*` | Sort parameter blocked |
| `/search?...&page=N` | ❌ **DISALLOWED** | `Disallow: *page=*` | Pagination blocked |

**⚠️ COMPLIANCE FLAG:** The connector's planned search URL pattern (`/search?q=...&sort=...&page=N`)
matches three Disallow rules. Category listing pages (`/tshirts`, `/shirts`, etc.) are fully allowed
and may be used as an alternative discovery mechanism.

**Researcher decision required before Phase 9 (Flipkart connector):**
- Option A: Use category listing pages instead of `/search?` — verify `*sort=*` scope
- Option B: Document academic-use rationale for robots.txt override
- Option C: Request formal academic data access from Flipkart

**Access method:** Playwright (browser automation)
**Compliance rationale:** Category pages allowed. Search URL pattern blocked — decision pending (see above).
**ToS last reviewed:** [REQUIRED — fill in before first run]

---

## Rate Limit Defaults

Defined in `config/rate_limits.yaml`. Never override in connector code.

| Platform | Requests/minute | Min delay between requests | Backoff base |
|---|---|---|---|
| Myntra | 6 | 10s | 2x |
| Amazon (browser) | 4 | 15s | 2x |
| Flipkart | 6 | 10s | 2x |

These are conservative starting points. Increase delays if any 429 or 503 responses are observed.

---

## Required Actions Before First Run

- [ ] Manually read Myntra ToS and record key clauses below
- [ ] Manually read Amazon ToS (PA API agreement + website ToS) and record key clauses
- [ ] Manually read Flipkart ToS and record key clauses
- [ ] Register for Amazon PA API affiliate account
- [ ] Run `scripts/check_compliance.py` to fetch current robots.txt for all platforms
- [ ] Record findings in each platform's `COMPLIANCE_NOTES.md`

---

## Academic Data Access Alternatives

If ToS review reveals unacceptable restrictions, consider:

1. **Myntra / Flipkart:** Contact platform research/partnerships teams with a formal academic data
   access request. Include IRB approval if applicable.
2. **Amazon:** PA API covers most product fields; negotiate directly with Amazon for academic
   researcher access if needed.
3. **Third-party data providers:** SimilarWeb, DataForSEO, or Bright Data Academic Programme
   may provide compliant panel data for Indian e-commerce.

---
## Automated Audit — 2026-06-17 13:58 UTC

| Platform | Fetched | Target Paths | Result |
|---|---|---|---|
| myntra | FAILED | /, /tshirts, /shirts, /trousers, /kurtas | BLOCKED: /, /tshirts, /shirts, /trousers, /kurtas |
| amazon | FAILED | /s | BLOCKED: /s |
| flipkart | FAILED | /search, /tshirts, /shirts, /trousers, /kurtas | BLOCKED: /search, /tshirts, /shirts, /trousers, /kurtas |

---
## Automated Audit — 2026-06-17 14:31 UTC

| Platform | Fetched | Target Paths | Result |
|---|---|---|---|
| myntra | FAILED | /, /tshirts, /shirts, /trousers, /kurtas | BLOCKED: /, /tshirts, /shirts, /trousers, /kurtas |
| amazon | FAILED | /s | BLOCKED: /s |
| flipkart | FAILED | /search, /tshirts, /shirts, /trousers, /kurtas | BLOCKED: /search, /tshirts, /shirts, /trousers, /kurtas |

---
## Automated Audit — 2026-06-17 14:32 UTC

| Platform | Fetched | Target Paths | Result |
|---|---|---|---|
| myntra | FAILED | /, /tshirts, /shirts, /trousers, /kurtas | BLOCKED: /, /tshirts, /shirts, /trousers, /kurtas |
| amazon | ✓ | /s | All allowed |
| flipkart | FAILED | /search, /tshirts, /shirts, /trousers, /kurtas | BLOCKED: /search, /tshirts, /shirts, /trousers, /kurtas |
