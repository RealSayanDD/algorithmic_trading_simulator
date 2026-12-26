import httpx
import pytest

from src.main import app
from src.services.prediction_service import PredictionService


@pytest.mark.asyncio
async def test_predict_stock_endpoint_success_and_closes_client(monkeypatch):
    seen = []
    closed = []
    original_close = PredictionService.close

    async def fake_predict(self, symbol: str):
        seen.append(symbol)
        return {
            "symbol": "AAPL",
            "current_price": 180.0,
            "predicted_price": 185.4,
            "expected_change_percent": 3.0,
            "trend": "UPWARD",
            "forecast_period": "Next trading day",
            "lower_estimate": 182.0,
            "upper_estimate": 188.8,
        }

    async def fake_close(self):
        closed.append(True)
        await original_close(self)

    monkeypatch.setattr(PredictionService, "predict_stock_price", fake_predict)
    monkeypatch.setattr(PredictionService, "close", fake_close)

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/predictions/aapl")

    assert response.status_code == 200
    assert seen == ["aapl"]
    assert response.json()["symbol"] == "AAPL"
    assert response.json()["trend"] == "UPWARD"
    assert closed == [True]


@pytest.mark.asyncio
async def test_predict_stock_endpoint_value_error_returns_400(monkeypatch):
    closed = []
    original_close = PredictionService.close

    async def fake_predict(self, symbol: str):
        raise ValueError("Invalid stock symbol.")

    async def fake_close(self):
        closed.append(True)
        await original_close(self)

    monkeypatch.setattr(PredictionService, "predict_stock_price", fake_predict)
    monkeypatch.setattr(PredictionService, "close", fake_close)

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/predictions/BAD!")

    assert response.status_code == 400
    assert response.json() == {"detail": "Invalid stock symbol."}
    assert closed == [True]


@pytest.mark.asyncio
async def test_predict_stock_endpoint_unexpected_error_returns_502(monkeypatch):
    closed = []
    original_close = PredictionService.close

    async def fake_predict(self, symbol: str):
        raise RuntimeError("Upstream crashed")

    async def fake_close(self):
        closed.append(True)
        await original_close(self)

    monkeypatch.setattr(PredictionService, "predict_stock_price", fake_predict)
    monkeypatch.setattr(PredictionService, "close", fake_close)

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/predictions/AAPL")

    assert response.status_code == 502
    assert response.json() == {"detail": "Unable to generate stock prediction."}
    assert closed == [True]