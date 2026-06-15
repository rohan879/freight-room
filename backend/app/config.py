from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Optional

class Settings(BaseSettings):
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
    DATABASE_URL: str = "postgresql+asyncpg://postgres@localhost/freightroom"
    REDIS_URL: str = "redis://localhost:6379"

    model_config = SettingsConfigDict(extra="ignore")

settings = Settings()
