# System Architecture — Digital Fraud AI Shield

## Request Flow (< 200ms SLA)

```
Bank App / NPCI UPI
       |
       v
API Gateway (FastAPI)
  |-- Auth: API Key validation          ~1ms
  |-- Cache: Redis check (known fraud)  ~1ms
  |
  |--[Parallel]------------------------------|
  |  DoT FRI API call                        |  ML Transaction Scorer
  |  (phone risk score)                      |  (XGBoost features)
  |  Target: < 100ms                         |  Target: < 10ms
  |------------------------------------------|
       |
       v
  Risk Engine (aggregate signals)        ~1ms
  |-- Score < 40  -> ALLOW
  |-- Score 40-70 -> WARN (add friction)
  +-- Score > 70  -> BLOCK
       |
       v
  Async Tasks (non-blocking):
  |-- Persist to TimescaleDB (RBI audit)
  |-- Update Redis cache
  +-- If BLOCK: alert 1930 + SMS victim

  Total target: < 200ms
```

## Data Flow & Compliance

```
Raw Transaction (PII present)
       |
       v
API Layer — validate + extract features
       |
       |-- Feature vector (no PII) -> ML Models
       |-- Phone hash (HMAC-SHA256) -> Database
       +-- Raw phone -> DoT FRI API (external, encrypted)

Database Storage:
  fraud_events table:
  YES  transaction_ref (opaque ID)
  YES  payer_phone_hash (SHA-256)
  YES  payee_phone_hash (SHA-256)
  YES  amount (needed for RBI reports)
  YES  risk_score, action, reason_codes
  NO   raw phone numbers
  NO   names
  NO   bank account numbers
  NO   UPI IDs
```

## Scaling Plan

| Traffic | Architecture | Cost/month |
|---------|-------------|------------|
| 0-1M tx/day | Single EC2 t3.medium + RDS | ~Rs.15,000 |
| 1-10M tx/day | ECS Fargate + RDS Multi-AZ | ~Rs.60,000 |
| 10M+ tx/day | EKS + Aurora + ElastiCache | ~Rs.3,00,000 |

## Security Layers

1. API Key authentication (rotate every 90 days)
2. TLS 1.3 everywhere (AWS ACM certificates)
3. VPC isolation (private subnets for DB + Redis)
4. WAF (AWS WAF) — rate limiting, bot protection
5. CloudTrail — all API calls logged
6. GuardDuty — anomaly detection on AWS infrastructure
7. Secrets Manager — no secrets in environment variables in production
