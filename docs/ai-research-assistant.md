# AI Research Assistant

The assistant is at `/ai-research` and uses the official ChatKit React component with a self-hosted ChatKit Python server at `/v1/chatkit`. It shares the existing app navigation and accepts optional NSE ticker context from the dashboard and Stock Intelligence page.

## Local configuration

1. Copy `.env.example` to `.env` in the repository root.
2. Set `OPENAI_API_KEY` to an OpenAI API key and choose an available `OPENAI_MODEL`.
3. Replace `CHATKIT_SESSION_SECRET` with a long random value and keep it stable between API restarts.
4. Broker integrations are disabled by default. Groww market data requires the explicit `BROKER_CONNECTIONS_ENABLED=true` setting and valid credentials; this setting is false in the local environment.
5. Start the API and frontend using [the Docker-free run guide](local-run.md).

The API key is read only by FastAPI and is never passed to browser code. If it is unset, the page explains that responses are disabled.
If OpenAI rejects the configured credential, replace `OPENAI_API_KEY` in the root `.env` with a valid key and restart the API. The endpoint status only reports whether a key is configured; it cannot confirm key validity without making a billable model request.

## Architecture and persistence

- React ChatKit runs in the Next.js client. Its custom fetch sends the optional selected ticker and the signed session cookie to FastAPI.
- FastAPI verifies the signed anonymous browser session, applies an in-process request limit, and passes a per-request context to ChatKit.
- ChatKit threads and items are stored in `backend/data/chatkit.sqlite3`, scoped by the signed session identity. Thread listing, loading, updates, and deletion are owner-scoped.
- The application has no login/authentication module. Browser-session isolation is not account authentication and does not associate conversations with a verified user.
- File attachments are not enabled because this project has no attachment object store.

## Connected research data

The assistant reuses the current Stock Intelligence RSS/exchange feed research service. Groww quote/history and Groww/Zerodha order connections are disabled by default. It does not have a financial statement, consensus estimate, portfolio holdings, options, or institutional-flow provider. It must mark unsupported data unavailable. The DCF tool only calculates from supplied assumptions and does not fetch company fundamentals.

The system instructions are maintained in `backend/services/api-gateway/app/prompts/stock_research_system_prompt.md`.

## Production requirements and gaps

- Set `ENV=production`, `OPENAI_API_KEY`, a strong persistent `CHATKIT_SESSION_SECRET`, production `CORS_ORIGINS`, and a durable `CHATKIT_DB_PATH`. Build the frontend with `NEXT_PUBLIC_CHATKIT_DOMAIN_KEY` set to the registered production key.
- Replace anonymous browser sessions with the application's authenticated identity before exposing private user data or claiming account-level conversation security. No such identity integration exists in this repository today.
- Move the SQLite store to a managed database-backed ChatKit Store before running multiple workers or replicas. SQLite is intended for local, single-instance development.
- The current 60-request/minute limiter is in-process, not distributed. Add a shared limiter and token/usage accounting before production traffic.
- Set a registered ChatKit domain key for the production frontend where required by the ChatKit deployment configuration. `local-dev` is for local development.
- Add a real financial statement/estimate provider and source-date handling before offering full fundamental, competitor, or analyst-consensus research.
- No order placement tools are exposed to the assistant.
