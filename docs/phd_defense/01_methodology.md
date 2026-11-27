# 01 — Data Collection Methodology

## 1. Research context

This dataset supports a PhD dissertation examining **platform self-preferencing** on Myntra, India's largest fashion e-commerce platform. The core research question: do platform-owned or platform-affiliated brands systematically receive superior search visibility relative to independent brands, controlling for product quality signals (ratings, reviews, price)?

The approach follows Jürgensmeier, Kinne & Skiera (2023) — using observational panel data on search rankings as the primary dependent variable, with platform promotion signals (`pla_slot`, `bestseller_badge`, `sponsored_flag`) as the key independent variables.

---

## 2. Platform choice

**Why Myntra:**
- Dominant in Indian fashion e-commerce (~60% market share in apparel)
- Has its own private labels (Roadster, HERE&NOW, Mast & Harbour etc.) alongside third-party brands
- Search results are algorithmic and not fully disclosed — creates scope for self-preferencing
- Web API embeds rich structured data (`window.__myx`) enabling systematic extraction

---

## 3. Observational design

**Type**: Platform-mediated observational panel  
**Method**: Non-participatory web scraping of public search results and product pages  
**Unit of observation**: Individual product listing × scrape week  
**Identification**: Within-product variation in ranking position and platform signals across weeks

The design captures:
1. **Search ranking** — where does each product appear across 10 pages of results?
2. **Platform promotion signals** — is the product in a PLA slot? Does it carry a badge?
3. **Product characteristics** — price, ratings, reviews, availability, fulfilment method
4. **Temporal dynamics** — how do these change week to week?

---

## 4. Scraping approach

### Phase 1 — Discovery (search results)
- 24 search queries across 4 categories × 3 genders run against Myntra's search API
- 10 pages per query × 50 products per page = up to 500 products per query
- Extracts: ranking position, price, badges, PLA slot, is_new_style
- JSON source: `window.__myx` embedded in each search results page
- New products are added to the panel; existing products get their ranking updated

### Phase 2 — Tracking (product detail pages)
- Every product in the panel (including those not found in search this week) is visited
- Extracts: ratings, reviews, available sizes/colours, delivery time, return policy, fulfilment
- JSON source: `window.__pdpData` embedded in each product page
- Products absent from search results still receive tracking visits — their absence is itself a data point

### Technical stack
- **Browser automation**: Playwright (headless Chromium) — required because Myntra is a React SPA
- **Data extraction**: JSON parsing from embedded `window.__myx` / `window.__pdpData`
- **Storage**: PostgreSQL (`weekly_snapshots` table, composite PK on product × date)
- **Rate limiting**: ~8–10 seconds between requests; robots.txt checked before every run
- **User agent**: `FashionEcomResearchBot/1.0 (+mailto:vatsima@socioven.com; academic research; conservative rate limits)`

---

## 5. Ethical considerations

- All data scraped is **publicly visible** — no authentication, no user data, no private APIs
- `robots.txt` is checked at the start of every run; all target paths are permitted
- Conservative rate limits applied — well below what a human browser session would generate
- Research user agent identifies the bot and provides contact information
- Data is used only for academic research, not commercial purposes

---

## 6. Pilot vs. data collection phases

| Phase | Waves | Dates | Cadence | Notes |
|-------|-------|-------|---------|-------|
| Pilot | 1–4 | Jun–Sep 2026 | Monthly | Schema development, parser fixes, infrastructure build |
| Data collection | 5+ | Nov 2026 – | Weekly (Fridays) | Final dataset; parser v0.4.0; 10 pages per query |

Wave 5 (2026-11-21) is the **first wave of the final data collection phase**.

---

## 7. Structural breaks

| Break | Date | Effect |
|-------|------|--------|
| `products_per_page` corrected 20→50 | Wave 4 (Sep 2026) | `ranking_position` for pages 2–5 was undercounted in Waves 1–3 |
| `pages_to_capture` increased 5→10 | Wave 5 (Nov 2026) | Positions 251–500 only exist from Wave 5 onward |
| `badge_text` extraction fixed | Wave 5 (Nov 2026) | Mobile API key used in Waves 1–4; web API key from Wave 5 |
| Monthly → weekly cadence | Wave 5 (Nov 2026) | 4 observations per month instead of 1 from Wave 5 onward |
