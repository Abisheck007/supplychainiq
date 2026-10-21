from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "SupplyChainIQ"
    app_env: str = "development"
    debug: bool = True

    api_v1_prefix: str = "/api/v1"

    mongo_uri: str
    mongo_db_name: str = "supplychain"
    api_v1_prefix = "/api/v1"
    jwt_secret_key: str
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60

    admin_email: str
    admin_password: str
    admin_full_name: str = "SupplyChainIQ Administrator"
    admin_tenant_id: str = "default-tenant"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
