"""
models/__init__.py
Export all ORM models so `from models import ProductsMaster` works cleanly.
"""

from models.base import Base, engine_factory
from models.products_master import ProductsMaster, PlatformName, GenderSegment, ProductCategory, PriceTier, ProductStatus
from models.monthly_snapshots import MonthlySnapshot, FulfilmentMethod
from models.product_variants import ProductVariant
from models.delisted_products_log import DelistedProductsLog
from models.scraping_logs import ScrapingLog, WorkflowType

__all__ = [
    "Base",
    "engine_factory",
    "ProductsMaster",
    "PlatformName",
    "GenderSegment",
    "ProductCategory",
    "PriceTier",
    "ProductStatus",
    "MonthlySnapshot",
    "FulfilmentMethod",
    "ProductVariant",
    "DelistedProductsLog",
    "ScrapingLog",
    "WorkflowType",
]
