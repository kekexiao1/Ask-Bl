from pathlib import Path
from typing import Any

from pydantic_settings import BaseSettings, SettingsConfigDict

_BACKEND_DIR = Path(__file__).resolve().parent.parent
_ENV_PATH = _BACKEND_DIR / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(_ENV_PATH),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # LLM
    llm_provider: str = "openai"
    llm_api_key: str = ""
    llm_api_base: str = "https://api.openai.com/v1"
    llm_model: str = "gpt-4o"
    llm_reviewer_model: str = ""
    llm_temperature: float = 0.1

    # MySQL
    db_host: str = "127.0.0.1"
    db_port: int = 3306
    db_user: str = "root"
    db_password: str = ""
    db_database: str = ""

    # SQL security
    sql_max_rows: int = 1000
    sql_read_only: bool = True
    sql_timeout_seconds: int = 30

    # Server
    backend_host: str = "0.0.0.0"
    backend_port: int = 8000

    # Embedding / 向量检索
    embedding_model_path: str = "BAAI/bge-base-zh-v1.5"
    embedding_dimension: int = 768
    qdrant_storage_path: str = "data/qdrant_storage"

    # UI
    ui_language: str = "zh"

    @property
    def db_url(self) -> str:
        return (
            f"mysql+pymysql://{self.db_user}:{self.db_password}"
            f"@{self.db_host}:{self.db_port}/{self.db_database}?charset=utf8mb4"
        )


# ── 全局单例（避免每次请求重新读 .env） ──────────────────────

_settings: Settings | None = None


def get_settings() -> Settings:
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings


def invalidate_settings() -> None:
    global _settings
    _settings = None


# ── 运行时持久化配置 ──────────────────────────────────────────


def _env_key(field: str) -> str:
    """snake_case → UPPER_SNAKE_CASE"""
    return field.upper()


def write_env_file(updates: dict[str, Any]) -> list[str]:
    """将运行时配置持久化写入 .env 文件，返回实际被更新的 key 列表。"""
    if not updates:
        return []

    env_updates: dict[str, str] = {
        _env_key(k): str(v) for k, v in updates.items() if v is not None and v != ""
    }

    lines = _ENV_PATH.read_text(encoding="utf-8").splitlines(keepends=True)

    updated: set[str] = set()
    out: list[str] = []
    for line in lines:
        s = line.strip()
        if "=" in s and not s.startswith("#"):
            ek = s.split("=", 1)[0].strip()
            if ek in env_updates:
                out.append(f"{ek}={env_updates[ek]}\n")
                updated.add(ek)
            else:
                out.append(line)
        else:
            out.append(line)

    for ek, ev in env_updates.items():
        if ek not in updated:
            out.append(f"{ek}={ev}\n")

    _ENV_PATH.write_text("".join(out), encoding="utf-8")
    return list(env_updates.keys())
