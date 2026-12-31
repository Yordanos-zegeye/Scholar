from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = "postgresql+asyncpg://scholar:scholar_local_dev@localhost:5432/scholar"

    # Local Ollama GPU inference ($0 cost)
    ollama_base_url: str = "http://localhost:11434"
    ollama_extract_model: str = "qwen3:4b"
    ollama_chat_model: str = "qwen3:4b"
    ollama_embed_model: str = "bge-m3:latest"
    embedding_dim: int = 1024
    ollama_keep_alive: str = "30m"
    ollama_timeout_seconds: float = 180.0

    # LLM routing: ollama (100% local $0) | gemini (cloud LLM + local bge-m3 embeddings) | hybrid (Ollama first, Gemini escalates low-confidence + chat)
    llm_provider: str = "ollama"
    gemini_api_key: str = ""
    gemini_extract_model: str = "gemini-3.5-flash-lite"
    gemini_chat_model: str = "gemini-3.5-flash-lite"
    hybrid_escalate_confidence: float = 0.60

    # Discovery & crawler settings
    searxng_url: str = "http://localhost:8080"
    enable_scheduled_discovery: bool = True
    discovery_interval_hours: int = 12
    discovery_queries_per_run: int = 8
    max_crawl_concurrency: int = 3
    max_crawl_depth: int = 2
    max_links_per_page: int = 12
    request_timeout_seconds: float = 25.0
    per_domain_delay_seconds: float = 2.0
    user_agent: str = "ScholarBot/0.1 (+https://localhost/scholar; polite research indexer)"
    seeds_path: str = "./seeds/sources.yaml"

    # API & multi-user sharing controls
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"
    admin_token: str = ""  # Optional: when set, protects /api/crawler mutations (recommended for public sharing)
    chat_rate_limit_per_hour: int = 40
    live_fetch_rate_limit_per_hour: int = 10

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
