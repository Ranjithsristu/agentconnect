"""Application settings, loaded from environment variables / .env file."""
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[1]
ROOT_DIR = BACKEND_DIR.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=str(ROOT_DIR / ".env"), extra="ignore")

    database_url: str = f"sqlite:///{(BACKEND_DIR / 'agentconnect.db').as_posix()}"
    admin_api_key: str = "dev-admin-key"

    # LLM
    llm_provider: str = "demo"  # demo | anthropic
    llm_api_key: str = ""
    llm_model: str = "claude-sonnet-5-5"
    llm_base_url: str = "https://api.anthropic.com"
    llm_timeout_seconds: float = 20.0

    # Embeddings
    embedding_backend: str = "auto"  # auto | sentence-transformers | ngram
    embedding_model: str = "all-MiniLM-L6-v2"

    # Relevance defaults
    relevance_threshold: float = 0.35
    relevance_top_k: int = 5
    weight_keyword: float = 0.35
    weight_category: float = 0.25
    weight_semantic: float = 0.40
    max_feedback_adjustment: float = 0.15

    # Safety
    rate_limit_enabled: bool = True
    rate_limit_per_minute: int = 30
    webhooks_enabled: bool = False


settings = Settings()
