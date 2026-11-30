/**
 * GameDeal & Hardware Pulse — Interactive Dashboard Client (Phase 5)
 * ------------------------------------------------------------------
 * Connects the static HTML/CSS UI to the FastAPI backend:
 *  - Global live 3-currency switcher (USD / EUR / IRR)
 *  - Floor 1: Live PC game deal explorer (5 storefronts via CheapShark)
 *  - Floor 2: Tracked hardware catalog + real Kaggle GPU histories
 *  - Phase 3: Interactive Chart.js ML price prediction modal
 *  - Watchlist & price-drop alert manager
 */

const state = {
  currency: "USD",
  activeTab: "deals",
  selectedStore: "",
  selectedBrand: "",
  allProductsCache: [],
  activePredictProductId: null,
  chartInstance: null,
};

// ==================== UTILITY & FORMATTING HELPERS ====================

/** Escape dynamic strings before inserting into HTML templates to prevent XSS. */
function escapeHtml(text) {
  const div = document.createElement("div");
  div.textContent = text ?? "";
  return div.innerHTML;
}

/** Format a numeric price cleanly according to USD, EUR, or whole-unit IRR rules. */
function formatMoney(amount, currency = state.currency) {
  const num = Number(amount);
  if (!Number.isFinite(num)) return "-";

  if (currency === "IRR") {
    return `${Math.round(num).toLocaleString("en-US")} IRR`;
  }
  const symbol = currency === "EUR" ? "€" : "$";
  return `${symbol}${num.toLocaleString("en-US", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })}`;
}

/** Fetch JSON from our FastAPI backend with standardized error extraction. */
async function apiFetch(url, options = {}) {
  const response = await fetch(url, options);
  if (!response.ok) {
    let detail = `HTTP ${response.status}`;
    try {
      const errBody = await response.json();
      if (errBody.detail) detail = errBody.detail;
    } catch {
      // Keep default HTTP status message if response body is not JSON
    }
    throw new Error(detail);
  }
  return response.json();
}

// ==================== PHASE 4: EXCHANGE RATES & CURRENCY SWITCHER ====================

/** Fetch and display live USD -> EUR / IRR conversion rates in the top banner. */
async function loadExchangeRates() {
  const strip = document.getElementById("rate-status");
  try {
    const data = await apiFetch("/currency/rates");
    const eur = Number(data.rates.EUR).toFixed(4);
    const irr = Math.round(Number(data.rates.IRR)).toLocaleString("en-US");
    strip.innerHTML =
      `Live FX Base <strong>1 USD</strong> = ` +
      `<strong>${eur} EUR</strong> &bull; ` +
      `<strong>${irr} IRR</strong> ` +
      `<span class="muted">(${escapeHtml(data.source)})</span>`;
  } catch (err) {
    strip.textContent = `Exchange rate status unavailable (${err.message})`;
  }
}

/** Switch the active display currency across all views and any open ML chart. */
function setCurrency(nextCurrency) {
  if (state.currency === nextCurrency) return;
  state.currency = nextCurrency;

  document.querySelectorAll(".curr-btn").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.currency === nextCurrency);
  });

  // Refresh whichever view is active plus the watchlist alert badge
  if (state.activeTab === "deals") loadDeals();
  if (state.activeTab === "hardware") loadHardware();
  loadWatchlist();

  // If the ML forecast modal is currently open, re-render the chart in the new currency
  const modal = document.getElementById("predict-modal");
  if (!modal.classList.contains("hidden") && state.activePredictProductId !== null) {
    runPrediction(state.activePredictProductId);
  }
}

// ==================== TAB NAVIGATION ====================

function switchTab(tabName) {
  state.activeTab = tabName;

  document.querySelectorAll(".tab-btn").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.tab === tabName);
  });
  document.querySelectorAll(".tab-panel").forEach((panel) => {
    panel.classList.toggle("active", panel.id === `tab-${tabName}`);
  });

  if (tabName === "deals") loadDeals();
  if (tabName === "hardware") loadHardware();
  if (tabName === "watchlist") loadWatchlist();
}

// ==================== FLOOR 1: LIVE PC GAME DEALS ====================

async function loadDeals() {
  const grid = document.getElementById("deals-grid");
  const statusEl = document.getElementById("deals-status");

  const searchRaw = document.getElementById("deal-search").value.trim();
  const maxPriceRaw = document.getElementById("deal-max-price").value.trim();
  const sortBy = document.getElementById("deal-sort").value;

  // Backend enforces min_length=2 for title search
  if (searchRaw.length === 1) {
    statusEl.textContent = "Please enter at least 2 characters to search game titles.";
    return;
  }

  statusEl.textContent = "Fetching live PC game deals...";
  grid.innerHTML = "";

  const params = new URLSearchParams({
    limit: "18",
    sort_by: sortBy,
    currency: state.currency,
  });
  if (searchRaw.length >= 2) params.set("search", searchRaw);
  if (maxPriceRaw !== "") params.set("max_price", maxPriceRaw);

  const endpoint = state.selectedStore
    ? `/stores/${state.selectedStore}/deals?${params}`
    : `/stores/deals/top?${params}`;

  try {
    const data = await apiFetch(endpoint);
    statusEl.textContent = `Showing ${data.count} live deals from ${data.store} (${data.currency}).`;

    if (!data.deals.length) {
      grid.innerHTML = `<div class="empty-state">No game deals matched your filters. Try clearing search or raising max price.</div>`;
      return;
    }

    grid.innerHTML = data.deals
      .map((deal) => {
        const usdNote =
          data.currency !== "USD"
            ? `<div class="price-usd-sub">Base: ${formatMoney(deal.sale_price_usd, "USD")}</div>`
            : "";

        const metaChips = [
          deal.metacritic_score ? `<span class="meta-chip">Metacritic ${deal.metacritic_score}</span>` : "",
          deal.steam_rating_percent ? `<span class="meta-chip">Steam ${deal.steam_rating_percent}%</span>` : "",
        ].join("");

        return `
          <article class="card">
            <div class="card-media">
              <img class="card-thumb" src="${escapeHtml(deal.thumb)}" alt="${escapeHtml(deal.title)}" loading="lazy" />
              <span class="store-tag">${escapeHtml(deal.store_name)}</span>
              <span class="discount-badge">-${Math.round(deal.discount_percent)}%</span>
            </div>
            <div class="card-body">
              <h3 class="card-title">${escapeHtml(deal.title)}</h3>
              ${metaChips ? `<div class="card-meta">${metaChips}</div>` : ""}
              <div class="price-block">
                <div class="price-row">
                  <span class="price-current">${formatMoney(deal.sale_price, data.currency)}</span>
                  <span class="price-normal">${formatMoney(deal.normal_price, data.currency)}</span>
                </div>
                ${usdNote}
              </div>
              <div class="card-actions">
                <a class="btn primary" href="${escapeHtml(deal.deal_url)}" target="_blank" rel="noopener">View Deal &rarr;</a>
              </div>
            </div>
          </article>
        `;
      })
      .join("");
  } catch (err) {
    statusEl.textContent = "Failed to load deals.";
    grid.innerHTML = `<div class="error-state">${escapeHtml(err.message)}</div>`;
  }
}

// ==================== FLOOR 2: HARDWARE CATALOG & ML ====================

async function loadHardware() {
  const grid = document.getElementById("hw-grid");
  const statusEl = document.getElementById("hw-status");

  const searchRaw = document.getElementById("hw-search").value.trim();
  const category = document.getElementById("hw-category").value;
  const sortBy = document.getElementById("hw-sort").value;

  if (searchRaw.length === 1) {
    statusEl.textContent = "Please enter at least 2 characters to search hardware.";
    return;
  }

  statusEl.textContent = "Loading tracked hardware catalog...";
  grid.innerHTML = "";

  const params = new URLSearchParams({
    sort_by: sortBy,
    currency: state.currency,
  });
  if (category) params.set("category", category);
  if (!state.selectedBrand && searchRaw.length >= 2) params.set("search", searchRaw);

  const endpoint = state.selectedBrand
    ? `/hardware/brands/${state.selectedBrand}/products?${params}`
    : `/hardware/products?${params}`;

  try {
    const data = await apiFetch(endpoint);

    // Apply client-side search when a specific brand endpoint is active
    let products = data.products;
    if (state.selectedBrand && searchRaw.length >= 2) {
      const needle = searchRaw.toLowerCase();
      products = products.filter((p) => p.name.toLowerCase().includes(needle));
    }

    // Keep full product list cached for the Watchlist dropdown selector
    if (!state.selectedBrand && !category && !searchRaw) {
      state.allProductsCache = products;
      populateWatchlistProductSelect(products);
    }

    statusEl.textContent = `Showing ${products.length} tracked hardware products (${data.brand} — ${data.currency}).`;

    if (!products.length) {
      grid.innerHTML = `<div class="empty-state">No hardware products matched these filters.</div>`;
      return;
    }

    grid.innerHTML = products
      .map((item) => {
        const hasDiscount = item.discount_percent > 0;
        const discountClass = hasDiscount ? "discount-badge" : "discount-badge zero";
        const discountText = hasDiscount ? `-${item.discount_percent}%` : "MSRP";
        const normalHtml = hasDiscount
          ? `<span class="price-normal">${formatMoney(item.normal_price, data.currency)}</span>`
          : "";
        const usdNote =
          data.currency !== "USD"
            ? `<div class="price-usd-sub">Base: ${formatMoney(item.current_price_usd, "USD")}</div>`
            : "";

        return `
          <article class="card">
            <div class="hw-banner">
              <span class="store-tag">${escapeHtml(item.brand_name)}</span>
              <span class="${discountClass}">${discountText}</span>
            </div>
            <div class="card-body">
              <h3 class="card-title">${escapeHtml(item.name)}</h3>
              <div class="card-meta">
                <span class="meta-chip">${escapeHtml(item.category)}</span>
                <span class="meta-chip">ID #${item.id}</span>
              </div>
              <p class="card-specs">${escapeHtml(item.specs || "Tracked gaming hardware item.")}</p>
              <div class="price-block">
                <div class="price-row">
                  <span class="price-current">${formatMoney(item.current_price, data.currency)}</span>
                  ${normalHtml}
                </div>
                ${usdNote}
              </div>
              <div class="card-actions">
                <button class="btn primary" data-predict-id="${item.id}">ML Forecast</button>
                <button class="btn secondary" data-watch-id="${item.id}" data-watch-price="${item.current_price_usd}">+ Watch</button>
              </div>
            </div>
          </article>
        `;
      })
      .join("");
  } catch (err) {
    statusEl.textContent = "Failed to load hardware catalog.";
    grid.innerHTML = `<div class="error-state">${escapeHtml(err.message)}</div>`;
  }
}

/** Populate the Watchlist product dropdown if it hasn't been populated yet. */
async function ensureProductSelectLoaded() {
  if (state.allProductsCache.length > 0) {
    populateWatchlistProductSelect(state.allProductsCache);
    return;
  }
  try {
    const data = await apiFetch("/hardware/products?sort_by=name&currency=USD");
    state.allProductsCache = data.products;
    populateWatchlistProductSelect(data.products);
  } catch {
    // Non-blocking: user will see an error in the main hardware tab if backend is down
  }
}

function populateWatchlistProductSelect(products) {
  const select = document.getElementById("wl-product-select");
  const previousValue = select.value;
  select.innerHTML =
    `<option value="">Select hardware product...</option>` +
    products
      .map(
        (p) =>
          `<option value="${p.id}">${escapeHtml(p.name)} — ${formatMoney(p.current_price_usd, "USD")}</option>`
      )
      .join("");
  if (previousValue) select.value = previousValue;
}

// ==================== WATCHLIST & PRICE-DROP ALERTS ====================

async function loadWatchlist() {
  const listEl = document.getElementById("watchlist-list");
  const statusEl = document.getElementById("watchlist-status");
  const badgeEl = document.getElementById("alert-badge");
  const alertsOnly = document.getElementById("watchlist-alerts-only").checked;

  const params = new URLSearchParams({
    alerts_only: String(alertsOnly),
    currency: state.currency,
  });

  try {
    const items = await apiFetch(`/watchlist/?${params}`);

    // Update top-bar triggered alert badge count
    const triggeredCount = items.filter((i) => i.alert_triggered).length;
    if (!alertsOnly) {
      badgeEl.textContent = String(triggeredCount);
      badgeEl.classList.toggle("hidden", triggeredCount === 0);
    }

    statusEl.textContent = `${items.length} watchlist ${items.length === 1 ? "entry" : "entries"} shown (${state.currency}).`;

    if (!items.length) {
      listEl.innerHTML = `<div class="empty-state">No watchlist alerts yet. Select a hardware product above to track a target price.</div>`;
      return;
    }

    listEl.innerHTML = items
      .map((item) => {
        const triggered = item.alert_triggered;
        const statusClass = triggered ? "triggered" : "waiting";
        const statusLabel = triggered ? "TARGET HIT" : "WAITING";
        const diffSign = item.difference > 0 ? "+" : "";

        return `
          <div class="watchlist-item ${triggered ? "triggered" : ""}">
            <div class="wl-info">
              <div class="wl-title">${escapeHtml(item.product_name)}</div>
              <div class="muted">${escapeHtml(item.brand_name)} &bull; Product #${item.product_id}</div>
              ${item.note ? `<div class="wl-note">Note: ${escapeHtml(item.note)}</div>` : ""}
            </div>

            <div class="wl-prices">
              <div class="wl-price-col">
                <span class="wl-price-label">Current</span>
                <span class="wl-price-val">${formatMoney(item.current_price, item.currency)}</span>
              </div>
              <div class="wl-price-col">
                <span class="wl-price-label">Target</span>
                <span class="wl-price-val">${formatMoney(item.target_price, item.currency)}</span>
              </div>
              <div class="wl-price-col">
                <span class="wl-price-label">Diff</span>
                <span class="wl-price-val">${diffSign}${formatMoney(item.difference, item.currency)}</span>
              </div>
              <span class="wl-status-pill ${statusClass}">${statusLabel}</span>
              <button class="btn secondary" data-predict-id="${item.product_id}">Chart</button>
              <button class="btn danger" data-delete-wl="${item.id}">Remove</button>
            </div>
          </div>
        `;
      })
      .join("");
  } catch (err) {
    statusEl.textContent = "Failed to load watchlist.";
    listEl.innerHTML = `<div class="error-state">${escapeHtml(err.message)}</div>`;
  }
}

async function handleAddWatchlist(event) {
  event.preventDefault();
  const productId = Number(document.getElementById("wl-product-select").value);
  const targetUsd = Number(document.getElementById("wl-target-usd").value);
  const note = document.getElementById("wl-note").value.trim();
  const statusEl = document.getElementById("watchlist-status");

  if (!productId || !targetUsd) return;

  try {
    await apiFetch("/watchlist/", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        product_id: productId,
        target_price_usd: targetUsd,
        note: note || null,
      }),
    });
    document.getElementById("wl-target-usd").value = "";
    document.getElementById("wl-note").value = "";
    await loadWatchlist();
  } catch (err) {
    statusEl.textContent = `Could not add alert: ${err.message}`;
  }
}

async function handleDeleteWatchlist(itemId) {
  try {
    await apiFetch(`/watchlist/${itemId}`, { method: "DELETE" });
    await loadWatchlist();
  } catch (err) {
    document.getElementById("watchlist-status").textContent = `Delete failed: ${err.message}`;
  }
}

/** Jump from a hardware card directly into the Watchlist form with a suggested target price. */
async function quickWatchProduct(productId, currentPriceUsd) {
  await ensureProductSelectLoaded();
  switchTab("watchlist");
  document.getElementById("wl-product-select").value = String(productId);
  // Suggest a target 5% below the current USD price
  const suggested = Math.max(1, Number((currentPriceUsd * 0.95).toFixed(2)));
  const targetInput = document.getElementById("wl-target-usd");
  targetInput.value = String(suggested);
  targetInput.focus();
}

// ==================== PHASE 3: ML FORECAST MODAL & CHART.JS ====================

function openPredictModal(productId) {
  state.activePredictProductId = productId;
  document.getElementById("predict-modal").classList.remove("hidden");
  runPrediction(productId);
}

function closePredictModal() {
  document.getElementById("predict-modal").classList.add("hidden");
  state.activePredictProductId = null;
}

async function runPrediction(productId) {
  const titleEl = document.getElementById("modal-title");
  const subtitleEl = document.getElementById("modal-subtitle");
  const kpisEl = document.getElementById("predict-kpis");
  const metricsBox = document.getElementById("predict-metrics-box");

  const model = document.getElementById("predict-model").value;
  const horizon = document.getElementById("predict-horizon").value;

  titleEl.textContent = "Training regression model...";
  subtitleEl.textContent = `Product #${productId} • Currency: ${state.currency}`;
  kpisEl.innerHTML = "";
  metricsBox.innerHTML = `<span class="muted">Running chronological 80/20 split and forecasting ${horizon} days ahead...</span>`;

  const params = new URLSearchParams({
    horizon_days: horizon,
    model,
    currency: state.currency,
  });

  try {
    const data = await apiFetch(`/products/${productId}/predict?${params}`);

    titleEl.textContent = data.product_name;
    subtitleEl.textContent =
      `${data.brand_name} • ${data.history_points_used} history points ` +
      `(Train: ${data.train_size} / Test: ${data.test_size}) • Currency: ${data.currency}`;

    const changePct = data.expected_change_percent;
    const trendClass = changePct <= 0 ? "drop" : "rise";
    const trendPrefix = changePct > 0 ? "+" : "";

    kpisEl.innerHTML = `
      <div class="kpi-card">
        <div class="kpi-label">Current Price</div>
        <div class="kpi-value">${formatMoney(data.current_price, data.currency)}</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Predicted (Day ${horizon})</div>
        <div class="kpi-value">${formatMoney(data.predicted_price_day_7, data.currency)}</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Expected Change</div>
        <div class="kpi-value ${trendClass}">${trendPrefix}${changePct}%</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Selected Model</div>
        <div class="kpi-value">${escapeHtml(data.selected_model)}</div>
      </div>
    `;

    // Render evaluation metrics for both candidate models
    const compPills = data.model_comparison
      .map(
        (m) =>
          `<span class="metric-pill"><strong>${escapeHtml(m.model_name)}</strong>: ` +
          `MAE $${m.metrics.mae} | RMSE $${m.metrics.rmse} | R² ${m.metrics.r2}</span>`
      )
      .join("");

    metricsBox.innerHTML = `
      <div class="metrics-grid">${compPills}</div>
      <p class="analysis-note">${escapeHtml(data.analysis_note)}</p>
    `;

    renderForecastChart(data);
  } catch (err) {
    titleEl.textContent = "Prediction Unavailable";
    metricsBox.innerHTML = `<div class="error-state">${escapeHtml(err.message)}</div>`;
    if (state.chartInstance) {
      state.chartInstance.destroy();
      state.chartInstance = null;
    }
  }
}

/** Render combined historical actual prices and dashed future forecast using Chart.js. */
function renderForecastChart(data) {
  const ctx = document.getElementById("forecast-chart").getContext("2d");

  if (state.chartInstance) {
    state.chartInstance.destroy();
  }

  const historyLabels = data.history.map((p) => p.date);
  const forecastLabels = data.forecast_7_days.map((p) => p.date);
  const allLabels = [...historyLabels, ...forecastLabels];

  const actualSeries = [
    ...data.history.map((p) => p.actual_price),
    ...new Array(forecastLabels.length).fill(null),
  ];

  // Anchor the first point of the forecast line onto the last observed actual price
  const lastActual = data.history[data.history.length - 1]?.actual_price ?? null;
  const forecastSeries = [
    ...new Array(Math.max(0, historyLabels.length - 1)).fill(null),
    lastActual,
    ...data.forecast_7_days.map((p) => p.predicted_price),
  ];

  state.chartInstance = new Chart(ctx, {
    type: "line",
    data: {
      labels: allLabels,
      datasets: [
        {
          label: `Actual History (${data.currency})`,
          data: actualSeries,
          borderColor: "#38bdf8",
          backgroundColor: "rgba(56, 189, 248, 0.14)",
          borderWidth: 2.5,
          pointRadius: 2.5,
          tension: 0.2,
          fill: true,
        },
        {
          label: `ML Forecast — ${data.selected_model} (${data.currency})`,
          data: forecastSeries,
          borderColor: "#10b981",
          backgroundColor: "rgba(16, 185, 129, 0.12)",
          borderWidth: 2.5,
          borderDash: [6, 5],
          pointRadius: 3.5,
          tension: 0.2,
          fill: false,
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      interaction: { mode: "index", intersect: false },
      plugins: {
        legend: {
          labels: { color: "#cbd5e1", font: { size: 12 } },
        },
        tooltip: {
          callbacks: {
            label: (context) =>
              `${context.dataset.label}: ${formatMoney(context.parsed.y, data.currency)}`,
          },
        },
      },
      scales: {
        x: {
          ticks: { color: "#94a3b8", maxTicksLimit: 10 },
          grid: { color: "rgba(148, 163, 184, 0.08)" },
        },
        y: {
          ticks: {
            color: "#94a3b8",
            callback: (val) => formatMoney(val, data.currency),
          },
          grid: { color: "rgba(148, 163, 184, 0.1)" },
        },
      },
    },
  });
}

// ==================== EVENT WIRING & INITIAL BOOT ====================

function initEventListeners() {
  // Primary floor tabs
  document.querySelectorAll(".tab-btn").forEach((btn) => {
    btn.addEventListener("click", () => switchTab(btn.dataset.tab));
  });

  // Global currency switcher (USD / EUR / IRR)
  document.querySelectorAll(".curr-btn").forEach((btn) => {
    btn.addEventListener("click", () => setCurrency(btn.dataset.currency));
  });

  // Floor 1 store filter pills & inputs
  document.getElementById("store-pills").addEventListener("click", (e) => {
    const pill = e.target.closest(".pill");
    if (!pill) return;
    state.selectedStore = pill.dataset.store;
    document.querySelectorAll("#store-pills .pill").forEach((p) => {
      p.classList.toggle("active", p === pill);
    });
    loadDeals();
  });

  document.getElementById("deal-refresh").addEventListener("click", loadDeals);
  document.getElementById("deal-sort").addEventListener("change", loadDeals);
  document.getElementById("deal-search").addEventListener("keydown", (e) => {
    if (e.key === "Enter") loadDeals();
  });

  // Floor 2 brand filter pills & inputs
  document.getElementById("brand-pills").addEventListener("click", (e) => {
    const pill = e.target.closest(".pill");
    if (!pill) return;
    state.selectedBrand = pill.dataset.brand;
    document.querySelectorAll("#brand-pills .pill").forEach((p) => {
      p.classList.toggle("active", p === pill);
    });
    loadHardware();
  });

  document.getElementById("hw-refresh").addEventListener("click", loadHardware);
  document.getElementById("hw-category").addEventListener("change", loadHardware);
  document.getElementById("hw-sort").addEventListener("change", loadHardware);
  document.getElementById("hw-search").addEventListener("keydown", (e) => {
    if (e.key === "Enter") loadHardware();
  });

  // Delegated clicks for Hardware cards & Watchlist buttons (ML Forecast, +Watch, Remove)
  document.addEventListener("click", (e) => {
    const predictBtn = e.target.closest("[data-predict-id]");
    if (predictBtn) {
      openPredictModal(Number(predictBtn.dataset.predictId));
      return;
    }

    const watchBtn = e.target.closest("[data-watch-id]");
    if (watchBtn) {
      quickWatchProduct(
        Number(watchBtn.dataset.watchId),
        Number(watchBtn.dataset.watchPrice)
      );
      return;
    }

    const deleteWlBtn = e.target.closest("[data-delete-wl]");
    if (deleteWlBtn) {
      handleDeleteWatchlist(Number(deleteWlBtn.dataset.deleteWl));
    }
  });

  // Watchlist form & filter toggle
  document.getElementById("watchlist-form").addEventListener("submit", handleAddWatchlist);
  document.getElementById("watchlist-alerts-only").addEventListener("change", loadWatchlist);

  // ML Modal controls
  document.getElementById("modal-close").addEventListener("click", closePredictModal);
  document.getElementById("modal-backdrop").addEventListener("click", closePredictModal);
  document.getElementById("predict-reload").addEventListener("click", () => {
    if (state.activePredictProductId !== null) runPrediction(state.activePredictProductId);
  });
  document.getElementById("predict-model").addEventListener("change", () => {
    if (state.activePredictProductId !== null) runPrediction(state.activePredictProductId);
  });
  document.getElementById("predict-horizon").addEventListener("change", () => {
    if (state.activePredictProductId !== null) runPrediction(state.activePredictProductId);
  });

  // Close modal on Escape key
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") closePredictModal();
  });
}

document.addEventListener("DOMContentLoaded", () => {
  initEventListeners();
  loadExchangeRates();
  loadDeals();
  ensureProductSelectLoaded();
  loadWatchlist();
});