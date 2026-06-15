from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import field_validator
from typing import Optional

class Settings(BaseSettings):
    # ... (rest of settings)
    # Band
    THENVOI_REST_URL: str = "https://app.band.ai/"
    THENVOI_WS_URL: str = "wss://app.band.ai/api/v1/socket/websocket"
    BAND_AGENT_ID: Optional[str] = None
    BAND_API_KEY: Optional[str] = None

    # Data
    AISSTREAM_API_KEY: Optional[str] = None

    # Models / partners
    AIMLAPI_KEY: Optional[str] = None
    FEATHERLESS_KEY: Optional[str] = None
    OPENAI_API_KEY: Optional[str] = None

    # Infra
    DATABASE_URL: str = "postgresql+asyncpg://postgres@localhost/freight-room"
    REDIS_URL: str = "redis://localhost:6379"

    @field_validator("DATABASE_URL", mode="before")
    @classmethod
    def fix_postgres_scheme(cls, v: str) -> str:
        if v.startswith("postgres://"):
            v = v.replace("postgres://", "postgresql+asyncpg://", 1)
        elif v.startswith("postgresql://") and "+asyncpg" not in v:
            v = v.replace("postgresql://", "postgresql+asyncpg://", 1)
        return v

    model_config = SettingsConfigDict(extra="ignore")

settings = Settings()
