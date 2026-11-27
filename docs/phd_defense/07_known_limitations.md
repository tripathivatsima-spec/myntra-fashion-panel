# 07 — Known Limitations

## 1. Structural breaks in the panel

Three breaks affect comparability across the pilot and data-collection phases:

| Break | Waves affected | Implication |
|-------|---------------|-------------|
| `products_per_page` 20→50 | Waves 1–3 have undercounted ranking_position for pages 2–5 | Ranking comparisons between Waves 1–3 and Wave 4+ for ranks >20 are unreliable |
| `pages_to_capture` 5→10 | Ranks 251–500 only exist from Wave 5 | Cannot measure wave-over-wave change for products currently at ranks 251–500 |
| `badge_text` extraction | Waves 1–4 always NULL (wrong API key) | Bestseller badge time-series only available from Wave 5 onward |

**Mitigation**: The fixed data-collection phase starts at Wave 5 with a clean, consistent configuration. Pilot waves (1–4) can be used for context but are excluded from primary longitudinal analysis.

---

## 2. Observational identification challenge

This is a non-experimental design. Ranking position is both influenced by platform algorithm and correlated with product quality signals (ratings, reviews, price, availability). Isolating algorithmic self-preferencing from genuine quality-based ranking requires:
- Within-product fixed effects (removes time-invariant product heterogeneity)
- Instrumentation or discontinuity design for the pla_slot variable
- Conditioning on observed quality signals as controls

The dataset supports these strategies but cannot rule out unobserved time-varying confounders.

---

## 3. `pla_slot` is binary and platform-reported

`pla_slot` captures whether Myntra marks a product's slot as a PLA (Product Listing Ad) in its own JSON. Myntra could change this labelling convention without notice. The binary flag also does not distinguish:
- Paid self-promotion (Myntra pays itself)
- Algorithmic preference without payment
- PLA slots purchased by third-party brands

**Coverage note**: pla_slot is `FALSE` for all Waves 1–2 (backfilled, not live). Treat Wave 3+ as the reliable pla_slot series.

---

## 4. `sponsored_flag` is always FALSE on Myntra web

Myntra does not label sponsored listings in its web JSON (`window.__myx`). The `sponsored_flag` field is structurally zero across all waves. This is a limitation of the platform's disclosure practices, not a scraping error.

**Implication**: Paid advertising by third-party brands cannot be distinguished from organic results using this dataset alone.

---

## 5. Single platform, single country

The panel covers Myntra (India) only. Findings cannot be directly generalised to:
- Other Indian platforms (Amazon.in, Flipkart)
- Global fashion platforms (Zalando, ASOS, Amazon US)
- Non-fashion verticals

The Indian market context (high private-label presence, specific regulatory regime, Reliance Industries ownership of Myntra) is both the motivation and the boundary of the study.

---

## 6. Missing seller-level fields

Myntra does not expose seller count, seller ID, or buy-box competition in its web JSON. Fields `seller_count`, `seller_partner_id`, and `buy_box_seller` have very low or zero coverage. Fulfilment method (`platform_fulfilled` vs `seller_fulfilled`) is extractable but `buy_box_seller = "Myntra"` is only inferred, not directly confirmed.

---

## 7. `brand_taxonomy_tier` is manually classified

The five-tier PBT classification is applied manually after data collection. Manual classification:
- Has inter-rater reliability limitations (single coder)
- May not keep pace with real-world brand ownership changes (e.g., a regional brand acquired by Myntra mid-study would change tier)
- Currently only classifies brands present at Wave 5 onward; backfilling pilot waves requires manual pass

**Mitigation**: Classification rules and decision log maintained in `docs/phd_defense/brand_taxonomy_decisions.md` (to be created post-Wave 5).

---

## 8. Rate limiting and timing variation

The ~8–10 second delay between requests means a full tracking run takes 12–27 hours. During this window:
- Myntra may update product data (prices, ratings, availability)
- Different products within a single wave's snapshot were observed at different times of day
- Discovery and tracking run sequentially — ranking data is 12–27 hours older than detail data for the same wave

**Implication**: Within-wave `scrape_timestamp` variation should be controlled for in any analysis of daily or hourly patterns.

---

## 9. HTML archive completeness

Raw HTML is archived for reproducibility. However:
- Archive gaps may exist if the scraper was interrupted and restarted
- HTML reflects what Playwright rendered; Myntra's server-side rendering may vary with user agent, geolocation, or A/B test assignment
- HTML archive is large (~several GB per wave) and not committed to git

---

## 10. Single-query best-rank selection

When a product appears in multiple search queries (e.g., both `"women ethnic dresses"` and `"women kurtas"`), only the **best rank** is stored in `weekly_snapshots`. The query that produced that rank is recorded in `search_query`. This design:
- Correctly captures peak visibility (the most consumer-relevant ranking)
- Loses information about how many queries a product appeared in
- Makes `search_query` a function of which query happened to rank the product highest, not necessarily its primary category

**Mitigation**: The `applied_filters` JSONB field records the query context. Future analysis could reconstruct multi-query exposure from scraping logs.
