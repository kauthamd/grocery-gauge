from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


PROJECT_ROOT = Path(__file__).resolve().parents[2]
ENV_PATH = PROJECT_ROOT / ".env"

load_dotenv(ENV_PATH)


class Settings(BaseSettings):
    openai_api_key: str = Field(default="", alias="OPENAI_API_KEY")
    openai_model: str = Field(default="gpt-4.1-mini", alias="OPENAI_MODEL")
    database_path: Path = Field(default=Path("data/grocery.db"), alias="DATABASE_PATH")

    model_config = SettingsConfigDict(env_file=ENV_PATH, extra="ignore")


@lru_cache
def get_settings() -> Settings:
    return Settings()
