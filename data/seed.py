"""
Database Seeding Script (Floor 2 Baseline Catalog)
--------------------------------------------------
Populates the local SQLite database with 15 flagship gaming hardware products
across the 5 Floor-2 brands (3 items per brand), generates a deterministic
60-day simulated price history for each item, and inserts 2 sample watchlist
alerts (one triggered, one pending) for immediate API demonstration.
"""

from datetime import date, timedelta
from pathlib import Path
import random
import sys

# Allow running directly as `python data/seed.py` from the project root
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app.database import Base, SessionLocal, engine
from app.models.hardware import HardwareProduct, PriceHistory, WatchlistItem

# Baseline Floor-2 catalog: 15 gaming hardware products (3 items per tracked brand)
SEED_PRODUCTS = [
    # 1. ASUS ROG
    {
        "name": "ASUS ROG Strix RTX 4070 Super OC",
        "brand_slug": "asus_rog",
        "brand_name": "ASUS ROG",
        "category": "GPU",
        "normal_price_usd": 699.99,
        "current_price_usd": 619.99,
        "specs": "12GB GDDR6X, Triple Axial-tech Fans, PCIe 4.0",
    },
    {
        "name": "ASUS ROG Azoth Wireless 75% Keyboard",
        "brand_slug": "asus_rog",
        "brand_name": "ASUS ROG",
        "category": "Keyboard",
        "normal_price_usd": 249.99,
        "current_price_usd": 199.99,
        "specs": "OLED Display, Hot-Swappable NX Switches, Tri-Mode Wireless",
    },
    {
        "name": "ASUS ROG Swift OLED PG27AQDM 27\" 240Hz",
        "brand_slug": "asus_rog",
        "brand_name": "ASUS ROG",
        "category": "Monitor",
        "normal_price_usd": 899.99,
        "current_price_usd": 749.99,
        "specs": "1440p OLED, 0.03ms GTG, G-SYNC Compatible",
    },
    # 2. Razer
    {
        "name": "Razer DeathAdder V3 Pro Wireless",
        "brand_slug": "razer",
        "brand_name": "Razer",
        "category": "Mouse",
        "normal_price_usd": 149.99,
        "current_price_usd": 119.99,
        "specs": "63g Ultra-Lightweight, Focus Pro 30K Optical Sensor",
    },
    {
        "name": "Razer Huntsman V3 Pro TKL",
        "brand_slug": "razer",
        "brand_name": "Razer",
        "category": "Keyboard",
        "normal_price_usd": 219.99,
        "current_price_usd": 179.99,
        "specs": "Analog Optical Switches Gen-2, Rapid Trigger Mode",
    },
    {
        "name": "Razer BlackShark V2 Pro (2023)",
        "brand_slug": "razer",
        "brand_name": "Razer",
        "category": "Headset",
        "normal_price_usd": 199.99,
        "current_price_usd": 159.99,
        "specs": "HyperSpeed Wireless, Super Wideband Mic, 70h Battery",
    },
    # 3. Logitech G
    {
        "name": "Logitech G PRO X SUPERLIGHT 2",
        "brand_slug": "logitech_g",
        "brand_name": "Logitech G",
        "category": "Mouse",
        "normal_price_usd": 159.99,
        "current_price_usd": 134.99,
        "specs": "60g, HERO 2 Sensor 32K DPI, LIGHTFORCE Hybrid Switches",
    },
    {
        "name": "Logitech G915 X LIGHTSPEED Wireless",
        "brand_slug": "logitech_g",
        "brand_name": "Logitech G",
        "category": "Keyboard",
        "normal_price_usd": 229.99,
        "current_price_usd": 189.99,
        "specs": "Low-Profile GL Tactile Switches, Aluminum Top Plate",
    },
    {
        "name": "Logitech G PRO X 2 LIGHTSPEED Headset",
        "brand_slug": "logitech_g",
        "brand_name": "Logitech G",
        "category": "Headset",
        "normal_price_usd": 249.99,
        "current_price_usd": 209.99,
        "specs": "50mm Graphene Drivers, Bluetooth + LIGHTSPEED, 50h Battery",
    },
    # 4. SteelSeries
    {
        "name": "SteelSeries Apex Pro TKL Gen 3",
        "brand_slug": "steelseries",
        "brand_name": "SteelSeries",
        "category": "Keyboard",
        "normal_price_usd": 219.99,
        "current_price_usd": 184.99,
        "specs": "OmniPoint 3.0 Hall Effect Switches, Rapid Tap & Protection Mode",
    },
    {
        "name": "SteelSeries Arctis Nova Pro Wireless",
        "brand_slug": "steelseries",
        "brand_name": "SteelSeries",
        "category": "Headset",
        "normal_price_usd": 349.99,
        "current_price_usd": 279.99,
        "specs": "Active Noise Cancellation, Dual Swappable Batteries, GameDAC",
    },
    {
        "name": "SteelSeries Aerox 5 Wireless",
        "brand_slug": "steelseries",
        "brand_name": "SteelSeries",
        "category": "Mouse",
        "normal_price_usd": 139.99,
        "current_price_usd": 99.99,
        "specs": "74g, 9 Programmable Buttons, IP54 AquaBarrier",
    },
    # 5. Corsair
    {
        "name": "Corsair K70 MAX Magnetic-Mechanical",
        "brand_slug": "corsair",
        "brand_name": "Corsair",
        "category": "Keyboard",
        "normal_price_usd": 229.99,
        "current_price_usd": 179.99,
        "specs": "MGX Adjustable Magnetic Switches, 8000Hz Hyper-Polling",
    },
    {
        "name": "Corsair HS80 MAX Wireless Headset",
        "brand_slug": "corsair",
        "brand_name": "Corsair",
        "category": "Headset",
        "normal_price_usd": 179.99,
        "current_price_usd": 139.99,
        "specs": "Dolby Atmos, Sonarworks SoundID, 65h Wireless Battery",
    },
    {
        "name": "Corsair Vengeance RGB DDR5 32GB (2x16GB) 6000MHz",
        "brand_slug": "corsair",
        "brand_name": "Corsair",
        "category": "Memory",
        "normal_price_usd": 124.99,
        "current_price_usd": 99.99,
        "specs": "CL30, Intel XMP 3.0 & AMD EXPO, 10-Zone Dynamic RGB",
    },
]


def _generate_price_series(
    normal_price: float,
    current_price: float,
    days: int,
    rng: random.Random,
) -> list[tuple[date, float]]:
    """Create a 60-day historical price series with gradual drift and a seasonal promo dip."""
    today = date.today()
    series: list[tuple[date, float]] = []

    for offset in range(days - 1, -1, -1):
        record_date = today - timedelta(days=offset)
        progress = (days - 1 - offset) / max(days - 1, 1)

        if offset == 0:
            # Anchor today's snapshot strictly to the product's current catalog price
            price = current_price
        else:
            # Gradual trend from normal_price toward current_price + small market noise
            trend = normal_price + (current_price - normal_price) * progress
            noise = rng.uniform(-0.025, 0.025) * normal_price
            price = trend + noise

            # Simulate a realistic mid-cycle seasonal flash sale (e.g., Black Friday dip)
            if 14 <= offset <= 19:
                price *= rng.uniform(0.86, 0.91)

            # Clamp simulated values between 65% of MSRP and full MSRP
            floor_price = round(normal_price * 0.65, 2)
            price = round(max(floor_price, min(normal_price, price)), 2)

        series.append((record_date, price))

    return series


def seed_database() -> None:
    """Create tables and populate initial Floor-2 catalog, price history, and watchlist."""
    Base.metadata.create_all(bind=engine)
    # Use a fixed RNG seed so generated baseline history is reproducible across runs
    rng = random.Random(42)

    with SessionLocal() as db:
        # Idempotency guard: avoid duplicating seed records if the DB is already populated
        existing_count = db.query(HardwareProduct).count()
        if existing_count > 0:
            print(f"Database already seeded ({existing_count} products found). Skipping.")
            return

        created_products: list[HardwareProduct] = []
        history_rows: list[PriceHistory] = []

        for item in SEED_PRODUCTS:
            product = HardwareProduct(**item)
            db.add(product)
            db.flush()  # Assigns product.id before creating child records
            created_products.append(product)

            for rec_date, price_val in _generate_price_series(
                normal_price=product.normal_price_usd,
                current_price=product.current_price_usd,
                days=60,
                rng=rng,
            ):
                history_rows.append(
                    PriceHistory(
                        product_id=product.id,
                        recorded_date=rec_date,
                        price_usd=price_val,
                        source="simulated_baseline",
                    )
                )

        db.add_all(history_rows)

        # Add 2 sample watchlist entries (1 alert triggered, 1 waiting)
        db.add_all(
            [
                WatchlistItem(
                    product_id=created_products[0].id,  # RTX 4070 Super ($619.99)
                    target_price_usd=630.00,
                    note="Alert should trigger immediately (current price is below target)",
                ),
                WatchlistItem(
                    product_id=created_products[3].id,  # Razer DeathAdder V3 Pro ($119.99)
                    target_price_usd=105.00,
                    note="Waiting for a deeper holiday drop",
                ),
            ]
        )

        db.commit()
        print(
            f"Seed complete: {len(created_products)} hardware products, "
            f"{len(history_rows)} price history rows, and 2 sample watchlist items created."
        )


if __name__ == "__main__":
    seed_database()