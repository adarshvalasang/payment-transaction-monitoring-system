"""
database.py
-----------
Database initialisation, session management, and seed-data loading
for the Payment Transaction Monitoring System.
"""

import csv
import logging
import os
import uuid
from datetime import datetime, timezone

from sqlalchemy import create_engine, inspect
from sqlalchemy.orm import DeclarativeBase, sessionmaker, Session

from config import get_config

logger = logging.getLogger(__name__)

# ------------------------------------------------------------------ #
# Base declarative class – imported by models.py
# ------------------------------------------------------------------ #


class Base(DeclarativeBase):
    """Shared declarative base for all ORM models."""
    pass


# ------------------------------------------------------------------ #
# Engine & session factory
# ------------------------------------------------------------------ #

_config = get_config()

engine = create_engine(
    _config.DATABASE_URL,
    connect_args={"check_same_thread": False},  # required for SQLite + multi-thread
    echo=_config.DEBUG,  # logs SQL statements in debug mode
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


# ------------------------------------------------------------------ #
# Public helpers
# ------------------------------------------------------------------ #


def init_db() -> None:
    """Create all tables defined by ORM models (idempotent)."""
    # Import models so their metadata is registered before create_all
    import models  # noqa: F401

    Base.metadata.create_all(bind=engine)
    logger.info("Database tables created / verified.")


def get_db() -> Session:
    """
    Yield a SQLAlchemy session and ensure it is closed after use.

    Usage (Flask route)::

        db: Session = next(get_db())
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def seed_database(db: Session) -> None:
    """
    Populate the database with sample transactions from the CSV file.

    Only inserts rows when the *transactions* table is empty to avoid
    duplicates on repeated application restarts.

    Parameters
    ----------
    db : Session
        An active SQLAlchemy session.
    """
    from models import Transaction  # local import to avoid circular deps

    inspector = inspect(engine)
    if "transactions" not in inspector.get_table_names():
        logger.warning("transactions table does not exist yet – skipping seed.")
        return

    existing_count = db.query(Transaction).count()
    if existing_count > 0:
        logger.info("Database already contains %d transactions – seed skipped.", existing_count)
        return

    csv_path = os.path.join(os.path.dirname(__file__), "sample_data", "transactions.csv")
    if not os.path.exists(csv_path):
        logger.warning("Seed CSV not found at %s – skipping seed.", csv_path)
        return

    inserted = 0
    with open(csv_path, newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            txn = Transaction(
                transaction_id=row.get("transaction_id") or str(uuid.uuid4()),
                user_id=row["user_id"],
                amount=float(row["amount"]),
                transaction_type=row["transaction_type"],
                timestamp=datetime.fromisoformat(row["timestamp"]),
                location=row["location"],
                status=row.get("status", "completed"),
            )
            db.add(txn)
            inserted += 1

    db.commit()
    logger.info("Seeded database with %d transactions.", inserted)
