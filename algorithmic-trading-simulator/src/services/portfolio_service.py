
from collections import defaultdict
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from src.models.transaction import Transaction, TransactionSide
from src.models.wallet import Wallet
from src.schemas.portfolio import (
    HoldingResponse,
    PortfolioResponse,
)


class PortfolioService:

    @staticmethod
    def calculate_holdings(transactions):
        holdings = defaultdict(Decimal)

        for transaction in transactions:
            symbol = transaction.asset.symbol

            if transaction.side == TransactionSide.BUY:
                holdings[symbol] += transaction.quantity

            elif transaction.side == TransactionSide.SELL:
                holdings[symbol] -= transaction.quantity

        return {
            symbol: quantity
            for symbol, quantity in holdings.items()
            if quantity > Decimal("0")
        }

    @staticmethod
    def calculate_portfolio_value(holdings, current_prices):
        total_value = Decimal("0")

        for symbol, quantity in holdings.items():
            price = current_prices.get(symbol)

            if price is None:
                continue

            price = Decimal(str(price))
            total_value += quantity * price

        return total_value

    @staticmethod
    def calculate_total_balance(wallet_balance, portfolio_value):
        wallet_balance = Decimal(str(wallet_balance))
        portfolio_value = Decimal(str(portfolio_value))

        return wallet_balance + portfolio_value

    @staticmethod
    def get_user_portfolio(db: Session, user_id: int) -> PortfolioResponse:
        wallet = db.scalar(
            select(Wallet).where(Wallet.user_id == user_id)
        )

        if wallet is None:
            raise ValueError("Wallet not found.")

        transactions = db.scalars(
            select(Transaction)
            .options(joinedload(Transaction.asset))
            .where(Transaction.user_id == user_id)
        ).all()

        holdings = PortfolioService.calculate_holdings(transactions)

        # Use the most recently stored price for each asset.
        current_prices = {}

        for transaction in transactions:
            symbol = transaction.asset.symbol
            current_prices[symbol] = transaction.asset.current_price

        portfolio_value = PortfolioService.calculate_portfolio_value(
            holdings,
            current_prices,
        )

        holding_responses = []

        for symbol, quantity in holdings.items():
            current_price = Decimal(str(current_prices[symbol]))

            holding_responses.append(
                HoldingResponse(
                    symbol=symbol,
                    quantity=quantity,
                    current_price=current_price,
                    market_value=quantity * current_price,
                )
            )

        wallet_balance = Decimal(str(wallet.balance))

        total_balance = PortfolioService.calculate_total_balance(
            wallet_balance,
            portfolio_value,
        )

        return PortfolioResponse(
            wallet_balance=wallet_balance,
            portfolio_value=portfolio_value,
            total_balance=total_balance,
            holdings=holding_responses,
        )
