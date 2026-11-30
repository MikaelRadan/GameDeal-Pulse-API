<p align="center">
  <img src="app/static/assets/MR_logo_clean.png" alt="MR Logo" width="85" />
</p>

# 📄 Technical Report — MR RigRadar

**Deep-dive engineering documentation covering the 5+5 dual-floor FastAPI architecture, leakage-free machine learning price forecasting, resilient multi-currency caching, and isolated end-to-end automated testing.**

[![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?style=flat&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-REST%20%2B%20SPA-009688?style=flat&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/Database-SQLAlchemy%20%2B%20SQLite-CC2927?style=flat&logo=sqlite&logoColor=white)](https://www.sqlalchemy.org/)
[![ML](https://img.shields.io/badge/ML-Scikit--Learn-F7931E?style=flat&logo=scikitlearn&logoColor=white)](https://scikit-learn.org/)
[![Tests](https://img.shields.io/badge/Pytest-5%2F5%20Passing-10B981?style=flat&logo=pytest&logoColor=white)](tests/test_api.py)

🏠 **Project Overview:** [Back to `README.md`](README.md)  
🧪 **Automated Verification:** [End-to-End Test Suite (`tests/test_api.py`)](tests/test_api.py)  
🚀 **Application Entry Point:** [FastAPI Core (`app/main.py`)](app/main.py)

---

## 🎯 1. Executive Summary & Engineering Goals

PC gamers and hardware buyers navigate two fragmented pricing ecosystems simultaneously: digital game storefronts that run rapid flash sales across competing platforms, and physical PC hardware markets where GPU and peripheral prices drift gradually over weeks. Most consumer trackers either aggregate game discounts alone or store static hardware listings without predictive analytics or localized currency conversion.

**MR RigRadar** was engineered across seven structured phases to unify both ecosystems under five core architectural goals:

1. **Dual-Floor (`5+5`) Domain Separation:** Combine stateless real-time external API aggregation (**Floor 1:** 5 PC game storefronts) with stateful relational persistence (**Floor 2:** 5 gaming hardware brands + real Kaggle GPU time-series and Watchlist alerts) inside one cohesive FastAPI backend.
2. **Leakage-Free Time-Series Forecasting:** Train and evaluate short-horizon hardware price regression models strictly on chronological splits so evaluation metrics (`MAE`, `RMSE`, `R²`) reflect genuine out-of-sample generalization rather than future leakage.
3. **USD-Canonical Multi-Currency Integrity:** Store every historical price, current listing, and watchlist target exclusively in `USD` at the database layer while converting presentation payloads dynamically into `USD`, `EUR`, or `IRR` via a resilient TTL-cached FX engine.
4. **Zero-Build Interactive Visualization:** Deliver a fast, responsive dark gaming dashboard (`/ui`) powered by vanilla HTML/CSS/JS and `Chart.js` directly from FastAPI's static mount—eliminating Node.js build pipelines while preserving real-time UX.
5. **Deterministic Isolated Verification:** Guarantee regression safety across all API domains via an automated `pytest` suite running against an in-memory SQLite database and mocked FX cache—ensuring tests execute offline in seconds without altering production data.

---

## 🏗️ 2. System Architecture & Layered Design

The backend enforces strict separation of concerns across five modular layers: **Routing (`routers/`)**, **Validation (`schemas/`)**, **Domain Services (`services/`)**, **Persistence (`models/` + `database.py`)**, and **Presentation (`static/`)**.

```text
GameDeal-Pulse-API/
├── app/
│   ├── main.py                            # FastAPI lifespan bootstrap, static file mount & router wiring
│   ├── database.py                        # SQLAlchemy engine, session factory & get_db() dependency
│   ├── models/
│   │   └── hardware.py                    # HardwareProduct, PriceHistory & WatchlistItem ORM tables
│   ├── routers/
│   │   ├── stores.py                      # Floor 1: 5 PC Storefronts & live CheapShark deal queries
│   │   ├── hardware.py                    # Floor 2: Hardware CRUD + price update & history logging
│   │   ├── watchlist.py                   # Target-price alert lifecycle & alerts_only filtering
│   │   ├── predict.py                     # Phase 3: ML forecasting endpoint (/products/{id}/predict)
│   │   └── currency.py                    # Phase 4: Live FX rates endpoint (/currency/rates)
│   ├── schemas/                           # Pydantic v2 input/output contracts & validation rules
│   ├── services/                          # CheapShark httpx client, ML engine & TTL FX currency service
│   └── static/
│       ├── index.html                     # Phase-5 dark gaming SPA dashboard
│       ├── styles.css                     # Responsive dark-theme styling & modal layout
│       ├── app.js                         # Client-side state, FX switcher & Chart.js rendering
│       └── assets/
│           ├── app_icon.ico               # Transparent MR brand icon & browser favicon
│           ├── MR_logo_clean.png          # High-resolution MR branding crest
│           ├── preview_deals.png          # UI preview: Floor 1 live game deals
│           ├── preview_hardware.png       # UI preview: Floor 2 hardware catalog
│           ├── preview_ml_forecast.png    # UI preview: Chart.js ML forecast modal
│           └── preview_watchlist.png      # UI preview: Watchlist & price-drop alerts
├── data/
│   └── gamedeal.db                        # Persistent SQLite database
├── notebooks/                             # Exploratory data analysis & Kaggle GPU ingestion notebooks
├── tests/
│   └── test_api.py                        # Phase 6: Automated end-to-end API test suite
├── .gitignore                             # Excludes .venv/, caches, secrets & OS metadata
├── README.md                              # Project overview, visual previews & quickstart guide
├── TECHNICAL_REPORT.md                    # Deep-dive engineering report (this document)
└── requirements.txt                       # Version-pinned Python dependencies
```

### 🔄 Request & Data Flow Pipeline

```text
Client Request (?currency=USD|EUR|IRR)
        │
        ▼
FastAPI Router (Pydantic Validation + Dependency Injection: get_db)
   ├──▶ Floor 1 (/stores/*)    ──► Async httpx ──► CheapShark API ──► Currency Service
   ├──▶ Floor 2 (/hardware/*)  ──► SQLAlchemy  ──► SQLite (USD)   ──► Currency Service
   ├──▶ Watchlist (/watchlist) ──► SQLAlchemy  ──► Trigger Eval   ──► Currency Service
   └──▶ Predict (/predict)     ──► PriceHistory──► Scikit-Learn   ──► Currency Service
                                                        │
                                                        ▼
                                     JSON Response / Interactive Chart.js UI
```

---

## 🗄️ 3. Dual-Floor Data Engineering

### 3.1 Floor 1 — Live Game Deal Aggregation (`app/routers/stores.py`)

Floor 1 avoids stale local game mirrors by querying CheapShark's public deals API asynchronously via `httpx`:

- **Normalized 5-Store Mapping:** Exposes clean internal slugs (`steam`, `epic`, `gog`, `humble`, `fanatical`) mapped deterministically to upstream store IDs so clients never couple to third-party numeric identifiers.
- **Server-Side Filtering & Currency Enrichment:** Supports title search, upper USD price caps, and sorting (`DealRating`, `Savings`, `Price`, `Metacritic`, `Title`) before enriching each deal with both converted prices (`sale_price`, `normal_price`) and canonical base USD values.

### 3.2 Floor 2 — Relational Schema & Watchlist Logic (`app/models/hardware.py`)

Floor 2 persists structured hardware entities and chronological observations in SQLite via SQLAlchemy ORM:

- **`HardwareProduct`:** Stores product metadata (`name`, `brand_slug`, `category`, `specs`), `normal_price_usd`, and `current_price_usd`, supporting full REST lifecycle (`POST`, `GET`, `PATCH /price`, `DELETE`).
- **`PriceHistory`:** Maintains dated USD price snapshots (`recorded_date`, `price_usd`, `source`) seeded from both curated 5-brand peripherals and real historical **Kaggle GPU** datasets, and updated whenever prices change.
- **`WatchlistItem`:** Links a tracked `product_id` to a user-defined `target_price_usd` and optional `note`. Alert status (`alert_triggered`) is computed deterministically on read in canonical USD:

$$
\text{AlertTriggered} = \mathbb{I}\big(P_{\text{current}} \le P_{\text{target}}\big)
$$

Comparing in canonical USD prevents false alert flips caused by short-term exchange-rate fluctuations.

---

## 🤖 4. Machine Learning Price Forecasting Methodology

The forecasting endpoint (`GET /products/{id}/predict`) predicts future daily hardware prices over configurable horizons (`7`, `14`, or `30` days) from each product's chronological `PriceHistory` sequence.

### 4.1 Chronological Feature Engineering & Zero-Leakage Split

Each historical observation $(d_i, y_i)$ is sorted strictly by `recorded_date` and converted into a continuous day index relative to the first recorded observation:

$$
t_i = (d_i - d_0).\text{days}
$$

Random train/test shuffling is deliberately avoided because time-series observations are autocorrelated—shuffling leaks future price trajectories into training folds and artificially inflates accuracy. Instead, the series is partitioned strictly chronologically (earliest segment for training, most recent tail for out-of-sample holdout evaluation).

### 4.2 Candidate Models & Selection Policy

Two interpretable parametric regression families are trained and compared on every request:

1. **Linear Regression (`linear` — Default):** Captures steady directional trend without oscillating wildly at the horizon boundary: $\hat{y}(t) = \beta_0 + \beta_1 t$.
2. **Degree-2 Polynomial Regression (`polynomial_deg2`):** Captures mild curvature (accelerating drops or post-launch price stabilization): $\hat{y}(t) = \beta_0 + \beta_1 t + \beta_2 t^2$.

Both models are benchmarked side-by-side on the chronological holdout window using three standard regression error metrics:

$$
\text{MAE} = \frac{1}{n}\sum_{i=1}^{n} |y_i - \hat{y}_i|, \qquad \text{RMSE} = \sqrt{\frac{1}{n}\sum_{i=1}^{n} (y_i - \hat{y}_i)^2}, \qquad R^2 = 1 - \frac{\sum_{i=1}^{n}(y_i - \hat{y}_i)^2}{\sum_{i=1}^{n}(y_i - \bar{y})^2}
$$

- **Explicit Mode Control:** Callers can request `model=linear`, `model=polynomial_deg2`, or `model=auto` (which selects whichever candidate achieved the lower holdout `RMSE`).
- **Non-Negative Price Guardrail:** Forecasted USD points are clamped cleanly above zero so steep downward trends never produce economically impossible negative prices.
- **Post-Inference Currency Conversion:** Models always fit and forecast in `USD` to keep scale stability across currencies; only final historical points, forecast curves, and error metrics are projected into the requested output currency (`USD`, `EUR`, or `IRR`).

---

## 💱 5. Multi-Currency FX Engine & Caching Strategy

To deliver responsive multi-currency browsing across Floor 1, Floor 2, Watchlist, and ML charts without hammering external FX APIs on every HTTP call, `app/services/currency.py` implements a lightweight **TTL-cached conversion layer**:

- **Canonical Storage Rule:** Every write operation (`POST /hardware/products`, `PATCH /price`, `POST /watchlist`) accepts and persists canonical `USD`. This guarantees historical consistency even as exchange rates evolve daily.
- **In-Memory TTL Cache:** Fetches live USD-based rates (`EUR`, `IRR`) from `open.er-api.com` and caches the rate table alongside an expiration timestamp (`expires_at`) and provenance tag (`source`, e.g., `live_open_er_api`).
- **Graceful Degradation:** If the upstream FX provider times out or becomes temporarily unreachable, the service falls back safely to cached/fallback rates rather than failing user-facing endpoints with `502/503` errors.
- **Currency-Aware Precision Formatting:** `USD` and `EUR` round to 2 decimal places (`0.01`), whereas `IRR` rounds to whole integers (`0` decimals) to eliminate meaningless fractional rial noise in both JSON payloads and UI cards.

---

## 🧪 6. Automated End-to-End Testing Architecture (`tests/test_api.py`)

Phase 6 introduces a fast, self-contained `pytest` suite covering all six functional layers through FastAPI's `TestClient`:

| Test Function | Verified System Guarantees |
| :--- | :--- |
| `test_health_root_dashboard_and_logo` | Verifies `/`, `/health`, `/ui` HTML delivery (`MR RigRadar` branding), and `/static/assets/app_icon.ico` availability |
| `test_floor1_stores_and_currency_rates` | Verifies all 5 Floor-1 storefront definitions and Phase-4 `/currency/rates` response contract |
| `test_hardware_crud_and_multi_currency_conversion` | Executes full `POST → GET (EUR/IRR) → PATCH → DELETE → 404` lifecycle and validates exact `EUR` decimal and `IRR` integer math |
| `test_watchlist_alert_lifecycle` | Verifies immediate `alert_triggered` activation, `alerts_only=true` filtering with `EUR` conversion, and clean deletion |
| `test_ml_price_prediction_linear_and_polynomial` | Seeds 10 chronological daily `PriceHistory` rows, executes 7-day `linear` forecasting in `IRR`, and verifies dual-model comparison output |

### Key Isolation Patterns

- **In-Memory SQLite with `StaticPool`:** An `autouse=True` fixture drops and recreates all SQLAlchemy tables on `sqlite:///:memory:` before each test and binds `app.dependency_overrides[get_db]`, ensuring zero side effects on `data/gamedeal.db`.
- **Offline Deterministic FX Mocking:** The test fixture pre-warms `currency_service._RATE_CACHE` (`EUR=0.90`, `IRR=50000.0`, `source="test_mock"`) so CI/CD runs execute in ~3 seconds with zero external internet dependency.

---

## ⚠️ 7. Trade-offs, Limitations & Cloud Deployment Readiness

> [!IMPORTANT]
> **Stateless vs. Ephemeral Disk in Cloud PaaS:** Deploying FastAPI with SQLite to free-tier container hosts (such as Render) works out of the box for portfolio demonstrations, because `lifespan` initializes schema tables automatically on boot. However, free container filesystems reset across redeploys or spin-downs—any production rollout requiring durable user watchlists should bind `DATABASE_URL` to a managed PostgreSQL instance or persistent disk mount.

Additional engineering trade-offs documented transparently:

1. **Univariate Time-Index Regression:** Current models use elapsed time ($t$) as the sole predictor. Incorporating exogenous signals (e.g., MSRP ratio, seasonal sale flags, or multi-retailer stock levels) via gradient boosting would further improve longer-horizon accuracy once larger multi-year series are ingested.
2. **Process-Local FX Cache:** The in-memory `_RATE_CACHE` dictionary is ideal for single-worker Uvicorn instances. Scaling horizontally across multiple Gunicorn/Uvicorn workers would benefit from migrating the cache key to Redis so all workers share one FX refresh budget.
3. **Frontend Asset Simplicity:** Serving `Chart.js` via CDN and authoring vanilla JS keeps repository footprint minimal and deployment instantaneous without Webpack/Vite overhead; adding TypeScript or component bundling becomes worthwhile only if multi-user authentication and complex state trees are added later.

---

<div align="center">
  <img src="app/static/assets/MR_logo_clean.png" alt="MR Logo" width="52" />
  <p>Technical Documentation by <strong><a href="https://github.com/MikaelRadan">Amir Hossein Pourramzan</a></strong></p>
</div>
