
import os
import re
import time
import math
import httpx
from typing import Optional


class PricingService:
    BASE_URL = "https://www.alphavantage.co/query"

    # Cache successful prices for 60 seconds.
    # If the API fails, allow a cached price up to 5 minutes old.
    CACHE_TTL = 60
    STALE_CACHE_TTL = 300

    # Shared across PricingService instances in this Python process.
    # Format: { "AAPL": (price, timestamp) }
    price_cache: dict[str, tuple[float, float]] = {}

    def __init__(self):
        self.api_key = os.getenv("ALPHA_VANTAGE_API_KEY")
        self.client = httpx.AsyncClient(timeout=10.0)

    def validate_symbol(self, symbol: str) -> bool:
        if not symbol:
            return False

        return bool(re.fullmatch(r"[A-Z0-9.-]{1,15}", symbol.strip().upper()))

    def prepare_request_params(self, symbol: str) -> dict:
        return {
            "function": "GLOBAL_QUOTE",
            "symbol": symbol.strip().upper(),
            "apikey": self.api_key,
        }

    async def make_request(self, params: dict) -> Optional[dict]:
        try:
            response = await self.client.get(self.BASE_URL, params=params)
            response.raise_for_status()
            return response.json()

        except httpx.TimeoutException:
            print("Market API request timed out.")

        except httpx.HTTPStatusError as exc:
            print(f"HTTP error: {exc.response.status_code}")

        except httpx.RequestError as exc:
            print(f"Network error: {exc}")

        except ValueError:
            print("Invalid JSON received.")

        return None

    def check_api_error(self, data: dict) -> Optional[str]:
        if not data:
            return "Empty response received."

        if "Error Message" in data:
            return data["Error Message"]

        if "Note" in data:
            return "API rate limit exceeded."

        if "Information" in data:
            return data["Information"]

        return None

    async def get_stock_price(self, symbol: str) -> Optional[float]:
        if not self.validate_symbol(symbol):
            print("Invalid stock symbol.")
            return None

        symbol = symbol.strip().upper()
        now = time.time()

        # 1. Return a fresh cached price without calling the external API.
        cached = self.price_cache.get(symbol)
        if cached:
            cached_price, cached_time = cached
            if now - cached_time <= self.CACHE_TTL:
                return cached_price

        # 2. Check whether an API key is configured.
        if not self.api_key:
            print("API key is missing.")
            return self._get_stale_price(symbol, now)

        # 3. Request the latest price.
        params = self.prepare_request_params(symbol)
        data = await self.make_request(params)

        if not data:
            return self._get_stale_price(symbol, now)

        error = self.check_api_error(data)
        if error:
            print(f"Market API error: {error}")
            return self._get_stale_price(symbol, now)

        quote = data.get("Global Quote")
        if not quote:
            print("Quote data not found.")
            return self._get_stale_price(symbol, now)

        raw_price = quote.get("05. price")
        if raw_price is None:
            print("Price field is missing.")
            return self._get_stale_price(symbol, now)

        try:
            price = float(raw_price)

            if not math.isfinite(price) or price <= 0:
                print("Invalid price received.")
                return self._get_stale_price(symbol, now)

            # 4. Save successful price in the cache.
            self.price_cache[symbol] = (price, now)
            return price

        except (ValueError, TypeError):
            print("Invalid price received.")
            return self._get_stale_price(symbol, now)

    def _get_stale_price(self, symbol: str, now: float) -> Optional[float]:
        cached = self.price_cache.get(symbol)

        if cached:
            cached_price, cached_time = cached
            if now - cached_time <= self.STALE_CACHE_TTL:
                print(f"Using cached fallback price for {symbol}.")
                return cached_price

        return None

    async def close(self):
        await self.client.aclose()
