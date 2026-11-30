"""
CheapShark External API Client (Floor 1 Service)
------------------------------------------------
Handles asynchronous HTTP requests to the CheapShark public deals API,
maps external store IDs to our 5 Floor-1 PC storefronts, handles upstream
timeouts/errors gracefully, and normalizes raw JSON into `GameDeal` schemas
with multi-currency conversion (USD / EUR / IRR).
"""

from typing import Optional

import httpx
from fastapi import HTTPException

from app.schemas.currency import CurrencyCode
from app.schemas.deals import GameDeal, SortOption, StoreInfo, StoreSlug
from app.services.currency import convert_price

CHEAPSHARK_DEALS_URL = "https://www.cheapshark.com/api/1.0/deals"
CHEAPSHARK_REDIRECT_BASE = "https://www.cheapshark.com/redirect?dealID="

# Official CheapShark store IDs for our 5 Floor-1 PC storefronts
STORE_CATALOG: dict[StoreSlug, StoreInfo] = {
    StoreSlug.steam: StoreInfo(slug=StoreSlug.steam, name="Steam", cheapshark_id="1"),
    StoreSlug.epic: StoreInfo(slug=StoreSlug.epic, name="Epic Games", cheapshark_id="25"),
    StoreSlug.gog: StoreInfo(slug=StoreSlug.gog, name="GOG", cheapshark_id="7"),
    StoreSlug.humble: StoreInfo(slug=StoreSlug.humble, name="Humble Store", cheapshark_id="11"),
    StoreSlug.fanatical: StoreInfo(slug=StoreSlug.fanatical, name="Fanatical", cheapshark_id="15"),
}

# Reverse lookup table to resolve CheapShark numeric storeID back to our StoreInfo
ID_TO_STORE: dict[str, StoreInfo] = {
    info.cheapshark_id: info for info in STORE_CATALOG.values()
}

# Identify our application politely to the upstream public API
HEADERS = {
    "User-Agent": "GameDealPulseAPI/0.4 (Educational Portfolio Project)"
}


def _parse_optional_int(raw_value: Optional[str]) -> Optional[int]:
    """Safely convert numeric string ratings to positive ints; treat '0' or empty as None."""
    if not raw_value:
        return None
    try:
        parsed = int(raw_value)
        return parsed if parsed > 0 else None
    except ValueError:
        return None


async def fetch_live_deals(
    store_slug: Optional[StoreSlug] = None,
    limit: int = 15,
    max_price: Optional[float] = None,
    search: Optional[str] = None,
    sort_by: SortOption = SortOption.deal_rating,
    currency: CurrencyCode = CurrencyCode.USD,
    exchange_rate: float = 1.0,
) -> list[GameDeal]:
    """Fetch live discounted PC game deals asynchronously from CheapShark."""
    # Query either a single selected storefront or all 5 Floor-1 stores combined
    if store_slug is not None:
        store_ids = STORE_CATALOG[store_slug].cheapshark_id
    else:
        store_ids = ",".join(info.cheapshark_id for info in STORE_CATALOG.values())

    params: dict[str, str | int | float] = {
        "storeID": store_ids,
        "pageSize": limit,
        "onSale": 1,
        "sortBy": sort_by.value,
    }
    if max_price is not None:
        params["upperPrice"] = max_price
    if search:
        params["title"] = search.strip()

    try:
        async with httpx.AsyncClient(timeout=10.0, headers=HEADERS) as client:
            response = await client.get(CHEAPSHARK_DEALS_URL, params=params)
            response.raise_for_status()
            raw_deals = response.json()
    except httpx.TimeoutException as exc:
        raise HTTPException(
            status_code=504,
            detail="External game store feed timed out. Please try again.",
        ) from exc
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Failed to fetch live game deals from upstream API: {exc}",
        ) from exc

    # Normalize each upstream deal object and convert prices to the requested currency
    deals: list[GameDeal] = []
    for item in raw_deals:
        store_info = ID_TO_STORE.get(str(item.get("storeID", "")))
        if not store_info:
            continue

        normal_usd = round(float(item["normalPrice"]), 2)
        sale_usd = round(float(item["salePrice"]), 2)

        deals.append(
            GameDeal(
                title=item["title"],
                store_slug=store_info.slug.value,
                store_name=store_info.name,
                currency=currency.value,
                normal_price=convert_price(normal_usd, currency, exchange_rate),
                sale_price=convert_price(sale_usd, currency, exchange_rate),
                normal_price_usd=normal_usd,
                sale_price_usd=sale_usd,
                discount_percent=round(float(item["savings"]), 1),
                metacritic_score=_parse_optional_int(item.get("metacriticScore")),
                steam_rating_percent=_parse_optional_int(item.get("steamRatingPercent")),
                thumb=item.get("thumb", ""),
                deal_url=f"{CHEAPSHARK_REDIRECT_BASE}{item['dealID']}",
            )
        )

    return deals