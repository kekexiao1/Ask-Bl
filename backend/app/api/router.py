import logging

from fastapi import APIRouter
from fastapi.responses import StreamingResponse

logger = logging.getLogger("askbi.api")

from ..config import write_env_file
from ..database.engine import dispose_engine
from ..database.schema import get_schema_text, refresh_schema
from ..llm.parser import validate_sql_syntax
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
async def query(request: QueryRequest):
    logger.info("→ query: %s", request.query[:80])
    resp = handle_query(request)
    status = "OK" if resp.success else "ERR"
    logger.info("← query: %s | %s | %dms", status, resp.sql or resp.error, resp.elapsed_ms)
    return resp


@router.post("/query/retry", response_model=QueryResponse)
async def query_with_retry(request: QueryRequest):
    return handle_query_with_retry(request)


@router.post("/query/stream")
async def query_stream(request: QueryRequest):
    logger.info("→ query/stream: %s", request.query[:80])
    return StreamingResponse(
        stream_query(request),
        media_type="application/x-ndjson",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/schema", response_model=SchemaResponse)
async def schema():
    try:
        text = get_schema_text()
        return SchemaResponse(success=True, schema_text=text)
    except Exception as e:
        return SchemaResponse(success=False, error=str(e))


@router.post("/schema/refresh", response_model=SchemaResponse)
async def refresh():
    try:
        text = refresh_schema()
        return SchemaResponse(success=True, schema_text=text)
    except Exception as e:
        return SchemaResponse(success=False, error=str(e))


@router.post("/validate-sql", response_model=ValidateSqlResponse)
async def validate_sql(request: ValidateSqlRequest):
    valid = validate_sql_syntax(request.sql)
    return ValidateSqlResponse(valid=valid, error=None if valid else "SQL 语法校验未通过")


@router.post("/settings/update")
async def update_settings(request: SettingsUpdateRequest):
    updates = request.model_dump(exclude_none=True)
    if updates:
        write_env_file(updates)
        dispose_engine()  # 断开旧连接，下次 query 用新配置重建
    return {"success": True, "updated": list(updates.keys())}
