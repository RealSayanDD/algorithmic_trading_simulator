import pytest

from src.services.pricing_service import PricingService


@pytest.fixture(autouse=True)
def clear_price_cache():
    PricingService.price_cache.clear()
    yield
    PricingService.price_cache.clear()


@pytest.mark.asyncio
async def test_get_stock_price_uses_fresh_cache_without_api_call(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("ALPHA_VANTAGE_API_KEY", "test-key")
    service = PricingService()
    calls = 0

    async def fake_make_request(params: dict) -> dict:
        nonlocal calls
        calls += 1
        return {"Global Quote": {"05. price": "195.50"}}

    monkeypatch.setattr(service, "make_request", fake_make_request)
    monkeypatch.setattr("src.services.pricing_service.time.time", lambda: 1000.0)

    first = await service.get_stock_price("aapl")
    assert first == 195.50
    assert calls == 1

    # Within CACHE_TTL (60s) -> served directly from cache
    monkeypatch.setattr("src.services.pricing_service.time.time", lambda: 1059.0)
    second = await service.get_stock_price("AAPL")
    assert second == 195.50
    assert calls == 1

    await service.close()


@pytest.mark.asyncio
async def test_get_stock_price_falls_back_to_stale_cache_on_api_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("ALPHA_VANTAGE_API_KEY", "test-key")
    service = PricingService()

    # Seed cache at t=1000
    PricingService.price_cache["TSLA"] = (250.75, 1000.0)

    async def failing_request(params: dict) -> None:
        return None

    monkeypatch.setattr(service, "make_request", failing_request)

    # At t=1200 (200s old: > 60s CACHE_TTL, <= 300s STALE_CACHE_TTL) -> stale fallback
    monkeypatch.setattr("src.services.pricing_service.time.time", lambda: 1200.0)
    stale_price = await service.get_stock_price("TSLA")
    assert stale_price == 250.75

    # At t=1301 (301s old: > 300s STALE_CACHE_TTL) -> expired, returns None
    monkeypatch.setattr("src.services.pricing_service.time.time", lambda: 1301.0)
    expired_price = await service.get_stock_price("TSLA")
    assert expired_price is None

    await service.close()


@pytest.mark.asyncio
async def test_get_stock_price_rejects_non_finite_values(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("ALPHA_VANTAGE_API_KEY", "test-key")
    service = PricingService()

    async def nan_request(params: dict) -> dict:
        return {"Global Quote": {"05. price": "NaN"}}

    monkeypatch.setattr(service, "make_request", nan_request)
    assert await service.get_stock_price("MSFT") is None

    async def inf_request(params: dict) -> dict:
        return {"Global Quote": {"05. price": "inf"}}

    monkeypatch.setattr(service, "make_request", inf_request)
    assert await service.get_stock_price("MSFT") is None

    await service.close()