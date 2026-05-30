"""
anomaly_detection.py
--------------------
Rule-based anomaly detection engine for payment transactions.

Each rule returns a partial risk score (0.0 – 1.0) and a human-readable
reason string.  The composite risk score is a weighted sum of all partial
scores; a transaction is marked suspicious when it exceeds 0.5.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import TYPE_CHECKING

import numpy as np

if TYPE_CHECKING:
    from sqlalchemy.orm import Session
    from models import Transaction

from config import get_config

logger = logging.getLogger(__name__)
_cfg = get_config()


# ------------------------------------------------------------------ #
# Individual rule functions
# ------------------------------------------------------------------ #


def _check_high_amount(amount: float, threshold: float) -> tuple[float, str | None]:
    """
    Rule 1 – Large transaction amount.

    Returns a proportional score based on how far the amount exceeds the
    threshold (capped at 1.0 for amounts ≥ 5× the threshold).

    Parameters
    ----------
    amount : float
        Transaction amount.
    threshold : float
        Configured upper limit for normal transactions.

    Returns
    -------
    (score, reason)
        score  – partial risk score [0, 1].
        reason – description string, or None if rule did not fire.
    """
    if amount <= threshold:
        return 0.0, None

    ratio = amount / threshold  # e.g. 2.5× threshold
    score = min(ratio / 5.0, 1.0)  # saturates at 5× threshold
    reason = f"Amount ${amount:,.2f} exceeds threshold ${threshold:,.2f} (ratio {ratio:.1f}×)"
    return score, reason


def _check_high_frequency(
    user_id: str,
    current_timestamp: datetime,
    db: "Session",
    window_minutes: int,
    max_count: int,
) -> tuple[float, str | None]:
    """
    Rule 2 – Rapid successive transactions from the same user.

    Queries the database for how many transactions the user has made inside
    the look-back window and scores based on how much they exceed the limit.

    Parameters
    ----------
    user_id : str
        The user being evaluated.
    current_timestamp : datetime
        Timestamp of the transaction under review.
    db : Session
        Active database session.
    window_minutes : int
        Look-back window in minutes.
    max_count : int
        Maximum allowed transactions within the window before flagging.

    Returns
    -------
    (score, reason)
    """
    from models import Transaction

    window_start = current_timestamp - timedelta(minutes=window_minutes)
    count = (
        db.query(Transaction)
        .filter(
            Transaction.user_id == user_id,
            Transaction.timestamp >= window_start,
            Transaction.timestamp <= current_timestamp,
        )
        .count()
    )

    if count <= max_count:
        return 0.0, None

    excess_ratio = (count - max_count) / max_count
    score = min(excess_ratio, 1.0)
    reason = (
        f"User {user_id} made {count} transactions within {window_minutes} min "
        f"(limit {max_count})"
    )
    return score, reason


def _check_unusual_location(location: str, trusted_locations: list[str]) -> tuple[float, str | None]:
    """
    Rule 3 – Transaction from an untrusted location.

    Performs a case-insensitive partial match so that "New York, NY" still
    matches the trusted entry "New York".

    Parameters
    ----------
    location : str
        Location string from the transaction.
    trusted_locations : list[str]
        List of known-good location strings.

    Returns
    -------
    (score, reason)
    """
    location_lower = location.lower()
    for trusted in trusted_locations:
        if trusted.lower() in location_lower or location_lower in trusted.lower():
            return 0.0, None

    reason = f"Transaction from unusual location: '{location}'"
    return 1.0, reason


# ------------------------------------------------------------------ #
# Composite evaluation
# ------------------------------------------------------------------ #


def calculate_risk_score(transaction: "Transaction", db: "Session") -> dict:
    """
    Evaluate all anomaly-detection rules for a transaction and return a
    composite risk assessment.

    The composite score is a NumPy dot-product of the individual rule scores
    with their configured weights.

    Parameters
    ----------
    transaction : Transaction
        The ORM model instance to evaluate.
    db : Session
        Active database session (used for frequency checks).

    Returns
    -------
    dict with keys:
        - ``risk_score``     (float) composite score [0, 1]
        - ``is_suspicious``  (bool)  True when score > 0.5
        - ``risk_reasons``   (list[str]) human-readable reasons
    """
    reasons: list[str] = []

    # --- Rule 1: high amount ---
    amount_score, amount_reason = _check_high_amount(
        transaction.amount, _cfg.AMOUNT_THRESHOLD
    )
    if amount_reason:
        reasons.append(amount_reason)

    # --- Rule 2: high frequency ---
    freq_score, freq_reason = _check_high_frequency(
        user_id=transaction.user_id,
        current_timestamp=transaction.timestamp or datetime.now(timezone.utc),
        db=db,
        window_minutes=_cfg.TIME_WINDOW_MINUTES,
        max_count=_cfg.MAX_TRANSACTIONS_PER_WINDOW,
    )
    if freq_reason:
        reasons.append(freq_reason)

    # --- Rule 3: unusual location ---
    loc_score, loc_reason = _check_unusual_location(
        transaction.location, _cfg.TRUSTED_LOCATIONS
    )
    if loc_reason:
        reasons.append(loc_reason)

    # --- Weighted composite via NumPy ---
    scores = np.array([amount_score, freq_score, loc_score], dtype=np.float64)
    weights = np.array(
        [_cfg.RISK_WEIGHT_AMOUNT, _cfg.RISK_WEIGHT_FREQUENCY, _cfg.RISK_WEIGHT_LOCATION],
        dtype=np.float64,
    )
    composite_score: float = float(np.dot(scores, weights))
    composite_score = min(max(composite_score, 0.0), 1.0)  # clamp to [0, 1]

    is_suspicious = composite_score > 0.5

    logger.debug(
        "Transaction %s → risk_score=%.4f suspicious=%s reasons=%s",
        transaction.transaction_id,
        composite_score,
        is_suspicious,
        reasons,
    )

    return {
        "risk_score": composite_score,
        "is_suspicious": is_suspicious,
        "risk_reasons": reasons,
    }
