from pydantic_settings import BaseSettings, SettingsConfigDict
from pathlib import Path


class Settings(BaseSettings):
    PROJECT_NAME: str = "Rheumatology MRI API"
    PROJECT_VERSION: str = "0.1.0"
    API_V1_PREFIX: str = "/api/v1"
    DEBUG: bool = False

    DATABASE_URL: str
    SECRET_KEY: str
    EMAIL_HASH_KEY: str

    SESSION_COOKIE_NAME: str = "session_token"
    SESSION_TTL_SECONDS: int = 86400
    SESSION_COOKIE_SECURE: bool = True

    STORAGE_ROOT: Path = Path("storage/studies")

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
