
from decimal import Decimal

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from src.models.asset import Asset
from src.models.transaction import Transaction, TransactionSide
from src.models.wallet import Wallet

from src.schemas.portfolio import (
    HoldingResponse,
    PortfolioResponse
)


class PortfolioService:

    @staticmethod
    def calculate_holdings(transactions):

        # Retained for compatibility with existing unit tests.
        holdings = {}

        for transaction in transactions:

            symbol = transaction.asset.symbol

            if transaction.side == TransactionSide.BUY:
                signed = transaction.quantity
            else:
                signed = -transaction.quantity

            holdings[symbol] = (
                holdings.get(symbol, Decimal("0")) + signed
            )

        return {
            symbol: quantity
            for symbol, quantity in holdings.items()
            if quantity > 0
        }

    @staticmethod
    def calculate_portfolio_value(
        holdings,
        current_prices
    ):

        return sum(
            (
                Decimal(str(current_prices[symbol])) * quantity
                for symbol, quantity in holdings.items()
                if symbol in current_prices
            ),
            Decimal("0")
        )

    @staticmethod
    def calculate_total_balance(
        wallet_balance,
        portfolio_value
    ):

        return (
            Decimal(str(wallet_balance))
            + Decimal(str(portfolio_value))
        )

    @staticmethod
    def get_user_portfolio(
        db: Session,
        user_id: int
    ) -> PortfolioResponse:

        wallet = db.scalar(
            select(Wallet)
            .where(Wallet.user_id == user_id)
        )

        if wallet is None:
            raise ValueError("Wallet not found.")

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

        # Calculate net holdings directly inside the database.
        rows = db.execute(
            select(
                Asset.symbol,
                func.sum(signed_quantity).label("quantity"),
                Asset.current_price
            )
            .join(
                Transaction,
                Transaction.asset_id == Asset.id
            )
            .where(
                Transaction.user_id == user_id
            )
            .group_by(
                Asset.id,
                Asset.symbol,
                Asset.current_price
            )
            .having(
                func.sum(signed_quantity) > 0
            )
            .order_by(Asset.symbol)
        ).all()

        holdings = []

        for row in rows:

            quantity = Decimal(str(row.quantity))

            current_price = Decimal(
                str(row.current_price)
            )

            market_value = quantity * current_price

            holdings.append(
                HoldingResponse(
                    symbol=row.symbol,
                    quantity=quantity,
                    current_price=current_price,
                    market_value=market_value
                )
            )

        portfolio_value = sum(
            (
                item.market_value
                for item in holdings
            ),
            Decimal("0")
        )

        wallet_balance = Decimal(str(wallet.balance))

        return PortfolioResponse(
            wallet_balance=wallet_balance,
            portfolio_value=portfolio_value,
            total_balance=wallet_balance + portfolio_value,
            holdings=holdings
        )
