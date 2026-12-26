
from decimal import Decimal, InvalidOperation

from fastapi import HTTPException, status
from sqlalchemy import case, func, select

from src.models.asset import Asset, AssetType
from src.models.transaction import Transaction, TransactionSide
from src.models.wallet import Wallet


class TradeService:

    @staticmethod
    def validate_quantity(quantity: Decimal) -> Decimal:

        try:
            value = Decimal(str(quantity))

        except (InvalidOperation, ValueError, TypeError):
            raise HTTPException(
                status_code=400,
                detail="Invalid quantity."
            )

        if not value.is_finite() or value <= 0:
            raise HTTPException(
                status_code=400,
                detail="Quantity must be greater than zero."
            )

        return value

    @staticmethod
    def validate_price(price: Decimal) -> Decimal:

        try:
            value = Decimal(str(price))

        except (InvalidOperation, ValueError, TypeError):
            raise HTTPException(
                status_code=400,
                detail="Invalid price."
            )

        if not value.is_finite() or value <= 0:
            raise HTTPException(
                status_code=400,
                detail="Price must be greater than zero."
            )

        return value

    @staticmethod
    def calculate_trade_value(
        quantity: Decimal,
        price: Decimal
    ) -> Decimal:

        return (
            TradeService.validate_quantity(quantity)
            * TradeService.validate_price(price)
        )

    @staticmethod
    def validate_buy_balance(
        balance: Decimal,
        trade_value: Decimal
    ) -> bool:

        if balance < trade_value:
            raise HTTPException(
                status_code=400,
                detail="Insufficient wallet balance."
            )

        return True

    @staticmethod
    def validate_sell_quantity(
        available_quantity: Decimal,
        sell_quantity: Decimal
    ) -> bool:

        available = Decimal(str(available_quantity))

        quantity = TradeService.validate_quantity(sell_quantity)

        if quantity > available:
            raise HTTPException(
                status_code=400,
                detail="Insufficient asset quantity."
            )

        return True

    @staticmethod
    def _get_available_quantity(
        db,
        user_id: int,
        asset_id: int
    ) -> Decimal:

        signed_quantity = case(
            (
                Transaction.side == TransactionSide.BUY,
                Transaction.quantity
            ),
            (
                Transaction.side == TransactionSide.SELL,
                -Transaction.quantity
            ),
            else_=Decimal("0")
        )

        result = db.scalar(
            select(
                func.coalesce(
                    func.sum(signed_quantity),
                    0
                )
            ).where(
                Transaction.user_id == user_id,
                Transaction.asset_id == asset_id
            )
        )

        return Decimal(str(result or 0))

    @staticmethod
    def execute_trade(
        db,
        user_id: int,
        symbol: str,
        side: TransactionSide,
        quantity: Decimal,
        price: Decimal
    ) -> Transaction:

        try:

            quantity = TradeService.validate_quantity(quantity)

            price = TradeService.validate_price(price)

            trade_value = quantity * price

            symbol = symbol.strip().upper()

            if not symbol:
                raise HTTPException(
                    status_code=400,
                    detail="Asset symbol is required."
                )

            if not isinstance(side, TransactionSide):
                raise HTTPException(
                    status_code=400,
                    detail="Invalid transaction side."
                )

            # Lock wallet to prevent concurrent balance updates.
            wallet = db.scalar(
                select(Wallet)
                .where(Wallet.user_id == user_id)
                .with_for_update()
            )

            if wallet is None:
                raise HTTPException(
                    status_code=404,
                    detail="Wallet not found."
                )

            asset = db.scalar(
                select(Asset)
                .where(Asset.symbol == symbol)
            )

            if asset is None:

                asset = Asset(
                    symbol=symbol,
                    name=symbol,
                    asset_type=AssetType.STOCK,
                    current_price=price,
                    is_active=True
                )

                db.add(asset)
                db.flush()

            if not asset.is_active:
                raise HTTPException(
                    status_code=400,
                    detail="This asset is currently inactive."
                )

            if side == TransactionSide.BUY:

                TradeService.validate_buy_balance(
                    wallet.balance,
                    trade_value
                )

                wallet.balance -= trade_value

            else:

                # Database aggregation replaces Python iteration.
                available = TradeService._get_available_quantity(
                    db,
                    user_id,
                    asset.id
                )

                TradeService.validate_sell_quantity(
                    available,
                    quantity
                )

                wallet.balance += trade_value

            asset.current_price = price

            transaction = Transaction(
                user_id=user_id,
                asset_id=asset.id,
                side=side,
                quantity=quantity,
                price=price,
                total_value=trade_value
            )

            db.add(transaction)

            db.flush()

            # Commit wallet and transaction together.
            db.commit()

            db.refresh(transaction)

            return transaction

        except HTTPException:

            db.rollback()
            raise

        except Exception:

            db.rollback()

            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Trade execution failed."
            ) from None
