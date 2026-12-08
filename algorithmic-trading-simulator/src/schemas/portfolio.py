
from decimal import Decimal

from pydantic import BaseModel


class HoldingResponse(BaseModel):
    symbol: str
    quantity: Decimal
    current_price: Decimal
    market_value: Decimal


class PortfolioResponse(BaseModel):
    wallet_balance: Decimal
    portfolio_value: Decimal
    total_balance: Decimal
    holdings: list[HoldingResponse]
