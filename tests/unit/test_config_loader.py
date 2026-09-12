"""
tests/unit/test_config_loader.py
Tests for ConfigLoader and Pydantic config models.
No network, no DB, no live platform access required.
"""

import pytest
from pathlib import Path

# Config directory is two levels up from this test file
CONFIG_DIR = Path(__file__).parent.parent.parent / "config"


class TestConfigLoaderIntegration:
    """Load real config files and verify they pass validation."""

    @pytest.fixture(scope="class")
    def cfg(self):
        from config.config_loader import ConfigLoader
        return ConfigLoader.load(CONFIG_DIR)

    def test_loads_without_error(self, cfg):
        assert cfg is not None

    def test_schema_version_is_semver(self, cfg):
        parts = cfg.schema_version.scraper_version.split(".")
        assert len(parts) == 3
        assert all(p.isdigit() for p in parts)

    def test_all_three_platforms_have_rate_limits(self, cfg):
        for platform in ["myntra", "amazon", "flipkart"]:
            rl = cfg.rate_limit_for(platform)
            assert rl.min_delay_seconds >= 10.0, (
                f"{platform} min_delay_seconds must be ≥ 10s for compliance"
            )

    def test_all_platforms_have_ranking_config(self, cfg):
        for platform in ["myntra", "amazon", "flipkart"]:
            rc = cfg.ranking_config_for(platform)
            assert rc.pages_to_capture >= 1

    def test_search_queries_defined_for_pilot(self, cfg):
        """Month 1 pilot: Myntra × all categories × all genders must have queries."""
        categories = [c.id for c in cfg.categories.categories]
        genders = [g.id for g in cfg.categories.gender_segments]
        for cat in categories:
            for gender in genders:
                queries = cfg.search_queries_for("myntra", cat, gender)
                assert len(queries) >= 1, (
                    f"No queries for myntra/{cat}/{gender}"
                )

    def test_search_queries_for_all_platforms(self, cfg):
        """Month 2+: all platforms × all categories × all genders."""
        categories = [c.id for c in cfg.categories.categories]
        genders = [g.id for g in cfg.categories.gender_segments]
        for platform in ["myntra", "amazon", "flipkart"]:
            for cat in categories:
                for gender in genders:
                    queries = cfg.search_queries_for(platform, cat, gender)
                    assert len(queries) >= 1

    def test_panel_shares_sum_to_one(self, cfg):
        total = cfg.sampling.panel.fixed_share + cfg.sampling.panel.rotating_share
        assert abs(total - 1.0) < 1e-6

    def test_never_delete_is_true(self, cfg):
        assert cfg.sampling.panel.never_delete is True

    def test_month1_expected_total(self, cfg):
        m1 = cfg.sampling.month_1
        expected = m1.expected_strata * m1.sample_size_per_stratum
        assert expected == m1.expected_total, (
            f"expected_total {m1.expected_total} ≠ strata × sample_size = {expected}"
        )

    def test_stratum_id_format(self, cfg):
        sid = cfg.stratum_id("myntra", "women", "tshirts", "budget")
        assert sid == "myntra__women__tshirts__budget"

    def test_active_platforms_month1(self, cfg):
        assert cfg.active_platforms(month=1) == ["myntra"]

    def test_active_platforms_month2(self, cfg):
        platforms = cfg.active_platforms(month=2)
        assert set(platforms) == {"myntra", "amazon", "flipkart"}

    def test_platform_configs_loaded(self, cfg):
        for platform in ["myntra", "amazon", "flipkart"]:
            pc = cfg.platform_config(platform)
            assert pc.platform == platform
            assert pc.base_url.startswith("https://")


class TestSchemaVersionValidation:

    def test_valid_version(self):
        from config.config_loader import SchemaVersion
        sv = SchemaVersion(scraper_version="1.2.3", parser_version="0.0.1")
        assert sv.scraper_version == "1.2.3"

    def test_invalid_version_raises(self):
        from config.config_loader import SchemaVersion
        from pydantic import ValidationError
        with pytest.raises(ValidationError):
            SchemaVersion(scraper_version="1.2", parser_version="0.0.1")

    def test_non_numeric_version_raises(self):
        from config.config_loader import SchemaVersion
        from pydantic import ValidationError
        with pytest.raises(ValidationError):
            SchemaVersion(scraper_version="1.2.x", parser_version="0.0.1")


class TestPanelConfigValidation:

    def test_shares_not_summing_to_one_raises(self):
        from config.config_loader import PanelConfig
        from pydantic import ValidationError
        with pytest.raises(ValidationError, match="must equal 1.0"):
            PanelConfig(
                fixed_share=0.70,
                rotating_share=0.20,
                lifecycle_fields=["first_seen_date"],
                never_delete=True,
                use_delisted_log=True,
            )

    def test_valid_panel_config(self):
        from config.config_loader import PanelConfig
        pc = PanelConfig(
            fixed_share=0.80,
            rotating_share=0.20,
            lifecycle_fields=["first_seen_date", "entry_month"],
            never_delete=True,
            use_delisted_log=True,
        )
        assert pc.fixed_share == 0.80


class TestMissingConfigFile:

    def test_missing_file_raises_file_not_found(self, tmp_path):
        from config.config_loader import ConfigLoader
        with pytest.raises(FileNotFoundError):
            ConfigLoader.load(tmp_path)  # Empty directory → missing schema_version.yaml


class TestSearchQueryAccess:

    @pytest.fixture(scope="class")
    def cfg(self):
        from config.config_loader import ConfigLoader
        return ConfigLoader.load(CONFIG_DIR)

    def test_unknown_platform_raises_key_error(self, cfg):
        with pytest.raises(KeyError):
            cfg.search_queries_for("nykaa", "tshirts", "women")

    def test_unknown_category_raises_key_error(self, cfg):
        with pytest.raises(KeyError):
            cfg.search_queries_for("myntra", "swimwear", "women")
