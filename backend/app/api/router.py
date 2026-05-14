import logging

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy import text

from ..config import write_env_file, invalidate_settings
from ..conversation import shared_store as _conversation_store
from ..database.engine import dispose_engine, get_engine
from ..database.schema import refresh_schema
from ..llm.parser import validate_sql_syntax
from .query import handle_query, stream_query
from .schemas import (
    QueryRequest,
    QueryResponse,
    SchemaResponse,
    SessionItem,
    SessionListResponse,
    SessionRenameRequest,
    SettingsUpdateRequest,
    ValidateSqlRequest,
    ValidateSqlResponse,
)

logger = logging.getLogger("askbi.api")

router = APIRouter(prefix="/api")


# ── 会话管理 ──────────────────────────

@router.get("/sessions", response_model=SessionListResponse)
def list_sessions():
    sessions_data = _conversation_store.list_sessions()
    logger.info("  list_sessions: %d sessions returned", len(sessions_data))
    items = [SessionItem(**s) for s in sessions_data]
    return SessionListResponse(sessions=items)


@router.get("/sessions/{session_id}")
def get_session_history(session_id: str):
    logger.info("  get_session_history: %s", session_id[:8])
    session = _conversation_store.get_session(session_id)
    if session is None:
        return {"messages": []}
    return {"messages": session["history"]}


@router.delete("/sessions/{session_id}")
def delete_session(session_id: str):
    logger.info("  delete_session: %s", session_id[:8])
    _conversation_store.clear_session(session_id)
    return {"success": True}


@router.put("/sessions/{session_id}/rename")
def rename_session(session_id: str, body: SessionRenameRequest):
    logger.info("  rename_session: %s -> %s", session_id[:8], body.title[:20])
    ok = _conversation_store.rename_session(session_id, body.title)
    if not ok:
        raise HTTPException(status_code=404, detail="会话不存在")
    return {"success": True}


# ── 查询（多 Agent 架构）─────────────────

@router.post("/query", response_model=QueryResponse)
def query(request: QueryRequest):
    logger.info("→ query: %s", request.query[:80])
    resp = handle_query(request)
    status = "OK" if resp.success else "ERR"
    logger.info("← query: %s | %s | %dms", status, resp.sql or resp.error, resp.elapsed_ms)
    return resp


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


# ── Schema ────────────────────────────

@router.post("/schema/refresh", response_model=SchemaResponse)
def refresh():
    try:
        text = refresh_schema()
        return SchemaResponse(success=True, schema_text=text)
    except Exception as e:
        return SchemaResponse(success=False, error=str(e))


# ── SQL 校验 ──────────────────────────

@router.post("/validate-sql", response_model=ValidateSqlResponse)
def validate_sql(request: ValidateSqlRequest):
    valid = validate_sql_syntax(request.sql)
    return ValidateSqlResponse(valid=valid, error=None if valid else "SQL 语法校验未通过")


# ── 设置 ──────────────────────────────

@router.post("/settings/update")
def update_settings(request: SettingsUpdateRequest):
    updates = request.model_dump(exclude_none=True)
    if updates:
        write_env_file(updates)
        invalidate_settings()
        dispose_engine()
    return {"success": True, "updated": list(updates.keys())}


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


# ── 健康检查 ──────────────────────────

class DbHealthResponse(BaseModel):
    connected: bool


@router.get("/health/db", response_model=DbHealthResponse)
def db_health():
    try:
        engine = get_engine()
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return DbHealthResponse(connected=True)
    except Exception:
        return DbHealthResponse(connected=False)
