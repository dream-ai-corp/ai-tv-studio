from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # LLM
    llm_provider: str = "claude"
    anthropic_api_key: str = ""
    claude_model: str = "claude-sonnet-4-6"
    lm_studio_base_url: str = "http://host.docker.internal:1234/v1"
    lm_studio_model: str = "lmstudio-community/Meta-Llama-3-8B-Instruct-GGUF"

    # Database
    database_url: str = "sqlite:////app/ai_tv_studio.db"

    # Media storage
    media_dir: str = "/app/media"

    # Logging
    log_level: str = "info"


settings = Settings()
