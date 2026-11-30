<div align="center">
  <img src="app/static/assets/MR_logo_clean.jpg" alt="MR RigRadar Logo" width="105"/>
  <h1>🎯 MR RigRadar — PC Game Deal &amp; Hardware Price Intelligence</h1>
  <p>
    <strong>Full-Stack FastAPI + SQLite Platform Combining Live 5-Store PC Game Deal Aggregation, 5-Brand Gaming Hardware &amp; Kaggle GPU Tracking, Leakage-Free ML Price Forecasting, a Live 3-Currency FX Engine (USD / EUR / IRR), and an Interactive Dark Gaming Dashboard</strong>
  </p>

  <p>
    <img src="https://img.shields.io/badge/Python-3.11+-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python"/>
    <img src="https://img.shields.io/badge/FastAPI-Backend%20API-009688?style=for-the-badge&logo=fastapi&logoColor=white" alt="FastAPI"/>
    <img src="https://img.shields.io/badge/SQLAlchemy-SQLite-CC2927?style=for-the-badge&logo=sqlite&logoColor=white" alt="SQLite"/>
    <img src="https://img.shields.io/badge/Scikit--Learn-ML%20Forecasting-F7931E?style=for-the-badge&logo=scikitlearn&logoColor=white" alt="Scikit-Learn"/>
    <img src="https://img.shields.io/badge/Chart.js-Interactive%20UI-FF6384?style=for-the-badge&logo=chartdotjs&logoColor=white" alt="Chart.js"/>
    <img src="https://img.shields.io/badge/Pytest-5%2F5%20Passing-10B981?style=for-the-badge&logo=pytest&logoColor=white" alt="Pytest"/>
  </p>

  <p>
    <a href="YOUR_LIVE_APP_URL/ui"><strong>🚀 Launch Live Web Dashboard</strong></a>
    &nbsp;•&nbsp;
    <a href="YOUR_LIVE_APP_URL/docs"><strong>📘 Interactive Swagger API Docs</strong></a>
    &nbsp;•&nbsp;
    <a href="TECHNICAL_REPORT.md"><strong>📄 Full Engineering &amp; Technical Report</strong></a>
  </p>
</div>

---

## 📌 Executive Highlights

| Architectural Dimension | Implemented Engineering Capability |
| :--- | :--- |
| **Floor 1 — Live Game Deals** | Real-time async aggregation via CheapShark API across **5 PC Storefronts** (`Steam`, `Epic Games`, `GOG`, `Humble Store`, `Fanatical`) with search, max-price filter, and multi-criteria sorting |
| **Floor 2 — Hardware Catalog** | Relational SQLite catalog (`SQLAlchemy`) tracking **5 Gaming Hardware Brands** (`ASUS ROG`, `Razer`, `Logitech G`, `SteelSeries`, `Corsair`) plus real **Kaggle GPU** historical price time-series |
| **Watchlist & Alert Engine** | Full CRUD target-price monitoring (`POST / GET / DELETE`) with instant `alert_triggered` evaluation, `alerts_only` filtering, and live header notification badge |
| **Phase 3 — ML Price Forecasting** | Leakage-free chronological train/test evaluation comparing **Linear Regression** and **Polynomial Regression (`deg=2`)** with `auto` lowest-RMSE selection across `7 / 14 / 30`-day horizons (`MAE`, `RMSE`, `R²`) |
| **Phase 4 — Multi-Currency FX Engine** | USD-canonical storage with live **`USD / EUR / IRR`** conversion (`open.er-api.com`), in-memory TTL caching, automatic fallback rates, and whole-integer IRR formatting |
| **Phase 5 — Dark Gaming Dashboard** | Zero-build vanilla HTML/CSS/JS interface served on `/ui` with live currency switching, custom `MR` brand favicon/logo, and interactive `Chart.js` forecast modals |
| **Phase 6 — Automated Verification** | Isolated end-to-end **`pytest`** suite (**`5 passed`**) using `sqlite:///:memory:` (`StaticPool`) and deterministic FX mocking with zero mutation of production data |

---

## 🖼️ Live Interface Previews (`/ui`)

Served directly by FastAPI with zero frontend build tooling required, the **MR RigRadar** dark gaming UI synchronizes live exchange rates across all views without page reloads:

### 🎮 Floor 1 — Live PC Game Deals & Multi-Currency Switcher
Filter live discounts across all 5 PC storefronts, search by title, cap maximum USD price, sort by Deal Rating / Savings / Price / Metacritic, and toggle instantaneously between **`USD $`**, **`EUR €`**, and **`IRR ﷼`**.

<p align="center">
  <img src="app/static/assets/preview_deals.jpg" alt="MR RigRadar — Floor 1 Live PC Game Deals" width="95%"/>
</p>

### 🖥️ Floor 2 — Gaming Hardware Catalog (5 Brands + Kaggle GPUs)
Browse tracked peripherals and real Kaggle GPU entries by brand or category (`GPU`, `Mouse`, `Keyboard`, `Headset`, `Monitor`, `Memory`) with discount badges and one-click access to ML forecasting or watchlist tracking.

<p align="center">
  <img src="app/static/assets/preview_hardware.jpg" alt="MR RigRadar — Floor 2 Gaming Hardware Catalog" width="95%"/>
</p>

### 📈 Interactive ML Price Forecast Modal (`Chart.js`)
Compare historical actual prices against dashed future regression forecasts (`Linear`, `Polynomial deg=2`, `Auto`) across `7 / 14 / 30`-day horizons with live KPI delta cards and holdout `MAE / RMSE / R²` metrics.

<p align="center">
  <img src="app/static/assets/preview_ml_forecast.png" alt="MR RigRadar — ML Price Forecast Modal" width="95%"/>
</p>

### 🔔 Watchlist & Real-Time Price-Drop Alerts
One-click `+ Watch` pre-fills any hardware item into the target-price form, highlights instant **`TARGET HIT`** triggers, supports `Show triggered alerts only`, and persists state cleanly in SQLite.

<p align="center">
  <img src="app/static/assets/preview_watchlist.jpg" alt="MR RigRadar — Watchlist & Price-Drop Alerts" width="95%"/>
</p>

---

## ⚙️ System Architecture & 5+5 Data Flow

```text
                      Web Browser (/ui)  •  Swagger UI (/docs)  •  API Clients
                                                 │
                                                 ▼
                           ┌───────────────────────────────────────────┐
                           │         FastAPI Application Core          │
                           │    (app/main.py + Modular APIRouters)     │
                           └───────┬─────────────┬─────────────┬───────┘
                                   │             │             │
            ┌──────────────────────┘             │             └──────────────────────┐
            ▼                                    ▼                                    ▼
┌───────────────────────┐          ┌───────────────────────────┐          ┌───────────────────────┐
│   Floor 1: Stores     │          │  Floor 2: Hardware & ML   │          │  Multi-Currency FX    │
│   /stores/*           │          │  /hardware/* /watchlist/* │          │  /currency/rates      │
│                       │          │  /products/{id}/predict   │          │                       │
│  Async httpx Client   │          │                           │          │  Live Open ER API     │
│  ──► CheapShark API   │          │  SQLAlchemy ORM (SQLite)  │          │  + In-Memory TTL Cache│
│  (5 PC Storefronts)   │          │  + Scikit-Learn Forecaster│          │  + Fallback Guardrail │
└───────────────────────┘          └───────────────────────────┘          └───────────────────────┘
                                                 │
                                                 ▼
                                   data/gamedeal.db (SQLite)
                            Hardware Products • PriceHistory • Watchlist
```

---

## 🔌 Core API Endpoints

Full interactive schemas and live try-it-out controls are exposed at **`/docs`** (Swagger UI) and **`/redoc`**:

| Domain | Method & Endpoint | Description |
| :--- | :--- | :--- |
| **Health & UI** | `GET /`, `GET /health`, `GET /ui` | Liveness probes, project metadata, and interactive dark web dashboard |
| **Floor 1 (Deals)** | `GET /stores/` | Lists the 5 supported PC game storefronts and metadata |
| **Floor 1 (Deals)** | `GET /stores/deals` | Fetches live discounted games with store, title, price, sort & currency filters |
| **Floor 2 (Hardware)** | `GET / POST /hardware/products` | Lists filtered/sorted hardware catalog or adds a new tracked hardware item |
| **Floor 2 (Hardware)** | `GET / PATCH / DELETE /hardware/products/{id}` | Retrieves item details, updates current USD price (`PATCH .../price`), or deletes product |
| **Watchlist** | `GET / POST / DELETE /watchlist/` | Manages target-price alerts with `alerts_only=true` and multi-currency conversion |
| **ML Forecasting** | `GET /products/{id}/predict` | Runs leakage-free Linear / Polynomial (`deg=2`) / Auto price forecasting (`7–30` days) |
| **FX Engine** | `GET /currency/rates` | Returns cached live `USD → EUR / IRR` conversion rates and rate source metadata |

---

## 🔬 Honest Methodological Limitations

- **Short-Horizon Extrapolation Boundaries:** Time-index regression (`Linear` and `Polynomial deg=2`) captures smooth local price drift over `7–30` days but cannot predict sudden external market shocks (e.g., surprise GPU launches, flash sales, or supply shortages). Quadratic curves can also bend sharply on noisy series, which is why **Linear Regression** is set as the conservative default alongside explicit model comparison metrics.
- **FX Cache TTL vs. Real-Time Market Spread:** Exchange rates are fetched from `open.er-api.com` and cached in memory to prevent upstream rate-limiting and latency spikes. Displayed `EUR` and `IRR` values reflect reference interbank FX rates rather than localized retail street pricing or import tariffs.
- **Single-File SQLite on Cloud PaaS:** SQLite (`data/gamedeal.db`) provides zero-config portability for local execution and demos; on ephemeral free-tier cloud containers that reset local disk on restart, persistent production deployments should attach a mounted volume or swap `DATABASE_URL` to managed PostgreSQL.
- **Pull-Based Alert Checking:** Watchlist triggers (`alert_triggered`) evaluate on demand against current stored prices rather than pushing unsolicited SMS/email notifications; background scheduling (e.g., `APScheduler` + Telegram/webhook dispatch) is an intended future extension.

---

## 🗂️ Repository Structure

```text
MR-RigRadar/
├── app/
│   ├── main.py                            # FastAPI entry point, lifespan DB boot, static mount & routers
│   ├── database.py                        # SQLAlchemy engine, SessionLocal & Base declaration
│   ├── models/                            # ORM models (HardwareProduct, PriceHistory, WatchlistItem)
│   ├── routers/                           # Modular API routes (stores, hardware, watchlist, predict, currency)
│   ├── schemas/                           # Pydantic request/response validation schemas
│   ├── services/                          # Business logic (CheapShark client, ML forecaster, FX cache engine)
│   └── static/
│       ├── index.html                     # Phase-5 dark gaming SPA dashboard
│       ├── styles.css                     # Responsive dark-theme styling & modal layout
│       ├── app.js                         # Frontend state, currency engine & Chart.js rendering
│       └── assets/
│           ├── app_icon.ico               # Transparent MR brand icon & browser favicon
│           ├── MR_logo_clean.jpg          # High-resolution MR branding crest
│           ├── preview_deals.jpg          # UI preview: Floor 1 live game deals
│           ├── preview_hardware.jpg       # UI preview: Floor 2 hardware catalog
│           ├── preview_ml_forecast.png    # UI preview: Chart.js ML forecast modal
│           └── preview_watchlist.jpg      # UI preview: Watchlist & price-drop alerts
├── data/
│   └── gamedeal.db                        # SQLite database seeded with 5 brands + Kaggle GPU histories
├── notebooks/                             # Data exploration & ML prototyping notebooks
├── tests/
│   └── test_api.py                        # 5-test automated pytest suite (isolated in-memory SQLite)
├── .gitignore                             # Excludes .venv/, caches, secrets & OS metadata
├── README.md                              # Project overview, visual previews & quickstart guide
├── TECHNICAL_REPORT.md                    # Deep-dive 7-section engineering & ML methodology report
└── requirements.txt                       # Version-pinned Python dependencies
```

---

## ⚡ Quickstart & Local Setup

1. **Clone the repository:**
```bash
git clone https://github.com/MikaelRadan/GameDeal-Pulse-API.git
cd GameDeal-Pulse-API
cd MR-RigRadar
```

2. **Create and activate a virtual environment:**
```bash
python -m venv .venv

# Windows (PowerShell):
.venv\Scripts\Activate.ps1
# Linux / macOS:
source .venv/bin/activate
```

3. **Install pinned dependencies:**
```bash
pip install -r requirements.txt
```

4. **Launch the FastAPI server & Web Dashboard:**
```bash
python -m uvicorn app.main:app --reload
```
Open **`http://127.0.0.1:8000/ui`** for the interactive dashboard or **`http://127.0.0.1:8000/docs`** for Swagger API documentation.

5. **Run the automated end-to-end test suite:**
```bash
python -m pytest -v
```

---

<div align="center">
  <img src="app/static/assets/MR_logo_clean.jpg" alt="MR Logo" width="52" />
  <p>Engineered by <strong><a href="https://github.com/MikaelRadan">Mikael Radan</a></strong></p>
</div>