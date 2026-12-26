from decimal import Decimal

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from src.models.asset import Asset
from src.models.transaction import Transaction, TransactionSide
from src.models.wallet import Wallet
from src.schemas.portfolio import HoldingResponse, PortfolioResponse


class PortfolioService:
    """Portfolio aggregation is performed in SQL to avoid loading the full ledger."""

    @staticmethod
    def calculate_holdings(transactions):
        # Kept for compatibility with unit tests and small in-memory collections.
        holdings: dict[str, Decimal] = {}
        for tx in transactions:
            symbol = tx.asset.symbol
            delta = tx.quantity if tx.side == TransactionSide.BUY else -tx.quantity
            holdings[symbol] = holdings.get(symbol, Decimal("0")) + delta
        return {s: q for s, q in holdings.items() if q > 0}

    @staticmethod
    def calculate_portfolio_value(holdings, current_prices):
        return sum((q * Decimal(str(current_prices[s])) for s, q in holdings.items()
                    if s in current_prices), Decimal("0"))

    @staticmethod
    def calculate_total_balance(wallet_balance, portfolio_value):
        return Decimal(str(wallet_balance)) + Decimal(str(portfolio_value))

    @staticmethod
    def get_user_portfolio(db: Session, user_id: int) -> PortfolioResponse:
        wallet = db.scalar(select(Wallet).where(Wallet.user_id == user_id))
        if wallet is None:
            raise ValueError("Wallet not found.")

        signed_quantity = case(
            (Transaction.side == TransactionSide.BUY, Transaction.quantity),
            else_=-Transaction.quantity,
        )
        # One grouped query returns one row per held asset: O(A) rows transferred,
        # instead of loading and iterating over all T historical transactions.
        rows = db.execute(
            select(Asset.symbol, func.sum(signed_quantity).label("quantity"),
                   Asset.current_price)
            .join(Transaction, Transaction.asset_id == Asset.id)
            .where(Transaction.user_id == user_id)
            .group_by(Asset.id, Asset.symbol, Asset.current_price)
            .having(func.sum(signed_quantity) > 0)
            .order_by(Asset.symbol)
        ).all()

        holdings = [
            HoldingResponse(
                symbol=symbol,
                quantity=Decimal(str(quantity)),
                current_price=Decimal(str(price)),
                market_value=Decimal(str(quantity)) * Decimal(str(price)),
            )
            for symbol, quantity, price in rows
        ]
        portfolio_value = sum((h.market_value for h in holdings), Decimal("0"))
        wallet_balance = Decimal(str(wallet.balance))
        return PortfolioResponse(
            wallet_balance=wallet_balance,
            portfolio_value=portfolio_value,
            total_balance=wallet_balance + portfolio_value,
            holdings=holdings,
        )
