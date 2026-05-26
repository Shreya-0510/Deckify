from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Deckify Backend"
    environment: str = "development"

    database_url: str = "postgresql+psycopg://deckify:deckify@db:5432/deckify"
    redis_url: str = "redis://redis:6379/0"

    storage_root: str = "/app/storage"
    asset_storage_backend: str = ""
    attachment_storage_backend: str = "cloudinary"
    template_storage_backend: str = "local"
    template_upload_root: str = "/app/uploads/templates"
    template_max_file_size_mb: int = 10
    deck_fail_prob: float = 0.0

    cloudinary_cloud_name: str = ""
    cloudinary_api_key: str = ""
    cloudinary_api_secret: str = ""

    jwt_secret: str = "dev-secret"
    jwt_alg: str = "HS256"
    jwt_expires_min: int = 60

    google_client_id: str = ""
    google_client_secret: str = ""
    google_redirect_uri: str = "http://localhost:8000/api/v1/auth/oauth/google/callback"
    frontend_url: str = "http://localhost:5173"

    admin_email: str = "admin@deckify.local"
    default_from_email: str = "noreply@deckify.local"
    smtp_host: str = "mailhog"
    smtp_port: int = 1025
    smtp_username: str = ""
    smtp_password: str = ""
    mailhog_api_base: str = "http://mailhog:8025"

    model_config = SettingsConfigDict(env_file=".env", case_sensitive=False)


@lru_cache
def get_settings() -> Settings:
    return Settings()
