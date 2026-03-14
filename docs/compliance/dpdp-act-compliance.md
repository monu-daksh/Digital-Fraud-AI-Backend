# DPDP Act 2023 Compliance Notes

## What We Store vs What We Don't

| Data | Stored? | How |
|------|---------|-----|
| Phone numbers | Hashed | HMAC-SHA256 with server key |
| UPI IDs | Never | Only hashed for DB lookup |
| Names | Never | Not needed for fraud detection |
| Bank accounts | Never | Not needed |
| Transaction amounts | Yes | Required for RBI reporting |
| Risk scores | Yes | Core product output |
| Device fingerprints | Hashed | For behavioural analysis |

## Data Retention

- Fraud events (score > 40): 7 years (RBI audit requirement)
- Low-risk logs: 90 days
- Redis cache: 5 minutes (FRI scores)

## Data Localisation

All data stored on AWS Mumbai (`ap-south-1`).
The `AWS_REGION` config variable is locked to `ap-south-1`.
Cross-region replication is disabled.

## User Rights

Under DPDP Act, users have the right to:
1. Know what data is stored — We store only hashed identifiers
2. Correction — Not applicable (hashes can't be corrected)
3. Erasure — Delete all records matching phone hash
4. Grievance — Contact dpo@fraudshield.in

## Data Fiduciary Registration

Register as Data Fiduciary with MeitY before commercial launch.
Form: https://dpdp.gov.in/
