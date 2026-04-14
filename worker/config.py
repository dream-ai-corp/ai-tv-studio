from pydantic_settings import BaseSettings, SettingsConfigDict


class WorkerSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    backend_url: str = "http://backend:8000"
    video_service: str = "kling"
    video_service_email: str = ""
    video_service_password: str = ""
    media_dir: str = "/app/media"
    poll_interval_seconds: int = 10
    log_level: str = "info"


settings = WorkerSettings()
