"""
Application Entry Point (FastAPI Server)
----------------------------------------
Initializes the FastAPI application, ensures database tables are created on
startup via lifespan events, mounts the Phase-5 static web dashboard (`/ui`),
registers all feature routers (Floor 1, Floor 2, Watchlist, ML Price
Prediction, and Multi-Currency Engine), and exposes health-check endpoints.
"""

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.database import Base, engine
# Import ORM models so SQLAlchemy registers their tables on Base.metadata before startup
from app.models import hardware as _hardware_models  # noqa: F401
from app.routers.currency import router as currency_router
from app.routers.hardware import router as hardware_router
from app.routers.predict import router as predict_router
from app.routers.stores import router as stores_router
from app.routers.watchlist import router as watchlist_router

# Locate the Phase-5 static frontend directory relative to this module
STATIC_DIR = Path(__file__).resolve().parent / "static"
STATIC_DIR.mkdir(parents=True, exist_ok=True)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Manage application startup/shutdown lifecycle; creates missing DB tables on boot."""
    Base.metadata.create_all(bind=engine)
    yield


# Initialize the main FastAPI instance with metadata displayed in Swagger UI (/docs)
app = FastAPI(
    title="MR RigRadar API",
    description=(
        "Unified API & Web Dashboard for tracking live PC game deals, gaming "
        "hardware prices, ML price forecasting, and multi-currency conversion (USD / EUR / IRR)."
    ),
    version="0.5.0",
    lifespan=lifespan,
)

# Serve CSS, JS, and optional logo assets from `app/static`
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

# Register modular routers for each API domain
app.include_router(stores_router)      # Floor 1: Live 5 PC Game Stores
app.include_router(hardware_router)    # Floor 2: 5 Hardware Brands CRUD Catalog
app.include_router(watchlist_router)   # Target Price Alerts & Watchlist
app.include_router(predict_router)     # Phase 3: ML Price Forecasting
app.include_router(currency_router)    # Phase 4: Multi-Currency Exchange Rates


@app.get("/ui", include_in_schema=False)
async def serve_dashboard():
    """Serve the interactive Phase-5 web dashboard."""
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/", tags=["Health"])
async def root():
    """Return high-level API metadata, dashboard link, supported currencies, and 5+5 architecture."""
    return {
        "project": "MR RigRadar",
        "status": "running",
        "version": "0.5.0",
        "dashboard_url": "/ui",
        "docs_url": "/docs",
        "supported_currencies": ["USD", "EUR", "IRR"],
        "stores_floor_1": ["Steam", "Epic Games", "GOG", "Humble Store", "Fanatical"],
        "brands_floor_2": ["ASUS ROG", "Razer", "Logitech G", "SteelSeries", "Corsair"],
    }


@app.get("/health", tags=["Health"])
async def health_check():
    """Lightweight liveness probe to verify that the API server is responsive."""
    return {"status": "ok"}