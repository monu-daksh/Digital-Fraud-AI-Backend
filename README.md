# Digital Fraud AI Shield — India

AI-powered platform to detect and prevent UPI fraud, phishing, digital arrest scams, and mule account networks in India.

## Architecture Overview
```
User → UPI Payment
     → API Gateway (< 200ms SLA)
     → [FRI Score] + [Anomaly ML] + [GNN Mule Check] (parallel)
     → Risk Score (0–100)
        < 40  → Allow + Log
        40–70 → Warn + Friction
        > 70  → Block + Alert Bank + Notify 1930
     → RBI Audit Trail (PostgreSQL + TimescaleDB)
```

## Project Structure
```
digital-fraud-ai-shield/
├── backend/              # FastAPI core backend
│   ├── app/
│   │   ├── api/v1/       # REST API endpoints (versioned)
│   │   ├── core/         # Business logic (risk engine, alert dispatcher)
│   │   ├── models/       # ML model wrappers (XGBoost, IndicBERT, GNN)
│   │   ├── schemas/      # Pydantic request/response schemas
│   │   ├── db/           # PostgreSQL ORM (SQLAlchemy + TimescaleDB)
│   │   ├── cache/        # Redis caching layer
│   │   ├── integrations/ # DoT FRI, NPCI, 1930 helpline, Twilio
│   │   └── utils/        # Logger, anonymizer (DPDP), validators
│   ├── ml_training/      # Offline model training scripts
│   ├── tests/            # Pytest test suite
│   ├── migrations/       # Alembic DB migrations
│   └── Dockerfile
├── frontend/             # React + Tailwind bank fraud ops dashboard
├── mobile/               # React Native citizen app
├── chrome-extension/     # Phishing URL checker extension
├── infrastructure/       # Docker Compose + Terraform (AWS Mumbai)
└── docs/                 # API docs, compliance notes, architecture
```

## Quick Start (Local Development)

### Prerequisites
- Python 3.11+
- Docker + Docker Compose
- Node.js 18+

### 1. Start infrastructure
```bash
cd infrastructure
docker-compose up -d
```

### 2. Run backend
```bash
cd backend
cp .env.example .env          # Fill in your API keys
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### 3. Run frontend
```bash
cd frontend
npm install
npm run dev
```

## API Endpoints (v1)
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | /api/v1/score | Score a UPI transaction (0–100) |
| POST | /api/v1/phishing/sms | Classify phishing SMS |
| POST | /api/v1/phishing/url | Classify phishing URL |
| POST | /api/v1/mule/detect | Detect mule account network |
| POST | /api/v1/report | Auto-report to 1930 helpline |
| GET | /api/v1/health | Health check |
| GET | /docs | Swagger UI |

## Compliance
- **DPDP Act 2023**: Only anonymised risk scores stored — no raw PII
- **Data Localisation**: AWS Mumbai `ap-south-1` only
- **RBI FRI Mandate**: Integrated with DoT Financial Risk Indicator API
- **Audit Trail**: All events logged to TimescaleDB for RBI inspection

## Environment Variables
See `backend/.env.example` for all required configuration.

## Grants & Partnerships
- DSCI Cyber Startup Programme (up to ₹25L)
- MeitY Startup Hub (up to ₹25L)
- AWS Activate ($100K credits)
- NPCI Innovation Lab
