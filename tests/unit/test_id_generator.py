"""
tests/unit/test_id_generator.py
Tests for infrastructure.id_generator — no network, no DB required.
"""

import pytest
from infrastructure.id_generator import make_internal_id, verify_internal_id


class TestMakeInternalId:

    def test_returns_64_char_hex(self):
        result = make_internal_id("myntra", "12345678")
        assert len(result) == 64
        assert all(c in "0123456789abcdef" for c in result)

    def test_deterministic(self):
        """Same inputs always produce same output."""
        a = make_internal_id("myntra", "12345678")
        b = make_internal_id("myntra", "12345678")
        assert a == b

    def test_case_insensitive_platform(self):
        """Platform name is normalised to lowercase."""
        lower = make_internal_id("myntra", "12345678")
        upper = make_internal_id("MYNTRA", "12345678")
        mixed = make_internal_id("Myntra", "12345678")
        assert lower == upper == mixed

    def test_different_platforms_different_ids(self):
        a = make_internal_id("myntra", "12345678")
        b = make_internal_id("amazon", "12345678")
        c = make_internal_id("flipkart", "12345678")
        assert len({a, b, c}) == 3

    def test_different_product_ids_different_results(self):
        a = make_internal_id("myntra", "111")
        b = make_internal_id("myntra", "222")
        assert a != b

    def test_whitespace_stripped_from_product_id(self):
        clean = make_internal_id("myntra", "12345678")
        padded = make_internal_id("myntra", "  12345678  ")
        assert clean == padded

    def test_empty_platform_raises(self):
        with pytest.raises(ValueError, match="platform"):
            make_internal_id("", "12345678")

    def test_empty_product_id_raises(self):
        with pytest.raises(ValueError, match="platform_product_id"):
            make_internal_id("myntra", "")

    def test_whitespace_only_product_id_raises(self):
        with pytest.raises(ValueError, match="platform_product_id"):
            make_internal_id("myntra", "   ")

    def test_known_hash_vector(self):
        """
        Regression test: fixes a known-good hash so we detect any change
        to the hashing algorithm or separator.
        Update this value if the algorithm is intentionally changed (and document why).
        """
        import hashlib
        expected = hashlib.sha256(b"myntra::12345678").hexdigest()
        assert make_internal_id("myntra", "12345678") == expected


class TestVerifyInternalId:

    def test_valid_id_returns_true(self):
        id_ = make_internal_id("myntra", "99887766")
        assert verify_internal_id(id_, "myntra", "99887766") is True

    def test_wrong_platform_returns_false(self):
        id_ = make_internal_id("myntra", "99887766")
        assert verify_internal_id(id_, "amazon", "99887766") is False

    def test_wrong_product_id_returns_false(self):
        id_ = make_internal_id("myntra", "99887766")
        assert verify_internal_id(id_, "myntra", "00000000") is False

    def test_tampered_id_returns_false(self):
        id_ = make_internal_id("myntra", "99887766")
        tampered = id_[:-1] + ("0" if id_[-1] != "0" else "1")
        assert verify_internal_id(tampered, "myntra", "99887766") is False
