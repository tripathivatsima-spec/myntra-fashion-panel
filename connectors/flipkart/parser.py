"""
connectors/flipkart/parser.py
------------------------------
Pure-function HTML parser for Flipkart search/listing pages and product pages.

Design rules:
  - No I/O, no network, no Playwright. Input: raw HTML string. Output: dict.
  - Every field extraction is wrapped in try/except. Missing fields → None.
  - All selectors defined as module-level constants. When Flipkart changes
    markup, update the constants and bump PARSER_VERSION.
  - Prices are normalised to float (INR). "₹1,299" → 1299.0.
  - Product ID extracted from URL path segment following '/p/'.

IMPORTANT — before first live run:
  1. Load a live Flipkart category page in a real (non-headless) browser.
  2. Inspect the DOM and verify all selectors below match live markup.
  3. Do the same for a product detail page.
  4. Save verified HTML as tests/fixtures/flipkart_*.html.
  5. Update any mismatched selectors and bump PARSER_VERSION.

Flipkart listing pages use client-side rendering: product data is injected
via AJAX after page load. The selectors below target the rendered DOM as
seen by a non-headless browser (or Playwright after JS execution settles).
"""

from __future__ import annotations

import logging
import re
from typing import Any

from bs4 import BeautifulSoup, Tag

logger = logging.getLogger(__name__)

PARSER_VERSION = "0.1.0"

# ---------------------------------------------------------------------------
# CSS selectors — update when Flipkart changes markup, bump PARSER_VERSION
# ---------------------------------------------------------------------------

# Search / listing results page (rendered DOM after JS)
_S_PRODUCT_CARD    = "div._1AtVbE"          # Product card wrapper
_S_PRODUCT_LINK    = "a._1fQZEK, a.s1Q9rs" # Product page link (two variants)
_S_PRODUCT_NAME    = "div._4rR01T, a.s1Q9rs"
_S_DISC_PRICE      = "div._30jeq3._1_WHN1"
_S_ORIG_PRICE      = "div._3I9_wc._2p6lqe"
_S_DISC_PCT        = "div._3Ay6Sb._31Dcoz span"
_S_SPONSORED       = "div._2A_-ss"           # 'Promoted' label

# Product detail page
_P_NAME            = "span.B_NuCI"
_P_BRAND           = "span.G6XhRU"
_P_DISC_PRICE      = "div._30jeq3._16Jk6d"
_P_ORIG_PRICE      = "div._3I9_wc._2p6lqe"
_P_DISC_PCT        = "div._3Ay6Sb._31Dcoz span"
_P_RATING          = "div._3LWZlK"
_P_RATING_COUNT    = "span._2_R_DZ span"
_P_STOCK_OOS       = "div._1dVbu9"           # 'Currently out of stock'
_P_SIZES           = "ul._1WfGMS li"
_P_COLORS          = "ul.K8dHxS li"
_P_DELIVERY        = "div._3XINqE"
_P_RETURN          = "div._3e_vbw"
_P_ASSURED         = "div._1BwtEg"           # 'Flipkart Assured'
_P_SELLER          = "div._3pgpnd a"
_P_IMAGES          = "div._2amPTt img"

# Product ID in URL: /p/{product_id}
_PRODUCT_ID_RE = re.compile(r"/p/(itm[A-Za-z0-9]+)(?:/|$|\?)")

# Price parsing: strip ₹, commas, whitespace → float
_PRICE_RE = re.compile(r"[\d,]+(?:\.\d+)?")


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
    Parse a Flipkart category/listing page (after JS rendering) into
    a list of SearchResult dicts.

    Args:
        html:             Full rendered HTML of the listing page.
        query:            Search query (category + gender, stored for audit).
        sort_order:       Sort parameter (stored for audit).
        applied_filters:  Filter dict (stored for audit).
        page:             Page number, 1-indexed.
        products_per_page: Expected results per page (for ranking offset).

    Returns:
        List of SearchResult dicts, one per product card found.
        Empty list if no cards found (page didn't render or selectors stale).
    """
    try:
        soup = BeautifulSoup(html, "lxml")
        cards = soup.select(_S_PRODUCT_CARD)

        if not cards:
            logger.warning(
                "parse_search_results: no product cards found "
                "(selector=%r, query=%r, page=%d). "
                "Page may not have rendered or selectors are stale. "
                "parser_version=%s",
                _S_PRODUCT_CARD, query, page, PARSER_VERSION,
            )
            return []

        results: list[dict[str, Any]] = []
        position = 1

        for card in cards:
            try:
                result = _parse_search_card(
                    card=card,
                    position_on_page=position,
                    page=page,
                    products_per_page=products_per_page,
                    query=query,
                    sort_order=sort_order,
                    applied_filters=applied_filters,
                )
                if result:
                    results.append(result)
                    position += 1
            except Exception as exc:
                logger.warning(
                    "parse_search_results: failed parsing card at position %d: %s",
                    position, exc,
                )

        logger.info(
            "parse_search_results: parsed %d/%d cards (query=%r, page=%d)",
            len(results), len(cards), query, page,
        )
        return results

    except Exception as exc:
        logger.warning("parse_search_results: unexpected error: %s", exc)
        return []


def parse_product_page(html: str) -> dict[str, Any]:
    """
    Parse a Flipkart product detail page (after JS rendering).

    Returns:
        Dict with ProductSnapshot fields. Missing fields are None.
        Empty dict on parse failure.
    """
    try:
        soup = BeautifulSoup(html, "lxml")

        # Detect soft-404 / homepage redirect (Flipkart serves homepage on bot detection)
        title = soup.find("title")
        if title and "All Categories" in title.get_text():
            logger.warning(
                "parse_product_page: got Flipkart homepage (bot detection likely). "
                "parser_version=%s", PARSER_VERSION,
            )
            return {}

        name        = _text(soup, _P_NAME)
        brand       = _text(soup, _P_BRAND)
        disc_price  = _price(soup, _P_DISC_PRICE)
        orig_price  = _price(soup, _P_ORIG_PRICE)
        disc_pct    = _disc_pct_from_text(_text(soup, _P_DISC_PCT))
        rating      = _to_float(_text(soup, _P_RATING))
        rating_text = _text(soup, _P_RATING_COUNT)
        rating_count, review_count = _parse_rating_count_text(rating_text)

        oos_text   = _text(soup, _P_STOCK_OOS)
        stock_status = (
            "out_of_stock"
            if oos_text and "out of stock" in oos_text.lower()
            else "in_stock"
        )

        sizes, oos_sizes = _parse_sizes(soup)
        colours = _parse_colours(soup)

        assured_el = soup.select_one(_P_ASSURED)
        fulfilment = "platform_fulfilled" if assured_el else "seller_fulfilled"
        buy_box_seller = _text(soup, _P_SELLER)
        if not buy_box_seller and assured_el:
            buy_box_seller = "Flipkart"

        delivery = _text(soup, _P_DELIVERY)
        return_policy = _text(soup, _P_RETURN)

        images = soup.select(_P_IMAGES)
        image_count = len(images) if images else None

        return {
            "product_name":            name,
            "brand":                   brand,
            "original_price":          orig_price,
            "discounted_price":        disc_price,
            "discount_percentage":     disc_pct,
            "average_rating":          rating,
            "rating_count":            rating_count,
            "review_count":            review_count,
            "stock_status":            stock_status,
            "available_sizes":         sizes,
            "available_sizes_count":   len(sizes) if sizes is not None else None,
            "available_colours":       colours,
            "available_colours_count": len(colours) if colours is not None else None,
            "out_of_stock_variants":   oos_sizes,
            "fulfilment_method":       fulfilment,
            "buy_box_seller":          buy_box_seller,
            "seller_count":            1,   # Flipkart shows one seller per page
            "delivery_time":           delivery,
            "return_policy":           return_policy,
            "image_count":             image_count,
            "sponsored_flag":          False,
            "bestseller_badge":        False,
            "shipping_fee":            None,
        }

    except Exception as exc:
        logger.warning("parse_product_page: %s", exc)
        return {}


def extract_product_id(url: str) -> str | None:
    """
    Extract Flipkart Product ID from a URL.

    URL format: /.../{slug}/p/{product_id}
    Example: /tshirts/levis/.../p/itm12345abcde → "itm12345abcde"

    Args:
        url: Full URL or URL path string.

    Returns:
        Product ID string (starts with "itm"), or None if not found.
    """
    m = _PRODUCT_ID_RE.search(url)
    return m.group(1) if m else None


# ---------------------------------------------------------------------------
# Internal helpers — search results parsing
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
    """Parse a single product card from a listing page."""
    link_el = card.select_one(_S_PRODUCT_LINK)
    if not link_el:
        return None

    href = link_el.get("href", "")
    product_id = extract_product_id(href)
    if not product_id:
        return None

    product_url = (
        f"https://www.flipkart.com{href}"
        if href.startswith("/")
        else href
    )

    name_el     = card.select_one(_S_PRODUCT_NAME)
    product_name = name_el.get_text(strip=True) if name_el else None

    disc_price  = _price(card, _S_DISC_PRICE)
    orig_price  = _price(card, _S_ORIG_PRICE)
    disc_pct_el = card.select_one(_S_DISC_PCT)
    disc_pct    = _disc_pct_from_text(
        disc_pct_el.get_text(strip=True) if disc_pct_el else None
    )

    sponsored   = bool(card.select_one(_S_SPONSORED))
    ranking_pos = (page - 1) * products_per_page + position_on_page

    return {
        "platform_product_id": product_id,
        "product_name":        product_name,
        "brand":               None,   # Brand not shown on Flipkart listing cards
        "ranking_position":    ranking_pos,
        "page_number":         page,
        "position_on_page":    position_on_page,
        "search_query":        query,
        "sort_order":          sort_order,
        "applied_filters":     applied_filters,
        "original_price":      orig_price,
        "discounted_price":    disc_price,
        "discount_percentage": disc_pct,
        "sponsored_flag":      sponsored,
        "bestseller_badge":    False,
        "product_url":         product_url,
    }


# ---------------------------------------------------------------------------
# Internal helpers — product detail parsing
# ---------------------------------------------------------------------------

def _parse_sizes(soup: BeautifulSoup) -> tuple[list[str] | None, list[dict]]:
    """
    Parse size buttons. Returns (available_sizes, out_of_stock_variants).
    OOS sizes have a strikethrough or disabled class.
    """
    size_els = soup.select(_P_SIZES)
    if not size_els:
        return None, []

    available: list[str] = []
    oos: list[dict] = []

    for li in size_els:
        size_text = li.get_text(strip=True)
        if not size_text:
            continue
        classes = " ".join(li.get("class", []))
        # Disabled sizes have a class like '_tD0zY' or contain a strikethrough
        # The exact class varies; check for common OOS indicators
        is_oos = (
            "_tD0zY" in classes            # OOS class (Flipkart 2024+)
            or "disabled" in classes.lower()
            or bool(li.find("s"))          # <s> strikethrough tag
        )
        if is_oos:
            oos.append({"size": size_text, "colour": None})
        else:
            available.append(size_text)

    return available or None, oos


def _parse_colours(soup: BeautifulSoup) -> list[str] | None:
    """Parse colour swatches. Returns list of colour names, or None if absent."""
    colour_els = soup.select(_P_COLORS)
    if not colour_els:
        return None
    colours = []
    for el in colour_els:
        # Colour name may be in img alt or aria-label or title
        name = (
            el.get("title")
            or el.get("aria-label")
            or (el.find("img") and el.find("img").get("alt"))  # type: ignore[union-attr]
            or el.get_text(strip=True)
        )
        if name:
            colours.append(name)
    return colours or None


def _parse_rating_count_text(text: str | None) -> tuple[int | None, int | None]:
    """
    Parse Flipkart's combined rating/review count string.
    Format: "X Ratings & Y Reviews" or "X Ratings"
    Returns (rating_count, review_count).
    """
    if not text:
        return None, None
    nums = re.findall(r"[\d,]+", text)
    nums = [int(n.replace(",", "")) for n in nums]
    if len(nums) >= 2:
        return nums[0], nums[1]
    if len(nums) == 1:
        return nums[0], None
    return None, None


# ---------------------------------------------------------------------------
# Low-level extraction helpers
# ---------------------------------------------------------------------------

def _text(soup_or_tag: Any, selector: str) -> str | None:
    """Select first matching element and return its text, or None."""
    try:
        el = soup_or_tag.select_one(selector)
        return el.get_text(strip=True) if el else None
    except Exception:
        return None


def _price(soup_or_tag: Any, selector: str) -> float | None:
    """Select first matching element and parse its text as INR price."""
    try:
        el = soup_or_tag.select_one(selector)
        if not el:
            return None
        return _parse_inr(el.get_text(strip=True))
    except Exception:
        return None


def _parse_inr(text: str | None) -> float | None:
    """Parse a price string like '₹1,299' or 'Rs. 1,299' to float."""
    if not text:
        return None
    m = _PRICE_RE.search(text)
    if not m:
        return None
    try:
        return float(m.group().replace(",", ""))
    except ValueError:
        return None


def _disc_pct_from_text(text: str | None) -> float | None:
    """Parse discount text like '(30% off)' → 30.0."""
    if not text:
        return None
    m = re.search(r"(\d+(?:\.\d+)?)\s*%", text)
    return float(m.group(1)) if m else None


def _to_float(val: Any) -> float | None:
    try:
        return float(val) if val is not None else None
    except (TypeError, ValueError):
        return None
