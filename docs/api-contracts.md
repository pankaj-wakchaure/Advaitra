# API Contracts

## Intraday Signals
- `POST /v1/signals/intraday/generate`
- `GET /v1/signals/intraday/live`

## Trading Controls
- `POST /v1/trading/auto/enable`
- `POST /v1/orders/place`

## Advisory + Portfolio
- `GET /v1/recommendations/longterm`
- `GET /v1/portfolio/analytics?user_id=...`

## WebSocket
- `GET ws://host/ws`
- Receives `signal.intraday.v1`, `order.status.v1`, `system.heartbeat.v1`
