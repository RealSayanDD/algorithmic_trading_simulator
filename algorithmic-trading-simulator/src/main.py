
from contextlib import asynccontextmanager

from fastapi import FastAPI

from src.api.auth import router as auth_router
from src.api.assets import router as assets_router
from src.api.portfolio import router as portfolio_router
from src.api.trading import router as trading_router
from src.api.websocket import router as websocket_router
from src.api.predictions import router as predictions_router

from src.core.config import get_settings
from src.core.cache import close_redis


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    await close_redis()


app = FastAPI(
    title=get_settings().app_name,
    lifespan=lifespan
)

app.include_router(auth_router)
app.include_router(assets_router)
app.include_router(trading_router)
app.include_router(portfolio_router)
app.include_router(websocket_router)
app.include_router(predictions_router)


@app.get("/health", tags=["system"])
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/health/redis", tags=["system"])
async def redis_health():
    from src.core.cache import get_redis_client
    from redis.exceptions import RedisError

    try:
        client = await get_redis_client()
        await client.ping()

        return {"status": "connected"}

    except RedisError:
        return {"status": "unavailable"}
