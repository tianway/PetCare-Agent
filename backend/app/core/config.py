from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    app_name: str = "PetCare-Agent"
    app_env: str = "development"
    backend_cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    mysql_host: str = "127.0.0.1"
    mysql_port: int = 3306
    mysql_database: str = "petcare_agent"
    mysql_user: str = "petcare"
    mysql_password: str = Field(default="petcare123", repr=False)

    agent_provider: str = "rule_based"
    dify_api_base_url: str = ""
    dify_api_key: str = Field(default="", repr=False)
    # Separate key for the chat-type Dify app (chat-messages endpoint).
    # Falls back to dify_api_key when unset, for single-app deployments.
    dify_chat_api_key: str = Field(default="", repr=False)
    ragflow_api_base_url: str = ""
    ragflow_api_key: str = Field(default="", repr=False)
    ragflow_dataset_ids: str = ""

    model_config = SettingsConfigDict(
        env_file=REPO_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    jwt_secret_key: str = "change-me-in-production-please"
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 60 * 8  # 8 小时

    @property
    def database_url(self) -> str:
        return (
            "mysql+pymysql://"
            f"{self.mysql_user}:{self.mysql_password}"
            f"@{self.mysql_host}:{self.mysql_port}/{self.mysql_database}"
            "?charset=utf8mb4"
        )

    @property
    def cors_origins(self) -> list[str]:
        return [
            item.strip()
            for item in self.backend_cors_origins.split(",")
            if item.strip()
        ]

    @property
    def ragflow_dataset_id_list(self) -> list[str]:
        return [item.strip() for item in self.ragflow_dataset_ids.split(",") if item.strip()]

    @property
    def effective_dify_chat_api_key(self) -> str:
        return self.dify_chat_api_key or self.dify_api_key


@lru_cache
def get_settings() -> Settings:
    return Settings()
