from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    app_name: str = "Enterprise Agent Platform"
    database_url: str = "sqlite:///./data/app.db"
    secret_key: str = "dev-secret-key-change-in-production"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 1440  # 24小时
    llm_provider: str = "mock"  # mock / qwen / deepseek
    llm_api_key: str = ""
    llm_base_url: str = ""
    llm_model: str = "qwen-max"

    class Config:
        env_file = ".env"


settings = Settings()
