-- Digital Fraud AI Shield — Database Initialisation
-- Runs once when PostgreSQL container starts for the first time.
-- Sets up TimescaleDB extension and creates hypertable for fraud events.

-- Enable TimescaleDB extension (pre-installed in timescale/timescaledb image)
CREATE EXTENSION IF NOT EXISTS timescaledb;

-- fraud_events table will be created by Alembic migrations.
-- TimescaleDB hypertable setup (run after first migration):
-- SELECT create_hypertable('fraud_events', 'created_at', if_not_exists => TRUE);

-- Create read-only user for analytics/BI tools (Metabase, Grafana)
CREATE USER fraud_readonly WITH PASSWORD 'readonly_password';
GRANT CONNECT ON DATABASE fraud_shield TO fraud_readonly;
GRANT USAGE ON SCHEMA public TO fraud_readonly;
-- Grant SELECT on all tables (run after migrations create tables):
-- GRANT SELECT ON ALL TABLES IN SCHEMA public TO fraud_readonly;
