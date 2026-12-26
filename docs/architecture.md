# Architecture

```mermaid
flowchart LR
  FE[Next.js Frontend] --> API[FastAPI API Gateway]
  API --> PG[(PostgreSQL)]
  API --> R[(Redis)]
  API --> WS[WebSocket Endpoint]
  API --> CEL[Celery Broker]
  CEL --> W[Celery Worker]
  W --> Z[Zerodha Executor Adapter]
  API --> AI[AI Scoring Service]
  API --> BT[Backtesting Service]
  W --> PG
  R --> WS
```

## Redis Channel Model
- `sig.intraday.{strategy}.{symbol}`
- `sig.longterm.{model}.{symbol}`
- `exec.orders.status.{scope}`
- `risk.events.{user_id}`
- `alerts.user.{user_id}`

## Security
- Broker tokens stored in encrypted secrets (KMS/Vault in production).
- Advisory and auto-execution domains are separated by API boundaries.
- Audit logs are append-only.
