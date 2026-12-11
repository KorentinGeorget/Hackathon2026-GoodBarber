from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=("../.env", ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Gemini API
    gemini_api_key: str = ""
    gemini_intake_model: str = "gemini-3.5-flash-lite"
    gemini_architect_model: str = "gemini-3.8-flash"
    gemini_image_model: str = "gemini-3.1-flash-image"
    enable_image_generation: bool = False
    enable_gemini_grounding: bool = False
    searxng_url: str = "http://localhost:8080"

    # OSINT BrandKit API (optional local/remote colleague service)
    osint_api_url: str = ""
    osint_api_key: str = ""

    # GoodBarber Builder API v1 & MCP v2
    goodbarber_api_key: str = ""
    goodbarber_webzine_id: str = ""
    goodbarber_host: Literal["classic.goodbarber.dev", "commerce.goodbarber.dev"] = Field(
        default="classic.goodbarber.dev",
        validation_alias=AliasChoices("GOODBARBER_API_HOST", "GOODBARBER_HOST"),
    )
    goodbarber_mcp_url: str = ""
    goodbarber_dry_run: bool = True

    # App / CORS
    cors_origins: list[str] = ["http://localhost:3000", "http://127.0.0.1:3000", "http://localhost:4173", "http://127.0.0.1:4173", "http://localhost:4174"]

    @property
    def gemini_mode(self) -> Literal["live", "mock_fallback"]:
        return "live" if bool(self.gemini_api_key.strip()) else "mock_fallback"

    @property
    def default_dry_run(self) -> bool:
        if self.goodbarber_dry_run:
            return True
        return not (
            bool(self.goodbarber_api_key.strip())
            and bool(self.goodbarber_webzine_id.strip())
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()
