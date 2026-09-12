# Flipkart — Compliance Notes

**Platform:** Flipkart (flipkart.com)
**Connector version:** 0.1.0
**Last ToS reviewed:** [REQUIRED — fill in date before first run]
**Reviewed by:** [REQUIRED]
**Researcher sign-off:** VT (2026-06-17) — approved conservative rate limiting approach

---

## Access Method

Browser automation (Playwright). Flipkart's public affiliate API was discontinued.
No official public API available for product data or search.

User-agent declared in `config/platforms/flipkart.yaml`.

---

## robots.txt Status

Last fetched: **2026-06-17** ✅ (via Playwright headless browser — curl/urllib blocked by reCAPTCHA; real browser succeeds)
Source: https://www.flipkart.com/robots.txt

### Full robots.txt (2026-06-17)

```
User-agent: Mediapartners-Google
Disallow:

User-agent: Adsbot-Google
Disallow:

User-agent: Googlebot-Image
Disallow:

# cart
User-agent: *
Disallow: /viewcart

# Something related to carousel and recommendation carousel
User-agent: *
Disallow: /dynamic/

# Permanent Link For Individual Review
User-agent: *
Disallow: /reviews/

# Affiliate Widget
User-agent: *
Disallow: /affiliateWidget/

# Social Connect Redirects
User-agent: *
Disallow: /sc/

# Product Seller Pages
User-agent: *
Disallow: /ps/

# Temporary Hack
User-agent: *
Disallow: /ph/search/

# Alliances Pages
User-agent: *
Disallow: /alliances/

# URL parameters blocking for SEO
User-agent: *
Disallow: /*?colorSelected=
Disallow: /*?layout=
Disallow: /*?primarySection=
Disallow: /*?sizeSelected=
Disallow: /*&colorSelected=
Disallow: /*&layout=
Disallow: /*&primarySection=
Disallow: /*&sizeSelected=
Disallow: *=facets*
Disallow: *sort=*
Disallow: */~cs-*
Disallow: */login?*
Disallow: */write-review/*
Disallow: */searchsuggestion*
Disallow: /search?
Disallow: /search-book?
Disallow: /search.php?
Disallow: *page=*
Disallow: *search.flipkart.com*
Disallow: */ratings-reviews-details-page
Disallow: */affiliate/displayWidget

# AMP Pages
User-agent: *
Disallow: /amp/

# Post Order Pages
User-agent: *
Disallow: /rv/orders/share
```

### Target path audit (2026-06-17)

| Path | Disallow rule matched | Status | Notes |
|---|---|---|---|
| `/tshirts` | None | ✅ ALLOWED | Category landing page — no disallow |
| `/shirts` | None | ✅ ALLOWED | Category landing page — no disallow |
| `/trousers` | None | ✅ ALLOWED | Category landing page — no disallow |
| `/kurtas` | None | ✅ ALLOWED | Category landing page — no disallow |
| `/search` (bare) | None | ✅ ALLOWED | Bare path not disallowed |
| `/search?q=...` | `Disallow: /search?` | ❌ DISALLOWED | Any `/search?` query string blocked |
| `/search?q=...&sort=...` | `Disallow: *sort=*` | ❌ DISALLOWED | Sort parameter blocked |
| `/search?q=...&page=2` | `Disallow: *page=*` | ❌ DISALLOWED | Pagination parameter blocked |

### ⚠️ COMPLIANCE FLAG — Search URL pattern blocked

The connector's search workflow uses URLs of the form:
`/search?q={query}&sort={sort_order}&page={page}`

This matches **three separate Disallow rules**: `/search?`, `*sort=*`, and `*page=*`.

**Category product listing pages** (`/tshirts`, `/shirts`, `/trousers`, `/kurtas`) are fully
allowed and may serve as an alternative discovery mechanism.

**Required researcher decision before first Flipkart run:**
- Option A: Use category listing pages (`/tshirts?sort=...`) instead of `/search?q=...`
  — verify whether `*sort=*` applies to these paths too
- Option B: Acknowledge robots.txt disallow and document the academic-use rationale
- Option C: Seek Flipkart academic data access via formal request

Update this note with the chosen approach before Phase 9 begins.

---

## Terms of Service — Key Clauses

[REQUIRED — Read https://www.flipkart.com/pages/privacypolicy and Terms of Use before first run.
Summarise clauses relevant to: automated access, data collection, commercial use restrictions.]

Clause references:
- Automated access: [fill in]
- Data scraping / crawling: [fill in]
- Data redistribution: [fill in]

---

## Product ID Identification

Flipkart uses multiple identifier types in URLs. The connector must extract the stable
parent Product ID (not variant-level item IDs). Verify this mapping during the smoke test.

URL pattern example: `flipkart.com/{category}/{product-slug}/p/{product_id}`
The `p/{product_id}` segment is the stable identifier.

---

## Risk Assessment

| Risk | Level | Mitigation |
|---|---|---|
| ToS automated access prohibition | Unknown — review required | Academic use; conservative rates; no commercial redistribution |
| IP blocking | Medium-High | Conservative rate limits; randomised delays |
| Product ID instability | Medium | Validate stability across two consecutive monthly runs |
| Page structure changes | High (inevitable) | Parser versioning; HTML archive for replay |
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

---

## Academic Use Statement

This data is collected for academic research on fashion e-commerce market dynamics in India.
The dataset will not be commercially redistributed. Collection is limited to publicly available
product information. If Flipkart requests cessation of data collection, the connector will be
immediately disabled.

Contact: vatsima@socioven.com
