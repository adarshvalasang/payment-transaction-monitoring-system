"""
routes/transaction_routes.py
-----------------------------
Flask Blueprint exposing all transaction-related REST API endpoints.

Base URL prefix: /api/v1/transactions
"""

import logging

from flask import Blueprint, jsonify, request
from sqlalchemy.orm import Session

from database import get_db
from services.transaction_service import (
    create_transaction,
    delete_transaction,
    generate_summary,
    get_all_transactions,
    get_suspicious_transactions,
    get_transaction_by_id,
)

logger = logging.getLogger(__name__)

transaction_bp = Blueprint("transactions", __name__, url_prefix="/api/v1/transactions")


# ------------------------------------------------------------------ #
# Helper
# ------------------------------------------------------------------ #


def _db() -> Session:
    """Convenience wrapper to obtain a session from the generator."""
    return next(get_db())


# ------------------------------------------------------------------ #
# Endpoints
# ------------------------------------------------------------------ #


@transaction_bp.route("", methods=["POST"])
def add_transaction():
    """
    Add a new payment transaction.

    **Request Body** (JSON):

    .. code-block:: json

        {
            "user_id": "USR001",
            "amount": 1500.00,
            "transaction_type": "debit",
            "location": "New York",
            "status": "completed",
            "timestamp": "2024-01-15T10:30:00"
        }

    **Response 201**:

    .. code-block:: json

        {
            "success": true,
            "message": "Transaction created successfully.",
            "data": { ... }
        }
    """
    data = request.get_json(force=True, silent=True)
    if not data:
        return jsonify({"success": False, "message": "Request body must be valid JSON."}), 400

    try:
        db = _db()
        txn = create_transaction(data, db)
        return jsonify({"success": True, "message": "Transaction created successfully.", "data": txn.to_dict()}), 201
    except ValueError as exc:
        return jsonify({"success": False, "message": str(exc)}), 400
    except Exception as exc:
        logger.exception("Unexpected error creating transaction.")
        return jsonify({"success": False, "message": "Internal server error.", "detail": str(exc)}), 500


@transaction_bp.route("", methods=["GET"])
def list_transactions():
    """
    Retrieve all transactions (paginated).

    **Query Parameters**:
    - ``limit``  (int, default 100) – maximum records to return.
    - ``offset`` (int, default 0)   – records to skip.

    **Response 200**:

    .. code-block:: json

        {
            "success": true,
            "count": 50,
            "data": [ { ... }, ... ]
        }
    """
    try:
        limit = int(request.args.get("limit", 100))
        offset = int(request.args.get("offset", 0))
        if limit < 1 or limit > 1000:
            raise ValueError("limit must be between 1 and 1000.")
        if offset < 0:
            raise ValueError("offset must be >= 0.")
    except ValueError as exc:
        return jsonify({"success": False, "message": str(exc)}), 400

    try:
        db = _db()
        transactions = get_all_transactions(db, limit=limit, offset=offset)
        return jsonify({
            "success": True,
            "count": len(transactions),
            "data": [t.to_dict() for t in transactions],
        }), 200
    except Exception as exc:
        logger.exception("Error fetching transactions.")
        return jsonify({"success": False, "message": "Internal server error.", "detail": str(exc)}), 500


@transaction_bp.route("/<string:transaction_id>", methods=["GET"])
def get_transaction(transaction_id: str):
    """
    Retrieve a single transaction by its ID.

    **Path Parameter**:
    - ``transaction_id`` – UUID of the transaction.

    **Response 200**::

        { "success": true, "data": { ... } }

    **Response 404**::

        { "success": false, "message": "Transaction not found." }
    """
    try:
        db = _db()
        txn = get_transaction_by_id(transaction_id, db)
        if not txn:
            return jsonify({"success": False, "message": "Transaction not found."}), 404
        return jsonify({"success": True, "data": txn.to_dict()}), 200
    except Exception as exc:
        logger.exception("Error fetching transaction %s.", transaction_id)
        return jsonify({"success": False, "message": "Internal server error.", "detail": str(exc)}), 500


@transaction_bp.route("/<string:transaction_id>", methods=["DELETE"])
def remove_transaction(transaction_id: str):
    """
    Delete a transaction by its ID.

    **Path Parameter**:
    - ``transaction_id`` – UUID of the transaction to delete.

    **Response 200**::

        { "success": true, "message": "Transaction deleted successfully." }

    **Response 404**::

        { "success": false, "message": "Transaction not found." }
    """
    try:
        db = _db()
        deleted = delete_transaction(transaction_id, db)
        if not deleted:
            return jsonify({"success": False, "message": "Transaction not found."}), 404
        return jsonify({"success": True, "message": "Transaction deleted successfully."}), 200
    except Exception as exc:
        logger.exception("Error deleting transaction %s.", transaction_id)
        return jsonify({"success": False, "message": "Internal server error.", "detail": str(exc)}), 500


@transaction_bp.route("/suspicious", methods=["GET"])
def list_suspicious():
    """
    Return all transactions flagged as suspicious.

    **Query Parameters**:
    - ``min_risk_score`` (float, default 0.0) – minimum risk score filter.

    **Response 200**::

        { "success": true, "count": 5, "data": [ { ... }, ... ] }
    """
    try:
        min_risk = float(request.args.get("min_risk_score", 0.0))
        if not (0.0 <= min_risk <= 1.0):
            raise ValueError("min_risk_score must be between 0.0 and 1.0.")
    except ValueError as exc:
        return jsonify({"success": False, "message": str(exc)}), 400

    try:
        db = _db()
        suspicious = get_suspicious_transactions(db, min_risk_score=min_risk)
        return jsonify({
            "success": True,
            "count": len(suspicious),
            "data": [t.to_dict() for t in suspicious],
        }), 200
    except Exception as exc:
        logger.exception("Error fetching suspicious transactions.")
        return jsonify({"success": False, "message": "Internal server error.", "detail": str(exc)}), 500


@transaction_bp.route("/summary", methods=["GET"])
def transaction_summary():
    """
    Generate an analytical summary of all transactions.

    Returns overall statistics, per-user aggregations, transaction-type
    breakdowns, and a daily summary powered by Pandas and NumPy.

    **Response 200**::

        {
            "success": true,
            "data": {
                "overall_statistics": { ... },
                "per_user_statistics": [ ... ],
                "transaction_type_breakdown": [ ... ],
                "daily_summary": [ ... ]
            }
        }
    """
    try:
        db = _db()
        summary = generate_summary(db)
        return jsonify({"success": True, "data": summary}), 200
    except Exception as exc:
        logger.exception("Error generating summary.")
        return jsonify({"success": False, "message": "Internal server error.", "detail": str(exc)}), 500
