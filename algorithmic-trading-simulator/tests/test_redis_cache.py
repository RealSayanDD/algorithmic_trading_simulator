from types import SimpleNamespace

import httpx
import pytest
from redis.exceptions import RedisError

from src.core import cache
from src.main import app


@pytest.fixture(autouse=True)
def reset_redis_client():
    cache.redis_client = None
    yield
    cache.redis_client = None


@pytest.mark.asyncio
async def test_get_redis_client_creates_once_and_reuses(monkeypatch):
    calls = []
    fake_client = object()

    def fake_from_url(url, **kwargs):
        calls.append({"url": url, **kwargs})
        return fake_client

    monkeypatch.setattr(
        cache,
        "get_settings",
        lambda: SimpleNamespace(redis_url="redis://localhost:6379/0"),
    )
    monkeypatch.setattr(cache.redis, "from_url", fake_from_url)

    first = await cache.get_redis_client()
    second = await cache.get_redis_client()

    assert first is fake_client
    assert second is first
    assert len(calls) == 1
    assert calls[0] == {
        "url": "redis://localhost:6379/0",
        "encoding": "utf-8",
        "decode_responses": True,
        "socket_connect_timeout": 2,
        "socket_timeout": 2,
    }


@pytest.mark.asyncio
async def test_close_redis_closes_and_resets_client():
    class FakeRedisClient:
        def __init__(self):
            self.closed = False

        async def aclose(self):
            self.closed = True

    fake_client = FakeRedisClient()
    cache.redis_client = fake_client

    await cache.close_redis()

    assert fake_client.closed is True
    assert cache.redis_client is None

    # Safe no-op when called again with no active client
    await cache.close_redis()
    assert cache.redis_client is None


@pytest.mark.asyncio
async def test_redis_health_connected(monkeypatch):
    class FakeRedisClient:
        async def ping(self):
            return True

    async def fake_get_client():
        return FakeRedisClient()

    monkeypatch.setattr(cache, "get_redis_client", fake_get_client)

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/health/redis")

    assert response.status_code == 200
    assert response.json() == {"status": "connected"}


@pytest.mark.asyncio
async def test_redis_health_unavailable_on_ping_error(monkeypatch):
    class FakeRedisClient:
        async def ping(self):
            raise RedisError("Redis connection failed")

    async def fake_get_client():
        return FakeRedisClient()

    monkeypatch.setattr(cache, "get_redis_client", fake_get_client)

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/health/redis")

    assert response.status_code == 200
    assert response.json() == {"status": "unavailable"}


@pytest.mark.asyncio
async def test_redis_health_unavailable_on_connect_error(monkeypatch):
    async def fake_get_client():
        raise RedisError("Unable to connect")

    monkeypatch.setattr(cache, "get_redis_client", fake_get_client)

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/health/redis")

    assert response.status_code == 200
    assert response.json() == {"status": "unavailable"}