"""
connectors/amazon/pa_api.py
----------------------------
Amazon Product Advertising API 5.0 client with AWS SigV4 request signing.

No third-party SDK — implements signing inline to avoid unmaintained packages
and to keep the dependency graph minimal.

Setup:
    Set these environment variables before running (never hardcode):
        AMAZON_PA_API_ACCESS_KEY
        AMAZON_PA_API_SECRET_KEY
        AMAZON_PA_API_PARTNER_TAG

Usage:
    from connectors.amazon.pa_api import PAAPIClient

    client = PAAPIClient.from_env()
    results = client.search_items(keywords="men tshirts", category="FashionMen")
    items   = client.get_items(asins=["B0CXK2PJ7F", "B09G8F7PJL"])

PA API 5.0 documentation:
    https://webservices.amazon.in/paapi5/documentation/
"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
import time
from datetime import datetime, timezone
from typing import Any

import requests

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

_SERVICE   = "ProductAdvertisingAPI"
_HOST      = "webservices.amazon.in"
_REGION    = "eu-west-1"
_ENDPOINT  = f"https://{_HOST}/paapi5"

_SEARCH_URL     = f"{_ENDPOINT}/searchitems"
_GET_ITEMS_URL  = f"{_ENDPOINT}/getitems"

_MAX_ASINS_PER_BATCH = 10   # PA API limit for GetItems

# Resources fetched for each call type (configured in amazon.yaml; mirrored here as defaults)
_SEARCH_RESOURCES = [
    "ItemInfo.Title",
    "ItemInfo.ByLineInfo",
    "Offers.Listings.Price",
    "Offers.Listings.SavingBasis",
    "CustomerReviews.StarRating",
    "CustomerReviews.Count",
]

_ITEM_RESOURCES = [
    "ItemInfo.Title",
    "ItemInfo.ByLineInfo",
    "ItemInfo.Features",
    "ItemInfo.ProductInfo",
    "Offers.Listings.Price",
    "Offers.Listings.SavingBasis",
    "Offers.Listings.Availability",
    "Offers.Listings.DeliveryInfo",
    "Offers.Listings.IsBuyBoxWinner",
    "Offers.Listings.MerchantInfo",
    "Offers.Summaries.OfferCount",
    "CustomerReviews.Count",
    "CustomerReviews.StarRating",
    "ParentASIN",
]


# ---------------------------------------------------------------------------
# Credentials error
# ---------------------------------------------------------------------------

class PAAPICredentialsError(Exception):
    """Raised when PA API credentials are absent or incomplete."""


class PAAPIError(Exception):
    """Raised on non-recoverable PA API errors (bad request, auth failure, etc.)."""
    def __init__(self, message: str, status_code: int | None = None, body: str | None = None):
        super().__init__(message)
        self.status_code = status_code
        self.body = body


# ---------------------------------------------------------------------------
# SigV4 signing helpers
# ---------------------------------------------------------------------------

def _sign(key: bytes, msg: str) -> bytes:
    return hmac.new(key, msg.encode("utf-8"), hashlib.sha256).digest()


def _get_signature_key(secret_key: str, date_stamp: str) -> bytes:
    k_date    = _sign(("AWS4" + secret_key).encode("utf-8"), date_stamp)
    k_region  = _sign(k_date, _REGION)
    k_service = _sign(k_region, _SERVICE)
    k_signing = _sign(k_service, "aws4_request")
    return k_signing


def _build_signed_headers(
    access_key: str,
    secret_key: str,
    payload: dict[str, Any],
    target: str,
) -> dict[str, str]:
    """
    Build Authorization header for a PA API POST request using AWS SigV4.

    Args:
        access_key: AWS access key ID.
        secret_key: AWS secret access key.
        payload:    Request body dict (will be JSON-serialised).
        target:     PA API target string (e.g. 'com.amazon.paapi5.v1.ProductAdvertisingAPIv1.SearchItems').

    Returns:
        Dict of HTTP headers including Authorization, x-amz-date, etc.
    """
    now = datetime.now(timezone.utc)
    amz_date   = now.strftime("%Y%m%dT%H%M%SZ")
    date_stamp = now.strftime("%Y%m%d")

    body_str = json.dumps(payload, separators=(",", ":"))
    body_hash = hashlib.sha256(body_str.encode("utf-8")).hexdigest()

    canonical_uri     = "/paapi5/" + target.rsplit(".", 1)[-1].lower().replace("searchitems", "searchitems").replace("getitems", "getitems")
    # Derive path from target name
    op = target.split(".")[-1]  # e.g. "SearchItems" or "GetItems"
    canonical_uri = f"/paapi5/{op[0].lower() + op[1:]}"  # /paapi5/searchItems → wrong
    # PA API uses lowercase path
    canonical_uri = "/paapi5/" + op.lower().replace("searchitems", "searchitems").replace("getitems", "getitems")

    canonical_headers = (
        f"content-encoding:amz-1.0\n"
        f"content-type:application/json; charset=utf-8\n"
        f"host:{_HOST}\n"
        f"x-amz-date:{amz_date}\n"
        f"x-amz-target:{target}\n"
    )
    signed_headers = "content-encoding;content-type;host;x-amz-date;x-amz-target"

    canonical_request = "\n".join([
        "POST",
        canonical_uri,
        "",  # query string
        canonical_headers,
        signed_headers,
        body_hash,
    ])

    credential_scope = f"{date_stamp}/{_REGION}/{_SERVICE}/aws4_request"
    string_to_sign = "\n".join([
        "AWS4-HMAC-SHA256",
        amz_date,
        credential_scope,
        hashlib.sha256(canonical_request.encode("utf-8")).hexdigest(),
    ])

    signing_key = _get_signature_key(secret_key, date_stamp)
    signature = hmac.new(signing_key, string_to_sign.encode("utf-8"), hashlib.sha256).hexdigest()

    auth_header = (
        f"AWS4-HMAC-SHA256 "
        f"Credential={access_key}/{credential_scope}, "
        f"SignedHeaders={signed_headers}, "
        f"Signature={signature}"
    )

    return {
        "content-encoding":  "amz-1.0",
        "content-type":      "application/json; charset=utf-8",
        "host":              _HOST,
        "x-amz-date":        amz_date,
        "x-amz-target":      target,
        "Authorization":     auth_header,
    }


# ---------------------------------------------------------------------------
# PA API Client
# ---------------------------------------------------------------------------

class PAAPIClient:
    """
    Amazon PA API 5.0 client for India (amazon.in).

    Handles request signing, rate-limiting (1 req/s), and error handling.
    Credentials are loaded from environment variables or passed directly.
    """

    def __init__(
        self,
        access_key: str,
        secret_key: str,
        partner_tag: str,
        marketplace: str = "www.amazon.in",
        timeout: int = 30,
    ) -> None:
        if not access_key or not secret_key or not partner_tag:
            raise PAAPICredentialsError(
                "PA API credentials are incomplete. Set environment variables: "
                "AMAZON_PA_API_ACCESS_KEY, AMAZON_PA_API_SECRET_KEY, "
                "AMAZON_PA_API_PARTNER_TAG"
            )
        self._access_key  = access_key
        self._secret_key  = secret_key
        self._partner_tag = partner_tag
        self._marketplace = marketplace
        self._timeout     = timeout
        self._session     = requests.Session()
        self._last_call   = 0.0   # Timestamp of last PA API call (rate limiting)

    @classmethod
    def from_env(cls) -> "PAAPIClient":
        """
        Create a PAAPIClient from environment variables.

        Raises PAAPICredentialsError if any required variable is missing.
        """
        access_key  = os.environ.get("AMAZON_PA_API_ACCESS_KEY", "")
        secret_key  = os.environ.get("AMAZON_PA_API_SECRET_KEY", "")
        partner_tag = os.environ.get("AMAZON_PA_API_PARTNER_TAG", "")

        if not access_key or not secret_key or not partner_tag:
            missing = [
                k for k, v in {
                    "AMAZON_PA_API_ACCESS_KEY":  access_key,
                    "AMAZON_PA_API_SECRET_KEY":  secret_key,
                    "AMAZON_PA_API_PARTNER_TAG": partner_tag,
                }.items() if not v
            ]
            raise PAAPICredentialsError(
                f"Missing PA API environment variables: {', '.join(missing)}. "
                "Register at https://affiliate-program.amazon.in/ and set these "
                "in your .env file before running the Amazon connector."
            )
        return cls(access_key=access_key, secret_key=secret_key, partner_tag=partner_tag)

    # -----------------------------------------------------------------------
    # Public API operations
    # -----------------------------------------------------------------------

    def search_items(
        self,
        keywords: str,
        search_index: str = "FashionMen",
        sort_by: str = "Relevance",
        item_page: int = 1,
        item_count: int = 10,
        resources: list[str] | None = None,
    ) -> dict[str, Any]:
        """
        Call PA API SearchItems.

        Args:
            keywords:     Search query string.
            search_index: Amazon search index ('FashionMen', 'FashionWomen', etc.)
            sort_by:      Sort order ('Relevance', 'Price:LowToHigh', etc.)
            item_page:    Page number (1-indexed, max 10).
            item_count:   Items per page (max 10 for PA API free tier).
            resources:    PA API resource list. Defaults to _SEARCH_RESOURCES.

        Returns:
            Raw parsed PA API response dict.
        """
        payload = {
            "Keywords":     keywords,
            "SearchIndex":  search_index,
            "SortBy":       sort_by,
            "ItemPage":     item_page,
            "ItemCount":    item_count,
            "PartnerTag":   self._partner_tag,
            "PartnerType":  "Associates",
            "Marketplace":  self._marketplace,
            "Resources":    resources or _SEARCH_RESOURCES,
        }
        target = "com.amazon.paapi5.v1.ProductAdvertisingAPIv1.SearchItems"
        return self._post(_SEARCH_URL, payload, target)

    def get_items(
        self,
        asins: list[str],
        resources: list[str] | None = None,
    ) -> dict[str, Any]:
        """
        Call PA API GetItems for up to 10 ASINs.

        Args:
            asins:     List of ASIN strings (max 10 per call).
            resources: PA API resource list. Defaults to _ITEM_RESOURCES.

        Returns:
            Raw parsed PA API response dict.
        """
        if len(asins) > _MAX_ASINS_PER_BATCH:
            raise ValueError(
                f"GetItems accepts at most {_MAX_ASINS_PER_BATCH} ASINs per call; "
                f"got {len(asins)}. Split into batches before calling."
            )
        payload = {
            "ItemIds":     asins,
            "PartnerTag":  self._partner_tag,
            "PartnerType": "Associates",
            "Marketplace": self._marketplace,
            "Resources":   resources or _ITEM_RESOURCES,
        }
        target = "com.amazon.paapi5.v1.ProductAdvertisingAPIv1.GetItems"
        return self._post(_GET_ITEMS_URL, payload, target)

    # -----------------------------------------------------------------------
    # Internal transport
    # -----------------------------------------------------------------------

    def _post(
        self,
        url: str,
        payload: dict[str, Any],
        target: str,
    ) -> dict[str, Any]:
        """
        Sign and POST a PA API request. Enforces 1-request-per-second rate limit.

        Raises PAAPIError on non-2xx responses or JSON decode failure.
        """
        # Enforce 1 req/s — PA API rate limit
        since_last = time.monotonic() - self._last_call
        if since_last < 1.0:
            time.sleep(1.0 - since_last)

        # Build signed headers
        op_name = target.rsplit(".", 1)[-1]   # e.g. "SearchItems"
        path = "/paapi5/" + op_name[0].lower() + op_name[1:]  # /paapi5/searchItems

        headers = _build_signed_headers(
            access_key=self._access_key,
            secret_key=self._secret_key,
            payload=payload,
            target=target,
        )

        body_str = json.dumps(payload, separators=(",", ":"))

        logger.debug(
            "PA API %s → %s (%d bytes)",
            op_name, url, len(body_str),
        )

        try:
            resp = self._session.post(
                url,
                data=body_str,
                headers=headers,
                timeout=self._timeout,
            )
        finally:
            self._last_call = time.monotonic()

        if resp.status_code == 429:
            raise PAAPIError(
                "PA API rate limited (TooManyRequests). "
                "Reduce request frequency and retry.",
                status_code=429,
                body=resp.text[:500],
            )

        if resp.status_code == 401:
            raise PAAPICredentialsError(
                "PA API authentication failed (401). "
                "Check AMAZON_PA_API_ACCESS_KEY and AMAZON_PA_API_SECRET_KEY."
            )

        if not resp.ok:
            raise PAAPIError(
                f"PA API {op_name} returned HTTP {resp.status_code}",
                status_code=resp.status_code,
                body=resp.text[:500],
            )

        try:
            return resp.json()
        except Exception as exc:
            raise PAAPIError(
                f"PA API {op_name}: failed to parse JSON response: {exc}",
                status_code=resp.status_code,
                body=resp.text[:200],
            ) from exc
