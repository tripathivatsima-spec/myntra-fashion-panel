"""
connectors/amazon/parser.py
----------------------------
Pure-function parsers for Amazon PA API responses and HTML search pages.

Two data sources:
  1. PA API response dicts (primary — used for all product data)
  2. HTML search pages via curl_cffi (secondary — ranking position only)

Design rules:
  - No I/O, no network calls. Input: dict or str. Output: dict.
  - Every field extraction is wrapped in try/except. Missing fields → None.
  - ASIN extraction is from the PA API response (canonical) or URL path (fallback).

ASIN format: 10-character alphanumeric, e.g. "B0CXK2PJ7F"
"""

from __future__ import annotations

import logging
import re
from typing import Any

from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)

PARSER_VERSION = "0.1.0"

# ASIN regex — 10 uppercase alphanumeric characters
_ASIN_RE = re.compile(r"\b([A-Z0-9]{10})\b")
# Amazon product URL patterns
_ASIN_URL_RE = re.compile(r"/dp/([A-Z0-9]{10})(?:/|$|\?)")

# Amazon India's merchant ID for Amazon-fulfilled items
_AMAZON_MERCHANT_ID = "ATVPDKIKX0DER"


# ---------------------------------------------------------------------------
# PA API response parsers
# ---------------------------------------------------------------------------

def parse_search_response(
    response: dict[str, Any],
    query: str,
    sort_order: str,
    applied_filters: dict[str, Any],
    page: int,
    products_per_page: int,
) -> list[dict[str, Any]]:
    """
    Parse a PA API SearchItems response into SearchResult dicts.

    Items are ordered as returned by PA API (reflects search ranking).

    Returns:
        List of SearchResult dicts, one per item. Empty list on parse failure.
    """
    try:
        items = (
            response
            .get("SearchResult", {})
            .get("Items", [])
        )
    except AttributeError:
        logger.warning(
            "parse_search_response: unexpected response structure. "
            "parser_version=%s", PARSER_VERSION,
        )
        return []

    if not items:
        logger.warning(
            "parse_search_response: no items in SearchResult "
            "(query=%r page=%d). parser_version=%s",
            query, page, PARSER_VERSION,
        )
        return []

    results = []
    for position_on_page, item in enumerate(items, start=1):
        try:
            result = _parse_search_item(
                item=item,
                position_on_page=position_on_page,
                page=page,
                products_per_page=products_per_page,
                query=query,
                sort_order=sort_order,
                applied_filters=applied_filters,
            )
            if result:
                results.append(result)
        except Exception as exc:
            logger.warning(
                "parse_search_response: failed at position %d: %s",
                position_on_page, exc,
            )

    logger.info(
        "parse_search_response: parsed %d/%d items (page=%d, query=%r)",
        len(results), len(items), page, query,
    )
    return results


def parse_item_response(
    response: dict[str, Any],
    asin: str,
) -> dict[str, Any]:
    """
    Parse a PA API GetItems response for a single ASIN.

    Args:
        response: Raw PA API GetItems response dict.
        asin:     The ASIN being looked up.

    Returns:
        ProductSnapshot field dict. Missing fields are None.
        Returns empty dict (all None fields) on parse failure.
    """
    try:
        items_result = response.get("ItemsResult", {})
        items = items_result.get("Items", [])
        errors = items_result.get("Errors", [])

        if errors:
            for err in errors:
                if err.get("ItemId") == asin:
                    code = err.get("Code", "")
                    logger.warning(
                        "PA API GetItems error for ASIN %s: %s — %s",
                        asin, code, err.get("Message", ""),
                    )
                    if code in ("ItemNotAccessible", "InvalidParameterValue"):
                        return {"_not_found": True}
            return {}

        item = next((i for i in items if i.get("ASIN") == asin), None)
        if item is None:
            logger.warning("parse_item_response: ASIN %s not in response", asin)
            return {}

        return _parse_item_detail(item)

    except Exception as exc:
        logger.warning("parse_item_response(%r): %s", asin, exc)
        return {}


# ---------------------------------------------------------------------------
# HTML search page parser (ranking position extraction only)
# ---------------------------------------------------------------------------

def parse_search_html_ranking(
    html: str,
    query: str,
    page: int,
    products_per_page: int,
) -> list[dict[str, str | int]]:
    """
    Extract ASIN ranking positions from a raw Amazon search results HTML page.

    Used to supplement PA API SearchItems with organic ranking position when
    the PA API response ordering doesn't precisely match the rendered page.
    In practice, PA API item order matches displayed rank, so this is a
    cross-validation tool rather than the primary ranking source.

    Returns:
        List of {asin, ranking_position, position_on_page, page_number, sponsored_flag}
        in page order. Empty list on parse failure.
    """
    try:
        soup = BeautifulSoup(html, "lxml")
        result_divs = soup.select("div[data-component-type='s-search-result'][data-asin]")

        if not result_divs:
            logger.warning(
                "parse_search_html_ranking: no search result divs found "
                "(query=%r page=%d). HTML may require JS rendering.",
                query, page,
            )
            return []

        results = []
        for pos, div in enumerate(result_divs, start=1):
            asin = div.get("data-asin", "").strip()
            if not asin or len(asin) != 10:
                continue
            sponsored = bool(div.select_one("span.puis-sponsored-label-text"))
            results.append({
                "asin":             asin,
                "position_on_page": pos,
                "ranking_position": (page - 1) * products_per_page + pos,
                "page_number":      page,
                "sponsored_flag":   sponsored,
            })

        logger.info(
            "parse_search_html_ranking: found %d ASINs from HTML (page=%d)",
            len(results), page,
        )
        return results

    except Exception as exc:
        logger.warning("parse_search_html_ranking: %s", exc)
        return []


# ---------------------------------------------------------------------------
# ASIN extraction helpers
# ---------------------------------------------------------------------------

def extract_asin(url_or_text: str) -> str | None:
    """
    Extract an ASIN from a URL or text string.

    Tries URL path pattern /dp/{ASIN} first, then bare ASIN regex.
    """
    m = _ASIN_URL_RE.search(url_or_text)
    if m:
        return m.group(1)
    # Fallback: first 10-char uppercase alphanumeric token
    m = _ASIN_RE.search(url_or_text)
    return m.group(1) if m else None


# ---------------------------------------------------------------------------
# Internal helpers — PA API item parsing
# ---------------------------------------------------------------------------

def _parse_search_item(
    item: dict[str, Any],
    position_on_page: int,
    page: int,
    products_per_page: int,
    query: str,
    sort_order: str,
    applied_filters: dict[str, Any],
) -> dict[str, Any] | None:
    asin = item.get("ASIN", "").strip()
    if not asin:
        return None

    ranking_position = (page - 1) * products_per_page + position_on_page

    # Title
    title = _deep(item, "ItemInfo", "Title", "DisplayValue")

    # Brand
    brand = _deep(item, "ItemInfo", "ByLineInfo", "Brand", "DisplayValue")

    # Pricing
    listing = _first_listing(item)
    disc_price = _price(listing, "Price", "Amount") if listing else None
    mrp        = _price(listing, "SavingBasis", "Amount") if listing else None
    disc_pct   = _discount_pct(listing) if listing else None

    # Rating
    rating = _deep(item, "CustomerReviews", "StarRating", "Value")
    rating_count = _deep(item, "CustomerReviews", "Count", "Value")

    # URL
    detail_url = item.get("DetailPageURL", f"https://www.amazon.in/dp/{asin}")

    return {
        "platform_product_id": asin,
        "product_name":        title,
        "brand":               brand,
        "ranking_position":    ranking_position,
        "page_number":         page,
        "position_on_page":    position_on_page,
        "search_query":        query,
        "sort_order":          sort_order,
        "applied_filters":     applied_filters,
        "original_price":      mrp,
        "discounted_price":    disc_price,
        "discount_percentage": disc_pct,
        "sponsored_flag":      False,   # PA API doesn't expose sponsored flag
        "bestseller_badge":    _has_bestseller(item),
        "product_url":         detail_url,
    }


def _parse_item_detail(item: dict[str, Any]) -> dict[str, Any]:
    """Parse a full PA API item dict into ProductSnapshot fields."""
    asin = item.get("ASIN", "")
    parent_asin = item.get("ParentASIN") or asin

    # Title and brand
    title  = _deep(item, "ItemInfo", "Title", "DisplayValue")
    brand  = _deep(item, "ItemInfo", "ByLineInfo", "Brand", "DisplayValue")
    manufacturer = _deep(item, "ItemInfo", "ByLineInfo", "Manufacturer", "DisplayValue")
    brand = brand or manufacturer

    # Pricing — from best listing (buy box winner preferred)
    listing = _first_listing(item, prefer_buy_box=True)
    disc_price = _price(listing, "Price", "Amount") if listing else None
    mrp        = _price(listing, "SavingBasis", "Amount") if listing else None
    disc_pct   = _discount_pct(listing) if listing else None

    # Availability
    avail = _deep(listing, "Availability", "Message") if listing else None
    stock_status = "out_of_stock" if (
        avail and "unavailable" in avail.lower()
    ) else "in_stock"

    # Ratings
    rating       = _to_float(_deep(item, "CustomerReviews", "StarRating", "Value"))
    rating_count = _to_int(_deep(item, "CustomerReviews", "Count", "Value"))

    # Fulfilment / seller
    merchant_id = _deep(listing, "MerchantInfo", "Id") if listing else None
    fulfilment = (
        "platform_fulfilled" if merchant_id == _AMAZON_MERCHANT_ID
        else "seller_fulfilled"
    )
    seller_name = _deep(listing, "MerchantInfo", "Name") if listing else None
    buy_box_seller = seller_name or ("Amazon" if fulfilment == "platform_fulfilled" else None)
    is_buy_box = _deep(listing, "IsBuyBoxWinner") if listing else None

    # Seller count
    offer_count = _to_int(
        _deep(item, "Offers", "Summaries", 0, "OfferCount")
        if isinstance(item.get("Offers", {}).get("Summaries"), list)
        else None
    )

    # Delivery info
    delivery_msg = _deep(listing, "DeliveryInfo", "IsAmazonFulfilled") if listing else None
    delivery_time = None  # PA API doesn't expose ETA in a clean field

    # Features (as a joined string for fabric/details)
    features = _deep(item, "ItemInfo", "Features", "DisplayValues")
    features_str = "; ".join(features) if isinstance(features, list) else None

    # Product URL
    detail_url = item.get("DetailPageURL", f"https://www.amazon.in/dp/{asin}")

    return {
        "platform_product_id": asin,
        "parent_asin":         parent_asin,
        "product_name":        title,
        "brand":               brand,
        "product_url":         detail_url,
        # Pricing
        "original_price":      mrp,
        "discounted_price":    disc_price,
        "discount_percentage": disc_pct,
        "shipping_fee":        None,       # PA API doesn't expose shipping fee
        # Engagement
        "average_rating":      rating,
        "rating_count":        rating_count,
        "review_count":        rating_count,  # PA API doesn't separate review count
        # Availability
        "stock_status":        stock_status,
        "available_sizes_count":   None,   # PA API doesn't expose size breakdown
        "available_colours_count": None,
        # Seller
        "buy_box_seller":      buy_box_seller,
        "seller_count":        offer_count,
        "fulfilment_method":   fulfilment,
        # Logistics
        "delivery_time":       delivery_time,
        "return_policy":       None,
        # Metadata
        "image_count":         None,
        "fabric_composition":  _extract_feature(features, ["fabric", "material", "cotton"]),
        "country_of_origin":   _extract_feature(features, ["country of origin", "made in"]),
        # Badges
        "sponsored_flag":      False,
        "bestseller_badge":    _has_bestseller(item),
        # Features
        "features":            features_str,
    }


# ---------------------------------------------------------------------------
# Low-level extraction helpers
# ---------------------------------------------------------------------------

def _deep(obj: Any, *keys: Any) -> Any:
    """Navigate nested dicts/lists safely. Returns None if any key is missing."""
    try:
        for k in keys:
            if isinstance(obj, list):
                obj = obj[int(k)]
            else:
                obj = obj[k]
        return obj
    except (KeyError, IndexError, TypeError):
        return None


def _first_listing(item: dict[str, Any], prefer_buy_box: bool = False) -> dict[str, Any] | None:
    """Return the first (or buy-box winner) Offers.Listings entry."""
    try:
        listings = item.get("Offers", {}).get("Listings", [])
        if not listings:
            return None
        if prefer_buy_box:
            for l in listings:
                if l.get("IsBuyBoxWinner"):
                    return l
        return listings[0]
    except Exception:
        return None


def _price(obj: dict | None, *keys: str) -> float | None:
    """Extract a price amount from nested PA API structure."""
    val = _deep(obj, *keys)
    return _to_float(val)


def _discount_pct(listing: dict | None) -> float | None:
    """Compute discount percentage from price and saving basis."""
    if not listing:
        return None
    disc = _to_float(_deep(listing, "Price", "Amount"))
    basis = _to_float(_deep(listing, "SavingBasis", "Amount"))
    if disc and basis and basis > 0 and basis > disc:
        return round((basis - disc) / basis * 100, 2)
    return None


def _has_bestseller(item: dict[str, Any]) -> bool:
    """Detect Amazon Best Seller badge from BrowseNodeInfo."""
    try:
        nodes = item.get("BrowseNodeInfo", {}).get("BrowseNodes", [])
        for node in nodes:
            if node.get("SalesRank", 0) == 1:
                return True
    except Exception:
        pass
    return False


def _extract_feature(features: list[str] | None, keywords: list[str]) -> str | None:
    """Find the first feature string containing any of the keywords."""
    if not features:
        return None
    for f in features:
        f_lower = f.lower()
        if any(kw in f_lower for kw in keywords):
            return f
    return None


def _to_float(val: Any) -> float | None:
    try:
        return float(val) if val is not None else None
    except (TypeError, ValueError):
        return None


def _to_int(val: Any) -> int | None:
    try:
        return int(val) if val is not None else None
    except (TypeError, ValueError):
        return None
