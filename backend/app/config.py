"""Pydantic configuration for ResQSwarm backend."""

from functools import lru_cache
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = Field(default="development")
    demo_mode: bool = Field(default=True)
    log_level: str = Field(default="INFO")
    cors_origins: str = Field(
        default="http://localhost:5173,http://127.0.0.1:5173,https://frontend-seven-rho-cpok8fek2i.vercel.app"
    )
    cors_origin_regex: str = Field(
        default=r"^https://(?:frontend-[a-zA-Z0-9-]+|resqswarm[a-zA-Z0-9-]*)\.vercel\.app$"
    )

    gemini_api_key: str = Field(default="")
    gemini_model: str = Field(default="gemini-2.5-flash")
    google_maps_server_api_key: str = Field(default="")
    openweather_api_key: str = Field(default="")

    firebase_project_id: str = Field(default="")
    firebase_credentials_path: str = Field(default="")
    firebase_use_emulator: bool = Field(default=False)

    require_auth: bool = Field(default=False)
    operator_api_secret: str = Field(default="dev-operator-secret-change-me")

    @property
    def cors_origin_list(self) -> List[str]:
        return [
            origin.strip().rstrip("/")
            for origin in self.cors_origins.split(",")
            if origin.strip()
        ]

    @property
    def has_gemini_key(self) -> bool:
        return bool(self.gemini_api_key and self.gemini_api_key.strip())

    @property
    def has_firebase_config(self) -> bool:
        return bool(self.firebase_project_id and self.firebase_credentials_path)

    @property
    def has_maps_key(self) -> bool:
        return bool(self.google_maps_server_api_key and self.google_maps_server_api_key.strip())

    @property
    def has_weather_key(self) -> bool:
        return bool(self.openweather_api_key and self.openweather_api_key.strip())


@lru_cache
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()
