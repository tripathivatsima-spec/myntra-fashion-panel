"""
connectors/myntra/parser.py
-----------------------------
Pure-function HTML parser for Myntra search results and product pages.

Design rules:
  - No I/O, no network, no Playwright. Input: raw HTML string. Output: dict.
  - Every field extraction is wrapped in a try/except. A broken selector
    returns None for that field, never crashes the whole parse.
  - All selectors are defined as module-level constants at the top.
    When Myntra changes markup, update the constants and bump PARSER_VERSION.
  - Price strings are normalised to float (INR). "Rs. 1,299" → 1299.0.
  - Style ID is extracted from the product URL path, not from page text.

IMPORTANT — before first live run:
  1. Load one real Myntra search results page in a browser.
  2. Inspect the HTML and verify the CSS selectors below match the live markup.
  3. Do the same for a product detail page.
  4. Update any selectors that don't match and bump PARSER_VERSION.
  5. Save a copy of the verified HTML as tests/fixtures/myntra_*.html.
"""

from __future__ import annotations

import json
import logging
import re
from typing import Any

from bs4 import BeautifulSoup, Tag

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Parser version — bump whenever any selector or extraction logic changes
# ---------------------------------------------------------------------------
PARSER_VERSION = "0.4.1"  # delivery_time/return_policy from serviceability.descriptors + returnPeriod

# ---------------------------------------------------------------------------
# CSS selectors — all platform-specific markup lives here
# Update these when Myntra changes their HTML structure.
# ---------------------------------------------------------------------------

# Search results page
_S_PRODUCT_LIST    = "li.product-base"
_S_PRODUCT_LINK    = "a.product-base"
_S_BRAND           = "h3.product-brand"
_S_PRODUCT_NAME    = "h3.product-productMetaInfo"
_S_DISC_PRICE      = "span.product-discountedPrice"
_S_ORIG_PRICE      = "span.product-strike"
_S_DISC_PCT        = "span.product-discountPercentage"
_S_RATING          = "div.product-ratingsContainer span"
_S_RATING_COUNT    = "span.product-ratingsCount"
_S_SPONSORED       = "span.product-injectedAd"

# Product detail page
_P_NAME            = "h1.pdp-name"
_P_DISC_PRICE      = "span.pdp-price strong"
_P_ORIG_PRICE      = "span.pdp-mrp s"
_P_DISC_PCT        = "span.pdp-discount"
_P_RATING          = "div.index-overallRating span"
_P_RATING_COUNT    = "div.index-ratingsCount"
_P_REVIEW_COUNT    = "a.ugc-count"
_P_SIZES           = "div.size-buttons-buttonContainer button"
_P_SIZE_OOS        = "div.size-buttons-buttonContainer button.size-buttons-size-disabled"
_P_COLORS          = "div.pdp-sizeGuide-section a"       # colour swatches
_P_DELIVERY        = "div.pdp-servicability-mainMessage"
_P_RETURN          = "div.return-revamp-container p"
_P_ASSURED         = "span.pdp-tag-label"                # 'Myntra Assured'
_P_IMAGES          = "div.image-grid-imageContainer img"
_P_DETAILS_TABLE   = "div.pdp-productDescriptorContainer p"
_P_SELLER          = "div.seller-name-container a"

# Style ID extraction — numeric segment before /buy in Myntra product URLs
_STYLE_ID_RE = re.compile(r"/(\d+)/buy", re.IGNORECASE)
_STYLE_ID_FALLBACK_RE = re.compile(r"/(\d+)/?$")


# ---------------------------------------------------------------------------
# Public entry points
# ---------------------------------------------------------------------------

def parse_search_results(
    html: str,
    query: str,
    sort_order: str,
    applied_filters: dict[str, Any],
    page: int,
    products_per_page: int,
) -> list[dict[str, Any]]:
    """
    Parse a Myntra search results page.

    Myntra embeds SSR product data as JSON in window.__myx. This parser
    extracts from that JSON directly. Falls back to CSS selectors if not found.

    Returns:
        List of dicts, one per product found on the page.
        Returns empty list (never raises) on parse failure.
    """
    # Primary path: extract from window.__myx JSON (SSR embedded data)
    products_json = _extract_myx_products(html)
    if products_json is not None:
        results = []
        for position_on_page, p in enumerate(products_json, start=1):
            try:
                result = _parse_myx_product(
                    p=p,
                    position_on_page=position_on_page,
                    page=page,
                    products_per_page=products_per_page,
                    query=query,
                    sort_order=sort_order,
                    applied_filters=applied_filters,
                )
                if result is not None:
                    results.append(result)
            except Exception as exc:
                logger.warning(
                    "parse_search_results: failed to parse JSON product at position %d: %s",
                    position_on_page, exc,
                )
        logger.info(
            "parse_search_results: parsed %d/%d products from JSON (page=%d, query=%r)",
            len(results), len(products_json), page, query,
        )
        return results

    # Fallback: CSS selectors (legacy / testing path)
    soup = BeautifulSoup(html, "lxml")
    cards = soup.select(_S_PRODUCT_LIST)

    if not cards:
        logger.warning(
            "parse_search_results: no product cards found (selector=%r). "
            "Page may not have loaded or selector needs updating. "
            "parser_version=%s",
            _S_PRODUCT_LIST, PARSER_VERSION,
        )
        return []

    results = []
    for position_on_page, card in enumerate(cards, start=1):
        try:
            result = _parse_search_card(
                card=card,
                position_on_page=position_on_page,
                page=page,
                products_per_page=products_per_page,
                query=query,
                sort_order=sort_order,
                applied_filters=applied_filters,
            )
            if result is not None:
                results.append(result)
        except Exception as exc:
            logger.warning(
                "parse_search_results: failed to parse card at position %d: %s",
                position_on_page, exc,
            )

    logger.info(
        "parse_search_results: parsed %d/%d cards (page=%d, query=%r)",
        len(results), len(cards), page, query,
    )
    return results


def parse_product_page(html: str) -> dict[str, Any]:
    """
    Parse a Myntra product detail page.

    Myntra product pages are client-side rendered — the visible DOM is empty
    when fetched with curl_cffi. All product data is embedded as SSR JSON in
    window.__myx = {"pdpData": {...}}. This parser extracts from that blob.
    Falls back to CSS selectors if the JSON is absent (legacy/testing path).

    Args:
        html: Raw HTML string of the product detail page.

    Returns:
        Dict mapping to ProductSnapshot + VariantSnapshot fields.
        Missing fields are None — never raises on individual field failure.
    """
    # Primary path: extract from window.__myx pdpData JSON
    pdp = _extract_pdp_data(html)
    if pdp is not None:
        return _parse_pdp_json(pdp)

    # Fallback: CSS selectors (kept for fixture-based tests)
    logger.warning(
        "parse_product_page: pdpData JSON not found — falling back to CSS selectors. "
        "parser_version=%s", PARSER_VERSION,
    )
    return _parse_product_page_css(html)


def _extract_pdp_data(html: str) -> dict[str, Any] | None:
    """Extract the pdpData dict from window.__myx SSR JSON blob."""
    try:
        m = re.search(r'window\.__myx\s*=\s*(\{)', html)
        if not m:
            return None
        start = m.start(1)
        raw = html[start:]
        depth = 0
        end = 0
        for i, ch in enumerate(raw):
            if ch == '{':
                depth += 1
            elif ch == '}':
                depth -= 1
                if depth == 0:
                    end = i + 1
                    break
        if not end:
            return None
        data = json.loads(raw[:end])
        pdp = data.get("pdpData")
        return pdp if isinstance(pdp, dict) else None
    except Exception as exc:
        logger.debug("_extract_pdp_data failed: %s", exc)
        return None


def _parse_pdp_json(pdp: dict[str, Any]) -> dict[str, Any]:
    """Build the result dict from the pdpData JSON object."""
    result: dict[str, Any] = {}

    # --- Identity ---
    result["product_name"] = pdp.get("name")
    brand_raw = pdp.get("brand")
    result["brand"] = brand_raw.get("name") if isinstance(brand_raw, dict) else brand_raw

    # --- Pricing ---
    price_block = pdp.get("price") or {}
    result["original_price"]    = float(pdp["mrp"]) if pdp.get("mrp") else price_block.get("mrp")
    result["discounted_price"]  = float(price_block["discounted"]) if price_block.get("discounted") else result["original_price"]
    mrp = result["original_price"]
    disc = result["discounted_price"]
    if mrp and disc and mrp > 0:
        result["discount_percentage"] = round((mrp - disc) / mrp * 100, 2)
    else:
        result["discount_percentage"] = 0.0

    # --- Ratings ---
    ratings = pdp.get("ratings") or {}
    avg = ratings.get("averageRating")
    result["average_rating"] = round(float(avg), 2) if avg is not None else None
    result["rating_count"]   = ratings.get("totalCount")  # 0 = confirmed zero; None = not extracted
    review_info = ratings.get("reviewInfo") or {}
    _rc = review_info.get("reviewsCount")
    result["review_count"] = int(_rc) if _rc is not None else None  # 0 = confirmed zero; None = not extracted

    # --- Sizes / availability ---
    sizes_raw = pdp.get("sizes") or []
    all_sizes      = [s["label"] for s in sizes_raw if s.get("label")]
    in_stock_sizes = [s["label"] for s in sizes_raw if s.get("label") and s.get("available")]
    oos_sizes      = [s["label"] for s in sizes_raw if s.get("label") and not s.get("available")]

    result["available_sizes"]           = in_stock_sizes if in_stock_sizes else None
    result["available_sizes_count"]     = len(all_sizes)   # 0 = extracted, no sizes listed
    result["out_of_stock_variants"]     = [{"size": s} for s in oos_sizes]
    result["out_of_stock_sizes_count"]  = len(oos_sizes)   # 0 = extracted, none OOS

    if all_sizes and len(oos_sizes) == len(all_sizes):
        result["stock_status"] = "out_of_stock"
    else:
        result["stock_status"] = "in_stock"

    # --- Colours ---
    colours_raw = pdp.get("colours") or []
    colour_labels = [c["label"] for c in colours_raw if c.get("label")]
    result["available_colours"]         = colour_labels if colour_labels else None
    result["available_colours_count"]   = len(colour_labels)  # 0 = extracted, single-colour product

    # --- Images ---
    media = pdp.get("media") or {}
    images = media.get("images") or media.get("albums") or []
    result["image_count"] = len(images)  # 0 = extracted, no images found

    # --- Fulfilment & seller ---
    sellers = pdp.get("sellers") or []
    selected_seller = pdp.get("selectedSeller") or {}
    buy_button_order = pdp.get("buyButtonSellerOrder") or []

    # seller_partner_id: buy-button winner from product page (mirrors search-result field)
    if buy_button_order:
        result["seller_partner_id"] = buy_button_order[0].get("sellerPartnerId")
    elif selected_seller:
        result["seller_partner_id"] = selected_seller.get("sellerPartnerId")
    else:
        result["seller_partner_id"] = None

    if sellers or selected_seller:
        is_assured = any(
            s.get("assured") or s.get("myntraAssured")
            for s in (sellers if isinstance(sellers, list) else [sellers])
        ) or selected_seller.get("assured") or selected_seller.get("myntraAssured")
        result["fulfilment_method"] = "platform_fulfilled" if is_assured else "seller_fulfilled"
    else:
        result["fulfilment_method"] = "unknown"

    result["buy_box_seller"] = selected_seller.get("sellerName") if selected_seller else None
    result["seller_count"]   = len(sellers) if isinstance(sellers, list) else 1

    # --- Logistics (from serviceability block) ---
    # serviceability = {"returnPeriod": 14, "descriptors": ["Easy 14 days returns and exchanges", ...]}
    # Myntra does not embed a delivery ETA in static page JSON (it is pincode-dynamic).
    serviceability = pdp.get("serviceability") or {}
    descriptors = serviceability.get("descriptors") or []
    result["delivery_time"] = None  # Not in static page JSON — pincode-dependent, loaded via API

    # return_policy: full descriptor string; fallback to "N days" from returnPeriod int
    return_desc = next((d for d in descriptors if "return" in d.lower() or "exchang" in d.lower()), None)
    if not return_desc and serviceability.get("returnPeriod"):
        return_desc = f"{serviceability['returnPeriod']} days"
    result["return_policy"] = return_desc

    # --- Details ---
    result["country_of_origin"] = pdp.get("countryOfOrigin")
    # Fabric from articleAttributes or productDetails
    article_attrs = pdp.get("articleAttributes") or {}
    result["fabric_composition"] = article_attrs.get("Fabric") or article_attrs.get("fabric")

    # --- Badges (not on product pages) ---
    result["sponsored_flag"]   = False
    result["bestseller_badge"] = False

    logger.debug(
        "parse_product_page(json): name=%r price=%s rating=%s sizes=%s colours=%s",
        result.get("product_name"), result.get("discounted_price"),
        result.get("average_rating"), result.get("available_sizes_count"),
        result.get("available_colours_count"),
    )
    return result


def _parse_product_page_css(html: str) -> dict[str, Any]:
    """CSS-selector fallback for parse_product_page (legacy/testing path)."""
    soup = BeautifulSoup(html, "lxml")
    result: dict[str, Any] = {}

    result["discounted_price"] = _extract_price(soup, _P_DISC_PRICE)
    result["original_price"]   = _extract_price(soup, _P_ORIG_PRICE)
    result["discount_percentage"] = _extract_discount_pct(soup, _P_DISC_PCT)
    result["product_name"] = _text(soup, _P_NAME)
    result["brand"]        = _extract_brand_from_name(result["product_name"])
    result["average_rating"] = _extract_rating(soup, _P_RATING)
    result["rating_count"]   = _extract_count(soup, _P_RATING_COUNT)
    result["review_count"]   = _extract_review_count(soup, _P_REVIEW_COUNT)

    sizes, oos_sizes = _extract_sizes(soup)
    colors           = _extract_colors(soup)
    result["available_sizes"]           = sizes
    result["available_sizes_count"]     = len(sizes) if sizes is not None else None
    result["available_colours"]         = colors
    result["available_colours_count"]   = len(colors) if colors is not None else None
    result["out_of_stock_sizes_count"]  = len(oos_sizes) if oos_sizes is not None else None
    result["out_of_stock_variants"]     = [{"size": s} for s in oos_sizes] if oos_sizes else []
    result["stock_status"] = "out_of_stock" if (
        sizes and oos_sizes and len(sizes) > 0 and len(oos_sizes) == len(sizes)
    ) else "in_stock"

    result["delivery_time"]  = _text(soup, _P_DELIVERY)
    result["return_policy"]  = _text(soup, _P_RETURN)
    result["fulfilment_method"] = _extract_fulfilment(soup)
    result["buy_box_seller"]    = _extract_seller(soup, result["fulfilment_method"])
    result["sponsored_flag"]   = False
    result["bestseller_badge"] = False
    result["image_count"]         = _count_elements(soup, _P_IMAGES)
    result["fabric_composition"]  = _extract_product_detail(soup, "fabric")
    result["country_of_origin"]   = _extract_product_detail(soup, "country of origin")
    result["seller_count"] = 1
    return result


# ---------------------------------------------------------------------------
# Style ID extraction (used by connector, exported here for testability)
# ---------------------------------------------------------------------------

def extract_style_id(href: str) -> str | None:
    """
    Extract Myntra Style ID from a product URL path or href.

    Examples:
        "/tshirts/levis/levis-slim-fit/12345678/buy" → "12345678"
        "https://www.myntra.com/shirts/brand/name/87654321/buy" → "87654321"
        "/kurtas/brand/name/11223344" → "11223344"

    Returns:
        Style ID string, or None if not found.
    """
    match = _STYLE_ID_RE.search(href)
    if match:
        return match.group(1)
    match = _STYLE_ID_FALLBACK_RE.search(href.rstrip("/"))
    return match.group(1) if match else None


# ---------------------------------------------------------------------------
# Internal helpers — window.__myx JSON extraction (primary path)
# ---------------------------------------------------------------------------

def _extract_myx_products(html: str) -> list[dict[str, Any]] | None:
    """
    Extract product list from Myntra's SSR JSON blob (window.__myx).
    Returns list of raw product dicts, or None if not found.
    """
    try:
        m = re.search(r'window\.__myx\s*=\s*(\{)', html)
        if not m:
            return None
        start = m.start(1)
        raw = html[start:]
        # Walk braces to find end of JSON object
        depth = 0
        end = 0
        for i, ch in enumerate(raw):
            if ch == '{':
                depth += 1
            elif ch == '}':
                depth -= 1
                if depth == 0:
                    end = i + 1
                    break
        if not end:
            return None
        data = json.loads(raw[:end])
        products = (
            data.get("searchData", {})
                .get("results", {})
                .get("products", [])
        )
        return products if isinstance(products, list) else None
    except Exception as exc:
        logger.debug("_extract_myx_products failed: %s", exc)
        return None


def _parse_myx_product(
    p: dict[str, Any],
    position_on_page: int,
    page: int,
    products_per_page: int,
    query: str,
    sort_order: str,
    applied_filters: dict[str, Any],
) -> dict[str, Any] | None:
    """Parse one product dict from window.__myx JSON into SearchResult format."""
    style_id = str(p.get("productId", "")).strip()
    if not style_id:
        return None

    landing = p.get("landingPageUrl", "")
    product_url = (
        f"https://www.myntra.com{landing}"
        if landing.startswith("/") else landing
    )

    mrp = p.get("mrp")
    price = p.get("price")

    # Myntra's `discount` field is a rupee amount, not a percentage — derive pct ourselves.
    if mrp and price and float(mrp) > 0:
        disc_pct = round((float(mrp) - float(price)) / float(mrp) * 100, 2)
    else:
        disc_pct = None

    ranking_position = (page - 1) * products_per_page + position_on_page

    # --- Ratings (available in search results JSON) ---
    raw_rating = p.get("rating")
    avg_rating = float(raw_rating) if raw_rating is not None else None
    if avg_rating is not None and not (0 <= avg_rating <= 5):
        avg_rating = None

    raw_rc = p.get("ratingCount")
    rating_count = int(raw_rc) if raw_rc is not None else None

    # --- Badge (Trending / Bestseller / New) ---
    # Web API surfaces badges inside styleTagEntry.tagGroups.selection.tagInfos[].name.
    # Mobile API (not used here) uses a flat "badgeText" key — kept as fallback.
    _style_tag   = p.get("styleTagEntry") or {}
    _tag_groups  = _style_tag.get("tagGroups") or {}
    _sel_infos   = (_tag_groups.get("selection") or {}).get("tagInfos") or []
    _sys_attrs   = p.get("systemAttributes") or []
    # systemAttributes can be a list of dicts or a list of lists
    _sys_vals = []
    for item in _sys_attrs:
        if isinstance(item, dict) and item.get("value"):
            _sys_vals.append(item["value"])
        elif isinstance(item, list):
            _sys_vals += [x.get("value", "") for x in item if isinstance(x, dict) and x.get("value")]
    badge_text = (
        next((t["name"] for t in _sel_infos if t.get("name")), None)
        or next((v for v in _sys_vals if v and v not in ("True", "False", "")), None)
        or p.get("badgeText") or p.get("badge")
        or None
    )
    bestseller_badge = bool(badge_text and "bestseller" in str(badge_text).lower())

    # --- Fulfilment ---
    if p.get("myntraAssured") or p.get("assured"):
        fulfilment_method = "platform_fulfilled"
    else:
        fulfilment_method = "unknown"

    # --- Colour & listing metadata ---
    primary_colour = p.get("primaryColour") or p.get("colour") or None
    catalogue_date = p.get("catalogDate") or p.get("catalogueDate") or None
    is_new_style   = bool(p.get("isNewStyle") or p.get("newStyle"))

    # Buy-button winner seller ID from search results
    raw_seller = p.get("buyButtonWinnerSellerPartnerId")
    buy_button_seller_partner_id = int(raw_seller) if raw_seller is not None else None

    # --- Sponsorship / slot promotion ---
    # sponsored_flag: True only for genuine paid PLAs (isPLA=True or non-empty adId).
    # Live investigation (2026-09): isPLA is always False even for slot-promoted products;
    # adId is always "". Keep the check in place for future PLAs.
    ad_id = p.get("adId") or ""
    sponsored_flag = bool(p.get("isPLA")) or bool(ad_id)

    # pla_slot: True when Myntra places this product in a "PLA slot" (sponsored position),
    # regardless of whether the placement is paid. Observed: ~16/50 products per page.
    # These slots frequently feature Myntra private-label brands (Anouk, HERE&NOW, Roadster).
    # Distinct from sponsored_flag — captures algorithmic slot allocation, not paid status.
    meta = p.get("productMetaData") or {}
    pla_slot = bool(meta.get("plaSlot"))

    return {
        "platform_product_id":              style_id,
        "product_name":                     p.get("productName"),
        "brand":                            p.get("brand"),
        "ranking_position":                 ranking_position,
        "page_number":                      page,
        "position_on_page":                 position_on_page,
        "search_query":                     query,
        "sort_order":                       sort_order,
        "applied_filters":                  applied_filters,
        "original_price":                   float(mrp) if mrp is not None else None,
        "discounted_price":                 float(price) if price is not None else None,
        "discount_percentage":              disc_pct,
        "sponsored_flag":                   sponsored_flag,
        "pla_slot":                         pla_slot,
        "bestseller_badge":                 bestseller_badge,
        "badge_text":                       badge_text,
        "average_rating":                   avg_rating,
        "rating_count":                     rating_count,
        "fulfilment_method":                fulfilment_method,
        "primary_colour":                   primary_colour,
        "catalogue_date":                   catalogue_date,
        "is_new_style":                     is_new_style,
        "product_url":                      product_url,
        "seller_partner_id":                buy_button_seller_partner_id,
    }


# ---------------------------------------------------------------------------
# Internal helpers — search results (CSS fallback)
# ---------------------------------------------------------------------------

def _parse_search_card(
    card: Tag,
    position_on_page: int,
    page: int,
    products_per_page: int,
    query: str,
    sort_order: str,
    applied_filters: dict[str, Any],
) -> dict[str, Any] | None:
    """Parse one product card from search results. Returns None if Style ID missing."""

    # Style ID is mandatory — skip card if we can't extract it
    link_tag = card.select_one(_S_PRODUCT_LINK)
    href = link_tag.get("href", "") if link_tag else ""
    style_id = extract_style_id(str(href))
    if not style_id:
        logger.debug("Skipping card — could not extract style_id from href=%r", href)
        return None

    ranking_position = (page - 1) * products_per_page + position_on_page

    return {
        "platform_product_id":  style_id,
        "product_name":         _text(card, _S_PRODUCT_NAME),
        "brand":                _text(card, _S_BRAND),
        "ranking_position":     ranking_position,
        "page_number":          page,
        "position_on_page":     position_on_page,
        "search_query":         query,
        "sort_order":           sort_order,
        "applied_filters":      applied_filters,
        "original_price":       _extract_price(card, _S_ORIG_PRICE),
        "discounted_price":     _extract_price(card, _S_DISC_PRICE),
        "discount_percentage":  _extract_discount_pct(card, _S_DISC_PCT),
        "sponsored_flag":       card.select_one(_S_SPONSORED) is not None,
        "bestseller_badge":     False,
        "product_url":          f"https://www.myntra.com{href}" if href.startswith("/") else href,
    }


# ---------------------------------------------------------------------------
# Internal helpers — field extractors
# ---------------------------------------------------------------------------

def _text(soup: BeautifulSoup | Tag, selector: str) -> str | None:
    """Return stripped text of the first matching element, or None."""
    try:
        el = soup.select_one(selector)
        return el.get_text(strip=True) if el else None
    except Exception:
        return None


def _count_elements(soup: BeautifulSoup | Tag, selector: str) -> int | None:
    """Count matching elements."""
    try:
        return len(soup.select(selector)) or None
    except Exception:
        return None


def _extract_price(soup: BeautifulSoup | Tag, selector: str) -> float | None:
    """Extract a price as float from a text like 'Rs. 1,299' or '₹1299'."""
    try:
        el = soup.select_one(selector)
        if not el:
            return None
        raw = el.get_text(strip=True)
        return _parse_inr(raw)
    except Exception:
        return None


def _parse_inr(text: str) -> float | None:
    """Convert 'Rs. 1,299' / '₹1,299' / '1299' to float.

    Strategy:
      1. Strip currency prefix (Rs., ₹, INR, etc.) and commas.
      2. Extract the first sequence of digits (with optional single decimal point).
    This avoids the "Rs. 599" → ".599" pitfall where the period in "Rs. "
    is mistakenly treated as a decimal separator.
    """
    try:
        if not text or not text.strip():
            return None
        # Remove currency symbols, commas, whitespace
        cleaned = re.sub(r"[Rs\.₹INR,\s]", "", text.strip())
        # Now extract first valid number (digits optionally followed by .digits)
        match = re.search(r"(\d+(?:\.\d+)?)", cleaned)
        return float(match.group(1)) if match else None
    except (ValueError, TypeError):
        return None


def _extract_discount_pct(soup: BeautifulSoup | Tag, selector: str) -> float | None:
    """Extract discount percentage from text like '(40% OFF)' or '40% off'."""
    try:
        el = soup.select_one(selector)
        if not el:
            return None
        raw = el.get_text(strip=True)
        match = re.search(r"(\d+(?:\.\d+)?)\s*%", raw)
        return float(match.group(1)) if match else None
    except Exception:
        return None


def _extract_rating(soup: BeautifulSoup | Tag, selector: str) -> float | None:
    """Extract a 0–5 star rating from text like '4.1 ★' or '4.1'."""
    try:
        el = soup.select_one(selector)
        if not el:
            return None
        raw = el.get_text(strip=True)
        match = re.search(r"(\d+\.\d+|\d+)", raw)
        if match:
            val = float(match.group(1))
            return val if 0 <= val <= 5 else None
        return None
    except Exception:
        return None


def _extract_count(soup: BeautifulSoup | Tag, selector: str) -> int | None:
    """Extract a numeric count from text like '1,234 Ratings' or '(1.2K)'."""
    try:
        el = soup.select_one(selector)
        if not el:
            return None
        raw = el.get_text(strip=True)
        # Handle abbreviated formats: 1.2K → 1200, 3.4L → 340000
        k_match = re.search(r"([\d.]+)\s*[Kk]", raw)
        l_match = re.search(r"([\d.]+)\s*[Ll]", raw)   # Lakh
        if k_match:
            return int(float(k_match.group(1)) * 1_000)
        if l_match:
            return int(float(l_match.group(1)) * 100_000)
        plain = re.search(r"[\d,]+", raw)
        if plain:
            return int(plain.group().replace(",", ""))
        return None
    except Exception:
        return None


def _extract_review_count(soup: BeautifulSoup | Tag, selector: str) -> int | None:
    """Extract review count from 'See All 312 Reviews' style text."""
    try:
        el = soup.select_one(selector)
        if not el:
            return None
        raw = el.get_text(strip=True)
        # Match the first number in the text: "See All 312 Reviews" → 312
        match = re.search(r"([\d,]+)", raw)
        if match:
            return int(match.group(1).replace(",", ""))
        return None
    except Exception:
        return None


def _extract_sizes(soup: BeautifulSoup) -> tuple[list[str] | None, list[str] | None]:
    """
    Return (available_sizes, out_of_stock_sizes).
    On Myntra, disabled buttons indicate out-of-stock sizes.
    """
    try:
        all_buttons = soup.select(_P_SIZES)
        oos_buttons = soup.select(_P_SIZE_OOS)
        if not all_buttons:
            return None, None

        def btn_text(btn: Tag) -> str:
            return btn.get_text(strip=True)

        all_sizes = [btn_text(b) for b in all_buttons if btn_text(b)]
        oos_sizes = [btn_text(b) for b in oos_buttons if btn_text(b)]
        return all_sizes, oos_sizes
    except Exception:
        return None, None


def _extract_colors(soup: BeautifulSoup) -> list[str] | None:
    """Extract available colour names from colour swatch links."""
    try:
        swatches = soup.select(_P_COLORS)
        if not swatches:
            return None
        colors = []
        for swatch in swatches:
            title = swatch.get("title") or swatch.get("aria-label") or swatch.get_text(strip=True)
            if title:
                colors.append(str(title).strip())
        return colors if colors else None
    except Exception:
        return None


def _extract_fulfilment(soup: BeautifulSoup) -> str:
    """Detect Myntra Assured (platform-fulfilled) badge."""
    try:
        tags = soup.select(_P_ASSURED)
        for tag in tags:
            if "assured" in tag.get_text(strip=True).lower():
                return "platform_fulfilled"
        return "seller_fulfilled"
    except Exception:
        return "unknown"


def _extract_seller(soup: BeautifulSoup, fulfilment: str) -> str | None:
    """Extract seller name. For Myntra Assured items, return 'Myntra'."""
    if fulfilment == "platform_fulfilled":
        return "Myntra"
    try:
        el = soup.select_one(_P_SELLER)
        return el.get_text(strip=True) if el else None
    except Exception:
        return None


def _extract_brand_from_name(product_name: str | None) -> str | None:
    """
    On Myntra, the product name typically starts with the brand:
    "Levi's Men 511 Slim Fit Jeans" → brand = "Levi's"
    This is a heuristic — the first word(s) before a gender/descriptor term.
    Returns None if product_name is None.
    """
    if not product_name:
        return None
    # Take up to the first comma or the first "Men"/"Women"/"Kids" keyword
    match = re.match(
        r"^(.+?)\s+(?:Men|Women|Boys|Girls|Kids|Unisex)\b",
        product_name,
        re.IGNORECASE,
    )
    if match:
        return match.group(1).strip()
    # Fallback: first word
    parts = product_name.split()
    return parts[0] if parts else None


def _extract_product_detail(soup: BeautifulSoup, key: str) -> str | None:
    """
    Extract a value from the product details section by key name.
    Myntra renders details as a list of paragraphs with key: value format.
    Example: "Fabric: Cotton" → _extract_product_detail(soup, "fabric") → "Cotton"
    """
    try:
        items = soup.select(_P_DETAILS_TABLE)
        for item in items:
            text = item.get_text(strip=True)
            if ":" in text:
                k, _, v = text.partition(":")
                if k.strip().lower() == key.lower():
                    return v.strip()
        return None
    except Exception:
        return None
