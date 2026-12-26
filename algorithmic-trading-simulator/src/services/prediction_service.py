import os
import re

import httpx
import numpy as np

from sklearn.ensemble import RandomForestRegressor


class PredictionService:

    BASE_URL = "https://www.alphavantage.co/query"

    WINDOW_SIZE = 5

    def __init__(self):

        self.api_key = os.getenv("ALPHA_VANTAGE_API_KEY")

        self.client = httpx.AsyncClient(timeout=20.0)

    def validate_symbol(self, symbol: str) -> bool:

        return bool(
            symbol
            and re.fullmatch(
                r"[A-Z0-9.-]{1,15}",
                symbol.strip().upper()
            )
        )

    async def fetch_historical_prices(self, symbol: str):

        if not self.api_key:
            raise ValueError(
                "Alpha Vantage API key is not configured."
            )

        params = {
            "function": "TIME_SERIES_DAILY",
            "symbol": symbol,
            "outputsize": "compact",
            "apikey": self.api_key,
        }

        response = await self.client.get(
            self.BASE_URL,
            params=params
        )

        response.raise_for_status()

        data = response.json()

        if (
            "Error Message" in data
            or "Note" in data
            or "Information" in data
        ):
            raise ValueError(
                "Unable to retrieve historical stock data."
            )

        daily_data = data.get("Time Series (Daily)")

        if not daily_data:
            raise ValueError(
                "Historical stock data is unavailable."
            )

        # Sort dates from oldest to newest.
        sorted_dates = sorted(daily_data.keys())

        prices = [
            float(daily_data[date]["4. close"])
            for date in sorted_dates
        ]

        prices = np.asarray(prices, dtype=float)

        if (
            not np.isfinite(prices).all()
            or np.any(prices <= 0)
        ):
            raise ValueError(
                "Invalid historical stock prices received."
            )

        if len(prices) < 40:
            raise ValueError(
                "Insufficient historical data for prediction."
            )

        return prices

    def prepare_training_data(self, prices):

        X = []
        y = []

        for i in range(self.WINDOW_SIZE, len(prices)):

            # Previous five closing prices.
            X.append(
                prices[i - self.WINDOW_SIZE:i]
            )

            # Actual closing price on the next day.
            y.append(prices[i])

        return np.asarray(X), np.asarray(y)

    def train_model(self, X, y):

        split_index = int(len(X) * 0.8)

        if split_index < 20 or len(X) - split_index < 5:
            raise ValueError(
                "Insufficient data for model training."
            )

        X_train = X[:split_index]
        y_train = y[:split_index]

        X_test = X[split_index:]
        y_test = y[split_index:]

        # Train a model on historical observations.
        model = RandomForestRegressor(
            n_estimators=200,
            max_depth=8,
            min_samples_leaf=2,
            random_state=42,
            n_jobs=-1
        )

        model.fit(X_train, y_train)

        # Evaluate on later, unseen observations.
        test_predictions = model.predict(X_test)

        errors = np.abs(
            y_test - test_predictions
        )

        # Refit using all available historical observations.
        model.fit(X, y)

        # Approximate error range based on held-out data.
        error_margin = float(
            np.quantile(errors, 0.90)
        )

        return model, error_margin

    async def predict_stock_price(self, symbol: str):

        symbol = symbol.strip().upper()

        if not self.validate_symbol(symbol):
            raise ValueError("Invalid stock symbol.")

        prices = await self.fetch_historical_prices(symbol)

        X, y = self.prepare_training_data(prices)

        model, error_margin = self.train_model(X, y)

        # Use the latest five closing prices.
        latest_prices = prices[-self.WINDOW_SIZE:]

        prediction = float(
            model.predict(
                latest_prices.reshape(1, -1)
            )[0]
        )

        current_price = float(prices[-1])

        if not np.isfinite(prediction) or prediction <= 0:
            raise ValueError(
                "The model generated an invalid prediction."
            )

        change_percent = (
            (prediction - current_price)
            / current_price
        ) * 100

        if change_percent > 0:
            trend = "UPWARD"
        elif change_percent < 0:
            trend = "DOWNWARD"
        else:
            trend = "SIDEWAYS"

        lower_estimate = max(
            0.01,
            prediction - error_margin
        )

        upper_estimate = prediction + error_margin

        return {
            "symbol": symbol,
            "current_price": round(current_price, 2),
            "predicted_price": round(prediction, 2),
            "expected_change_percent": round(
                change_percent, 2
            ),
            "trend": trend,
            "forecast_period": "Next trading day",
            "lower_estimate": round(
                lower_estimate, 2
            ),
            "upper_estimate": round(
                upper_estimate, 2
            )
        }

    async def close(self):
        await self.client.aclose()
