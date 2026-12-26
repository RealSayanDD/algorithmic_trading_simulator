from fastapi import APIRouter, HTTPException

from src.schemas.prediction import PredictionResponse
from src.services.prediction_service import PredictionService


router = APIRouter(
    prefix="/api/predictions",
    tags=["AI Stock Predictions"]
)


@router.get(
    "/{symbol}",
    response_model=PredictionResponse
)
async def predict_stock(symbol: str):

    prediction_service = PredictionService()

    try:

        result = await prediction_service.predict_stock_price(
            symbol
        )

        return PredictionResponse(**result)

    except ValueError as exc:

        raise HTTPException(
            status_code=400,
            detail=str(exc)
        )

    except Exception:

        raise HTTPException(
            status_code=502,
            detail="Unable to generate stock prediction."
        )

    finally:

        await prediction_service.close()
