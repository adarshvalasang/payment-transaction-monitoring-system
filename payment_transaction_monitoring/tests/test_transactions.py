"""
tests/test_transactions.py
--------------------------
Unit and integration tests for the Payment Transaction Monitoring System.

Run with::

    pytest tests/ -v
"""

import json
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# ------------------------------------------------------------------ #
# Fixtures
# ------------------------------------------------------------------ #


@pytest.fixture(scope="session")
def app():
    """Create a Flask test app backed by an in-memory SQLite database."""
    import os
    os.environ["APP_ENV"] = "testing"
    os.environ["DATABASE_URL"] = "sqlite:///:memory:"

    from database import Base, engine as _engine, init_db
    from app import create_app

    application = create_app()
    application.config["TESTING"] = True
    application.config["DATABASE_URL"] = "sqlite:///:memory:"

    with application.app_context():
        init_db()

    return application


@pytest.fixture(scope="session")
def client(app):
    """Return a Flask test client."""
    return app.test_client()


@pytest.fixture()
def sample_payload():
    """Return a valid transaction payload for POST requests."""
    return {
        "user_id": "TEST_USER",
        "amount": 500.00,
        "transaction_type": "debit",
        "location": "New York",
        "status": "completed",
        "timestamp": "2024-06-01T10:00:00",
    }


# ------------------------------------------------------------------ #
# Health check
# ------------------------------------------------------------------ #


def test_health_endpoint(client):
    """GET /health should return 200 with status ok."""
    response = client.get("/health")
    assert response.status_code == 200
    data = json.loads(response.data)
    assert data["status"] == "ok"


def test_root_endpoint(client):
    """GET / should return 200 and list available endpoints."""
    response = client.get("/")
    assert response.status_code == 200
    data = json.loads(response.data)
    assert "endpoints" in data


# ------------------------------------------------------------------ #
# Add transaction – POST /api/v1/transactions
# ------------------------------------------------------------------ #


def test_add_transaction_success(client, sample_payload):
    """Valid payload should create a transaction and return 201."""
    response = client.post(
        "/api/v1/transactions",
        data=json.dumps(sample_payload),
        content_type="application/json",
    )
    assert response.status_code == 201
    data = json.loads(response.data)
    assert data["success"] is True
    assert "data" in data
    assert data["data"]["user_id"] == sample_payload["user_id"]
    assert data["data"]["amount"] == sample_payload["amount"]


def test_add_transaction_missing_fields(client):
    """Payload missing required fields should return 400."""
    response = client.post(
        "/api/v1/transactions",
        data=json.dumps({"amount": 100}),
        content_type="application/json",
    )
    assert response.status_code == 400
    data = json.loads(response.data)
    assert data["success"] is False


def test_add_transaction_invalid_amount(client, sample_payload):
    """Negative amount should return 400."""
    payload = {**sample_payload, "amount": -50}
    response = client.post(
        "/api/v1/transactions",
        data=json.dumps(payload),
        content_type="application/json",
    )
    assert response.status_code == 400


def test_add_transaction_invalid_type(client, sample_payload):
    """Unknown transaction_type should return 400."""
    payload = {**sample_payload, "transaction_type": "magic"}
    response = client.post(
        "/api/v1/transactions",
        data=json.dumps(payload),
        content_type="application/json",
    )
    assert response.status_code == 400


# ------------------------------------------------------------------ #
# Get all transactions – GET /api/v1/transactions
# ------------------------------------------------------------------ #


def test_get_all_transactions(client, sample_payload):
    """Should return 200 and a list of transactions."""
    # Ensure at least one transaction exists
    client.post(
        "/api/v1/transactions",
        data=json.dumps(sample_payload),
        content_type="application/json",
    )
    response = client.get("/api/v1/transactions")
    assert response.status_code == 200
    data = json.loads(response.data)
    assert data["success"] is True
    assert isinstance(data["data"], list)
    assert data["count"] >= 1


def test_get_all_transactions_pagination(client):
    """limit and offset query parameters should be respected."""
    response = client.get("/api/v1/transactions?limit=2&offset=0")
    assert response.status_code == 200
    data = json.loads(response.data)
    assert len(data["data"]) <= 2


def test_get_all_transactions_invalid_limit(client):
    """limit=0 should return 400."""
    response = client.get("/api/v1/transactions?limit=0")
    assert response.status_code == 400


# ------------------------------------------------------------------ #
# Get transaction by ID – GET /api/v1/transactions/<id>
# ------------------------------------------------------------------ #


def test_get_transaction_by_id(client, sample_payload):
    """Should return the transaction matching the given ID."""
    post_resp = client.post(
        "/api/v1/transactions",
        data=json.dumps(sample_payload),
        content_type="application/json",
    )
    txn_id = json.loads(post_resp.data)["data"]["transaction_id"]

    response = client.get(f"/api/v1/transactions/{txn_id}")
    assert response.status_code == 200
    data = json.loads(response.data)
    assert data["data"]["transaction_id"] == txn_id


def test_get_transaction_not_found(client):
    """Non-existent transaction ID should return 404."""
    response = client.get("/api/v1/transactions/does-not-exist")
    assert response.status_code == 404


# ------------------------------------------------------------------ #
# Delete transaction – DELETE /api/v1/transactions/<id>
# ------------------------------------------------------------------ #


def test_delete_transaction(client, sample_payload):
    """Should return 200 and remove the transaction from the database."""
    post_resp = client.post(
        "/api/v1/transactions",
        data=json.dumps(sample_payload),
        content_type="application/json",
    )
    txn_id = json.loads(post_resp.data)["data"]["transaction_id"]

    del_resp = client.delete(f"/api/v1/transactions/{txn_id}")
    assert del_resp.status_code == 200

    # Verify it's gone
    get_resp = client.get(f"/api/v1/transactions/{txn_id}")
    assert get_resp.status_code == 404


def test_delete_transaction_not_found(client):
    """Deleting a non-existent transaction should return 404."""
    response = client.delete("/api/v1/transactions/ghost-id")
    assert response.status_code == 404


# ------------------------------------------------------------------ #
# Suspicious transactions – GET /api/v1/transactions/suspicious
# ------------------------------------------------------------------ #


def test_suspicious_transactions_endpoint(client):
    """Should return 200 and a list (possibly empty) of suspicious transactions."""
    response = client.get("/api/v1/transactions/suspicious")
    assert response.status_code == 200
    data = json.loads(response.data)
    assert data["success"] is True
    assert isinstance(data["data"], list)


def test_high_amount_flagged_as_suspicious(client):
    """A very high-amount transaction should be flagged as suspicious."""
    payload = {
        "user_id": "SUSPUSER",
        "amount": 100000.00,
        "transaction_type": "transfer",
        "location": "Unknown City",
        "status": "completed",
        "timestamp": "2024-06-01T12:00:00",
    }
    post_resp = client.post(
        "/api/v1/transactions",
        data=json.dumps(payload),
        content_type="application/json",
    )
    txn_data = json.loads(post_resp.data)["data"]
    assert txn_data["is_suspicious"] is True
    assert txn_data["risk_score"] > 0.5


# ------------------------------------------------------------------ #
# Summary – GET /api/v1/transactions/summary
# ------------------------------------------------------------------ #


def test_summary_endpoint(client, sample_payload):
    """Should return 200 with summary statistics."""
    client.post(
        "/api/v1/transactions",
        data=json.dumps(sample_payload),
        content_type="application/json",
    )
    response = client.get("/api/v1/transactions/summary")
    assert response.status_code == 200
    data = json.loads(response.data)
    assert data["success"] is True
    summary = data["data"]
    assert "overall_statistics" in summary
    assert "per_user_statistics" in summary
    assert "daily_summary" in summary
    assert summary["overall_statistics"]["total_transactions"] > 0


# ------------------------------------------------------------------ #
# Anomaly detection unit tests
# ------------------------------------------------------------------ #


def test_anomaly_high_amount():
    """_check_high_amount should return non-zero score for amounts above threshold."""
    from anomaly_detection import _check_high_amount
    score, reason = _check_high_amount(50000, 10000)
    assert score > 0
    assert reason is not None


def test_anomaly_normal_amount():
    """_check_high_amount should return zero score for amounts within threshold."""
    from anomaly_detection import _check_high_amount
    score, reason = _check_high_amount(500, 10000)
    assert score == 0.0
    assert reason is None


def test_anomaly_unusual_location():
    """_check_unusual_location should flag locations not in the trusted list."""
    from anomaly_detection import _check_unusual_location
    score, reason = _check_unusual_location("Unknown City", ["New York", "Chicago"])
    assert score == 1.0
    assert reason is not None


def test_anomaly_trusted_location():
    """_check_unusual_location should not flag locations in the trusted list."""
    from anomaly_detection import _check_unusual_location
    score, reason = _check_unusual_location("New York", ["New York", "Chicago"])
    assert score == 0.0
    assert reason is None
