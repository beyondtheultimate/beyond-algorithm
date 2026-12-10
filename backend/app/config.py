from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    database_url: str = "sqlite:///./beyond_algorithm.db"
    jwt_secret: str = ""
    access_token_minutes: int = 15
    refresh_token_days: int = 30
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.0-flash"
    frontend_origins: str = "http://localhost:5500,http://127.0.0.1:5500"
    password_reset_minutes: int = 30
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = ""
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

settings = Settings()
