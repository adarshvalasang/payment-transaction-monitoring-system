"""
services/transaction_service.py
--------------------------------
Business-logic layer for transaction CRUD operations and data analytics.

All database interactions go through this service so that route handlers
remain thin and are easy to test independently.
"""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone
from typing import Any

import numpy as np
import pandas as pd
from sqlalchemy.orm import Session

from anomaly_detection import calculate_risk_score
from models import Transaction

logger = logging.getLogger(__name__)


# ------------------------------------------------------------------ #
# CRUD helpers
# ------------------------------------------------------------------ #


def create_transaction(data: dict, db: Session) -> Transaction:
    """
    Persist a new transaction after running anomaly detection.

    Parameters
    ----------
    data : dict
        Validated request payload containing transaction fields.
    db : Session
        Active database session.

    Returns
    -------
    Transaction
        The newly created ORM instance (with risk score populated).

    Raises
    ------
    ValueError
        When required fields are missing or values are invalid.
    """
    # Validate required fields
    required = ["user_id", "amount", "transaction_type", "location"]
    missing = [f for f in required if not data.get(f)]
    if missing:
        raise ValueError(f"Missing required fields: {', '.join(missing)}")

    amount = float(data["amount"])
    if amount <= 0:
        raise ValueError("amount must be a positive number.")

    valid_types = {"credit", "debit", "transfer", "withdrawal"}
    if data["transaction_type"] not in valid_types:
        raise ValueError(f"transaction_type must be one of: {', '.join(sorted(valid_types))}")

    valid_statuses = {"completed", "pending", "failed", "reversed"}
    status = data.get("status", "completed")
    if status not in valid_statuses:
        raise ValueError(f"status must be one of: {', '.join(sorted(valid_statuses))}")

    # Parse or default timestamp
    if data.get("timestamp"):
        try:
            timestamp = datetime.fromisoformat(str(data["timestamp"]))
        except ValueError as exc:
            raise ValueError(f"Invalid timestamp format: {exc}") from exc
    else:
        timestamp = datetime.now(timezone.utc)

    txn = Transaction(
        transaction_id=data.get("transaction_id") or str(uuid.uuid4()),
        user_id=data["user_id"],
        amount=amount,
        transaction_type=data["transaction_type"],
        timestamp=timestamp,
        location=data["location"],
        status=status,
    )

    # Run anomaly detection before persisting
    risk = calculate_risk_score(txn, db)
    txn.risk_score = risk["risk_score"]
    txn.is_suspicious = risk["is_suspicious"]
    txn.risk_reasons = "|".join(risk["risk_reasons"])

    db.add(txn)
    db.commit()
    db.refresh(txn)
    logger.info("Created transaction %s (suspicious=%s)", txn.transaction_id, txn.is_suspicious)
    return txn


def get_all_transactions(db: Session, limit: int = 100, offset: int = 0) -> list[Transaction]:
    """
    Return a paginated list of all transactions ordered by timestamp (newest first).

    Parameters
    ----------
    db : Session
    limit : int
        Maximum number of records to return.
    offset : int
        Number of records to skip (for pagination).
    """
    return (
        db.query(Transaction)
        .order_by(Transaction.timestamp.desc())
        .limit(limit)
        .offset(offset)
        .all()
    )


def get_transaction_by_id(transaction_id: str, db: Session) -> Transaction | None:
    """Fetch a single transaction by its primary key."""
    return db.query(Transaction).filter(Transaction.transaction_id == transaction_id).first()


def delete_transaction(transaction_id: str, db: Session) -> bool:
    """
    Delete a transaction by ID.

    Returns
    -------
    bool
        True if the record existed and was deleted; False if not found.
    """
    txn = db.query(Transaction).filter(Transaction.transaction_id == transaction_id).first()
    if not txn:
        return False
    db.delete(txn)
    db.commit()
    logger.info("Deleted transaction %s", transaction_id)
    return True


def get_suspicious_transactions(db: Session, min_risk_score: float = 0.0) -> list[Transaction]:
    """
    Return all transactions flagged as suspicious, optionally filtered by a
    minimum risk score.

    Parameters
    ----------
    db : Session
    min_risk_score : float
        Only return transactions whose risk score is ≥ this value.
    """
    return (
        db.query(Transaction)
        .filter(Transaction.is_suspicious == True, Transaction.risk_score >= min_risk_score)  # noqa: E712
        .order_by(Transaction.risk_score.desc())
        .all()
    )


# ------------------------------------------------------------------ #
# Analytics / summary
# ------------------------------------------------------------------ #


def generate_summary(db: Session) -> dict[str, Any]:
    """
    Produce a comprehensive statistical summary of all transactions using
    Pandas for grouping and NumPy for numerical aggregations.

    Returns
    -------
    dict
        JSON-serialisable summary containing overall stats, per-user stats,
        and a daily breakdown.
    """
    transactions = db.query(Transaction).all()

    if not transactions:
        return {"message": "No transactions available for summary."}

    # Build a Pandas DataFrame from ORM objects
    records = [
        {
            "transaction_id": t.transaction_id,
            "user_id": t.user_id,
            "amount": t.amount,
            "transaction_type": t.transaction_type,
            "timestamp": t.timestamp,
            "location": t.location,
            "status": t.status,
            "is_suspicious": t.is_suspicious,
            "risk_score": t.risk_score,
        }
        for t in transactions
    ]
    df = pd.DataFrame(records)
    df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)
    df["date"] = df["timestamp"].dt.date

    amounts: np.ndarray = df["amount"].to_numpy(dtype=np.float64)

    # ---- Overall statistics (NumPy) --------------------------------- #
    overall = {
        "total_transactions": int(len(df)),
        "total_amount": float(np.sum(amounts)),
        "average_amount": float(np.mean(amounts)),
        "median_amount": float(np.median(amounts)),
        "max_amount": float(np.max(amounts)),
        "min_amount": float(np.min(amounts)),
        "std_deviation": float(np.std(amounts)),
        "suspicious_count": int(df["is_suspicious"].sum()),
        "suspicious_percentage": float(round(df["is_suspicious"].mean() * 100, 2)),
    }

    # ---- Per-user statistics (Pandas groupby) ----------------------- #
    user_group = df.groupby("user_id")["amount"]
    per_user_df = user_group.agg(
        transaction_count="count",
        total_amount="sum",
        average_amount="mean",
        max_amount="max",
    ).reset_index()
    per_user = per_user_df.round(2).to_dict(orient="records")

    # ---- Transaction-type breakdown --------------------------------- #
    type_breakdown = (
        df.groupby("transaction_type")
        .agg(count=("amount", "count"), total_amount=("amount", "sum"))
        .reset_index()
        .round(2)
        .to_dict(orient="records")
    )

    # ---- Daily summary (Pandas groupby on date) -------------------- #
    daily_df = (
        df.groupby("date")
        .agg(
            transaction_count=("amount", "count"),
            total_amount=("amount", "sum"),
            average_amount=("amount", "mean"),
            suspicious_count=("is_suspicious", "sum"),
        )
        .reset_index()
        .sort_values("date", ascending=False)
    )
    daily_df["date"] = daily_df["date"].astype(str)
    daily_summary = daily_df.round(2).to_dict(orient="records")

    return {
        "overall_statistics": overall,
        "per_user_statistics": per_user,
        "transaction_type_breakdown": type_breakdown,
        "daily_summary": daily_summary,
    }
