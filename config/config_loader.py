"""
config/config_loader.py
-----------------------
Validated configuration loader for the fashion e-commerce panel pipeline.

Loads all YAML files from the config/ directory and validates them using
Pydantic v2 models. Raises clearly on missing required keys or invalid values —
fail fast at startup rather than silently using bad config mid-run.

Usage:
    from config.config_loader import ConfigLoader

    cfg = ConfigLoader.load()          # loads from default config/ directory
    cfg = ConfigLoader.load("/path/to/config")   # explicit path

    # Access validated config sections
    queries = cfg.search_queries_for("myntra", "tshirts", "women")
    rate    = cfg.rate_limit_for("myntra")
    version = cfg.schema_version
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field, field_validator, model_validator


# ---------------------------------------------------------------------------
# Pydantic models — one per config file section
# ---------------------------------------------------------------------------

class SchemaVersion(BaseModel):
    scraper_version: str
    parser_version: str

    @field_validator("scraper_version", "parser_version")
    @classmethod
    def must_be_semver_like(cls, v: str) -> str:
        parts = v.split(".")
        if len(parts) != 3 or not all(p.isdigit() for p in parts):
            raise ValueError(f"Version must be MAJOR.MINOR.PATCH, got: {v!r}")
        return v


class CategoryDefinition(BaseModel):
    id: str
    label: str


class GenderSegment(BaseModel):
    id: str
    label: str


class CategoriesConfig(BaseModel):
    categories: list[CategoryDefinition]
    gender_segments: list[GenderSegment]
    search_queries: dict[str, dict[str, dict[str, list[str]]]]
    # search_queries[platform][category][gender] = [query1, query2, ...]

    @model_validator(mode="after")
    def queries_cover_all_categories_and_genders(self) -> "CategoriesConfig":
        cat_ids = {c.id for c in self.categories}
        gender_ids = {g.id for g in self.gender_segments}
        for platform, cats in self.search_queries.items():
            for cat_id, genders in cats.items():
                if cat_id not in cat_ids:
                    raise ValueError(
                        f"search_queries[{platform}][{cat_id}] references unknown category"
                    )
                for gender_id in genders:
                    if gender_id not in gender_ids:
                        raise ValueError(
                            f"search_queries[{platform}][{cat_id}][{gender_id}] "
                            f"references unknown gender"
                        )
        return self


class RankingDefaults(BaseModel):
    sort_order: str
    pages_to_capture: int = Field(ge=1, le=20)
    products_per_page: int = Field(ge=1, le=100)
    include_sponsored: bool = True
    filters: dict[str, Any] = Field(default_factory=dict)


class RankingPlatformConfig(BaseModel):
    sort_order: str
    pages_to_capture: int = Field(ge=1, le=20)
    products_per_page: int = Field(ge=1, le=100)
    filters: dict[str, Any] = Field(default_factory=dict)
    notes: str | None = None


class RankingConfig(BaseModel):
    defaults: RankingDefaults
    platforms: dict[str, RankingPlatformConfig]


class PanelConfig(BaseModel):
    fixed_share: float = Field(ge=0.0, le=1.0)
    rotating_share: float = Field(ge=0.0, le=1.0)
    lifecycle_fields: list[str]
    never_delete: bool
    use_delisted_log: bool

    @model_validator(mode="after")
    def shares_sum_to_one(self) -> "PanelConfig":
        total = round(self.fixed_share + self.rotating_share, 6)
        if abs(total - 1.0) > 1e-4:
            raise ValueError(
                f"fixed_share + rotating_share must equal 1.0, got {total}"
            )
        return self


class MonthConfig(BaseModel):
    active_platforms: list[str]
    sample_size_per_stratum: int = Field(ge=1)
    expected_strata: int = Field(ge=1)
    expected_total: int = Field(ge=1)


class Month2Config(BaseModel):
    active_platforms: list[str]
    sample_size_per_stratum: int = Field(ge=1)
    expected_strata: int = Field(ge=1)
    expected_total_active: int = Field(ge=1)
    expected_cumulative_year_1: dict[str, int]


class SamplingConfig(BaseModel):
    stratification_dimensions: list[str]
    month_1: MonthConfig
    month_2_plus: Month2Config
    panel: PanelConfig
    discovery: dict[str, Any]
    stratum_id_format: str


class RateLimitEntry(BaseModel):
    bucket_capacity: int = Field(ge=1)
    refill_rate: float = Field(gt=0)
    min_delay_seconds: float = Field(ge=1.0)
    jitter_factor: float = Field(ge=0.0, le=1.0)
    max_retries: int = Field(ge=0)
    backoff_base: float = Field(ge=1.0)
    backoff_max_seconds: int = Field(ge=1)
    backoff_jitter: bool = True
    page_load_timeout_seconds: int = Field(ge=5)
    retry_on_status: list[int]
    abort_on_status: list[int]
    # Optional PA API setting (Amazon only)
    pa_api_requests_per_second: float | None = None


class RateLimitsConfig(BaseModel):
    platforms: dict[str, RateLimitEntry]
    circuit_breaker: dict[str, Any]
    browser: dict[str, Any]


class PriceTierFallback(BaseModel):
    budget_max_inr: float
    mid_range_max_inr: float


class PriceTiersConfig(BaseModel):
    defaults: dict[str, Any]
    global_fallback_thresholds: dict[str, PriceTierFallback]
    platform_overrides: dict[str, Any]
    classification_field: str
    fallback_field: str
    tier_labels: list[str]


class PlatformConfig(BaseModel):
    """Generic container for platform YAML — validated loosely since structure varies."""
    platform: str
    base_url: str
    product_id_type: str
    # All other fields stored as-is for connector use
    model_config = {"extra": "allow"}


# ---------------------------------------------------------------------------
# Top-level loader
# ---------------------------------------------------------------------------

class Config:
    """
    Fully validated configuration bundle.
    Constructed by ConfigLoader.load() — do not instantiate directly.
    """

    def __init__(
        self,
        schema_version: SchemaVersion,
        categories: CategoriesConfig,
        ranking: RankingConfig,
        sampling: SamplingConfig,
        rate_limits: RateLimitsConfig,
        price_tiers: PriceTiersConfig,
        platforms: dict[str, PlatformConfig],
    ) -> None:
        self.schema_version = schema_version
        self.categories = categories
        self.ranking = ranking
        self.sampling = sampling
        self.rate_limits = rate_limits
        self.price_tiers = price_tiers
        self.platforms = platforms

    # -----------------------------------------------------------------------
    # Convenience accessors
    # -----------------------------------------------------------------------

    def search_queries_for(
        self, platform: str, category: str, gender: str
    ) -> list[str]:
        """
        Return the list of search query strings for a given
        platform × category × gender combination.

        Raises KeyError if the combination is not defined in categories.yaml.
        """
        try:
            return self.categories.search_queries[platform][category][gender]
        except KeyError as exc:
            raise KeyError(
                f"No search queries defined for: platform={platform!r}, "
                f"category={category!r}, gender={gender!r}"
            ) from exc

    def rate_limit_for(self, platform: str) -> RateLimitEntry:
        """Return the rate limit config for a platform."""
        try:
            return self.rate_limits.platforms[platform]
        except KeyError as exc:
            raise KeyError(f"No rate limit config for platform: {platform!r}") from exc

    def ranking_config_for(self, platform: str) -> RankingPlatformConfig:
        """Return the ranking config for a platform."""
        try:
            return self.ranking.platforms[platform]
        except KeyError as exc:
            raise KeyError(f"No ranking config for platform: {platform!r}") from exc

    def platform_config(self, platform: str) -> PlatformConfig:
        """Return the platform-specific config."""
        try:
            return self.platforms[platform]
        except KeyError as exc:
            raise KeyError(f"No platform config for: {platform!r}") from exc

    def active_platforms(self, month: int = 1) -> list[str]:
        """Return list of active platforms for a given study month."""
        if month == 1:
            return self.sampling.month_1.active_platforms
        return self.sampling.month_2_plus.active_platforms

    def stratum_id(
        self, platform: str, gender: str, category: str, price_tier: str
    ) -> str:
        """Generate a stratum ID string from the configured format."""
        fmt = self.sampling.stratum_id_format
        return fmt.format(
            platform=platform,
            gender=gender,
            category=category,
            price_tier=price_tier,
        )


class ConfigLoader:
    """
    Loads and validates all configuration files from the config/ directory.
    """

    CONFIG_DIR = Path(__file__).parent  # Default: same directory as this file

    @classmethod
    def load(cls, config_dir: str | Path | None = None) -> Config:
        """
        Load and validate all config files.

        Args:
            config_dir: Path to config directory. Defaults to the config/
                        directory containing this file.

        Returns:
            Validated Config instance.

        Raises:
            FileNotFoundError: If a required config file is missing.
            pydantic.ValidationError: If a config file fails validation.
        """
        base = Path(config_dir) if config_dir else cls.CONFIG_DIR

        schema_version = SchemaVersion(**cls._load(base / "schema_version.yaml"))
        categories     = CategoriesConfig(**cls._load(base / "categories.yaml"))
        ranking        = RankingConfig(**cls._load(base / "ranking.yaml"))
        sampling       = SamplingConfig(**cls._load(base / "sampling.yaml"))
        rate_limits    = RateLimitsConfig(**cls._load(base / "rate_limits.yaml"))
        price_tiers    = PriceTiersConfig(**cls._load(base / "price_tiers.yaml"))

        platforms: dict[str, PlatformConfig] = {}
        platforms_dir = base / "platforms"
        for yaml_file in sorted(platforms_dir.glob("*.yaml")):
            raw = cls._load(yaml_file)
            platform_name = raw.get("platform")
            if not platform_name:
                raise ValueError(
                    f"Platform config {yaml_file} is missing required 'platform' key"
                )
            platforms[platform_name] = PlatformConfig(**raw)

        return Config(
            schema_version=schema_version,
            categories=categories,
            ranking=ranking,
            sampling=sampling,
            rate_limits=rate_limits,
            price_tiers=price_tiers,
            platforms=platforms,
        )

    @staticmethod
    def _load(path: Path) -> dict[str, Any]:
        if not path.exists():
            raise FileNotFoundError(f"Required config file not found: {path}")
        with open(path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f)
        if not isinstance(data, dict):
            raise ValueError(f"Config file must be a YAML mapping: {path}")
        return data
