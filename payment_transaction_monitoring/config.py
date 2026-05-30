"""
config.py
---------
Central configuration for the Payment Transaction Monitoring System.
All sensitive values are read from environment variables with sensible defaults
for local development.
"""

import os
from dotenv import load_dotenv

# Load .env file if present (ignored in production where env vars are injected)
load_dotenv()


class Config:
    """Base configuration shared across all environments."""

    # ------------------------------------------------------------------ #
    # Flask
    # ------------------------------------------------------------------ #
    SECRET_KEY: str = os.getenv("SECRET_KEY", "dev-secret-key-change-in-prod")
    DEBUG: bool = os.getenv("DEBUG", "false").lower() == "true"

    # ------------------------------------------------------------------ #
    # Database
    # ------------------------------------------------------------------ #
    BASE_DIR: str = os.path.abspath(os.path.dirname(__file__))
    DATABASE_URL: str = os.getenv(
        "DATABASE_URL",
        f"sqlite:///{os.path.join(BASE_DIR, 'transactions.db')}",
    )

    # ------------------------------------------------------------------ #
    # Anomaly-detection thresholds
    # ------------------------------------------------------------------ #
    # Flag any single transaction whose amount exceeds this value
    AMOUNT_THRESHOLD: float = float(os.getenv("AMOUNT_THRESHOLD", "10000"))

    # Flag a user when they make more than N transactions within TIME_WINDOW_MINUTES
    MAX_TRANSACTIONS_PER_WINDOW: int = int(os.getenv("MAX_TRANSACTIONS_PER_WINDOW", "5"))
    TIME_WINDOW_MINUTES: int = int(os.getenv("TIME_WINDOW_MINUTES", "10"))

    # Locations considered "trusted" – transactions from other locations get flagged
    TRUSTED_LOCATIONS: list = os.getenv(
        "TRUSTED_LOCATIONS",
        "New York,Los Angeles,Chicago,Houston,Phoenix,Philadelphia,San Antonio,San Diego",
    ).split(",")

    # ------------------------------------------------------------------ #
    # Risk-score weights (must sum to 1.0)
    # ------------------------------------------------------------------ #
    RISK_WEIGHT_AMOUNT: float = float(os.getenv("RISK_WEIGHT_AMOUNT", "0.4"))
    RISK_WEIGHT_FREQUENCY: float = float(os.getenv("RISK_WEIGHT_FREQUENCY", "0.35"))
    RISK_WEIGHT_LOCATION: float = float(os.getenv("RISK_WEIGHT_LOCATION", "0.25"))


class DevelopmentConfig(Config):
    """Development-specific overrides."""

    DEBUG = True


class ProductionConfig(Config):
    """Production-specific overrides."""

    DEBUG = False


class TestingConfig(Config):
    """Testing-specific overrides – uses an in-memory SQLite database."""

    TESTING = True
    DATABASE_URL = "sqlite:///:memory:"


# Map environment name → config class
config_map = {
    "development": DevelopmentConfig,
    "production": ProductionConfig,
    "testing": TestingConfig,
}


def get_config() -> Config:
    """Return the appropriate config object based on the APP_ENV environment variable."""
    env = os.getenv("APP_ENV", "development").lower()
    return config_map.get(env, DevelopmentConfig)()
