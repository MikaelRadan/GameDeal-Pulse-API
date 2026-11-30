"""
ML Price Forecasting Service (Phase 3 & 4)
------------------------------------------
Trains scikit-learn regression models (`LinearRegression` and degree-2
`PolynomialFeatures` pipeline) on a product's chronological `PriceHistory`
records in base USD, evaluates them on a non-shuffled tail test split,
and returns both base USD and converted display-currency (USD / EUR / IRR)
series for frontend visualization.
"""

from datetime import timedelta
import math

from fastapi import HTTPException
import numpy as np
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.pipeline import Pipeline, make_pipeline
from sklearn.preprocessing import PolynomialFeatures
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.hardware import HardwareProduct, PriceHistory
from app.schemas.currency import CurrencyCode
from app.schemas.prediction import (
    ForecastPoint,
    HistoricalPoint,
    ModelEvaluation,
    PricePredictionResponse,
    RegressionMetrics,
    RegressionModelChoice,
)
from app.services.currency import convert_price, get_exchange_rates_sync

# Minimum chronological snapshots needed to form a meaningful train/test split
MIN_HISTORY_POINTS = 7


def _build_model(model_key: str) -> Pipeline | LinearRegression:
    """Instantiate either a degree-2 polynomial regression pipeline or a linear model."""
    if model_key == "polynomial_deg2":
        return make_pipeline(PolynomialFeatures(degree=2), LinearRegression())
    return LinearRegression()


def _evaluate_model(
    model_key: str,
    x_train: np.ndarray,
    y_train: np.ndarray,
    x_test: np.ndarray,
    y_test: np.ndarray,
) -> RegressionMetrics:
    """Fit a candidate model on training data and compute MAE, RMSE, and R² on test data."""
    model = _build_model(model_key)
    model.fit(x_train, y_train)
    y_pred = model.predict(x_test)

    mae = float(mean_absolute_error(y_test, y_pred))
    rmse = float(np.sqrt(mean_squared_error(y_test, y_pred)))
    r2_raw = float(r2_score(y_test, y_pred)) if len(y_test) >= 2 else 0.0
    # Guard against NaN/Inf when test target variance is zero or poorly fit
    r2 = 0.0 if math.isnan(r2_raw) or math.isinf(r2_raw) else r2_raw

    return RegressionMetrics(
        mae=round(mae, 2),
        rmse=round(rmse, 2),
        r2=round(r2, 4),
    )


def _generate_analysis_note(r2: float, model_name: str) -> str:
    """Provide a concise domain-aware interpretation of the test-set R² score."""
    if r2 < 0.4:
        return (
            f"Low R² ({r2}) on chronological test data using {model_name}. "
            "Retail hardware prices often exhibit sudden promotional drops "
            "(e.g., seasonal flash sales) that simple time-based regression cannot fully capture."
        )
    if r2 < 0.75:
        return (
            f"Moderate R² ({r2}) using {model_name}. The model captures the general "
            "price drift, though short-term retail promotions still introduce variance."
        )
    return (
        f"Strong trend fit (R² = {r2}) using {model_name} across the recent historical window."
    )


def predict_product_price(
    db: Session,
    product_id: int,
    horizon_days: int = 7,
    model_choice: RegressionModelChoice = RegressionModelChoice.linear,
    currency: CurrencyCode = CurrencyCode.USD,
) -> PricePredictionResponse:
    """Train Linear & Polynomial regression models on PriceHistory and forecast future prices."""
    product = db.get(HardwareProduct, product_id)
    if not product:
        raise HTTPException(status_code=404, detail="Hardware product not found.")

    history_rows = db.scalars(
        select(PriceHistory)
        .where(PriceHistory.product_id == product_id)
        .order_by(PriceHistory.recorded_date.asc())
    ).all()

    if len(history_rows) < MIN_HISTORY_POINTS:
        raise HTTPException(
            status_code=400,
            detail=(
                f"Not enough price history to train a regression model "
                f"(found {len(history_rows)} records, need at least {MIN_HISTORY_POINTS})."
            ),
        )

    # Fetch active exchange rate for converting display prices while keeping ML in base USD
    rates, _ = get_exchange_rates_sync()
    exchange_rate = rates[currency.value]

    # Convert dates into elapsed days since the first observation for regression features
    start_date = history_rows[0].recorded_date
    day_indices = np.array(
        [(row.recorded_date - start_date).days for row in history_rows],
        dtype=float,
    ).reshape(-1, 1)
    prices = np.array([row.price_usd for row in history_rows], dtype=float)

    # Chronological 80/20 split (no shuffling) to prevent time-series data leakage
    test_size = max(2, int(round(len(history_rows) * 0.2)))
    train_size = len(history_rows) - test_size

    x_train, x_test = day_indices[:train_size], day_indices[train_size:]
    y_train, y_test = prices[:train_size], prices[train_size:]

    linear_metrics = _evaluate_model("linear", x_train, y_train, x_test, y_test)
    poly_metrics = _evaluate_model("polynomial_deg2", x_train, y_train, x_test, y_test)

    comparison = [
        ModelEvaluation(model_name="linear", metrics=linear_metrics),
        ModelEvaluation(model_name="polynomial_deg2", metrics=poly_metrics),
    ]

    # Select model either automatically by lowest test RMSE or explicitly as requested
    if model_choice == RegressionModelChoice.auto:
        selected_key = (
            "polynomial_deg2" if poly_metrics.rmse < linear_metrics.rmse else "linear"
        )
    else:
        selected_key = model_choice.value

    selected_metrics = (
        poly_metrics if selected_key == "polynomial_deg2" else linear_metrics
    )

    # Refit the selected model on full history for the forward price forecast
    final_model = _build_model(selected_key)
    final_model.fit(day_indices, prices)

    last_date = history_rows[-1].recorded_date
    last_day_index = int(day_indices[-1, 0])

    future_days = np.array(
        [last_day_index + step for step in range(1, horizon_days + 1)],
        dtype=float,
    ).reshape(-1, 1)
    raw_forecasts = final_model.predict(future_days)

    forecast_points: list[ForecastPoint] = []
    for step, pred_val in enumerate(raw_forecasts, start=1):
        # Prevent unrealistic negative or zero price extrapolation on steep downward trends
        safe_price_usd = round(max(1.0, float(pred_val)), 2)
        forecast_points.append(
            ForecastPoint(
                date=last_date + timedelta(days=step),
                day_index=last_day_index + step,
                predicted_price=convert_price(safe_price_usd, currency, exchange_rate),
                predicted_price_usd=safe_price_usd,
            )
        )

    current_price_usd = round(product.current_price_usd, 2)
    final_predicted_usd = forecast_points[-1].predicted_price_usd
    expected_change = (
        round(((final_predicted_usd - current_price_usd) / current_price_usd) * 100, 2)
        if current_price_usd > 0
        else 0.0
    )

    history_points = [
        HistoricalPoint(
            date=row.recorded_date,
            day_index=int((row.recorded_date - start_date).days),
            actual_price=convert_price(round(row.price_usd, 2), currency, exchange_rate),
            actual_price_usd=round(row.price_usd, 2),
        )
        for row in history_rows
    ]

    return PricePredictionResponse(
        product_id=product.id,
        product_name=product.name,
        brand_name=product.brand_name,
        currency=currency.value,
        exchange_rate=exchange_rate,
        history_points_used=len(history_rows),
        train_size=train_size,
        test_size=test_size,
        selected_model=selected_key,
        metrics=selected_metrics,
        model_comparison=comparison,
        current_price=convert_price(current_price_usd, currency, exchange_rate),
        predicted_price_day_7=convert_price(final_predicted_usd, currency, exchange_rate),
        current_price_usd=current_price_usd,
        predicted_price_day_7_usd=final_predicted_usd,
        expected_change_percent=expected_change,
        analysis_note=_generate_analysis_note(selected_metrics.r2, selected_key),
        history=history_points,
        forecast_7_days=forecast_points,
    )