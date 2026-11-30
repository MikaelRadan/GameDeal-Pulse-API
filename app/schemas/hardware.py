"""
Pydantic Schemas for Floor 2 (Hardware Catalog & Watchlist)
-----------------------------------------------------------
Defines request validation models (POST/PATCH) and response schemas for
gaming hardware brands, product details, price history, and watchlist alerts,
with multi-currency display fields (USD / EUR / IRR) alongside base USD values.
"""

from datetime import date, datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class BrandSlug(str, Enum):
    """Supported Floor-2 gaming hardware brands (rendered as a dropdown in Swagger UI)."""

    asus_rog = "asus_rog"
    razer = "razer"
    logitech_g = "logitech_g"
    steelseries = "steelseries"
    corsair = "corsair"


class HardwareSortOption(str, Enum):
    """Available sorting criteria for hardware catalog endpoints."""

    discount = "discount"
    price_asc = "price_asc"
    price_desc = "price_desc"
    name = "name"


# Human-readable display names mapped from internal BrandSlug enum values
BRAND_NAMES: dict[BrandSlug, str] = {
    BrandSlug.asus_rog: "ASUS ROG",
    BrandSlug.razer: "Razer",
    BrandSlug.logitech_g: "Logitech G",
    BrandSlug.steelseries: "SteelSeries",
    BrandSlug.corsair: "Corsair",
}


class BrandInfo(BaseModel):
    """Summary metadata for a hardware brand including its tracked product count."""

    slug: BrandSlug
    name: str
    product_count: int


class PriceHistoryPoint(BaseModel):
    """Single historical price snapshot in both base USD and the requested display currency."""

    # Enable ORM mode in Pydantic v2 so attributes can be read from SQLAlchemy models
    model_config = ConfigDict(from_attributes=True)

    recorded_date: date
    price_usd: float
    price: float
    source: str


class HardwareProductCreate(BaseModel):
    """Request payload for adding a new tracked hardware product (POST)."""

    name: str = Field(..., min_length=3, max_length=150)
    brand_slug: BrandSlug
    category: str = Field(
        ...,
        min_length=2,
        max_length=50,
        examples=["GPU", "Mouse", "Keyboard", "Headset", "Monitor"],
    )
    normal_price_usd: float = Field(..., gt=0)
    current_price_usd: float = Field(..., gt=0)
    specs: str = Field(default="", max_length=500)
    image_url: str = Field(default="", max_length=300)


class HardwarePriceUpdate(BaseModel):
    """Request payload for updating a product's tracked price (PATCH)."""

    current_price_usd: float = Field(..., gt=0, description="New tracked price in USD")
    normal_price_usd: Optional[float] = Field(
        default=None,
        gt=0,
        description="Optional updated MSRP in USD",
    )


class HardwareProductOut(BaseModel):
    """Standard serialized view of a tracked gaming hardware product."""

    id: int
    name: str
    brand_slug: str
    brand_name: str
    category: str
    currency: str = "USD"
    normal_price: float
    current_price: float
    normal_price_usd: float
    current_price_usd: float
    discount_percent: float
    specs: str
    image_url: str
    updated_at: datetime


class HardwareProductDetail(HardwareProductOut):
    """Extended product view including exchange rate metadata and recent price history."""

    exchange_rate: float = 1.0
    recent_history: list[PriceHistoryPoint]


class HardwareCatalogResponse(BaseModel):
    """Envelope response returned by Floor-2 hardware catalog queries."""

    source: str = "Tracked Catalog (SQLite)"
    brand: str
    currency: str = "USD"
    exchange_rate: float = 1.0
    count: int
    products: list[HardwareProductOut]


class WatchlistCreate(BaseModel):
    """Request payload for registering a new target-price alert."""

    product_id: int = Field(..., ge=1)
    target_price_usd: float = Field(..., gt=0)
    note: Optional[str] = Field(default=None, max_length=200)


class WatchlistItemOut(BaseModel):
    """Watchlist entry enriched with live product price, converted currency values, and alert status."""

    id: int
    product_id: int
    product_name: str
    brand_name: str
    currency: str = "USD"
    exchange_rate: float = 1.0
    current_price: float
    target_price: float
    difference: float
    current_price_usd: float
    target_price_usd: float
    alert_triggered: bool
    difference_usd: float
    note: Optional[str] = None
    created_at: datetime