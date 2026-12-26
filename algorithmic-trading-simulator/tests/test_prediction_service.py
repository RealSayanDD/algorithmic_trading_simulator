from datetime import date, timedelta

import httpx
import numpy as np
import pytest

from src.services.prediction_service import PredictionService


def _build_daily_payload(prices, reverse=False):
    start = date(2026, 1, 1)
    entries = [
        ((start + timedelta(days=i)).isoformat(), {"4. close": str(price)})
        for i, price in enumerate(prices)
    ]
    if reverse:
        entries.reverse()
    return {"Time Series (Daily)": dict(entries)}


async def _attach_mock_transport(service, handler):
    await service.client.aclose()
    service.client = httpx.AsyncClient(transport=httpx.MockTransport(handler))


@pytest.mark.parametrize(
    ("symbol", "expected"),
    [
        ("AAPL", True),
        ("  msft  ", True),
        ("BRK.B", True),
        ("RDS-A", True),
        ("A" * 15, True),
        ("", False),
        ("   ", False),
        ("A" * 16, False),
        ("AAPL!", False),
        ("AA PL", False),
        (None, False),
    ],
)
def test_validate_symbol(symbol, expected):
    service = PredictionService()
    assert service.validate_symbol(symbol) is expected


def test_prepare_training_data():
    service = PredictionService()
    prices = np.array([10.0, 11.0, 12.0, 13.0, 14.0, 15.0, 16.0])

    X, y = service.prepare_training_data(prices)

    assert X.shape == (2, 5)
    assert y.shape == (2,)
    assert np.array_equal(X[0], [10.0, 11.0, 12.0, 13.0, 14.0])
    assert y[0] == 15.0
    assert np.array_equal(X[1], [11.0, 12.0, 13.0, 14.0, 15.0])
    assert y[1] == 16.0


def test_train_model_insufficient_data():
    service = PredictionService()
    X = np.ones((24, 5))
    y = np.ones(24)

    with pytest.raises(ValueError, match="Insufficient data for model training"):
        service.train_model(X, y)


@pytest.mark.asyncio
async def test_fetch_historical_prices_missing_api_key(monkeypatch):
    monkeypatch.delenv("ALPHA_VANTAGE_API_KEY", raising=False)
    service = PredictionService()
    try:
        with pytest.raises(ValueError, match="API key is not configured"):
            await service.fetch_historical_prices("AAPL")
    finally:
        await service.close()


@pytest.mark.asyncio
async def test_fetch_historical_prices_sorts_oldest_to_newest(monkeypatch):
    monkeypatch.setenv("ALPHA_VANTAGE_API_KEY", "test-key")
    captured = {}

    def handler(request: httpx.Request):
        captured["params"] = dict(request.url.params)
        payload = _build_daily_payload([100.0 + i for i in range(45)], reverse=True)
        return httpx.Response(200, json=payload)

    service = PredictionService()
    try:
        await _attach_mock_transport(service, handler)
        prices = await service.fetch_historical_prices("AAPL")
    finally:
        await service.close()

    assert captured["params"] == {
        "function": "TIME_SERIES_DAILY",
        "symbol": "AAPL",
        "outputsize": "compact",
        "apikey": "test-key",
    }
    assert len(prices) == 45
    assert prices[0] == 100.0
    assert prices[-1] == 144.0


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("payload", "match"),
    [
        ({"Error Message": "Invalid API call"}, "Unable to retrieve"),
        ({"Note": "API rate limit reached"}, "Unable to retrieve"),
        ({"Information": "Premium endpoint"}, "Unable to retrieve"),
        ({}, "unavailable"),
        (_build_daily_payload([100.0] * 39), "Insufficient historical data"),
        (_build_daily_payload([100.0] * 40 + ["0"]), "Invalid historical stock prices"),
        (_build_daily_payload([100.0] * 40 + ["-5.0"]), "Invalid historical stock prices"),
        (_build_daily_payload([100.0] * 40 + ["NaN"]), "Invalid historical stock prices"),
        (_build_daily_payload([100.0] * 40 + ["inf"]), "Invalid historical stock prices"),
    ],
)
async def test_fetch_historical_prices_rejects_bad_payloads(monkeypatch, payload, match):
    monkeypatch.setenv("ALPHA_VANTAGE_API_KEY", "test-key")

    def handler(request: httpx.Request):
        return httpx.Response(200, json=payload)

    service = PredictionService()
    try:
        await _attach_mock_transport(service, handler)
        with pytest.raises(ValueError, match=match):
            await service.fetch_historical_prices("AAPL")
    finally:
        await service.close()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("current", "predicted", "margin", "expected_trend", "expected_change", "expected_lower", "expected_upper"),
    [
        (100.0, 110.0, 2.5, "UPWARD", 10.0, 107.5, 112.5),
        (100.0, 95.0, 1.25, "DOWNWARD", -5.0, 93.75, 96.25),
        (100.0, 100.0, 0.5, "SIDEWAYS", 0.0, 99.5, 100.5),
        (1.0, 0.5, 5.0, "DOWNWARD", -50.0, 0.01, 5.5),
    ],
)
async def test_predict_stock_price_trend_and_bounds(
    monkeypatch,
    current,
    predicted,
    margin,
    expected_trend,
    expected_change,
    expected_lower,
    expected_upper,
):
    class FakeModel:
        def predict(self, features):
            return np.array([predicted])

    service = PredictionService()
    try:
        async def fake_fetch(symbol):
            return np.array([current] * 40)

        monkeypatch.setattr(service, "fetch_historical_prices", fake_fetch)
        monkeypatch.setattr(service, "train_model", lambda X, y: (FakeModel(), margin))

        result = await service.predict_stock_price("  aapl  ")
    finally:
        await service.close()

    assert result == {
        "symbol": "AAPL",
        "current_price": round(current, 2),
        "predicted_price": round(predicted, 2),
        "expected_change_percent": expected_change,
        "trend": expected_trend,
        "forecast_period": "Next trading day",
        "lower_estimate": expected_lower,
        "upper_estimate": expected_upper,
    }


@pytest.mark.asyncio
@pytest.mark.parametrize("bad_prediction", [float("nan"), float("inf"), 0.0, -10.0])
async def test_predict_stock_price_rejects_invalid_model_output(monkeypatch, bad_prediction):
    class FakeModel:
        def predict(self, features):
            return np.array([bad_prediction])

    service = PredictionService()
    try:
        async def fake_fetch(symbol):
            return np.array([100.0] * 40)

        monkeypatch.setattr(service, "fetch_historical_prices", fake_fetch)
        monkeypatch.setattr(service, "train_model", lambda X, y: (FakeModel(), 1.0))

        with pytest.raises(ValueError, match="invalid prediction"):
            await service.predict_stock_price("AAPL")
    finally:
        await service.close()


@pytest.mark.asyncio
async def test_predict_stock_price_end_to_end_real_model(monkeypatch):
    service = PredictionService()
    try:
        async def fake_fetch(symbol):
            return np.array([100.0 + i for i in range(50)])

        monkeypatch.setattr(service, "fetch_historical_prices", fake_fetch)
        result = await service.predict_stock_price("AAPL")
    finally:
        await service.close()

    assert result["symbol"] == "AAPL"
    assert result["current_price"] == 149.0
    assert result["predicted_price"] > 0
    assert result["trend"] in {"UPWARD", "DOWNWARD", "SIDEWAYS"}
    assert result["forecast_period"] == "Next trading day"
    assert 0.01 <= result["lower_estimate"] <= result["predicted_price"] <= result["upper_estimate"]