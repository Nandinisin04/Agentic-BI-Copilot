from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # LLM
    anthropic_api_key: str = ""
    claude_model: str = "claude-sonnet-4-6"

    # Database
    postgres_url: str = "postgresql+asyncpg://postgres:postgres@postgres:5432/agentic_bi"

    # RAG / ChromaDB
    chroma_host: str = "chromadb"
    chroma_port: int = 8000  # container-internal port; exposed externally as 8001

    # App
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]
    session_ttl_seconds: int = 3600


@lru_cache
def get_settings() -> Settings:
    return Settings()
