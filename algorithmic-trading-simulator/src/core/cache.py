
import redis.asyncio as redis

from src.core.config import get_settings

redis_client = None


async def get_redis_client():
    """
    Create the Redis connection when first required.
    Reuse the same connection for future requests.
    """
    global redis_client

    if redis_client is None:
        redis_client = redis.from_url(
            get_settings().redis_url,
            encoding="utf-8",
            decode_responses=True,
            socket_connect_timeout=2,
            socket_timeout=2,
        )

    return redis_client


async def close_redis():
    """Close the Redis connection when the application shuts down."""
    global redis_client

    if redis_client is not None:
        await redis_client.aclose()
        redis_client = None
