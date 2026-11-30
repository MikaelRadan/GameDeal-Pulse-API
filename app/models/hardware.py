"""
SQLAlchemy ORM Models (Floor 2 Catalog, Price History & Watchlist)
------------------------------------------------------------------
Defines the three core relational database tables:
1. `hardware_products`: Tracked gaming hardware items and imported Kaggle GPUs.
2. `price_history`: Chronological price snapshots used for Phase-3 ML regression.
3. `watchlist_items`: User-defined target prices for automatic drop alerts.
"""

from datetime import date, datetime, timezone
from typing import Optional

from sqlalchemy import Date, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class HardwareProduct(Base):
    """Floor-2 catalog table for the 5 tracked gaming hardware brands and Kaggle GPUs."""

    __tablename__ = "hardware_products"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False, unique=True)
    brand_slug: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    brand_name: Mapped[str] = mapped_column(String(60), nullable=False)
    category: Mapped[str] = mapped_column(String(50), nullable=False)
    normal_price_usd: Mapped[float] = mapped_column(Float, nullable=False)
    current_price_usd: Mapped[float] = mapped_column(Float, nullable=False)
    specs: Mapped[str] = mapped_column(Text, default="")
    image_url: Mapped[str] = mapped_column(String(300), default="")
    # Store UTC timestamps automatically on row creation and every subsequent update
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    # Cascade deletes ensure removing a product cleans up its history and watchlist entries
    price_history: Mapped[list["PriceHistory"]] = relationship(
        back_populates="product",
        cascade="all, delete-orphan",
    )
    watchlist_entries: Mapped[list["WatchlistItem"]] = relationship(
        back_populates="product",
        cascade="all, delete-orphan",
    )


class PriceHistory(Base):
    """Daily historical price records used for trend tracking and Phase-3 ML regression."""

    __tablename__ = "price_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    product_id: Mapped[int] = mapped_column(
        ForeignKey("hardware_products.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    recorded_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    price_usd: Mapped[float] = mapped_column(Float, nullable=False)
    # Tracks data provenance (e.g. 'simulated_baseline', 'kaggle_gpu_retail', 'manual_update')
    source: Mapped[str] = mapped_column(String(50), default="seed")

    product: Mapped["HardwareProduct"] = relationship(back_populates="price_history")


class WatchlistItem(Base):
    """User target prices for automatic price-drop alert detection."""

    __tablename__ = "watchlist_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    product_id: Mapped[int] = mapped_column(
        ForeignKey("hardware_products.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    target_price_usd: Mapped[float] = mapped_column(Float, nullable=False)
    note: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
    )

    product: Mapped["HardwareProduct"] = relationship(back_populates="watchlist_entries")