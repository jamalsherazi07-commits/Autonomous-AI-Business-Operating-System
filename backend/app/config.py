from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Infrastructure. SQLite/in-memory fallbacks keep local dev and tests friction-free;
    # docker-compose points these at PostgreSQL and Redis.
    database_url: str = "sqlite:///./bos.db"
    redis_url: str = "redis://localhost:6379/0"

    # Optional LLM (used for planning + narrative only; business actions are deterministic tools).
    llm_provider: str = "none"  # none | openai | gemini
    openai_api_key: str = ""
    openai_base_url: str = "https://api.openai.com/v1"
    openai_model: str = "gpt-4o-mini"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.0-flash"

    # Human-approval policy thresholds.
    pay_invoice_threshold: float = 5000.0
    purchase_order_threshold: float = 2000.0
    discount_threshold_pct: float = 15.0
    leave_days_threshold: int = 5

    seed_demo: bool = True
    scheduler_enabled: bool = True
    scheduler_tick_seconds: int = 30
    max_delegation_depth: int = 3
    cors_origins: str = "http://localhost:5173,http://localhost:3000"


settings = Settings()
