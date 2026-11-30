"""
Floor 1 API Router — Live PC Game Stores
----------------------------------------
Exposes read-only endpoints for listing the 5 supported PC game storefronts
and fetching live discounted game deals via the CheapShark service with
live multi-currency conversion (USD / EUR / IRR).
"""

from typing import Optional

from fastapi import APIRouter, Query

from app.schemas.currency import CurrencyCode
from app.schemas.deals import SortOption, StoreDealsResponse, StoreInfo, StoreSlug
from app.services.cheapshark import STORE_CATALOG, fetch_live_deals
from app.services.currency import get_exchange_rates

# Group all live PC storefront endpoints under the `/stores` prefix in Swagger UI
router = APIRouter(prefix="/stores", tags=["Floor 1 — PC Game Stores (Live)"])


@router.get("/", response_model=list[StoreInfo])
async def list_pc_stores() -> list[StoreInfo]:
    """List all 5 supported Floor-1 PC game storefronts."""
    return list(STORE_CATALOG.values())


@router.get("/deals/top", response_model=StoreDealsResponse)
async def get_top_deals_across_all_stores(
    limit: int = Query(default=15, ge=1, le=60, description="Number of deals to return"),
    max_price: Optional[float] = Query(default=None, ge=0, description="Max sale price in USD"),
    search: Optional[str] = Query(default=None, min_length=2, description="Filter by game title"),
    sort_by: SortOption = Query(default=SortOption.deal_rating, description="Sort order"),
    currency: CurrencyCode = Query(default=CurrencyCode.USD, description="Display currency (USD, EUR, IRR)"),
) -> StoreDealsResponse:
    """Fetch top live discounts aggregated across all 5 PC game stores."""
    rates, _ = await get_exchange_rates()
    rate = rates[currency.value]

    # Passing `store_slug=None` instructs the service to query all 5 storefronts at once
    deals = await fetch_live_deals(
        store_slug=None,
        limit=limit,
        max_price=max_price,
        search=search,
        sort_by=sort_by,
        currency=currency,
        exchange_rate=rate,
    )
    return StoreDealsResponse(
        store="All 5 PC Stores",
        currency=currency.value,
        exchange_rate=rate,
        count=len(deals),
        deals=deals,
    )


@router.get("/{store_slug}/deals", response_model=StoreDealsResponse)
async def get_store_deals(
    store_slug: StoreSlug,
    limit: int = Query(default=15, ge=1, le=60, description="Number of deals to return"),
    max_price: Optional[float] = Query(default=None, ge=0, description="Max sale price in USD"),
    search: Optional[str] = Query(default=None, min_length=2, description="Filter by game title"),
    sort_by: SortOption = Query(default=SortOption.deal_rating, description="Sort order"),
    currency: CurrencyCode = Query(default=CurrencyCode.USD, description="Display currency (USD, EUR, IRR)"),
) -> StoreDealsResponse:
    """Fetch live discounted games from a specific PC storefront."""
    rates, _ = await get_exchange_rates()
    rate = rates[currency.value]

    # `StoreSlug` enum validates the path parameter automatically and rejects unknown stores
    deals = await fetch_live_deals(
        store_slug=store_slug,
        limit=limit,
        max_price=max_price,
        search=search,
        sort_by=sort_by,
        currency=currency,
        exchange_rate=rate,
    )
    return StoreDealsResponse(
        store=STORE_CATALOG[store_slug].name,
        currency=currency.value,
        exchange_rate=rate,
        count=len(deals),
        deals=deals,
    )