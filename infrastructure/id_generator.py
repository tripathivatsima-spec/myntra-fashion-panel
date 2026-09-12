"""
infrastructure/id_generator.py
-------------------------------
Deterministic internal product ID generator.

    internal_product_id = SHA-256(platform + '::' + platform_product_id)

Design decisions:
- Uses '::' as separator to avoid collisions if platform names ever contain digits
- Lowercase platform name enforced to prevent case-sensitivity bugs
- Output is a 64-character hex string (fits in TEXT; no binary storage needed)
- Deterministic: the same inputs always produce the same ID, even offline
- This means the ID can be reconstructed from raw data if the DB is lost

Usage:
    from infrastructure.id_generator import make_internal_id
    id_ = make_internal_id("myntra", "12345678")
    # -> "a3f2c1..." (64-char hex)
"""

import hashlib


def make_internal_id(platform: str, platform_product_id: str) -> str:
    """
    Generate a stable internal product ID.

    Args:
        platform:            Platform name string, e.g. 'myntra', 'amazon', 'flipkart'.
                             Case-insensitive (normalised to lowercase internally).
        platform_product_id: Native platform identifier (Style ID / ASIN / Product ID).
                             Whitespace is stripped.

    Returns:
        64-character lowercase hex string (SHA-256 digest).

    Raises:
        ValueError: If either argument is empty after normalisation.

    Examples:
        >>> make_internal_id("myntra", "12345678")
        'a3f2c1...'   # 64 chars
        >>> make_internal_id("MYNTRA", "12345678")  # same — case-insensitive
        'a3f2c1...'
    """
    platform_norm = platform.strip().lower()
    product_id_norm = platform_product_id.strip()

    if not platform_norm:
        raise ValueError("platform must not be empty")
    if not product_id_norm:
        raise ValueError("platform_product_id must not be empty")

    raw = f"{platform_norm}::{product_id_norm}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def verify_internal_id(
    internal_product_id: str,
    platform: str,
    platform_product_id: str,
) -> bool:
    """
    Verify that a stored internal_product_id matches the expected inputs.
    Useful for data integrity checks during analysis.

    Args:
        internal_product_id: The stored 64-char hex ID to verify.
        platform:            Platform name (case-insensitive).
        platform_product_id: Native platform identifier.

    Returns:
        True if the ID is consistent with the inputs.
    """
    return internal_product_id == make_internal_id(platform, platform_product_id)
