from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Literal

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

SecretName = Literal["meko_api_key", "groq_api_key"]
LOCAL_API_KEY = "local"
GROQ_TIMEOUT_SECONDS = 60.0


class MissingSettingError(RuntimeError):
    pass


class Provider(StrEnum):
    LOCAL = "local"
    GROQ = "groq"

    @property
    def has_quota(self) -> bool:
        return self is Provider.GROQ


@dataclass(frozen=True, slots=True)
class Endpoint:
    provider: Provider
    base_url: str
    api_key: str
    model: str
    timeout: float
    pause_seconds: float = 0.0


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        frozen=True,
    )

    meko_mcp_url: str = "https://mcp.mekodata.ai/mcp"
    meko_api_key: SecretStr | None = None
    llm_provider: Provider = Provider.LOCAL
    local_base_url: str = "http://localhost:11434/v1"
    local_model: str = "qwen3:4b-instruct"
    local_timeout_seconds: float = 300.0
    local_pause_seconds: float = 2.0
    groq_api_key: SecretStr | None = None
    groq_base_url: str = "https://api.groq.com/openai/v1"
    groq_model: str = "qwen/qwen3.8-27b"

    def secret(self, name: SecretName) -> str:
        value: SecretStr | None = getattr(self, name)
        if value is None or not value.get_secret_value():
            raise MissingSettingError(f"{name.upper()} is not set; add it to .env")
        return value.get_secret_value()

    def endpoint(self, provider: Provider | None = None) -> Endpoint:
        chosen = provider or self.llm_provider
        if chosen is Provider.GROQ:
            return Endpoint(
                provider=chosen,
                base_url=self.groq_base_url,
                api_key=self.secret("groq_api_key"),
                model=self.groq_model,
                timeout=GROQ_TIMEOUT_SECONDS,
            )
        return Endpoint(
            provider=chosen,
            base_url=self.local_base_url,
            api_key=LOCAL_API_KEY,
            model=self.local_model,
            timeout=self.local_timeout_seconds,
            pause_seconds=self.local_pause_seconds,
        )
