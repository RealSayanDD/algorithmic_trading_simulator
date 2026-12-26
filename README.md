<div align="center">

# Algorithmic Trading Simulator

### A virtual trading platform built with FastAPI, PostgreSQL, Redis and Python

<img src="https://readme-typing-svg.demolab.com?font=Fira+Code&size=22&pause=1000&center=true&vCenter=true&width=700&lines=Simulate+Stock+and+Crypto+Trading;Manage+Virtual+Portfolios;Explore+Market+Data+and+ML+Forecasting" alt="Typing SVG" />

![Python](https://img.shields.io/badge/Python-3.10%2B-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-Backend-009688)
![PostgreSQL](https://img.shields.io/badge/Database-PostgreSQL-336791)
![Redis](https://img.shields.io/badge/Cache-Redis-DC382D)
![SQLAlchemy](https://img.shields.io/badge/ORM-SQLAlchemy-red)
![Pydantic](https://img.shields.io/badge/Validation-Pydantic-E92063)
![WebSocket](https://img.shields.io/badge/Realtime-WebSockets-black)
![Alembic](https://img.shields.io/badge/Migrations-Alembic-6BA81E)
![Pytest](https://img.shields.io/badge/Testing-Pytest-0A9EDC)

</div>

---

## 📌 Project Overview

The **Algorithmic Trading Simulator** is a backend application for experimenting with stock and cryptocurrency trading without using real money. It provides user authentication, virtual wallets, market-price retrieval, trade execution, and portfolio tracking.

The project is designed with a modular FastAPI architecture. PostgreSQL stores persistent application data, SQLAlchemy manages database operations, and external market data is retrieved through Alpha Vantage.

Additional development work includes Redis-based price caching, database migrations, WebSocket price updates, and an experimental machine-learning prediction endpoint. These extensions should be considered enabled only after their code has been integrated, configured, and tested in the target repository.

## ✨ Features

| Feature | Description |
|---|---|
| 🔐 Authentication | User registration, login, password hashing and JWT-based access control. |
| 👛 Virtual Wallet | A wallet for each user to manage simulated funds. |
| 📈 Market Data | Retrieves market prices through the Alpha Vantage API. |
| 💱 Trade Execution | Supports simulated buy and sell transactions with balance and quantity validation. |
| 📊 Portfolio | Tracks holdings, transactions and portfolio value. |
| ⚡ Redis Caching | Caches market-price responses to reduce repeated external API calls. |
| 🔄 WebSockets | Provides a real-time communication channel for price updates. |
| 🤖 ML Forecasting Extension | Experimental next-day price forecasting using a Scikit-learn regression model. |
| 🗃️ Database Migrations | Alembic-based schema versioning. |
| 🧪 Testing | Pytest-based unit and API tests. |

## 🏗️ Architecture

```mermaid
flowchart TD
    A[Client] --> B[FastAPI Application]
    B --> C[API Routers]
    C --> D[Authentication Service]
    C --> E[Trading Service]
    C --> F[Portfolio Service]
    C --> G[Pricing Service]
    C --> H[Prediction Service]
    D --> I[(PostgreSQL)]
    E --> I
    F --> I
    G --> J[(Redis Cache)]
    G --> K[Alpha Vantage API]
    H --> K
    B --> L[WebSocket Endpoint]
```

### Main layers

- **API layer:** Handles HTTP requests, validates input and returns responses.
- **Service layer:** Contains business logic for authentication, pricing, trading and portfolio operations.
- **Model layer:** Defines SQLAlchemy database models.
- **Database layer:** Stores users, wallets, assets and transactions in PostgreSQL.
- **Caching layer:** Uses Redis to cache frequently requested market prices.
- **External services:** Alpha Vantage supplies market data.

## 🧰 Technology Stack

| Technology | Purpose |
|---|---|
| Python 3.10+ | Main programming language |
| FastAPI | REST API framework |
| PostgreSQL | Relational database |
| SQLAlchemy 2.0 | ORM and database interaction |
| Pydantic v2 | Request and response validation |
| JWT | Authentication and authorization |
| Passlib | Password hashing |
| HTTPX | Asynchronous HTTP requests |
| Alpha Vantage | External market data |
| Redis | Price caching |
| WebSockets | Real-time client communication |
| Alembic | Database migrations |
| Pytest | Automated testing |
| NumPy / Scikit-learn | Experimental ML forecasting |

## 📁 Project Structure

```text
algorithmic_trading_simulator/
│
├── src/
│   ├── api/
│   │   ├── assets.py
│   │   ├── auth.py
│   │   ├── portfolio.py
│   │   ├── trading.py
│   │   ├── websocket.py
│   │   └── predictions.py
│   │
│   ├── core/
│   │   ├── config.py
│   │   ├── database.py
│   │   ├── security.py
│   │   └── cache.py
│   │
│   ├── models/
│   │   ├── asset.py
│   │   ├── transaction.py
│   │   ├── user.py
│   │   └── wallet.py
│   │
│   ├── schemas/
│   │   ├── asset.py
│   │   ├── transaction.py
│   │   ├── user.py
│   │   ├── wallet.py
│   │   └── prediction.py
│   │
│   ├── services/
│   │   ├── auth_service.py
│   │   ├── portfolio_service.py
│   │   ├── pricing_service.py
│   │   ├── trade_service.py
│   │   └── prediction_service.py
│   │
│   └── main.py
│
├── migrations/
│   ├── env.py
│   ├── script.py.mako
│   └── versions/
│
├── tests/
│   ├── test_api_integration.py
│   ├── test_assets_api.py
│   ├── test_auth.py
│   ├── test_portfolio_service.py
│   ├── test_pricing_service.py
│   ├── test_trade_service.py
│   ├── test_websocket.py
│   └── test_redis_cache.py
│
├── alembic.ini
├── .env.example
├── .gitignore
├── requirements.txt
└── README.md
```

> The tree shows the intended extended structure. Keep only files that actually exist in your current repository; in particular, a migration environment is not the same as a generated migration revision.

## 🔄 Core Workflows

### 1. User registration and authentication

1. A user submits registration details.
2. The application validates the input.
3. The password is hashed before storage.
4. A user record and associated virtual wallet are created.
5. On successful login, the API issues a JWT access token.
6. Protected endpoints validate the token before processing requests.

### 2. Buy transaction

1. The user submits an asset symbol and quantity.
2. The application obtains the relevant asset price.
3. The total transaction value is calculated.
4. The wallet balance is checked.
5. If sufficient funds are available, the wallet is debited.
6. The transaction is recorded and the portfolio holdings are updated.

### 3. Sell transaction

1. The user submits the asset symbol and quantity to sell.
2. The application checks the user's available holdings.
3. The sale value is calculated using the applicable price.
4. The wallet is credited.
5. The sell transaction is recorded and holdings are reduced.

### 4. Portfolio tracking

The portfolio service uses the user's recorded transactions and asset information to determine holdings and calculate portfolio value. The exact valuation freshness depends on whether the implementation refreshes asset prices before calculating the response.

## ⚡ Redis Price Caching

Redis can reduce repeated calls to the external market-data provider.

**Intended cache flow:**

1. The pricing service checks Redis for the requested symbol.
2. If a fresh cached value exists, it is returned.
3. If there is no fresh value, the service requests the price from Alpha Vantage.
4. A successful response is cached for later requests.
5. If the external provider is temporarily unavailable, a recently cached value may be used as a fallback when available.

The proposed configuration uses a short fresh-cache lifetime (60 seconds) and a longer stale fallback lifetime (up to 300 seconds). These values are configuration choices, not guarantees about market-price freshness.

### Start Redis locally

```bash
docker run -d --name trading-redis -p 6379:6379 redis:7-alpine
```

Check that Redis is responding:

```bash
docker exec -it trading-redis redis-cli ping
```

Expected output:

```text
PONG
```

## 🤖 Experimental ML Price Forecasting

An optional machine-learning extension can estimate the next trading day's closing price using historical daily closing prices from Alpha Vantage.

**Proposed workflow:**

1. Retrieve historical daily closing-price data.
2. Sort the observations from oldest to newest.
3. Create features using a rolling window of the previous five closing prices.
4. Split the data chronologically into training and validation portions.
5. Train a `RandomForestRegressor`.
6. Evaluate the model on the held-out observations.
7. Refit using the available historical data and generate the next-step estimate.

**Proposed model configuration:**

| Parameter | Value |
|---|---:|
| Model | RandomForestRegressor |
| Estimators | 200 |
| Maximum depth | 8 |
| Minimum samples per leaf | 2 |
| Lookback window | 5 trading days |
| Validation split | 80% train / 20% validation |
| Forecast horizon | Next trading day |

The forecast is experimental and should not be treated as reliable investment guidance. A model trained only on recent closing prices does not account for all factors that affect markets. Any displayed estimate range is an approximation based on model validation errors, not a guaranteed confidence interval.

## 🔌 API Overview

The following routes describe the intended API layout. Confirm the exact paths and methods in the current source code or through the FastAPI Swagger page at `/docs`.

| Area | Endpoint | Purpose |
|---|---|---|
| Authentication | `POST /api/auth/register` | Register a user |
| Authentication | `POST /api/auth/login` | Log in and receive a token |
| Authentication | `GET /api/auth/me` | Get the authenticated user's details |
| Authentication | `GET /api/auth/wallet` | Retrieve wallet details |
| Assets | `GET /api/assets/{symbol}/price` | Retrieve an asset price |
| Trading | `POST /api/trading/trade` | Submit a trade |
| Trading | `GET /api/trading/transactions` | Retrieve transaction history |
| Portfolio | `GET /api/portfolio/` | Retrieve portfolio information |
| Predictions | `GET /api/predictions/{symbol}` | Experimental next-day price estimate |

The WebSocket endpoint is intended for price updates. Verify its exact path in `src/api/websocket.py` and the router registration in `src/main.py`. The WebSocket stream may use simulated prices; it should not be described as a direct live Alpha Vantage stream unless the implementation explicitly connects those sources.

## 🚀 Getting Started

### Prerequisites

- Python 3.10 or later
- PostgreSQL
- Redis (if Redis caching is enabled)
- An Alpha Vantage API key

### 1. Clone the repository

```bash
git clone <your-repository-url>
cd algorithmic_trading_simulator
```

### 2. Create and activate a virtual environment

```bash
python -m venv venv
```

macOS / Linux:

```bash
source venv/bin/activate
```

Windows:

```bash
venv\Scripts\activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment variables

Create a `.env` file using `.env.example` as a reference.

Example configuration:

```env
DATABASE_URL=postgresql+psycopg://username:password@localhost:5432/trading_simulator
SECRET_KEY=replace_with_a_secure_secret
ALPHA_VANTAGE_API_KEY=your_alpha_vantage_api_key
REDIS_URL=redis://localhost:6379/0
```

Use the exact variable names expected by `src/core/config.py`. Never commit your real `.env` file or API keys to GitHub.

### 5. Start PostgreSQL and Redis

Ensure PostgreSQL is running and the configured database exists.

If Redis caching is enabled, start Redis using Docker:

```bash
docker run -d --name trading-redis -p 6379:6379 redis:7-alpine
```

### 6. Apply database migrations

If Alembic has been configured and a migration revision has been generated, run:

```bash
alembic upgrade head
```

If no revision exists yet, create one after confirming that Alembic can import the current models and connect to the intended database:

```bash
alembic revision --autogenerate -m "initial schema"
alembic upgrade head
```

Review the generated migration before applying it. Do not assume that adding model constraints automatically updates an existing database.

### 7. Run the application

```bash
uvicorn src.main:app --reload
```

Open the interactive API documentation:

```text
http://127.0.0.1:8000/docs
```

## 🧪 Running Tests

Run the test suite with:

```bash
pytest
```

For a more detailed report:

```bash
pytest -v
```

Tests that depend on PostgreSQL-specific behaviour, such as row-level locking, should be run against PostgreSQL. SQLite-based tests alone do not prove that PostgreSQL concurrency behaviour works correctly.

## 🔒 Security and Data Integrity

- Passwords should be stored as secure hashes, never as plain text.
- Protected routes should validate JWT access tokens.
- Trade quantities and prices should be positive.
- Wallet balances should not become negative.
- Buy and sell operations should update balances and transactions consistently.
- Database transactions and appropriate row-level locking can help prevent concurrent trades from spending the same funds.
- API keys and secret values must be kept in environment variables.
- Validate all client input before processing trades.

## 🗃️ Database Migrations

Alembic tracks database schema changes over time. Generated migration scripts should be reviewed and committed to version control along with the model changes that require them.

Typical workflow:

```bash
alembic revision --autogenerate -m "describe schema change"
alembic upgrade head
```

To inspect the current revision:

```bash
alembic current
```

To view migration history:

```bash
alembic history
```

A configured `migrations/` folder and `alembic.ini` do not by themselves mean that an initial migration has been generated or applied.

## 🛣️ Development Roadmap

```mermaid
flowchart LR
    A[Foundation and Database] --> B[Authentication and Wallet]
    B --> C[Market Data Integration]
    C --> D[Trading and Portfolio]
    D --> E[WebSocket Updates]
    E --> F[Testing and Optimization]
    F --> G[Redis and ML Extensions]
```

## 👥 Team Contributions

Update the following responsibilities to match the work actually completed by each team member.

| Role | Responsibility |
|---|---|
| Project Lead & Integration | Overall architecture, integration of modules, API coordination, debugging and documentation. |
| Database & Authentication | Database models, user registration and login, password hashing, JWT authentication and wallet creation. |
| Market Data & Pricing | Alpha Vantage integration, asynchronous HTTP requests, price retrieval and error handling. |
| Trading Engine & Portfolio | Buy/sell logic, wallet validation, transaction history, holdings and portfolio calculations. |
| WebSocket & QA | WebSocket communication, testing, integration checks and issue fixing. |

## 🔮 Future Enhancements

- Improve forecasting with additional market indicators and more historical data.
- Persist trained ML models rather than training on every prediction request.
- Add caching and rate-limit handling for prediction requests.
- Add richer portfolio analytics and performance charts.
- Add more comprehensive integration and concurrency tests.
- Add deployment automation and monitoring.
- Support additional market-data providers.

## ⚠️ Disclaimer

This project is an educational trading simulator. It does not execute real trades and its experimental machine-learning forecasts are not financial advice. Market data may be delayed, limited by the provider's API plan, or unavailable.

---

<div align="center">

**Built as an educational backend project using Python and FastAPI.**

</div>
