"""
Watchlist & Price-Drop Alerts API Router
----------------------------------------
Manages user-defined target prices for tracked hardware products, evaluates
live alert status by comparing current prices against target thresholds,
converts displayed amounts into USD / EUR / IRR, and supports CRUD operations.
"""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models.hardware import HardwareProduct, WatchlistItem
from app.schemas.currency import CurrencyCode
from app.schemas.hardware import WatchlistCreate, WatchlistItemOut
from app.services.currency import convert_price, get_exchange_rates_sync

# Group all target-price alert endpoints under the `/watchlist` prefix
router = APIRouter(prefix="/watchlist", tags=["Watchlist & Price-Drop Alerts"])


def _serialize_watchlist_item(
    item: WatchlistItem,
    currency: CurrencyCode = CurrencyCode.USD,
    exchange_rate: float = 1.0,
) -> WatchlistItemOut:
    """Serialize a WatchlistItem with live pricing, currency conversion, and alert status."""
    current_usd = round(item.product.current_price_usd, 2)
    target_usd = round(item.target_price_usd, 2)

    current_conv = convert_price(current_usd, currency, exchange_rate)
    target_conv = convert_price(target_usd, currency, exchange_rate)
    # Keep converted difference strictly equal to (current_price - target_price)
    diff_conv = (
        float(round(current_conv - target_conv))
        if currency == CurrencyCode.IRR
        else round(current_conv - target_conv, 2)
    )

    return WatchlistItemOut(
        id=item.id,
        product_id=item.product_id,
        product_name=item.product.name,
        brand_name=item.product.brand_name,
        currency=currency.value,
        exchange_rate=exchange_rate,
        current_price=current_conv,
        target_price=target_conv,
        difference=diff_conv,
        current_price_usd=current_usd,
        target_price_usd=target_usd,
        # Trigger alert once the current tracked price drops to or below the user's target
        alert_triggered=current_usd <= target_usd,
        difference_usd=round(current_usd - target_usd, 2),
        note=item.note,
        created_at=item.created_at,
    )


@router.get("/", response_model=list[WatchlistItemOut])
def list_watchlist(
    alerts_only: bool = Query(
        default=False,
        description="Return only items whose current price is at or below the target price",
    ),
    currency: CurrencyCode = Query(
        default=CurrencyCode.USD,
        description="Display currency (USD, EUR, IRR)",
    ),
    db: Session = Depends(get_db),
) -> list[WatchlistItemOut]:
    """View all watched hardware items and check which price-drop alerts are triggered."""
    rates, _ = get_exchange_rates_sync()
    rate = rates[currency.value]

    # Eager-load the related HardwareProduct in one query to avoid N+1 database lookups
    items = db.scalars(
        select(WatchlistItem)
        .options(joinedload(WatchlistItem.product))
        .order_by(WatchlistItem.created_at.desc())
    ).all()

    serialized = [_serialize_watchlist_item(item, currency, rate) for item in items]
    if alerts_only:
        return [entry for entry in serialized if entry.alert_triggered]
    return serialized


@router.post(
    "/",
    response_model=WatchlistItemOut,
    status_code=status.HTTP_201_CREATED,
)
def add_to_watchlist(
    payload: WatchlistCreate,
    db: Session = Depends(get_db),
) -> WatchlistItemOut:
    """Register a target price alert for a tracked hardware product."""
    # Verify the referenced hardware product exists before creating the alert
    product = db.get(HardwareProduct, payload.product_id)
    if not product:
        raise HTTPException(status_code=404, detail="Hardware product not found.")

    entry = WatchlistItem(
        product_id=payload.product_id,
        target_price_usd=round(payload.target_price_usd, 2),
        note=payload.note.strip() if payload.note else None,
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    # Attach the already-fetched product instance so serialization needs no extra query
    entry.product = product
    return _serialize_watchlist_item(entry)


@router.delete("/{item_id}")
def remove_from_watchlist(
    item_id: int,
    db: Session = Depends(get_db),
) -> dict[str, str | int]:
    """Remove an alert entry from the watchlist."""
    entry = db.get(WatchlistItem, item_id)
    if not entry:
        raise HTTPException(status_code=404, detail="Watchlist item not found.")

    db.delete(entry)
    db.commit()
    return {"message": "Watchlist item removed.", "deleted_id": item_id}