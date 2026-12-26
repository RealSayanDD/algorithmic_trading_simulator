
import math
import os
import re
import time
from typing import Optional

import httpx


class PricingService:

    BASE_URL = "https://www.alphavantage.co/query"

    CACHE_TTL = 60
    STALE_CACHE_TTL = 300
    MAX_CACHE_ENTRIES = 1000

    # symbol -> (price, timestamp)
    price_cache: dict[str, tuple[float, float]] = {}

    def __init__(self):
        self.api_key = os.getenv("ALPHA_VANTAGE_API_KEY")
        self.client = httpx.AsyncClient(timeout=10.0)

    def validate_symbol(self, symbol: str) -> bool:
        return bool(
            symbol
            and re.fullmatch(
                r"[A-Z0-9.-]{1,15}",
                symbol.strip().upper()
            )
        )

    def prepare_request_params(self, symbol: str) -> dict:
        return {
            "function": "GLOBAL_QUOTE",
            "symbol": symbol.strip().upper(),
            "apikey": self.api_key,
        }

    async def make_request(self, params: dict) -> Optional[dict]:
        try:
            response = await self.client.get(
                self.BASE_URL,
                params=params
            )

            response.raise_for_status()

            payload = response.json()

            return payload if isinstance(payload, dict) else None

        except (
            httpx.TimeoutException,
            httpx.RequestError,
            httpx.HTTPStatusError,
            ValueError,
        ):
            return None

    def check_api_error(self, data: dict) -> Optional[str]:

        if not data:
            return "Empty response received."

        if "Error Message" in data:
            return str(data["Error Message"])

        if "Note" in data:
            return "API rate limit exceeded."

        if "Information" in data:
            return str(data["Information"])

        return None

    def _get_cached_price(
        self,
        symbol: str,
        now: float,
        max_age: int
    ) -> Optional[float]:

        cached = self.price_cache.get(symbol)

        if cached is None:
            return None

        price, saved_at = cached

        age = now - saved_at

        if 0 <= age <= max_age:
            return price

        return None

    def _store_price(
        self,
        symbol: str,
        price: float,
        now: float
    ) -> None:

        # Remove expired entries.
        expired = [
            key
            for key, (_, saved_at) in self.price_cache.items()
            if now - saved_at > self.STALE_CACHE_TTL
        ]

        for key in expired:
            self.price_cache.pop(key, None)

        # Remove oldest entry if cache is full.
        if (
            symbol not in self.price_cache
            and len(self.price_cache) >= self.MAX_CACHE_ENTRIES
        ):

            oldest_symbol = min(
                self.price_cache,
                key=lambda key: self.price_cache[key][1]
            )

            self.price_cache.pop(oldest_symbol, None)

        self.price_cache[symbol] = (price, now)

    async def get_stock_price(
        self,
        symbol: str
    ) -> Optional[float]:

        if not self.validate_symbol(symbol):
            return None

        symbol = symbol.strip().upper()

        now = time.time()

        # 1. Check fresh cache first.
        fresh_price = self._get_cached_price(
            symbol,
            now,
            self.CACHE_TTL
        )

        if fresh_price is not None:
            return fresh_price

        # 2. If API key is missing, try stale cache.
        if not self.api_key:
            return self._get_cached_price(
                symbol,
                now,
                self.STALE_CACHE_TTL
            )

        # 3. Fetch price from external API.
        data = await self.make_request(
            self.prepare_request_params(symbol)
        )

        if not data or self.check_api_error(data):
            return self._get_cached_price(
                symbol,
                now,
                self.STALE_CACHE_TTL
            )

        quote = data.get("Global Quote")

        raw_price = (
            quote.get("05. price")
            if isinstance(quote, dict)
            else None
        )

        try:
            price = float(raw_price)

        except (TypeError, ValueError):
            return self._get_cached_price(
                symbol,
                now,
                self.STALE_CACHE_TTL
            )

        if not math.isfinite(price) or price <= 0:
            return self._get_cached_price(
                symbol,
                now,
                self.STALE_CACHE_TTL
            )

        # 4. Store valid price in cache.
        self._store_price(
            symbol,
            price,
            now
        )

        return price

    async def close(self):
        await self.client.aclose()
