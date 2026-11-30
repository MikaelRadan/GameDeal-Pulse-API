"""
Pydantic Schemas for Phase 3 & 4 (ML Price Forecasting + Multi-Currency)
------------------------------------------------------------------------
Defines model selection options, regression evaluation metrics (MAE, RMSE, R²),
historical/forecast time-series points, and the complete `/predict` JSON payload
with converted display prices alongside base USD values.
"""

from datetime import date
from enum import Enum

from pydantic import BaseModel


class RegressionModelChoice(str, Enum):
    """Regression strategy selectable via query parameter on `/products/{id}/predict`."""

    linear = "linear"
    polynomial_deg2 = "polynomial_deg2"
    auto = "auto"  # Automatically selects whichever model achieves the lowest test RMSE


class RegressionMetrics(BaseModel):
    """Standard supervised regression evaluation metrics (computed on base USD prices)."""

    mae: float
    rmse: float
    r2: float


class ModelEvaluation(BaseModel):
    """Pairs a candidate regression model name with its test-set evaluation metrics."""

    model_name: str
    metrics: RegressionMetrics


class HistoricalPoint(BaseModel):
    """Single observed historical price point used for training and frontend charting."""

    date: date
    day_index: int
    actual_price: float
    actual_price_usd: float


class ForecastPoint(BaseModel):
    """Single projected future price point produced by the fitted regression model."""

    date: date
    day_index: int
    predicted_price: float
    predicted_price_usd: float


class PricePredictionResponse(BaseModel):
    """Full JSON response returned by `GET /products/{product_id}/predict`."""

    product_id: int
    product_name: str
    brand_name: str
    currency: str = "USD"
    exchange_rate: float = 1.0
    history_points_used: int
    train_size: int
    test_size: int
    selected_model: str
    metrics: RegressionMetrics
    model_comparison: list[ModelEvaluation]
    current_price: float
    predicted_price_day_7: float
    current_price_usd: float
    predicted_price_day_7_usd: float
    expected_change_percent: float
    analysis_note: str
    history: list[HistoricalPoint]
    forecast_7_days: list[ForecastPoint]