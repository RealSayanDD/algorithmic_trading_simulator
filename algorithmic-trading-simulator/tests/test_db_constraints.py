from decimal import Decimal

import pytest
from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from src.core.database import Base
from src.models.asset import Asset, AssetType
from src.models.transaction import Transaction, TransactionSide
from src.models.user import User
from src.models.wallet import Wallet


@pytest.fixture()
def db_engine():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def enable_sqlite_foreign_keys(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(engine)
    yield engine
    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture()
def db_session(db_engine):
    SessionLocal = sessionmaker(bind=db_engine, autoflush=False, autocommit=False)
    session = SessionLocal()
    try:
        yield session
    finally:
        session.rollback()
        session.close()


def _seed_user(session, username="tester", email="tester@example.com") -> User:
    user = User(
        email=email,
        username=username,
        password_hash="hashed-password",
    )
    session.add(user)
    session.flush()
    return user


def _seed_asset(session, symbol="AAPL") -> Asset:
    asset = Asset(
        symbol=symbol,
        name="Apple Inc.",
        asset_type=AssetType.STOCK,
        current_price=Decimal("150.00"),
        is_active=True,
    )
    session.add(asset)
    session.flush()
    return asset


def test_wallet_allows_zero_balance(db_session):
    user = _seed_user(db_session)
    wallet = Wallet(user_id=user.id, balance=Decimal("0"))

    db_session.add(wallet)
    db_session.commit()

    assert wallet.id is not None
    assert wallet.balance == Decimal("0")


def test_wallet_rejects_negative_balance(db_session):
    user = _seed_user(db_session)
    wallet = Wallet(user_id=user.id, balance=Decimal("-0.01"))

    db_session.add(wallet)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_wallet_enforces_unique_user_id(db_session):
    user = _seed_user(db_session)
    db_session.add(Wallet(user_id=user.id, balance=Decimal("100.00")))
    db_session.commit()

    db_session.add(Wallet(user_id=user.id, balance=Decimal("50.00")))
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_transaction_allows_positive_values(db_session):
    user = _seed_user(db_session)
    asset = _seed_asset(db_session)
    tx = Transaction(
        user_id=user.id,
        asset_id=asset.id,
        side=TransactionSide.BUY,
        quantity=Decimal("2.5"),
        price=Decimal("150.00"),
        total_value=Decimal("375.00"),
    )

    db_session.add(tx)
    db_session.commit()

    assert tx.id is not None
    assert tx.quantity == Decimal("2.5")


@pytest.mark.parametrize(
    ("quantity", "price", "total_value"),
    [
        (Decimal("0"), Decimal("100.00"), Decimal("100.00")),
        (Decimal("-1"), Decimal("100.00"), Decimal("100.00")),
        (Decimal("1"), Decimal("0"), Decimal("100.00")),
        (Decimal("1"), Decimal("-10.00"), Decimal("100.00")),
        (Decimal("1"), Decimal("100.00"), Decimal("0")),
        (Decimal("1"), Decimal("100.00"), Decimal("-100.00")),
    ],
)
def test_transaction_rejects_nonpositive_values(
    db_session, quantity, price, total_value
):
    user = _seed_user(db_session)
    asset = _seed_asset(db_session)
    tx = Transaction(
        user_id=user.id,
        asset_id=asset.id,
        side=TransactionSide.BUY,
        quantity=quantity,
        price=price,
        total_value=total_value,
    )

    db_session.add(tx)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_check_constraints_and_composite_indexes_registered(db_engine):
    inspector = inspect(db_engine)

    wallet_checks = {c["name"] for c in inspector.get_check_constraints("wallets")}
    assert "ck_wallets_balance_nonnegative" in wallet_checks

    tx_checks = {c["name"] for c in inspector.get_check_constraints("transactions")}
    assert {
        "ck_transactions_quantity_positive",
        "ck_transactions_price_positive",
        "ck_transactions_total_value_positive",
    }.issubset(tx_checks)

    tx_indexes = {
        idx["name"]: idx["column_names"]
        for idx in inspector.get_indexes("transactions")
    }
    assert tx_indexes["ix_transactions_user_asset"] == ["user_id", "asset_id"]
    assert tx_indexes["ix_transactions_user_created"] == ["user_id", "created_at"]


def test_delete_user_cascades_wallet_and_transactions(db_session):
    user = _seed_user(db_session)
    asset = _seed_asset(db_session)
    db_session.add(Wallet(user_id=user.id, balance=Decimal("500.00")))
    db_session.add(
        Transaction(
            user_id=user.id,
            asset_id=asset.id,
            side=TransactionSide.BUY,
            quantity=Decimal("1"),
            price=Decimal("150.00"),
            total_value=Decimal("150.00"),
        )
    )
    db_session.commit()

    user_id = user.id
    db_session.execute(
        text("DELETE FROM users WHERE id = :user_id"),
        {"user_id": user_id},
    )
    db_session.commit()
    db_session.expire_all()

    assert db_session.query(Wallet).filter_by(user_id=user_id).count() == 0
    assert db_session.query(Transaction).filter_by(user_id=user_id).count() == 0
    # Asset row itself should stay intact
    assert db_session.query(Asset).filter_by(id=asset.id).count() == 1