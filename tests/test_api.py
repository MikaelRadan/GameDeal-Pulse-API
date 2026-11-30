"""
Automated End-to-End API Test Suite (Phase 6)
---------------------------------------------
Verifies Health, Web Dashboard (/ui) & brand logo asset, Floor 1 metadata,
Floor 2 CRUD lifecycle, Watchlist alert logic, Phase-3 ML price forecasting,
and Phase-4 multi-currency conversion using an isolated in-memory SQLite
database and deterministic FX rates.
"""

from datetime import date, timedelta
import time

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app
from app.models.hardware import PriceHistory
from app.services import currency as currency_service

# Isolated in-memory SQLite database so tests never modify `data/gamedeal.db`
TEST_DATABASE_URL = "sqlite:///:memory:"
test_engine = create_engine(
    TEST_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)


def override_get_db():
    """Provide a fresh isolated database session for each test request."""
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture(autouse=True)
def setup_test_environment():
    """Reset the in-memory database and seed deterministic FX rates before each test."""
    Base.metadata.drop_all(bind=test_engine)
    Base.metadata.create_all(bind=test_engine)
    app.dependency_overrides[get_db] = override_get_db

    # Pre-warm FX cache so currency conversion tests run offline and deterministically
    currency_service._RATE_CACHE["rates"] = {
        "USD": 1.0,
        "EUR": 0.90,
        "IRR": 50000.0,
    }
    currency_service._RATE_CACHE["source"] = "test_mock"
    currency_service._RATE_CACHE["expires_at"] = time.time() + 3600

    yield

    app.dependency_overrides.clear()


client = TestClient(app)


def test_health_root_dashboard_and_logo():
    """Verify core liveness endpoints, Phase-5 dashboard HTML, and brand logo asset."""
    root_res = client.get("/")
    assert root_res.status_code == 200
    assert root_res.json()["status"] == "running"
    assert root_res.json()["dashboard_url"] == "/ui"

    health_res = client.get("/health")
    assert health_res.status_code == 200
    assert health_res.json() == {"status": "ok"}

    ui_res = client.get("/ui")
    assert ui_res.status_code == 200
    assert "MR RigRadar" in ui_res.text

    logo_res = client.get("/static/assets/app_icon.ico")
    assert logo_res.status_code == 200


def test_floor1_stores_and_currency_rates():
    """Verify all 5 Floor-1 stores and the Phase-4 FX rates endpoint."""
    stores_res = client.get("/stores/")
    assert stores_res.status_code == 200
    assert len(stores_res.json()) == 5

    fx_res = client.get("/currency/rates")
    assert fx_res.status_code == 200
    body = fx_res.json()
    assert body["base_currency"] == "USD"
    assert body["rates"]["EUR"] == 0.90
    assert body["rates"]["IRR"] == 50000.0


def test_hardware_crud_and_multi_currency_conversion():
    """Verify POST, GET (USD/EUR/IRR), PATCH, and DELETE on Floor-2 hardware products."""
    # 1. Create product
    create_res = client.post(
        "/hardware/products",
        json={
            "name": "ROG Strix Test Mouse",
            "brand_slug": "asus_rog",
            "category": "Mouse",
            "normal_price_usd": 120.0,
            "current_price_usd": 100.0,
            "specs": "Wireless 36K DPI",
        },
    )
    assert create_res.status_code == 201
    product_id = create_res.json()["id"]

    # 2. Fetch in EUR (100 * 0.90 = 90.0)
    eur_res = client.get(f"/hardware/products/{product_id}?currency=EUR")
    assert eur_res.status_code == 200
    assert eur_res.json()["current_price"] == 90.0
    assert eur_res.json()["current_price_usd"] == 100.0

    # 3. Fetch in IRR (100 * 50000 = 5,000,000 whole integer)
    irr_res = client.get("/hardware/products?currency=IRR")
    assert irr_res.status_code == 200
    assert irr_res.json()["products"][0]["current_price"] == 5000000.0

    # 4. Update price via PATCH
    patch_res = client.patch(
        f"/hardware/products/{product_id}/price",
        json={"current_price_usd": 80.0},
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["current_price_usd"] == 80.0

    # 5. Delete product
    del_res = client.delete(f"/hardware/products/{product_id}")
    assert del_res.status_code == 200
    assert client.get(f"/hardware/products/{product_id}").status_code == 404


def test_watchlist_alert_lifecycle():
    """Verify alert triggering, alerts_only filtering, currency conversion, and deletion."""
    product = client.post(
        "/hardware/products",
        json={
            "name": "Razer Test Headset",
            "brand_slug": "razer",
            "category": "Headset",
            "normal_price_usd": 150.0,
            "current_price_usd": 100.0,
        },
    ).json()

    # Target ($110) >= Current ($100) -> alert must trigger immediately
    wl_create = client.post(
        "/watchlist/",
        json={
            "product_id": product["id"],
            "target_price_usd": 110.0,
            "note": "Buy immediately",
        },
    )
    assert wl_create.status_code == 201
    wl_item = wl_create.json()
    assert wl_item["alert_triggered"] is True

    # Verify alerts_only filter with EUR conversion
    wl_list = client.get("/watchlist/?alerts_only=true&currency=EUR")
    assert wl_list.status_code == 200
    entries = wl_list.json()
    assert len(entries) == 1
    assert entries[0]["current_price"] == 90.0
    assert entries[0]["target_price"] == 99.0

    # Delete watchlist item
    wl_del = client.delete(f"/watchlist/{wl_item['id']}")
    assert wl_del.status_code == 200
    assert client.get("/watchlist/").json() == []


def test_ml_price_prediction_linear_and_polynomial():
    """Seed chronological price history and verify 7-day ML forecasting in IRR."""
    product = client.post(
        "/hardware/products",
        json={
            "name": "Test RTX 4070 GPU",
            "brand_slug": "asus_rog",
            "category": "GPU",
            "normal_price_usd": 650.0,
            "current_price_usd": 550.0,
        },
    ).json()

    # Seed 10 prior daily snapshots (clean downward price drift)
    db = TestingSessionLocal()
    try:
        today = date.today()
        for days_ago in range(10, 0, -1):
            db.add(
                PriceHistory(
                    product_id=product["id"],
                    recorded_date=today - timedelta(days=days_ago),
                    price_usd=550.0 + (days_ago * 5.0),
                    source="test_seed",
                )
            )
        db.commit()
    finally:
        db.close()

    pred_res = client.get(
        f"/products/{product['id']}/predict?horizon_days=7&model=linear&currency=IRR"
    )
    assert pred_res.status_code == 200
    body = pred_res.json()
    assert body["currency"] == "IRR"
    assert body["selected_model"] == "linear"
    assert len(body["forecast_7_days"]) == 7
    assert len(body["model_comparison"]) == 2
    assert body["history_points_used"] == 11