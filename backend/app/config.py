"""
Configuration & Environment Settings
=====================================
All configuration is loaded from environment variables (12-factor app).
Never hardcode secrets. Use .env.example as the template.

Compliance:
- AWS region is locked to ap-south-1 (Mumbai) for data localisation
- No PII fields in config (DPDP Act 2023)
"""

from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """
    Application settings loaded from environment variables.
    Pydantic-settings automatically reads from .env file.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    # ---------------------------------------------------------------------------
    # App
    # ---------------------------------------------------------------------------
    APP_VERSION: str = "0.1.0"
    ENVIRONMENT: str = "development"  # development | staging | production
    DEBUG: bool = False
    SECRET_KEY: str = "change-this-in-production"

    # ---------------------------------------------------------------------------
    # API Security
    # ---------------------------------------------------------------------------
    API_KEY_HEADER: str = "X-API-Key"
    # Comma-separated list of valid API keys (rotate regularly)
    API_KEYS: List[str] = ["dev-key-change-in-production"]

    # ---------------------------------------------------------------------------
    # Database — PostgreSQL + TimescaleDB (RBI audit trail)
    # ---------------------------------------------------------------------------
    DATABASE_URL: str = "postgresql+asyncpg://fraud_user:password@localhost:5432/fraud_shield"
    DB_POOL_SIZE: int = 10
    DB_MAX_OVERFLOW: int = 20

    # ---------------------------------------------------------------------------
    # Redis — sub-millisecond risk score caching
    # ---------------------------------------------------------------------------
    REDIS_HOST: str = "localhost"
    REDIS_PORT: int = 6379
    REDIS_PASSWORD: str = ""
    REDIS_DB: int = 0
    REDIS_TTL_SECONDS: int = 300  # Cache phone FRI scores for 5 minutes

    # ---------------------------------------------------------------------------
    # AWS — LOCKED to Mumbai for data localisation compliance
    # ---------------------------------------------------------------------------
    AWS_REGION: str = "ap-south-1"  # DO NOT change — data localisation mandate
    AWS_S3_BUCKET: str = "fraud-shield-models-prod"

    # ---------------------------------------------------------------------------
    # ML Model Paths (local or S3 URI)
    # ---------------------------------------------------------------------------
    XGBOOST_MODEL_PATH: str = "ml_training/artifacts/xgboost_fraud_model.pkl"
    INDICBERT_MODEL_PATH: str = "ml_training/artifacts/indicbert_phishing"
    GNN_MODEL_PATH: str = "ml_training/artifacts/gnn_mule_detector.pt"

    # ---------------------------------------------------------------------------
    # External Integrations
    # ---------------------------------------------------------------------------
    # DoT Financial Risk Indicator API
    DOT_FRI_API_URL: str = "https://api.dot.gov.in/fri/v1"
    DOT_FRI_API_KEY: str = ""

    # 1930 Cybercrime Helpline webhook
    HELPLINE_1930_WEBHOOK_URL: str = ""
    HELPLINE_1930_API_KEY: str = ""

    # Twilio SMS alerts (Rs.0.15/SMS via India routes)
    TWILIO_ACCOUNT_SID: str = ""
    TWILIO_AUTH_TOKEN: str = ""
    TWILIO_FROM_NUMBER: str = "+91XXXXXXXXXX"

    # NPCI UPI sandbox
    NPCI_SANDBOX_URL: str = "https://sandbox.npci.org.in/upi/v1"
    NPCI_API_KEY: str = ""

    # ---------------------------------------------------------------------------
    # Risk Score Thresholds
    # ---------------------------------------------------------------------------
    RISK_THRESHOLD_ALLOW: int = 40   # Score < 40 -> allow transaction
    RISK_THRESHOLD_WARN: int = 70    # Score 40-70 -> warn + friction
    # Score > 70 -> block + alert bank + notify 1930

    # ---------------------------------------------------------------------------
    # CORS & Security
    # ---------------------------------------------------------------------------
    CORS_ORIGINS: List[str] = [
        "http://localhost:3000",      # Local dashboard dev
        "https://dashboard.fraudshield.in",  # Production dashboard
    ]
    TRUSTED_HOSTS: List[str] = ["fraudshield.in", "*.fraudshield.in", "localhost"]


# Singleton settings instance — import this everywhere
settings = Settings()
