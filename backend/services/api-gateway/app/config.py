from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "advaitra-api-gateway"
    env: str = "dev"
    database_url: str = "postgresql+psycopg://advaitra:advaitra@localhost:5432/advaitra"
    redis_url: str = "redis://localhost:6379/0"
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"
    advisory_disclaimer: str = "Long-term recommendations are advisory only and not auto-executed."
    broker_connections_enabled: bool = False

    zerodha_api_key: str = ""
    zerodha_access_token: str = ""
    zerodha_base_url: str = "https://api.kite.trade"

    groww_api_key: str = ""
    groww_api_secret: str = ""
    groww_access_token: str = ""
    groww_base_url: str = "https://api.groww.in"
    groww_api_version: str = "1.0"

    stock_research_cache_seconds: int = 900

    openai_api_key: str = ""
    openai_model: str = "gpt-4.1-mini"
    chatkit_session_secret: str = "local-development-only-change-this-secret"
    chatkit_db_path: str = "backend/data/chatkit.sqlite3"

    market_timezone: str = "Asia/Kolkata"
    market_exchange: str = "NSE"
    market_segment: str = "CASH"
    market_country: str = "IN"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()

