# Amazon India — Compliance Notes

**Platform:** Amazon India (amazon.in)
**Connector version:** 0.1.0
**Last ToS reviewed:** [REQUIRED — fill in date before first run]
**Reviewed by:** [REQUIRED]
**Researcher sign-off:** VT (2026-06-17) — approved browser-based ranking capture

---

## Access Methods

**Primary:** Amazon Product Advertising API 5.0 (PA API)
- Covers: product name, brand, pricing, ratings, availability, fulfilment method, images
- Requires: Amazon Associate affiliate account (https://affiliate-program.amazon.in/)
- Does NOT cover: organic search ranking position

**Secondary (ranking capture only):** Browser automation (Playwright)
- Used exclusively to capture organic search ranking position
- All other fields sourced from PA API where possible
- Researcher has explicitly approved this approach (2026-06-17)

---

## PA API Setup Requirements

1. Register for Amazon Associates India: https://affiliate-program.amazon.in/
2. Apply for PA API access through the Associates dashboard
3. Store credentials in `.env` (never in code or config):
   ```
   AMAZON_PA_API_ACCESS_KEY=...
   AMAZON_PA_API_SECRET_KEY=...
   AMAZON_PA_API_PARTNER_TAG=...
   ```
4. PA API rate limit: 1 request/second (built-in; do not exceed)

---

## robots.txt Status

Run `python scripts/check_compliance.py --platform amazon` to fetch and display current robots.txt.

Last fetched: [pending]
Key note: Amazon's robots.txt is extensive. Validate `/s` (search) and `/dp/*` (product) paths
before running the browser-based ranking workflow.

---

## Terms of Service — Key Clauses

[REQUIRED — Read https://www.amazon.in/gp/help/customer/display.html?nodeId=201909000
and PA API ToS before first run.]

- Amazon Conditions of Use: [fill in automated access clause]
- PA API Operating Agreement: [fill in data usage clause]
- Key restriction: PA API data may not be stored beyond permitted retention windows

---

## Risk Assessment

| Risk | Level | Mitigation |
|---|---|---|
| PA API data retention limits | Medium | Review PA API Operating Agreement; document retention policy |
| Browser-based ranking: ToS conflict | Medium-High | Researcher-approved; conservative rates; academic use only |
| CAPTCHA / bot detection | High | Conservative delays; standard browser headers; no CAPTCHA bypass |
| PA API account suspension | Low-Medium | Comply fully with affiliate program rules |

---

## Rate Limit Configuration

**PA API:** Enforced by SDK — 1 request/second maximum.

**Browser (ranking only):**
Configured in `config/rate_limits.yaml`:
- Requests per minute: 4 (one per ~15 seconds)
- Minimum delay: 15 seconds
- Jitter: ±25% randomised
- Backoff on 429/503: exponential, base 2x, max 5 retries

---

## Data Scope

- Product data: sourced from PA API (within API terms)
- Ranking position: captured from public search results pages
- No PII collected; no account or login required for ranking capture
- PA API data used only for academic research

---

## Academic Use Statement

This data is collected for academic research on fashion e-commerce market dynamics in India.
PA API data is used in compliance with the Amazon Associates Operating Agreement.
Browser-based ranking data is limited to publicly visible organic search results.
No data will be commercially redistributed.

Contact: vatsima@socioven.com
