"""
Phase 4 API Router — Currency Exchange Rates
--------------------------------------------
Exposes a lightweight endpoint to inspect active USD-based conversion rates
(`USD`, `EUR`, `IRR`), the active rate source (live API vs. offline fallback),
and the in-memory cache TTL.
"""

from fastapi import APIRouter

from app.schemas.currency import ExchangeRatesResponse
from app.services.currency import CACHE_TTL_SECONDS, get_exchange_rates

router = APIRouter(prefix="/currency", tags=["Phase 4 — Multi-Currency Engine"])


@router.get("/rates", response_model=ExchangeRatesResponse)
async def read_exchange_rates() -> ExchangeRatesResponse:
    """Return current USD -> EUR / IRR exchange rates and cache provenance."""
    rates, source = await get_exchange_rates()
    return ExchangeRatesResponse(
        base_currency="USD",
        rates=rates,
        source=source,
        cache_ttl_seconds=CACHE_TTL_SECONDS,
    )