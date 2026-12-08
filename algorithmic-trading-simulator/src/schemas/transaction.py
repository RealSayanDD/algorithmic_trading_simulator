# Validates trade requests and transaction responses.

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from src.models.transaction import TransactionSide


class TradeRequest(BaseModel):
    symbol: str = Field(min_length=1, max_length=20)
    side: TransactionSide
    quantity: Decimal = Field(gt=0)


class TransactionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    asset_id: int
    side: TransactionSide
    quantity: Decimal
    price: Decimal
    total_value: Decimal
    created_at: datetime


class TradeResult(BaseModel):
    message: str
    transaction: TransactionResponse
    remaining_balance: Decimal
