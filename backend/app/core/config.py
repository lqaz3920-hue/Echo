from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from urllib.parse import urlsplit

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# backend/app/core/config.py -> 项目根目录
BASE_DIR = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    """应用配置。

    所有敏感值只从环境变量或本地 .env 读取，绝不写入前端或日志。
    """

    app_name: str = "unfinished-relations-api"
    project_name: str = "未完待续——在关系里，看见自己"
    app_version: str = "0.8.0"
    app_env: str = "development"
    debug: bool = True
    api_prefix: str = "/api/v1"
    stage: int = 8
    log_level: str = "INFO"

    # 逗号分隔，例如 http://localhost:5173,http://127.0.0.1:5173
    backend_cors_origins: str = (
        "http://localhost:5173,http://127.0.0.1:5173,"
        "http://localhost:4173,http://127.0.0.1:4173"
    )

    frontend_dist_dir: Path = BASE_DIR / "frontend" / "dist"

    # 默认放在项目根目录 data/app.db；测试和部署可通过 DATABASE_URL 覆盖。
    database_url: str = f"sqlite:///{(BASE_DIR / 'data' / 'app.db').as_posix()}"

    # 匿名会话。开发环境可留空，进程内会自动生成临时密钥；
    # 生产环境必须显式配置，并通过下面的校验。
    session_secret: str = ""
    session_cookie_name: str = "ur_session"
    session_ttl_days: int = Field(default=30, ge=1, le=365)
    cookie_secure: bool = False
    cookie_samesite: str = "lax"
    cookie_domain: str = ""

    # 阶段 1 只展示模式，不调用外部服务。
    llm_mode: str = "mock"
    zhihu_mode: str = "mock"
    demo_mode: bool = True
    demo_seeded_results: bool = True

    # 阶段 5：知乎搜索。Mock 默认可用；真实模式必须有服务端 Access Secret。
    zhihu_api_base: str = "https://developer.zhihu.com"
    zhihu_access_secret: str = ""
    zhihu_timeout_seconds: int = 20
    zhihu_result_count: int = Field(default=5, ge=1, le=10)
    zhihu_policy_version: str = "2026-11-24"
    zhihu_cache_ttl_seconds: int = 600
    zhihu_min_query_length: int = 2
    zhihu_max_query_length: int = 100
    zhihu_rate_limit_requests: int = Field(default=6, ge=1, le=100)
    zhihu_rate_limit_window_seconds: int = Field(default=60, ge=10, le=3600)

    # 阶段 9 预留：OAuth 仅做配置占位，当前没有 OAuth 路由或回调处理。
    # 不要把 App Key 写入前端；是否接入取决于赛事分配的凭据与回调域名。
    zhihu_oauth_app_id: str = ""
    zhihu_oauth_app_key: str = ""
    zhihu_oauth_redirect_uri: str = ""

    # 阶段 3：OpenAI 兼容模型。真实调用必须显式配置 Key，默认 Mock。
    llm_base_url: str = "https://api.deepseek.com/v1"
    llm_model: str = "deepseek-chat"
    llm_api_key: str = ""
    llm_timeout_seconds: int = 60
    llm_provider_label: str = "OpenAI 兼容服务"
    llm_policy_version: str = "2026-11-23"
    llm_max_output_tokens: int = 3000
    llm_json_mode: bool = True
    llm_reasoning_effort: str | None = None
    llm_max_retries: int = Field(default=0, ge=0, le=2)
    llm_temperature: float = Field(default=0.0, ge=0.0, le=2.0)

    preview_call_ledger: Path | None = None
    preview_llm_call_limit: int | None = Field(default=None, ge=0)
    preview_zhihu_call_limit: int | None = Field(default=None, ge=0)
    llm_free_only_confirmed: bool = False
    zhihu_free_only_confirmed: bool = False

    model_config = SettingsConfigDict(
        env_file=(BASE_DIR / ".env",),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
        hide_input_in_errors=True,
    )

    @property
    def is_production(self) -> bool:
        return self.app_env.strip().lower() in {"production", "prod"}

    @property
    def cors_origins(self) -> list[str]:
        return [
            origin.strip()
            for origin in self.backend_cors_origins.split(",")
            if origin.strip()
        ]

    @property
    def frontend_dist_path(self) -> Path:
        path = self.frontend_dist_dir
        return path if path.is_absolute() else BASE_DIR / path

    @property
    def effective_cookie_secure(self) -> bool:
        # 生产环境强制 Secure，避免为了本地测试关闭保护。
        return True if self.is_production else self.cookie_secure

    @property
    def seeded_demo_available(self) -> bool:
        return self.demo_mode and self.demo_seeded_results and not self.is_production

    @model_validator(mode="after")
    def validate_security_settings(self) -> "Settings":
        if self.database_url.startswith(("postgresql://", "postgres://")):
            self.database_url = "postgresql+psycopg://" + self.database_url.split("://", 1)[1]
        if self.llm_mode.strip().lower() not in {"mock", "real"}:
            raise ValueError("LLM_MODE must be one of: mock, real")
        if self.zhihu_mode.strip().lower() not in {"mock", "real"}:
            raise ValueError("ZHIHU_MODE must be one of: mock, real")

        same_site = self.cookie_samesite.strip().lower()
        if same_site not in {"lax", "strict", "none"}:
            raise ValueError("COOKIE_SAMESITE must be one of: lax, strict, none")
        if same_site == "none" and not self.effective_cookie_secure:
            raise ValueError("COOKIE_SAMESITE=none requires COOKIE_SECURE=true")

        if self.is_production:
            if self.debug:
                raise ValueError("DEBUG must be false when APP_ENV=production")
            if not self.session_secret or len(self.session_secret) < 32:
                raise ValueError(
                    "SESSION_SECRET with at least 32 characters is required "
                    "when APP_ENV=production"
                )
            if not self.cookie_secure:
                raise ValueError(
                    "COOKIE_SECURE must be true when APP_ENV=production"
                )
            if self.llm_mode != "real" or self.zhihu_mode != "real":
                raise ValueError("Production requires LLM_MODE=real and ZHIHU_MODE=real")
            if not self.llm_api_key.strip() or not self.zhihu_access_secret.strip():
                raise ValueError("Production requires credentials for both real providers")
            model_host = urlsplit(self.llm_base_url).hostname or ""
            if "token-plan" in model_host or self.llm_api_key.strip().startswith("sk-sp-"):
                raise ValueError("Production needs a model credential that can be used by application backends")
            if not self.llm_free_only_confirmed or not self.zhihu_free_only_confirmed:
                raise ValueError("Production requires confirmation of both providers' free-only limits")
            has_call_ledger = (
                self.preview_call_ledger is not None
                or self.database_url.startswith("postgresql+")
            )
            if not has_call_ledger or not self.preview_llm_call_limit or not self.preview_zhihu_call_limit:
                raise ValueError("Production requires a call ledger and positive limits for both providers")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()

