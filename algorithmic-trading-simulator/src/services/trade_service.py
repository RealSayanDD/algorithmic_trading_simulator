
from decimal import Decimal, InvalidOperation

from fastapi import HTTPException, status
from sqlalchemy import select

from src.models.asset import Asset, AssetType
from src.models.transaction import Transaction, TransactionSide
from src.models.wallet import Wallet


class TradeService:

    @staticmethod
    def validate_quantity(quantity: Decimal) -> Decimal:
        try:
            quantity = Decimal(str(quantity))
        except (InvalidOperation, ValueError, TypeError):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid quantity.",
            )

        if not quantity.is_finite() or quantity <= Decimal("0"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Quantity must be greater than zero.",
            )

        return quantity

    @staticmethod
    def validate_price(price: Decimal) -> Decimal:
        try:
            price = Decimal(str(price))
        except (InvalidOperation, ValueError, TypeError):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid price.",
            )

        if not price.is_finite() or price <= Decimal("0"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Price must be greater than zero.",
            )

        return price

    @staticmethod
    def calculate_trade_value(
        quantity: Decimal,
        price: Decimal,
    ) -> Decimal:
        quantity = TradeService.validate_quantity(quantity)
        price = TradeService.validate_price(price)
        return quantity * price

    @staticmethod
    def validate_buy_balance(
        balance: Decimal,
        trade_value: Decimal,
    ) -> bool:
        if balance < trade_value:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Insufficient wallet balance.",
            )

        return True

    @staticmethod
    def validate_sell_quantity(
        available_quantity: Decimal,
        sell_quantity: Decimal,
    ) -> bool:
        available_quantity = Decimal(str(available_quantity))
        sell_quantity = TradeService.validate_quantity(sell_quantity)

        if sell_quantity > available_quantity:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Insufficient asset quantity.",
            )

        return True

    @staticmethod
    def execute_trade(
        db,
        user_id: int,
        symbol: str,
        side: TransactionSide,
        quantity: Decimal,
        price: Decimal,
    ) -> Transaction:
        """
        Executes a buy or sell operation.

        The wallet update and transaction record are committed together.
        A wallet row lock helps prevent concurrent trades from spending
        or selling the same funds/holdings twice on PostgreSQL.
        """

        try:
            quantity = TradeService.validate_quantity(quantity)
            price = TradeService.validate_price(price)
            trade_value = TradeService.calculate_trade_value(quantity, price)

            symbol = symbol.strip().upper()

            if not symbol:
                raise HTTPException(
                    status_code=400,
                    detail="Asset symbol is required.",
                )

            # Lock the user's wallet while processing the trade.
            wallet = db.scalar(
                select(Wallet)
                .where(Wallet.user_id == user_id)
                .with_for_update()
            )

            if wallet is None:
                raise HTTPException(
                    status_code=404,
                    detail="Wallet not found.",
                )

            # Find the asset. If it does not exist, create it as a stock.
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
                    is_active=True,
                )
                db.add(asset)
                db.flush()

            if not asset.is_active:
                raise HTTPException(
                    status_code=400,
                    detail="This asset is currently inactive.",
                )

            if side == TransactionSide.BUY:
                TradeService.validate_buy_balance(
                    wallet.balance,
                    trade_value,
                )

                wallet.balance -= trade_value

            elif side == TransactionSide.SELL:
                # Calculate the user's current quantity of this asset.
                previous_transactions = db.scalars(
                    select(Transaction).where(
                        Transaction.user_id == user_id,
                        Transaction.asset_id == asset.id,
                    )
                ).all()

                available_quantity = Decimal("0")

                for transaction in previous_transactions:
                    if transaction.side == TransactionSide.BUY:
                        available_quantity += transaction.quantity
                    elif transaction.side == TransactionSide.SELL:
                        available_quantity -= transaction.quantity

                TradeService.validate_sell_quantity(
                    available_quantity,
                    quantity,
                )

                wallet.balance += trade_value

            else:
                raise HTTPException(
                    status_code=400,
                    detail="Invalid transaction side.",
                )

            # Update the latest stored asset price.
            asset.current_price = price

            # Create the transaction ledger entry.
            transaction = Transaction(
                user_id=user_id,
                asset_id=asset.id,
                side=side,
                quantity=quantity,
                price=price,
                total_value=trade_value,
            )

            db.add(transaction)
            db.flush()

            # Commit wallet update and transaction together.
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
                detail="Trade execution failed.",
            ) from None
