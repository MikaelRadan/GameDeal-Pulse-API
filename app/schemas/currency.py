"""
Pydantic Schemas for Phase 4 (Multi-Currency Engine)
----------------------------------------------------
Defines the supported currency codes (`USD`, `EUR`, `IRR`) and the response
model for inspecting active exchange rates and their data source.
"""

from enum import Enum

from pydantic import BaseModel


class CurrencyCode(str, Enum):
    """Supported display currencies across all storefronts and ML predictions."""

    USD = "USD"
    EUR = "EUR"
    IRR = "IRR"


class ExchangeRatesResponse(BaseModel):
    """Snapshot of active USD-based conversion rates and cache/source status."""

    base_currency: str = "USD"
    rates: dict[str, float]
    source: str
    cache_ttl_seconds: int