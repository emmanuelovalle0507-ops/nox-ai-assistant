from functools import lru_cache
from urllib.parse import quote_plus

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: str = "dev"
    host: str = "0.0.0.0"
    port: int = 8000

    cors_origins: str = "http://localhost:3000"

    # OpenAI
    openai_api_key: str | None = None
    openai_chat_model: str = "gpt-4o"
    openai_embedding_model: str = "text-embedding-3-small"

    # Supabase / PostgreSQL (pooler)
    supabase_db_host: str = ""
    supabase_db_port: int = 6543
    supabase_db_name: str = "postgres"
    supabase_db_user: str = "postgres"
    supabase_db_password: str = ""

    rag_top_k: int = 4

    # MCP
    mcp_servers: str = ""

    @property
    def database_url(self) -> str:
        """Connection string for langchain-postgres (psycopg3 driver)."""
        pwd = quote_plus(self.supabase_db_password)
        return (
            f"postgresql+psycopg://{self.supabase_db_user}:{pwd}"
            f"@{self.supabase_db_host}:{self.supabase_db_port}"
            f"/{self.supabase_db_name}?sslmode=require"
        )

    @property
    def database_url_sync(self) -> str:
        """Connection string for psycopg2 (sync driver)."""
        pwd = quote_plus(self.supabase_db_password)
        return (
            f"postgresql://{self.supabase_db_user}:{pwd}"
            f"@{self.supabase_db_host}:{self.supabase_db_port}"
            f"/{self.supabase_db_name}?sslmode=require"
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()
