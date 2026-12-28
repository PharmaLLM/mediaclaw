import os
from pydantic_settings import BaseSettings
from pydantic import ConfigDict
from functools import lru_cache


class Settings(BaseSettings):
    model_config = ConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    BASE_URL: str = ""
    API_KEY: str = ""
    MODEL: str = "qwen/qwen3.5-122b-a10b"
    EMBEDDING_MODEL: str = "text-embedding-v3"
    DB_PATH: str = "./data/mediaclaw.db"
    VEC_DB_PATH: str = "./data/mediaclaw_vec.db"
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    LOG_LEVEL: str = "INFO"
    CORS_ORIGINS: list[str] = ["*"]
    JWT_SECRET: str = ""
    JWT_ALGORITHM: str = "HS256"


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
