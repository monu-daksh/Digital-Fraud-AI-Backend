"""
SQLAlchemy Async Database Session
====================================
PostgreSQL + TimescaleDB for fraud event storage and RBI audit trail.

TimescaleDB extends PostgreSQL with time-series optimisation.
All fraud_events are auto-partitioned by time for fast RBI audit queries.

Data retention:
- Fraud events: 7 years (RBI audit requirement)
- Low-risk events: 90 days
- Raw PII: NEVER stored (DPDP Act 2023)
"""

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import declarative_base

from app.config import settings

# Async engine with connection pooling
engine = create_async_engine(
    settings.DATABASE_URL,
    pool_size=settings.DB_POOL_SIZE,
    max_overflow=settings.DB_MAX_OVERFLOW,
    echo=settings.DEBUG,  # Log SQL in debug mode only
    pool_pre_ping=True,   # Verify connections before using from pool
)

# Session factory
AsyncSessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)

# Base class for all ORM models
Base = declarative_base()
