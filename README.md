# Advaitra

AI-powered Indian stock market analytics and intraday auto-trading platform.

## Workspaces
- frontend: Next.js 15 app router UI
- backend: FastAPI microservices + workers

## Local Run (Windows, without Docker)

For the current Docker-free startup and smoke-check checklist, see [docs/local-run.md](docs/local-run.md). Read it before starting or checking the services.

### Prerequisites
- Node.js 20+
- Python 3.13 (tested)
- Stock Intelligence reads publisher and exchange public RSS feeds directly; it needs no search or market-data API key.

### 1) Start the API locally
```powershell
cd "D:\Pankaj\Learning\Mastery on AI\Advaitra"
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --app-dir backend/services/api-gateway --reload --host 127.0.0.1 --port 8000
```

Backend endpoints:
- API: `http://localhost:8000`
- Health: `http://localhost:8000/v1/health`

The Stock Intelligence research route does not require PostgreSQL or Redis. Existing trading, portfolio and worker features still need local PostgreSQL and Redis services; start those separately if you use those modules.

### AI Research Assistant

The `/ai-research` page uses the official OpenAI ChatKit React component and the self-hosted ChatKit Python SDK. Copy `.env.example` to `.env`, set `OPENAI_API_KEY`, and set a stable random `CHATKIT_SESSION_SECRET` before starting the API. Chat threads are persisted in `backend/data/chatkit.sqlite3` and scoped to a signed anonymous browser session because this repository does not yet have application login/authentication. This is browser-session isolation, not account authentication.

The assistant can use the existing public news and exchange feed research service. Groww and Zerodha broker connections are disabled by default with `BROKER_CONNECTIONS_ENABLED=false`; market-data and order integrations remain disconnected. The app has no connected financial-statement or analyst-estimate provider; the assistant must label those fields unavailable. DCF calculations require explicit inputs and are not sourced company valuations.

For architecture, data-source limits, and production requirements, see [docs/ai-research-assistant.md](docs/ai-research-assistant.md).

### AI Research Lab

The separate `/ai-research-lab` module imports plain text, Markdown, or JSON stock research without an LLM or paid API. Review or manually map category scores, validate the report, and process it to see the deterministic weighted score and verdict. Saved versions preserve their original text in the separate `backend/data/ai_research_lab.sqlite3` database. Reports are labeled UNVERIFIED because this module does not independently match sources or fetch market data. See [docs/ai-research-lab.md](docs/ai-research-lab.md) for the score formula, override rules, and usage steps.

### 2) Start frontend (second terminal)
```powershell
cd "D:\Pankaj\Learning\Mastery on AI\Advaitra\frontend"
$env:NEXT_PUBLIC_API_BASE="http://localhost:8000/v1"
$env:NEXT_PUBLIC_WS_URL="ws://localhost:8000/ws"
npm run dev
```

Open: `http://127.0.0.1:3000`

### Stock Intelligence sources and limits
- No subscription search API, market-data vendor, LLM, or third-party aggregator is used. The module reads the NSE announcements RSS feed, BSE announcements and financial-results XML feeds, plus publisher RSS feeds from Mint, Economic Times, and Business Standard.
- The app links to the official NSE and BSE quote pages for manual price lookup. NSE's website guidance prohibits scripted downloads and scraping; BSE market-data APIs are offered through its data plans.
- Search cache expiry defaults to 15 minutes and can be changed with `STOCK_RESEARCH_CACHE_SECONDS`.
- Headlines and feed summaries are classified with a small transparent keyword rule. Calls require coverage across multiple items and publishers; they remain news-only signals, not full investment recommendations.
- With no permitted automatic quote source configured, the current price is not shown in-app. Use the NSE or BSE link to search the company directly. Full article text is not copied. Analyst ratings and targets are not inferred from news headlines.

### Quick smoke test
```powershell
Invoke-RestMethod -Method Get -Uri "http://localhost:8000/v1/health"

Invoke-RestMethod -Method Post -Uri "http://localhost:8000/v1/signals/intraday/generate" -ContentType "application/json" -Body '{"symbol":"RELIANCE","strategy":"momentum_v1"}'

Invoke-RestMethod -Method Post -Uri "http://localhost:8000/v1/trading/auto/enable" -ContentType "application/json" -Body '{"user_id":"u1","enabled":true,"max_daily_loss":5000,"max_position_size":100000}'

Invoke-RestMethod -Method Post -Uri "http://localhost:8000/v1/orders/place" -ContentType "application/json" -Body '{"user_id":"u1","symbol":"RELIANCE","side":"BUY","qty":1}'
```

Expected for the existing trading stack (with its local database, Redis, and broker configuration):
- health returns `status: ok`
- signal generation returns an `id`
- auto-enable returns `enabled: true`
- order placement returns `status: QUEUED`

Note:
- Run auto-enable before placing an order for the same `user_id`.

### Stop services
Press `Ctrl + C` in each API and frontend terminal.
