# Architecture notes — Single-table DynamoDB schema (L5)

> High-level diagrams live in root [`ARCHITECTURE.md`](../ARCHITECTURE.md). This file records the exact single-table key design implemented in Layer 5 (`backend/src/hoarfrost/adapters/dynamo_store.py`).

## Single DynamoDB table (`hoarfrost`)

- **Billing mode:** On-demand (`PAY_PER_REQUEST`)
- **Primary key:** `PK` (String, HASH), `SK` (String, RANGE)
- **Encryption:** SSE enabled
- **TTL attribute:** `ttl` (epoch seconds). **DynamoDB TTL deletion lags**, so every read in `DynamoStore` and `MemoryStore` explicitly checks `ttl > now` (`RULES.md` R-5, `E6`, `E29`).

| Entity | `PK` | `SK` | TTL | Notes |
| --- | --- | --- | --- | --- |
| Household profile | `HH#{id}` | `PROFILE` | 14 days | Conditional write (`attribute_not_exists`); coords rounded to 2 dp; no phone/exact address |
| Household index | `INDEX#HOUSEHOLDS` | `HH#{id}` | 14 days | Supports listing non-expired households (W2/W5) |
| Assessment snapshot | `HH#{id}` | `ASSESS#{anchor}#{kind}` | 7 days | Stored as `payload_json`; supports conditional idempotent writes |
| Forecast cache | `CACHE#{lat},{lon}` | `FORECAST#{anchor}` | 12 hours | Checked explicitly against `expires_at` and `ttl` on read |
| Daily counter | `HH#{id}` | `COUNTER#{yyyymmdd}#{name}` | 2 days | Atomic conditional increment (`calls` cap 50, `questions` cap 30) |
| Call *(reserved L6)* | `HH#{id}` | `CALL#{anchor}#{kind}` | — | Stores S3 key only, never presigned URL |
| Action *(reserved L8)* | `HH#{id}` | `ACT#{anchor}#{action_id}` | — | Action confirmation state |
| Job *(reserved W4)* | `HH#{id}` | `JOB#{job_id}` | — | Async Transcribe job tracking |

## IAM for `ApiFunctionRole` (L5)

Only `dynamodb:GetItem`, `PutItem`, `UpdateItem`, `Query`, and `DeleteItem` scoped to `HoarfrostTable.Arn` (no wildcards), plus `logs:CreateLogStream`, `logs:PutLogEvents` on `${ApiFunctionLogGroup.Arn}:*` and X-Ray (`xray:PutTraceSegments`, `xray:PutTelemetryRecords` on `*` with inline comment).
