from collections.abc import Generator
from decimal import Decimal

import httpx
import pytest
from httpx import ASGITransport
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from src.core.database import Base, get_db
from src.main import app
import src.models  # noqa: F401
from src.models.asset import Asset, AssetType
from src.models.user import User
from src.models.wallet import Wallet
from src.services.pricing_service import PricingService

engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


@pytest.fixture(autouse=True)
def setup_test_db() -> Generator[None, None, None]:
    Base.metadata.create_all(engine)
    previous_override = app.dependency_overrides.get(get_db)

    def override_get_db() -> Generator[Session, None, None]:
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    yield
    if previous_override is not None:
        app.dependency_overrides[get_db] = previous_override
    else:
        app.dependency_overrides.pop(get_db, None)
    Base.metadata.drop_all(engine)


async def _register_and_login(
    client: httpx.AsyncClient,
    email: str = "trader@example.com",
    username: str = "alpha_trader",
    password: str = "StrongPass123!",
) -> dict[str, str]:
    reg_resp = await client.post(
        "/api/auth/register",
        json={"email": email, "username": username, "password": password},
    )
    assert reg_resp.status_code == 201

    login_resp = await client.post(
        "/api/auth/login",
        json={"username": username, "password": password},
    )
    assert login_resp.status_code == 200
    token = login_resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.asyncio
async def test_trading_and_portfolio_require_authentication() -> None:
    transport = ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        trade_resp = await client.post(
            "/api/trading/trade",
            json={"symbol": "AAPL", "side": "buy", "quantity": "1"},
        )
        tx_resp = await client.get("/api/trading/transactions")
        portfolio_resp = await client.get("/api/portfolio/")

    assert trade_resp.status_code in (401, 403)
    assert tx_resp.status_code in (401, 403)
    assert portfolio_resp.status_code in (401, 403)


@pytest.mark.asyncio
async def test_end_to_end_buy_sell_portfolio_and_history_flow(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    current_market_price = 150.00

    async def fake_get_stock_price(self: PricingService, symbol: str) -> float:
        return current_market_price

    monkeypatch.setattr(PricingService, "get_stock_price", fake_get_stock_price)

    transport = ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        headers = await _register_and_login(client)

        # 1. Check initial portfolio balance
        init_portfolio = await client.get("/api/portfolio/", headers=headers)
        assert init_portfolio.status_code == 200
        init_data = init_portfolio.json()
        initial_balance = Decimal(str(init_data["wallet_balance"]))
        assert Decimal(str(init_data["portfolio_value"])) == Decimal("0")
        assert init_data["holdings"] == []

        # 2. Execute BUY order: 4 AAPL @ $150.00 = $600.00
        buy_resp = await client.post(
            "/api/trading/trade",
            headers=headers,
            json={"symbol": "aapl", "side": "buy", "quantity": "4"},
        )
        assert buy_resp.status_code == 201
        buy_data = buy_resp.json()
        assert buy_data["message"] == "Buy order executed successfully."
        assert buy_data["transaction"]["side"] == "buy"
        assert Decimal(str(buy_data["transaction"]["quantity"])) == Decimal("4")
        assert Decimal(str(buy_data["transaction"]["price"])) == Decimal("150.00")
        assert Decimal(str(buy_data["transaction"]["total_value"])) == Decimal("600.00")
        assert Decimal(str(buy_data["remaining_balance"])) == initial_balance - Decimal("600.00")

        # 3. Verify portfolio reflects holding and unchanged total balance
        mid_portfolio = await client.get("/api/portfolio/", headers=headers)
        assert mid_portfolio.status_code == 200
        mid_data = mid_portfolio.json()
        assert Decimal(str(mid_data["portfolio_value"])) == Decimal("600.00")
        assert Decimal(str(mid_data["total_balance"])) == initial_balance
        assert len(mid_data["holdings"]) == 1
        assert mid_data["holdings"][0]["symbol"] == "AAPL"
        assert Decimal(str(mid_data["holdings"][0]["quantity"])) == Decimal("4")

        # 4. Price rises to $175.00; execute partial SELL of 1.5 AAPL = $262.50
        current_market_price = 175.00
        sell_resp = await client.post(
            "/api/trading/trade",
            headers=headers,
            json={"symbol": "AAPL", "side": "sell", "quantity": "1.5"},
        )
        assert sell_resp.status_code == 201
        sell_data = sell_resp.json()
        assert sell_data["message"] == "Sell order executed successfully."
        assert sell_data["transaction"]["side"] == "sell"
        assert Decimal(str(sell_data["remaining_balance"])) == initial_balance - Decimal("337.50")

        # 5. Verify updated portfolio valuation (2.5 shares @ $175.00 = $437.50)
        final_portfolio = await client.get("/api/portfolio/", headers=headers)
        assert final_portfolio.status_code == 200
        final_data = final_portfolio.json()
        assert Decimal(str(final_data["portfolio_value"])) == Decimal("437.50")
        assert Decimal(str(final_data["total_balance"])) == initial_balance + Decimal("100.00")
        assert Decimal(str(final_data["holdings"][0]["quantity"])) == Decimal("2.5")

        # 6. Verify transaction history returns both trades
        tx_resp = await client.get("/api/trading/transactions", headers=headers)
        assert tx_resp.status_code == 200
        tx_list = tx_resp.json()
        assert len(tx_list) == 2
        assert {tx["side"] for tx in tx_list} == {"buy", "sell"}


@pytest.mark.asyncio
async def test_trade_validation_and_failure_edge_cases(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    market_price: float | None = 200.00

    async def fake_get_stock_price(self: PricingService, symbol: str) -> float | None:
        return market_price

    monkeypatch.setattr(PricingService, "get_stock_price", fake_get_stock_price)

    transport = ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        headers = await _register_and_login(
            client, email="edge@example.com", username="edge_trader"
        )

        # 1. Insufficient wallet balance on BUY
        over_buy = await client.post(
            "/api/trading/trade",
            headers=headers,
            json={"symbol": "NVDA", "side": "buy", "quantity": "1000000"},
        )
        assert over_buy.status_code == 400
        assert over_buy.json()["detail"] == "Insufficient wallet balance."

        # 2. Insufficient asset quantity on SELL when holding 0
        over_sell = await client.post(
            "/api/trading/trade",
            headers=headers,
            json={"symbol": "NVDA", "side": "sell", "quantity": "1"},
        )
        assert over_sell.status_code == 400
        assert over_sell.json()["detail"] == "Insufficient asset quantity."

       # 3. Inactive asset cannot be traded
        with TestingSessionLocal() as db:
            db.add(
                Asset(
                    symbol="DELIST",
                    name="Delisted Corp",
                    asset_type=AssetType.STOCK,
                    current_price=Decimal("50.00"),
                    is_active=False,
                )
            )
            db.commit()

        inactive_resp = await client.post(
            "/api/trading/trade",
            headers=headers,
            json={"symbol": "DELIST", "side": "buy", "quantity": "1"},
        )
        assert inactive_resp.status_code == 400
        assert inactive_resp.json()["detail"] == "This asset is currently inactive."

        # 4. Pricing service failure returns 503 Service Unavailable
        market_price = None
        unavailable_resp = await client.post(
            "/api/trading/trade",
            headers=headers,
            json={"symbol": "NVDA", "side": "buy", "quantity": "1"},
        )
        assert unavailable_resp.status_code == 503
        assert unavailable_resp.json()["detail"] == "Unable to retrieve a valid market price."


@pytest.mark.asyncio
async def test_portfolio_returns_404_when_wallet_missing() -> None:
    transport = ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        headers = await _register_and_login(
            client, email="nowallet@example.com", username="no_wallet_user"
        )

        with TestingSessionLocal() as db:
            user = db.scalar(select(User).where(User.username == "no_wallet_user"))
            assert user is not None
            wallet = db.scalar(select(Wallet).where(Wallet.user_id == user.id))
            assert wallet is not None
            db.delete(wallet)
            db.commit()

        resp = await client.get("/api/portfolio/", headers=headers)
        assert resp.status_code == 404
        assert resp.json()["detail"] == "Wallet not found."