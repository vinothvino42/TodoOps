from functools import lru_cache

from pydantic import SecretStr
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Settings read from environment variables."""

    database_url: str
    vault_addr: str
    vault_token: SecretStr
    vault_transit_key: str = "todoops"


@lru_cache
def get_settings() -> Settings:
    return Settings()
