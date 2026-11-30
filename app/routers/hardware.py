"""
Floor 2 API Router — Gaming Hardware Catalog (CRUD)
---------------------------------------------------
Provides endpoints for browsing tracked gaming hardware brands and products,
inspecting recent price history with multi-currency conversion (USD / EUR / IRR),
creating new tracked items, updating prices (upserting today's `PriceHistory`),
and deleting products.
"""

from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.hardware import HardwareProduct, PriceHistory
from app.schemas.currency import CurrencyCode
from app.schemas.hardware import (
    BRAND_NAMES,
    BrandInfo,
    BrandSlug,
    HardwareCatalogResponse,
    HardwarePriceUpdate,
    HardwareProductCreate,
    HardwareProductDetail,
    HardwareProductOut,
    HardwareSortOption,
    PriceHistoryPoint,
)
from app.services.currency import convert_price, get_exchange_rates_sync

# Group all Floor-2 hardware catalog endpoints under the `/hardware` prefix
router = APIRouter(prefix="/hardware", tags=["Floor 2 — Gaming Hardware (Tracked Catalog)"])


def _calculate_discount(normal_price: float, current_price: float) -> float:
    """Compute percentage discount off MSRP; returns 0.0 when no discount applies."""
    if normal_price > 0 and current_price < normal_price:
        return round(((normal_price - current_price) / normal_price) * 100, 1)
    return 0.0


def _serialize_product(
    product: HardwareProduct,
    currency: CurrencyCode = CurrencyCode.USD,
    exchange_rate: float = 1.0,
) -> HardwareProductOut:
    """Convert an ORM HardwareProduct row into a response schema with currency conversion."""
    normal_usd = round(product.normal_price_usd, 2)
    current_usd = round(product.current_price_usd, 2)
    return HardwareProductOut(
        id=product.id,
        name=product.name,
        brand_slug=product.brand_slug,
        brand_name=product.brand_name,
        category=product.category,
        currency=currency.value,
        normal_price=convert_price(normal_usd, currency, exchange_rate),
        current_price=convert_price(current_usd, currency, exchange_rate),
        normal_price_usd=normal_usd,
        current_price_usd=current_usd,
        discount_percent=_calculate_discount(normal_usd, current_usd),
        specs=product.specs,
        image_url=product.image_url,
        updated_at=product.updated_at,
    )


def _apply_sort(
    items: list[HardwareProductOut], sort_by: HardwareSortOption
) -> list[HardwareProductOut]:
    """Sort serialized products in memory according to the requested HardwareSortOption."""
    if sort_by == HardwareSortOption.discount:
        return sorted(items, key=lambda p: p.discount_percent, reverse=True)
    if sort_by == HardwareSortOption.price_asc:
        return sorted(items, key=lambda p: p.current_price_usd)
    if sort_by == HardwareSortOption.price_desc:
        return sorted(items, key=lambda p: p.current_price_usd, reverse=True)
    return sorted(items, key=lambda p: p.name.lower())


@router.get("/brands", response_model=list[BrandInfo])
def list_hardware_brands(db: Session = Depends(get_db)) -> list[BrandInfo]:
    """List all 5 supported Floor-2 gaming hardware brands with product counts."""
    # Aggregate product counts per brand slug in a single grouped SQL query
    rows = db.execute(
        select(HardwareProduct.brand_slug, func.count(HardwareProduct.id)).group_by(
            HardwareProduct.brand_slug
        )
    ).all()
    counts = {slug: count for slug, count in rows}

    return [
        BrandInfo(
            slug=slug,
            name=name,
            product_count=counts.get(slug.value, 0),
        )
        for slug, name in BRAND_NAMES.items()
    ]


@router.get("/products", response_model=HardwareCatalogResponse)
def list_all_hardware_products(
    category: Optional[str] = Query(default=None, description="Filter by category (e.g. GPU, Mouse)"),
    max_price: Optional[float] = Query(default=None, ge=0, description="Max current price in USD"),
    search: Optional[str] = Query(default=None, min_length=2, description="Search in product name"),
    sort_by: HardwareSortOption = Query(default=HardwareSortOption.discount),
    currency: CurrencyCode = Query(default=CurrencyCode.USD, description="Display currency (USD, EUR, IRR)"),
    db: Session = Depends(get_db),
) -> HardwareCatalogResponse:
    """List tracked gaming hardware across all Floor-2 brands."""
    rates, _ = get_exchange_rates_sync()
    rate = rates[currency.value]

    # Dynamically chain optional SQL filters before executing the query
    stmt = select(HardwareProduct)
    if category:
        stmt = stmt.where(func.lower(HardwareProduct.category) == category.strip().lower())
    if max_price is not None:
        stmt = stmt.where(HardwareProduct.current_price_usd <= max_price)
    if search:
        stmt = stmt.where(HardwareProduct.name.ilike(f"%{search.strip()}%"))

    products = db.scalars(stmt).all()
    serialized = _apply_sort(
        [_serialize_product(p, currency, rate) for p in products],
        sort_by,
    )

    return HardwareCatalogResponse(
        brand="All 5 Hardware Brands",
        currency=currency.value,
        exchange_rate=rate,
        count=len(serialized),
        products=serialized,
    )


@router.get("/brands/{brand_slug}/products", response_model=HardwareCatalogResponse)
def get_brand_products(
    brand_slug: BrandSlug,
    category: Optional[str] = Query(default=None, description="Filter by category"),
    max_price: Optional[float] = Query(default=None, ge=0, description="Max current price in USD"),
    sort_by: HardwareSortOption = Query(default=HardwareSortOption.discount),
    currency: CurrencyCode = Query(default=CurrencyCode.USD, description="Display currency (USD, EUR, IRR)"),
    db: Session = Depends(get_db),
) -> HardwareCatalogResponse:
    """Fetch tracked products for a single Floor-2 gaming hardware brand."""
    rates, _ = get_exchange_rates_sync()
    rate = rates[currency.value]

    stmt = select(HardwareProduct).where(HardwareProduct.brand_slug == brand_slug.value)
    if category:
        stmt = stmt.where(func.lower(HardwareProduct.category) == category.strip().lower())
    if max_price is not None:
        stmt = stmt.where(HardwareProduct.current_price_usd <= max_price)

    products = db.scalars(stmt).all()
    serialized = _apply_sort(
        [_serialize_product(p, currency, rate) for p in products],
        sort_by,
    )

    return HardwareCatalogResponse(
        brand=BRAND_NAMES[brand_slug],
        currency=currency.value,
        exchange_rate=rate,
        count=len(serialized),
        products=serialized,
    )


@router.get("/products/{product_id}", response_model=HardwareProductDetail)
def get_hardware_product_detail(
    product_id: int,
    history_days: int = Query(default=30, ge=1, le=365),
    currency: CurrencyCode = Query(default=CurrencyCode.USD, description="Display currency (USD, EUR, IRR)"),
    db: Session = Depends(get_db),
) -> HardwareProductDetail:
    """Retrieve a single hardware product along with its recent price history."""
    product = db.get(HardwareProduct, product_id)
    if not product:
        raise HTTPException(status_code=404, detail="Hardware product not found.")

    rates, _ = get_exchange_rates_sync()
    rate = rates[currency.value]

    # Fetch the most recent N records descending, then reverse for chronological display
    history_rows = db.scalars(
        select(PriceHistory)
        .where(PriceHistory.product_id == product_id)
        .order_by(PriceHistory.recorded_date.desc())
        .limit(history_days)
    ).all()

    base = _serialize_product(product, currency, rate)
    return HardwareProductDetail(
        **base.model_dump(),
        exchange_rate=rate,
        recent_history=[
            PriceHistoryPoint(
                recorded_date=row.recorded_date,
                price_usd=round(row.price_usd, 2),
                price=convert_price(round(row.price_usd, 2), currency, rate),
                source=row.source,
            )
            for row in reversed(history_rows)
        ],
    )


@router.post(
    "/products",
    response_model=HardwareProductOut,
    status_code=status.HTTP_201_CREATED,
)
def create_hardware_product(
    payload: HardwareProductCreate,
    db: Session = Depends(get_db),
) -> HardwareProductOut:
    """Add a new gaming hardware product and record its initial price history point."""
    # Prevent duplicate product names using a case-insensitive check
    existing = db.scalar(
        select(HardwareProduct).where(func.lower(HardwareProduct.name) == payload.name.strip().lower())
    )
    if existing:
        raise HTTPException(
            status_code=409,
            detail="A hardware product with this name already exists.",
        )

    product = HardwareProduct(
        name=payload.name.strip(),
        brand_slug=payload.brand_slug.value,
        brand_name=BRAND_NAMES[payload.brand_slug],
        category=payload.category.strip(),
        normal_price_usd=round(payload.normal_price_usd, 2),
        current_price_usd=round(payload.current_price_usd, 2),
        specs=payload.specs.strip(),
        image_url=payload.image_url.strip(),
    )
    db.add(product)
    # Flush assigns the primary key `product.id` so it can be linked to PriceHistory
    db.flush()

    db.add(
        PriceHistory(
            product_id=product.id,
            recorded_date=date.today(),
            price_usd=product.current_price_usd,
            source="manual_create",
        )
    )
    db.commit()
    db.refresh(product)
    return _serialize_product(product)


@router.patch("/products/{product_id}/price", response_model=HardwareProductOut)
def update_hardware_price(
    product_id: int,
    payload: HardwarePriceUpdate,
    db: Session = Depends(get_db),
) -> HardwareProductOut:
    """Update a product's tracked price and log today's price point in Price History."""
    product = db.get(HardwareProduct, product_id)
    if not product:
        raise HTTPException(status_code=404, detail="Hardware product not found.")

    product.current_price_usd = round(payload.current_price_usd, 2)
    if payload.normal_price_usd is not None:
        product.normal_price_usd = round(payload.normal_price_usd, 2)

    # Upsert today's snapshot so multiple updates on the same day do not create duplicates
    today = date.today()
    today_record = db.scalar(
        select(PriceHistory).where(
            PriceHistory.product_id == product_id,
            PriceHistory.recorded_date == today,
        )
    )
    if today_record:
        today_record.price_usd = product.current_price_usd
        today_record.source = "manual_update"
    else:
        db.add(
            PriceHistory(
                product_id=product.id,
                recorded_date=today,
                price_usd=product.current_price_usd,
                source="manual_update",
            )
        )

    db.commit()
    db.refresh(product)
    return _serialize_product(product)


@router.delete("/products/{product_id}")
def delete_hardware_product(
    product_id: int,
    db: Session = Depends(get_db),
) -> dict[str, str | int]:
    """Delete a hardware product along with its price history and watchlist entries."""
    product = db.get(HardwareProduct, product_id)
    if not product:
        raise HTTPException(status_code=404, detail="Hardware product not found.")

    deleted_name = product.name
    # Cascading ORM relationships automatically delete child PriceHistory and Watchlist rows
    db.delete(product)
    db.commit()
    return {"message": f"Deleted '{deleted_name}' successfully.", "deleted_id": product_id}