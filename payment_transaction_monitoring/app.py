"""
app.py
------
Application factory and entry point for the
Payment Transaction Monitoring System.

Run locally::

    python app.py

Or with Gunicorn::

    gunicorn -w 4 -b 0.0.0.0:5000 "app:create_app()"
"""

import logging
import os

from flask import Flask, jsonify

from config import get_config
from database import get_db, init_db, seed_database
from routes.transaction_routes import transaction_bp

# ------------------------------------------------------------------ #
# Logging configuration
# ------------------------------------------------------------------ #

logging.basicConfig(
    level=logging.DEBUG if os.getenv("DEBUG", "false").lower() == "true" else logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)


# ------------------------------------------------------------------ #
# Application factory
# ------------------------------------------------------------------ #


def create_app() -> Flask:
    """
    Construct and configure the Flask application.

    1. Load configuration from :mod:`config`.
    2. Initialise the SQLite database (creates tables if absent).
    3. Seed the database with sample data (no-op when data already exists).
    4. Register all route Blueprints.
    5. Register global error handlers.

    Returns
    -------
    Flask
        Fully configured application instance.
    """
    app = Flask(__name__)
    cfg = get_config()
    app.config.from_object(cfg)

    # ---- Database setup -------------------------------------------- #
    with app.app_context():
        init_db()
        db = next(get_db())
        seed_database(db)

    # ---- Blueprints ------------------------------------------------- #
    app.register_blueprint(transaction_bp)

    # ---- Health-check endpoint -------------------------------------- #
    @app.route("/health", methods=["GET"])
    def health():
        """Simple liveness probe."""
        return jsonify({"status": "ok", "service": "Payment Transaction Monitoring System"}), 200

    # ---- Root ------------------------------------------------------- #
    @app.route("/", methods=["GET"])
    def index():
        """API root – returns available endpoints."""
        return jsonify({
            "service": "Payment Transaction Monitoring System",
            "version": "1.0.0",
            "endpoints": {
                "health": "GET /health",
                "add_transaction": "POST /api/v1/transactions",
                "list_transactions": "GET /api/v1/transactions",
                "get_transaction": "GET /api/v1/transactions/<id>",
                "delete_transaction": "DELETE /api/v1/transactions/<id>",
                "suspicious_transactions": "GET /api/v1/transactions/suspicious",
                "transaction_summary": "GET /api/v1/transactions/summary",
            },
        }), 200

    # ---- Global error handlers -------------------------------------- #
    @app.errorhandler(404)
    def not_found(error):
        return jsonify({"success": False, "message": "Endpoint not found."}), 404

    @app.errorhandler(405)
    def method_not_allowed(error):
        return jsonify({"success": False, "message": "Method not allowed."}), 405

    @app.errorhandler(500)
    def internal_error(error):
        logger.exception("Unhandled internal server error.")
        return jsonify({"success": False, "message": "Internal server error."}), 500

    logger.info("Payment Transaction Monitoring System started (env=%s).", os.getenv("APP_ENV", "development"))
    return app


# ------------------------------------------------------------------ #
# Dev-server entry point
# ------------------------------------------------------------------ #

if __name__ == "__main__":
    application = create_app()
    application.run(
        host=os.getenv("HOST", "0.0.0.0"),
        port=int(os.getenv("PORT", 5000)),
        debug=os.getenv("DEBUG", "false").lower() == "true",
    )
