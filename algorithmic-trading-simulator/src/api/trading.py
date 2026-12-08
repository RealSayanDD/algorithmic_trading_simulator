
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.core.database import get_db
from src.core.security import get_current_user
from src.models.transaction import Transaction
from src.schemas.transaction import (
    TradeRequest,
    TradeResult,
    TransactionResponse,
)
from src.services.pricing_service import PricingService
from src.services.trade_service import TradeService


router = APIRouter(
    prefix="/api/trading",
    tags=["Trading"],
)


@router.post(
    "/trade",
    response_model=TradeResult,
    status_code=status.HTTP_201_CREATED,
)
async def place_trade(
    request: TradeRequest,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    pricing_service = PricingService()

    try:
        price = await pricing_service.get_stock_price(request.symbol)
    finally:
        await pricing_service.close()

    if price is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Unable to retrieve a valid market price.",
        )

    transaction = TradeService.execute_trade(
        db=db,
        user_id=current_user.id,
        symbol=request.symbol,
        side=request.side,
        quantity=request.quantity,
        price=price,
    )

    # Read the updated wallet balance after the trade commits.
    db.refresh(current_user.wallet)

    message = (
        "Buy order executed successfully."
        if request.side.value == "buy"
        else "Sell order executed successfully."
    )

    return TradeResult(
        message=message,
        transaction=TransactionResponse.model_validate(transaction),
        remaining_balance=current_user.wallet.balance,
    )


@router.get(
    "/transactions",
    response_model=list[TransactionResponse],
)
def get_transactions(
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    transactions = db.scalars(
        select(Transaction)
        .where(Transaction.user_id == current_user.id)
        .order_by(Transaction.created_at.desc())
    ).all()

    return transactions
