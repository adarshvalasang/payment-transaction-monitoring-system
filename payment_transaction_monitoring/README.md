# 💳 Payment Transaction Monitoring System

A production-style REST API service for storing, monitoring, and analysing payment transactions. Built with **Python**, **Flask**, **SQLAlchemy**, **Pandas**, and **NumPy**, it ships with a rule-based anomaly-detection engine that automatically scores every transaction for fraud risk.

---

## 📋 Table of Contents

- [Features](#-features)
- [Architecture](#-architecture)
- [Project Structure](#-project-structure)
- [Tech Stack](#-tech-stack)
- [Installation](#-installation)
- [Running the Application](#-running-the-application)
- [API Endpoints](#-api-endpoints)
- [API Examples](#-api-examples)
- [Anomaly Detection](#-anomaly-detection)
- [Running Tests](#-running-tests)
- [Environment Variables](#-environment-variables)
- [Future Enhancements](#-future-enhancements)

---

## ✨ Features

| Feature | Description |
|---------|-------------|
| **Transaction Storage** | Full CRUD operations backed by SQLite + SQLAlchemy ORM |
| **Anomaly Detection** | Three configurable rules with weighted risk scoring |
| **Statistical Analysis** | Pandas & NumPy-powered summaries and aggregations |
| **REST API** | Six clean JSON endpoints with pagination support |
| **Seed Data** | 50 sample transactions loaded automatically on first run |
| **Configurable Thresholds** | All detection rules driven by environment variables |
| **PEP 8 Compliant** | Full docstrings, type hints, and logging throughout |

---

## 🏗 Architecture

```
┌─────────────────────────────────────────────────────────┐
│                     HTTP Client                         │
│              (curl / Postman / frontend)                │
└────────────────────────┬────────────────────────────────┘
                         │ HTTP Request
                         ▼
┌─────────────────────────────────────────────────────────┐
│                   Flask Application                     │
│                      (app.py)                           │
│                                                         │
│  ┌──────────────────────────────────────────────────┐  │
│  │          Routes Blueprint                        │  │
│  │    routes/transaction_routes.py                  │  │
│  │   POST /transactions   GET /transactions         │  │
│  │   GET  /transactions/<id>                        │  │
│  │   DELETE /transactions/<id>                      │  │
│  │   GET  /transactions/suspicious                  │  │
│  │   GET  /transactions/summary                     │  │
│  └────────────────────┬─────────────────────────────┘  │
│                       │                                 │
│  ┌────────────────────▼─────────────────────────────┐  │
│  │          Service Layer                           │  │
│  │   services/transaction_service.py                │  │
│  │   • CRUD operations                              │  │
│  │   • Pandas/NumPy analytics                       │  │
│  └──────────┬──────────────────────┬────────────────┘  │
│             │                      │                    │
│  ┌──────────▼──────────┐  ┌───────▼────────────────┐  │
│  │  Anomaly Detection  │  │    Database Layer       │  │
│  │  anomaly_detection  │  │    database.py          │  │
│  │  .py                │  │    models.py            │  │
│  │  Rule 1: Amount     │  │    SQLAlchemy ORM       │  │
│  │  Rule 2: Frequency  │  │    SQLite               │  │
│  │  Rule 3: Location   │  │                         │  │
│  └─────────────────────┘  └─────────────────────────┘  │
└─────────────────────────────────────────────────────────┘
```

### Request Lifecycle

```
Request → Route Handler → Service Layer → Anomaly Detection
                                       ↘ Database (SQLAlchemy)
                       ← JSON Response ← ORM Model → .to_dict()
```

---

## 📁 Project Structure

```
payment_transaction_monitoring/
│
├── app.py                          # Application factory & entry point
├── config.py                       # Environment-based configuration
├── models.py                       # SQLAlchemy ORM Transaction model
├── database.py                     # Engine, session factory, seed loader
├── anomaly_detection.py            # Rule-based risk scoring engine
│
├── routes/
│   ├── __init__.py
│   └── transaction_routes.py       # Flask Blueprint with all 6 endpoints
│
├── services/
│   ├── __init__.py
│   └── transaction_service.py      # CRUD + Pandas/NumPy analytics
│
├── sample_data/
│   └── transactions.csv            # 50 seed transactions
│
├── tests/
│   ├── __init__.py
│   └── test_transactions.py        # 20 unit + integration tests
│
├── .env.example                    # Environment variable template
├── .gitignore
├── requirements.txt
└── README.md
```

---

## 🛠 Tech Stack

| Layer | Technology |
|-------|-----------|
| Language | Python 3.11+ |
| Web Framework | Flask 3.0 |
| ORM | SQLAlchemy 2.0 |
| Database | SQLite (production-swappable to PostgreSQL) |
| Data Analysis | Pandas 2.2 |
| Numerics | NumPy 2.1 |
| Testing | pytest + pytest-flask |
| WSGI Server | Gunicorn (production) |

---

## ⚙ Installation

### Prerequisites

- Python 3.11 or higher
- `pip`
- `git`

### Steps

```bash
# 1. Clone the repository
git clone https://github.com/YOUR_USERNAME/payment-transaction-monitoring.git
cd payment-transaction-monitoring

# 2. Create and activate a virtual environment
python -m venv venv
source venv/bin/activate        # macOS / Linux
# venv\Scripts\activate         # Windows

# 3. Install dependencies
pip install -r requirements.txt

# 4. Configure environment variables
cp .env.example .env
# Edit .env with your preferred settings (the defaults work for local dev)
```

---

## 🚀 Running the Application

### Development server

```bash
python app.py
```

The API starts on **http://localhost:5000**.  
On first run the database is created and seeded with 50 sample transactions automatically.

### Production server (Gunicorn)

```bash
APP_ENV=production gunicorn -w 4 -b 0.0.0.0:5000 "app:create_app()"
```

### Verify the server is running

```bash
curl http://localhost:5000/health
# → {"status": "ok", "service": "Payment Transaction Monitoring System"}
```

---

## 🔌 API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/health` | Liveness probe |
| `GET` | `/` | API index with all endpoints |
| `POST` | `/api/v1/transactions` | Add a new transaction |
| `GET` | `/api/v1/transactions` | List all transactions (paginated) |
| `GET` | `/api/v1/transactions/<id>` | Get a transaction by ID |
| `DELETE` | `/api/v1/transactions/<id>` | Delete a transaction |
| `GET` | `/api/v1/transactions/suspicious` | List suspicious transactions |
| `GET` | `/api/v1/transactions/summary` | Statistical summary |

---

## 📖 API Examples

### 1. Add a Transaction

**Request**
```bash
curl -X POST http://localhost:5000/api/v1/transactions \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "USR001",
    "amount": 1500.00,
    "transaction_type": "debit",
    "location": "New York",
    "status": "completed",
    "timestamp": "2024-06-01T10:30:00"
  }'
```

**Response 201**
```json
{
  "success": true,
  "message": "Transaction created successfully.",
  "data": {
    "transaction_id": "e3f7a1bc-...",
    "user_id": "USR001",
    "amount": 1500.0,
    "transaction_type": "debit",
    "timestamp": "2024-06-01T10:30:00",
    "location": "New York",
    "status": "completed",
    "is_suspicious": false,
    "risk_score": 0.0,
    "risk_reasons": []
  }
}
```

---

### 2. List All Transactions

```bash
curl "http://localhost:5000/api/v1/transactions?limit=5&offset=0"
```

**Response 200**
```json
{
  "success": true,
  "count": 5,
  "data": [
    { "transaction_id": "...", "amount": 500.0, ... },
    ...
  ]
}
```

---

### 3. Get Transaction by ID

```bash
curl http://localhost:5000/api/v1/transactions/txn-0001
```

**Response 200**
```json
{
  "success": true,
  "data": {
    "transaction_id": "txn-0001",
    "user_id": "USR001",
    "amount": 250.0,
    "transaction_type": "debit",
    "location": "New York",
    "is_suspicious": false,
    "risk_score": 0.0,
    "risk_reasons": []
  }
}
```

**Response 404**
```json
{ "success": false, "message": "Transaction not found." }
```

---

### 4. Delete a Transaction

```bash
curl -X DELETE http://localhost:5000/api/v1/transactions/txn-0001
```

**Response 200**
```json
{ "success": true, "message": "Transaction deleted successfully." }
```

---

### 5. Get Suspicious Transactions

```bash
curl "http://localhost:5000/api/v1/transactions/suspicious?min_risk_score=0.6"
```

**Response 200**
```json
{
  "success": true,
  "count": 3,
  "data": [
    {
      "transaction_id": "txn-0010",
      "user_id": "USR005",
      "amount": 15000.0,
      "location": "Moscow",
      "is_suspicious": true,
      "risk_score": 0.865,
      "risk_reasons": [
        "Amount $15000.00 exceeds threshold $10000.00 (ratio 1.5×)",
        "Transaction from unusual location: 'Moscow'"
      ]
    }
  ]
}
```

---

### 6. Transaction Summary

```bash
curl http://localhost:5000/api/v1/transactions/summary
```

**Response 200**
```json
{
  "success": true,
  "data": {
    "overall_statistics": {
      "total_transactions": 50,
      "total_amount": 287450.50,
      "average_amount": 5749.01,
      "median_amount": 725.0,
      "max_amount": 25000.0,
      "min_amount": 50.0,
      "std_deviation": 7214.32,
      "suspicious_count": 12,
      "suspicious_percentage": 24.0
    },
    "per_user_statistics": [
      { "user_id": "USR001", "transaction_count": 8, "total_amount": 2310.50, "average_amount": 288.81, "max_amount": 480.0 }
    ],
    "transaction_type_breakdown": [
      { "transaction_type": "debit", "count": 22, "total_amount": 8450.50 }
    ],
    "daily_summary": [
      { "date": "2024-01-18", "transaction_count": 5, "total_amount": 39205.0, "average_amount": 7841.0, "suspicious_count": 3 }
    ]
  }
}
```

---

### Postman Collection (Quick Import)

Create a new Postman collection with the **base URL** `http://localhost:5000` and add the requests above. Alternatively import the following environment:

```json
{
  "name": "Payment Monitoring",
  "values": [
    { "key": "base_url", "value": "http://localhost:5000", "enabled": true }
  ]
}
```

---

## 🔍 Anomaly Detection

Each incoming transaction is evaluated against three rules. A weighted **NumPy dot-product** combines partial scores into a composite risk score. Transactions scoring **> 0.5** are marked `is_suspicious = true`.

### Rule 1 – High Amount (weight: 40%)

Triggered when `amount > AMOUNT_THRESHOLD` (default **$10,000**).  
The score scales proportionally up to 5× the threshold.

### Rule 2 – High Frequency (weight: 35%)

Triggered when a user submits more than `MAX_TRANSACTIONS_PER_WINDOW` (default **5**) transactions within `TIME_WINDOW_MINUTES` (default **10 minutes**).

### Rule 3 – Unusual Location (weight: 25%)

Triggered when the transaction location does not partially match any entry in `TRUSTED_LOCATIONS`. Non-matching locations receive a full score of 1.0.

### Risk Score Formula

```
risk_score = (amount_score × 0.40) + (frequency_score × 0.35) + (location_score × 0.25)
```

All weights are configurable via environment variables.

---

## 🧪 Running Tests

```bash
# Run all tests
pytest tests/ -v

# Run with coverage report
pytest tests/ -v --cov=. --cov-report=term-missing
```

The test suite covers: health check, CRUD operations, pagination, validation errors, suspicious-transaction detection, anomaly-detection unit functions, and summary statistics.

---

## 🌿 Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `APP_ENV` | `development` | `development` / `production` / `testing` |
| `SECRET_KEY` | `dev-secret-key-...` | Flask secret key |
| `DEBUG` | `false` | Enable Flask debug mode |
| `DATABASE_URL` | `sqlite:///transactions.db` | SQLAlchemy connection string |
| `AMOUNT_THRESHOLD` | `10000` | Flag transactions above this USD amount |
| `MAX_TRANSACTIONS_PER_WINDOW` | `5` | Max transactions per user per time window |
| `TIME_WINDOW_MINUTES` | `10` | Time window length in minutes |
| `TRUSTED_LOCATIONS` | *(8 US cities)* | Comma-separated list of trusted locations |
| `RISK_WEIGHT_AMOUNT` | `0.4` | Weight for the amount rule |
| `RISK_WEIGHT_FREQUENCY` | `0.35` | Weight for the frequency rule |
| `RISK_WEIGHT_LOCATION` | `0.25` | Weight for the location rule |

---

## 🚀 Future Enhancements

- **Machine-learning scoring** – Replace rule-based logic with an Isolation Forest or LSTM model trained on historical data.
- **PostgreSQL support** – The `DATABASE_URL` variable already supports any SQLAlchemy-compatible backend.
- **Authentication** – Add JWT-based auth for all write endpoints.
- **Real-time alerts** – Publish suspicious transactions to a Kafka topic or send email/SMS via Twilio.
- **Dashboard** – Build a React + Recharts front-end that polls the summary endpoint.
- **Rate limiting** – Integrate `Flask-Limiter` to prevent API abuse.
- **Docker** – Add a `Dockerfile` + `docker-compose.yml` for one-command deployment.
- **CI/CD** – Add a GitHub Actions workflow to run the test suite on every push.
- **Metrics** – Expose Prometheus metrics via `prometheus-flask-exporter`.

---

## 📄 License

MIT © 2024 – feel free to use, modify, and distribute.
