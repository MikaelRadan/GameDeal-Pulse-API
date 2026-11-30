"""
Multi-Currency Exchange Rate & Conversion Service (Phase 4)
-----------------------------------------------------------
Fetches live USD -> EUR and USD -> IRR exchange rates from ExchangeRate-API's
open endpoint, caches them in memory for 1 hour to minimize latency, supports
an optional `IRR_RATE_OVERRIDE` environment variable, and falls back safely
if the upstream FX feed is unreachable.
"""

import os
import time
from typing import Any

import httpx

from app.schemas.currency import CurrencyCode

FX_API_URL = "https://open.er-api.com/v6/latest/USD"
CACHE_TTL_SECONDS = 3600  # Cache live rates in RAM for 1 hour

# Safe fallback rates used only when the external FX API is offline or times out
DEFAULT_RATES: dict[str, float] = {
    "USD": 1.0,
    "EUR": 0.92,
    "IRR": 42000.0,
}

# In-memory TTL cache shared between async and sync route handlers
_RATE_CACHE: dict[str, Any] = {
    "expires_at": 0.0,
    "rates": DEFAULT_RATES.copy(),
    "source": "fallback_default",
}


def _apply_env_overrides(rates: dict[str, float], source: str) -> tuple[dict[str, float], str]:
    """Allow overriding the IRR rate via `IRR_RATE_OVERRIDE` environment variable."""
    override_raw = os.getenv("IRR_RATE_OVERRIDE", "").strip()
    if override_raw:
        try:
            custom_irr = float(override_raw)
            if custom_irr > 0:
                rates["IRR"] = custom_irr
                source = f"{source}+irr_env_override"
        except ValueError:
            pass
    return rates, source


def _parse_fx_payload(payload: dict[str, Any]) -> dict[str, float]:
    """Extract USD, EUR, and IRR rates safely from the upstream JSON response."""
    raw_rates = payload.get("rates", {})
    eur_rate = float(raw_rates.get("EUR", DEFAULT_RATES["EUR"]))
    irr_rate = float(raw_rates.get("IRR", DEFAULT_RATES["IRR"]))
    return {
        "USD": 1.0,
        "EUR": round(eur_rate, 6),
        "IRR": round(irr_rate, 2),
    }


def _is_cache_valid() -> bool:
    """Return True when cached exchange rates have not yet expired."""
    return time.time() < float(_RATE_CACHE["expires_at"])


def _update_cache(rates: dict[str, float], source: str) -> tuple[dict[str, float], str]:
    """Store updated rates in the module-level TTL cache."""
    final_rates, final_source = _apply_env_overrides(rates, source)
    _RATE_CACHE["rates"] = final_rates
    _RATE_CACHE["source"] = final_source
    _RATE_CACHE["expires_at"] = time.time() + CACHE_TTL_SECONDS
    return final_rates, final_source


async def get_exchange_rates() -> tuple[dict[str, float], str]:
    """Asynchronously return cached or freshly fetched USD exchange rates."""
    if _is_cache_valid():
        return _RATE_CACHE["rates"], _RATE_CACHE["source"]

    try:
        async with httpx.AsyncClient(timeout=6.0) as client:
            response = await client.get(FX_API_URL)
            response.raise_for_status()
            rates = _parse_fx_payload(response.json())
            return _update_cache(rates, "live_open_er_api")
    except (httpx.HTTPError, ValueError, KeyError):
        # Keep API operational using fallback defaults if upstream FX service fails
        return _update_cache(DEFAULT_RATES.copy(), "fallback_offline")


def get_exchange_rates_sync() -> tuple[dict[str, float], str]:
    """Synchronously return cached or freshly fetched USD exchange rates for DB routes."""
    if _is_cache_valid():
        return _RATE_CACHE["rates"], _RATE_CACHE["source"]

    try:
        with httpx.Client(timeout=6.0) as client:
            response = client.get(FX_API_URL)
            response.raise_for_status()
            rates = _parse_fx_payload(response.json())
            return _update_cache(rates, "live_open_er_api")
    except (httpx.HTTPError, ValueError, KeyError):
        return _update_cache(DEFAULT_RATES.copy(), "fallback_offline")


def convert_price(amount_usd: float, currency: CurrencyCode, rate: float) -> float:
    """Convert a USD amount into the target currency with appropriate decimal precision."""
    converted = amount_usd * rate
    # Iranian Rial (IRR) is displayed as whole integer units; USD and EUR use 2 decimals
    if currency == CurrencyCode.IRR:
        return float(round(converted))
    return round(converted, 2)