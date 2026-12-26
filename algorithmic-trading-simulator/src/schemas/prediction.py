from pydantic import BaseModel, Field


class PredictionResponse(BaseModel):

    symbol: str

    current_price: float = Field(gt=0)

    predicted_price: float = Field(gt=0)

    expected_change_percent: float

    trend: str

    forecast_period: str

    lower_estimate: float = Field(gt=0)

    upper_estimate: float = Field(gt=0)
