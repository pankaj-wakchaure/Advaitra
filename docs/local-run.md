# Local run guide (Docker-free)

Before starting, restarting, or checking the app, read this guide first. This project should be run locally without Docker.

## API

From the repository root, start the API in its own PowerShell terminal:

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
# Edit .env: set OPENAI_API_KEY and a stable random CHATKIT_SESSION_SECRET.
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend/services/api-gateway --host 127.0.0.1 --port 8000
```

Check API health:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/v1/health
```

Expected response: `status: ok`.

## Frontend

In a second PowerShell terminal:

```powershell
Set-Location frontend
$env:NEXT_PUBLIC_API_BASE = "http://127.0.0.1:8000/v1"
$env:NEXT_PUBLIC_WS_URL = "ws://127.0.0.1:8000/ws"
$env:NEXT_PUBLIC_CHATKIT_DOMAIN_KEY = "local-dev"
npm.cmd run dev -- --hostname 127.0.0.1 --port 3000
```

Open `http://127.0.0.1:3000/stock-intelligence`, `http://127.0.0.1:3000/ai-research`, or `http://127.0.0.1:3000/ai-research-lab`.

AI Research Lab processing does not use `OPENAI_API_KEY`. It stores report history in `backend/data/ai_research_lab.sqlite3`.

Groww and Zerodha connections are disabled locally with `BROKER_CONNECTIONS_ENABLED=false`. No broker credentials are configured in the local `.env`.

The Next.js build output uses the ignored `frontend/.next-local` directory. This avoids the pre-existing `.next` output that caused filesystem permission errors in this workspace.

If Next.js reports a filesystem permission error, allow it to write its TypeScript configuration and build output, then start it again using the command above. If it remains at `Starting...` and port 3000 does not open, stop it with `Ctrl+C` and inspect the terminal output. The API may still be used independently while frontend startup is investigated.

## Local service requirements

The API health and Stock Intelligence routes can run without PostgreSQL or Redis. ChatKit stores thread history in `backend/data/chatkit.sqlite3`, so it does not need PostgreSQL or Redis. Trading, portfolio, and worker features need PostgreSQL and Redis running locally, plus any required broker configuration. Start those services through locally installed Windows services or local binaries as appropriate; do not use Docker for this project.

## Smoke checks

Run these only after the API is healthy. Intraday signal generation, auto trading, and order placement are stateful trading actions; verify local database, Redis, and broker settings before using them.

```powershell
Invoke-RestMethod -Method Post -Uri "http://localhost:8000/v1/signals/intraday/generate" -ContentType "application/json" -Body '{"symbol":"RELIANCE","strategy":"momentum_v1"}'
Invoke-RestMethod -Method Post -Uri "http://localhost:8000/v1/trading/auto/enable" -ContentType "application/json" -Body '{"user_id":"u1","enabled":true,"max_daily_loss":5000,"max_position_size":100000}'
Invoke-RestMethod -Method Post -Uri "http://localhost:8000/v1/orders/place" -ContentType "application/json" -Body '{"user_id":"u1","symbol":"RELIANCE","side":"BUY","qty":1}'
```

Stop each foreground server with `Ctrl+C` in its terminal.
