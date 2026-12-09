from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    database_url: str = "postgresql+psycopg://secretsanta:secretsanta@db:5432/secretsanta"
    google_client_id: str = ""
    google_client_secret: str = ""
    google_redirect_uri: str = "http://localhost:8000/api/v1/auth/google/callback"
    frontend_url: str = "http://localhost:3000"
    cookie_secure: bool = False
    session_ttl_days: int = 14
    invite_ttl_days: int = 14
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

settings = Settings()
