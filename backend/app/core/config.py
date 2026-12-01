"""全局配置：全部通过环境变量注入，禁止硬编码密钥与地址。"""

from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    APP_NAME: str = "文镜 WenJing"
    APP_VERSION: str = "0.1.0"
    API_V1_PREFIX: str = "/api/v1"
    ENV: Literal["dev", "prod"] = "dev"
    DEBUG: bool = False

    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    DATABASE_URL: str = "sqlite+aiosqlite:///./wenjing.db"
    DB_ECHO: bool = False

    JWT_SECRET: str = "dev-insecure-change-me"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    APP_MASTER_KEY: str = ""
    APP_KEY_VERSION: int = 1
    APP_MASTER_KEY_LEGACY: str = ""

    ADMIN_USERNAME: str = "admin"
    ADMIN_PASSWORD: str = "ChangeMe123!"

    LOGIN_MAX_FAILURES: int = 5
    LOGIN_LOCK_MINUTES: int = 10
    RATE_LIMIT_ENABLED: bool = True

    AI_THRESHOLD_DEFAULT: float = 60.0
    UPLOAD_MAX_MB: int = 10

    LLM_MOCK: bool = False
    LLM_BASE_URL: str = ""
    LLM_API_KEY: str = ""
    LLM_MODEL: str = "deepseek-chat"
    LLM_TIMEOUT: int = 60
    LLM_MAX_PARAGRAPHS: int = 20

    # 检测引擎：local（默认）| remote（ModelArts 内网推理服务）
    DETECTOR_MODE: Literal["local", "remote"] = "local"
    MODELARTS_ENDPOINT: str = ""
    MODELARTS_TIMEOUT: int = 10

    ROUTING_HIGH_THRESHOLD: int = 75
    ROUTING_MANUAL_LOW: int = 40
    ROUTING_MANUAL_HIGH: int = 75
    ROUTING_ABSTAIN_ENABLED: bool = True

    PROCESS_TRACE_ENABLED: bool = True
    EVIDENCE_EXPORT_ENABLED: bool = True

    @property
    def cors_origins_list(self) -> list[str]:
        return [item.strip() for item in self.CORS_ORIGINS.split(",") if item.strip()]

    @property
    def llm_mode(self) -> str:
        return "mock" if self.LLM_MOCK else "real"


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
