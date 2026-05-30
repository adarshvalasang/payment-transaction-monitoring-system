"""
models.py
---------
SQLAlchemy ORM models for the Payment Transaction Monitoring System.
"""

from datetime import datetime, timezone
from sqlalchemy import Column, String, Float, DateTime, Integer, Boolean, Text
from database import Base


class Transaction(Base):
    """
    Represents a single payment transaction stored in the database.

    Attributes
    ----------
    transaction_id : str
        UUID-based primary key for the transaction.
    user_id : str
        Identifier of the user who initiated the transaction.
    amount : float
        Monetary value of the transaction (in USD).
    transaction_type : str
        Category of the transaction: 'credit', 'debit', 'transfer', 'withdrawal'.
    timestamp : datetime
        UTC datetime when the transaction occurred.
    location : str
        City/location string where the transaction originated.
    status : str
        Current status: 'completed', 'pending', 'failed', 'reversed'.
    is_suspicious : bool
        True when anomaly detection has flagged this transaction.
    risk_score : float
        Composite risk score between 0.0 (clean) and 1.0 (highly suspicious).
    risk_reasons : str
        Pipe-delimited list of human-readable reasons for the risk score.
    """

    __tablename__ = "transactions"

    # Primary fields
    transaction_id = Column(String(36), primary_key=True, index=True)
    user_id = Column(String(50), nullable=False, index=True)
    amount = Column(Float, nullable=False)
    transaction_type = Column(String(20), nullable=False)
    timestamp = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False, index=True)
    location = Column(String(100), nullable=False)
    status = Column(String(20), nullable=False, default="completed")

    # Anomaly-detection fields
    is_suspicious = Column(Boolean, default=False, nullable=False)
    risk_score = Column(Float, default=0.0, nullable=False)
    risk_reasons = Column(Text, default="", nullable=False)

    def to_dict(self) -> dict:
        """Serialize the model to a JSON-friendly dictionary."""
        return {
            "transaction_id": self.transaction_id,
            "user_id": self.user_id,
            "amount": self.amount,
            "transaction_type": self.transaction_type,
            "timestamp": self.timestamp.isoformat() if self.timestamp else None,
            "location": self.location,
            "status": self.status,
            "is_suspicious": self.is_suspicious,
            "risk_score": round(self.risk_score, 4),
            "risk_reasons": self.risk_reasons.split("|") if self.risk_reasons else [],
        }

    def __repr__(self) -> str:
        return (
            f"<Transaction id={self.transaction_id} user={self.user_id} "
            f"amount={self.amount} suspicious={self.is_suspicious}>"
        )
