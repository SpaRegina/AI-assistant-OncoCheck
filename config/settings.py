from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    openai_api_key: str = ""
    anthropic_api_key: str = ""
    openrouter_api_key: str = ""
    openrouter_base_url: str = "https://openrouter.ai/api/v1"
    openrouter_model: str = "google/gemini-3-flash-preview"
    openrouter_enabled: bool = True

    chroma_persist_directory: str = "./data/chroma_db"
    embeddings_model: str = "sentence-transformers/paraphrase-multilingual-mpnet-base-v2"

    api_host: str = "0.0.0.0"
    api_port: int = 8000
    debug: bool = True

    chunk_size: int = 1000
    chunk_overlap: int = 200
    top_k_retrieval: int = 5

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )


@lru_cache
def get_settings() -> Settings:
    """Return cached settings instance."""

    return Settings()
