"""
Phase 3 & 4 API Router — ML Price Prediction (Multi-Currency)
-------------------------------------------------------------
Exposes the forecasting endpoint that triggers chronological regression
training, model evaluation (MAE, RMSE, R²), and multi-day price projection
in USD, EUR, or IRR for any tracked hardware product.
"""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.currency import CurrencyCode
from app.schemas.prediction import PricePredictionResponse, RegressionModelChoice
from app.services.prediction import predict_product_price

# Group ML forecasting endpoints under the Phase 3 tag in Swagger UI
router = APIRouter(tags=["Phase 3 — ML Price Prediction"])


@router.get("/products/{product_id}/predict", response_model=PricePredictionResponse)
def get_price_prediction(
    product_id: int,
    horizon_days: int = Query(
        default=7,
        ge=1,
        le=30,
        description="Number of future days to forecast (default: 7)",
    ),
    model: RegressionModelChoice = Query(
        default=RegressionModelChoice.linear,
        description="Choose linear, polynomial_deg2, or auto (lowest test RMSE)",
    ),
    currency: CurrencyCode = Query(
        default=CurrencyCode.USD,
        description="Display currency (USD, EUR, IRR)",
    ),
    db: Session = Depends(get_db),
) -> PricePredictionResponse:
    """Predict future hardware prices using regression trained on Price History."""
    # Delegate chronological splitting, model evaluation, and forecasting to the ML service
    return predict_product_price(
        db=db,
        product_id=product_id,
        horizon_days=horizon_days,
        model_choice=model,
        currency=currency,
    )