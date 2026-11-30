"""
Pydantic Schemas for Floor 1 (Live PC Game Deals)
-------------------------------------------------
Defines strict enums and response models for validating query parameters
and structuring normalized game deal data fetched from the CheapShark API,
including converted multi-currency pricing (USD / EUR / IRR).
"""

from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class StoreSlug(str, Enum):
    """Supported Floor-1 PC game storefronts (rendered as a dropdown in Swagger UI)."""

    steam = "steam"
    epic = "epic"
    gog = "gog"
    humble = "humble"
    fanatical = "fanatical"


class SortOption(str, Enum):
    """Sorting criteria mapped directly to CheapShark's `sortBy` query parameter."""

    deal_rating = "DealRating"
    savings = "Savings"
    price = "Price"
    title = "Title"
    metacritic = "Metacritic"


class StoreInfo(BaseModel):
    """Metadata describing a supported PC storefront and its external CheapShark ID."""

    slug: StoreSlug
    name: str
    cheapshark_id: str


class GameDeal(BaseModel):
    """Normalized representation of a single discounted PC game deal."""

    title: str
    store_slug: str
    store_name: str
    currency: str = "USD"
    normal_price: float = Field(..., ge=0)
    sale_price: float = Field(..., ge=0)
    normal_price_usd: float = Field(..., ge=0)
    sale_price_usd: float = Field(..., ge=0)
    discount_percent: float = Field(..., ge=0, le=100)
    metacritic_score: Optional[int] = None
    steam_rating_percent: Optional[int] = None
    thumb: str
    deal_url: str


class StoreDealsResponse(BaseModel):
    """Envelope response returned by Floor-1 live game deal endpoints."""

    source: str = "Live Store Feed (CheapShark)"
    store: str
    currency: str = "USD"
    exchange_rate: float = 1.0
    count: int
    deals: list[GameDeal]