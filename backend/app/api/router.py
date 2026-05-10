import logging

from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

logger = logging.getLogger("askbi.api")

from ..config import write_env_file, invalidate_settings
from ..database.engine import dispose_engine, get_engine
from ..database.schema import refresh_schema
from ..llm.parser import validate_sql_syntax
from sqlalchemy import text
from .query import handle_query, handle_query_with_retry, stream_query
from .schemas import (
    QueryRequest,
    QueryResponse,
    SchemaResponse,
    SettingsUpdateRequest,
    ValidateSqlRequest,
    ValidateSqlResponse,
)

router = APIRouter(prefix="/api")


@router.post("/query", response_model=QueryResponse)
def query(request: QueryRequest):
    logger.info("→ query: %s", request.query[:80])
    resp = handle_query(request)
    status = "OK" if resp.success else "ERR"
    logger.info("← query: %s | %s | %dms", status, resp.sql or resp.error, resp.elapsed_ms)
    return resp


@router.post("/query/retry", response_model=QueryResponse)
def query_with_retry(request: QueryRequest):
    return handle_query_with_retry(request)


@router.post("/query/stream")
def query_stream(request: QueryRequest):
    logger.info("→ query/stream: %s", request.query[:80])
    return StreamingResponse(
        stream_query(request),
        media_type="application/x-ndjson",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


@router.post("/schema/refresh", response_model=SchemaResponse)
def refresh():
    try:
        text = refresh_schema()
        return SchemaResponse(success=True, schema_text=text)
    except Exception as e:
        return SchemaResponse(success=False, error=str(e))


@router.post("/validate-sql", response_model=ValidateSqlResponse)
def validate_sql(request: ValidateSqlRequest):
    valid = validate_sql_syntax(request.sql)
    return ValidateSqlResponse(valid=valid, error=None if valid else "SQL 语法校验未通过")


@router.post("/settings/update")
def update_settings(request: SettingsUpdateRequest):
    updates = request.model_dump(exclude_none=True)
    if updates:
        write_env_file(updates)
        invalidate_settings()
        dispose_engine()
    return {"success": True, "updated": list(updates.keys())}


class DbHealthResponse(BaseModel):
    connected: bool


class SettingsResponse(BaseModel):
    db_host: str = ""
    db_port: int = 3306
    db_user: str = ""
    db_password: str = ""
    db_database: str = ""
    sql_max_rows: int = 1000
    sql_timeout_seconds: int = 30


@router.get("/settings", response_model=SettingsResponse)
def get_settings():
    """返回当前运行时配置。"""
    from ..config import get_settings as _cfg
    cfg = _cfg()
    return SettingsResponse(
        db_host=cfg.db_host,
        db_port=cfg.db_port,
        db_user=cfg.db_user,
        db_password=cfg.db_password,
        db_database=cfg.db_database,
        sql_max_rows=cfg.sql_max_rows,
        sql_timeout_seconds=cfg.sql_timeout_seconds,
    )


@router.get("/health/db", response_model=DbHealthResponse)
def db_health():
    """轻量级数据库连接检查，仅做连接测试，不拉取 Schema。"""
    try:
        engine = get_engine()
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return DbHealthResponse(connected=True)
    except Exception:
        return DbHealthResponse(connected=False)
