from decimal import Decimal, InvalidOperation

from fastapi import HTTPException, status
from sqlalchemy import case, func, select

from src.models.asset import Asset, AssetType
from src.models.transaction import Transaction, TransactionSide
from src.models.wallet import Wallet


class TradeService:
    """Trade operations. Ledger quantity checks are aggregated in SQL."""

    @staticmethod
    def validate_quantity(quantity: Decimal) -> Decimal:
        try:
            value = Decimal(str(quantity))
        except (InvalidOperation, ValueError, TypeError):
            raise HTTPException(400, "Invalid quantity.") from None
        if not value.is_finite() or value <= 0:
            raise HTTPException(400, "Quantity must be greater than zero.")
        return value

    @staticmethod
    def validate_price(price: Decimal) -> Decimal:
        try:
            value = Decimal(str(price))
        except (InvalidOperation, ValueError, TypeError):
            raise HTTPException(400, "Invalid price.") from None
        if not value.is_finite() or value <= 0:
            raise HTTPException(400, "Price must be greater than zero.")
        return value

    @staticmethod
    def calculate_trade_value(quantity: Decimal, price: Decimal) -> Decimal:
        return TradeService.validate_quantity(quantity) * TradeService.validate_price(price)

    @staticmethod
    def validate_buy_balance(balance: Decimal, trade_value: Decimal) -> bool:
        if balance < trade_value:
            raise HTTPException(400, "Insufficient wallet balance.")
        return True

    @staticmethod
    def validate_sell_quantity(available_quantity: Decimal, sell_quantity: Decimal) -> bool:
        if sell_quantity > available_quantity:
            raise HTTPException(400, "Insufficient asset quantity.")
        return True

    @staticmethod
    def execute_trade(db, user_id: int, symbol: str, side: TransactionSide,
                      quantity: Decimal, price: Decimal) -> Transaction:
        try:
            quantity = TradeService.validate_quantity(quantity)
            price = TradeService.validate_price(price)
            total = quantity * price
            symbol = symbol.strip().upper()
            if not symbol:
                raise HTTPException(400, "Asset symbol is required.")

            # Serializes this user's trades on PostgreSQL.
            wallet = db.scalar(select(Wallet).where(Wallet.user_id == user_id).with_for_update())
            if wallet is None:
                raise HTTPException(404, "Wallet not found.")

            asset = db.scalar(select(Asset).where(Asset.symbol == symbol))
            if asset is None:
                # Simple simulator default: newly encountered symbols are stocks.
                asset = Asset(symbol=symbol, name=symbol, asset_type=AssetType.STOCK,
                              current_price=price, is_active=True)
                db.add(asset)
                db.flush()
            if not asset.is_active:
                raise HTTPException(400, "This asset is currently inactive.")

            if side == TransactionSide.BUY:
                TradeService.validate_buy_balance(wallet.balance, total)
                wallet.balance -= total
            elif side == TransactionSide.SELL:
                # O(1) result from database aggregation; composite index narrows rows.
                signed_quantity = case(
                    (Transaction.side == TransactionSide.BUY, Transaction.quantity),
                    else_=-Transaction.quantity,
                )
                available = db.scalar(
                    select(func.coalesce(func.sum(signed_quantity), 0)).where(
                        Transaction.user_id == user_id,
                        Transaction.asset_id == asset.id,
                    )
                )
                TradeService.validate_sell_quantity(Decimal(str(available or 0)), quantity)
                wallet.balance += total
            else:
                raise HTTPException(400, "Invalid transaction side.")

            asset.current_price = price
            transaction = Transaction(user_id=user_id, asset_id=asset.id, side=side,
                                       quantity=quantity, price=price, total_value=total)
            db.add(transaction)
            db.flush()
            db.commit()
            db.refresh(transaction)
            return transaction
        except HTTPException:
            db.rollback()
            raise
        except Exception:
            db.rollback()
            raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                                detail="Trade execution failed.") from None
