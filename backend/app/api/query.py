import json
import logging
import math
import re
import time
from typing import Any, Generator

import numpy as np
from fastapi.encoders import jsonable_encoder

from ..config import Settings
from ..database.executor import execute_sql
from ..database.schema import get_schema_text
from ..knowledge.loader import KnowledgeLoader
from ..llm.client import LLMClient, LLMException
from ..llm.parser import LLMResponse, parse_llm_response
from ..llm.time_parser import parse_time_range, strip_time_phrases
from ..visualization.router import recommend_chart
from .schemas import ChartPayload, DataPayload, QueryRequest, QueryResponse

logger = logging.getLogger("askbi.query")

_PLACEHOLDER_COND = re.compile(
    r"(?:WHERE|AND|OR)\s+\S+\s*(?:>=|<=|>|<|=)\s*\{\w+\}",
    re.IGNORECASE,
)

_knowledge = KnowledgeLoader()


def _safe(obj: Any) -> Any:
    return jsonable_encoder(obj)


def _clean_plotly(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {k: _clean_plotly(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_clean_plotly(v) for v in obj]
    if isinstance(obj, np.ndarray):
        return obj.tolist()
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating,)):
        return float(obj)
    if isinstance(obj, float) and (math.isnan(obj) or math.isinf(obj)):
        return None
    return obj


def _strip_placeholders(sql: str, time_range) -> str:
    if time_range is None and ("{start_date}" in sql or "{end_date}" in sql):
        sql = _PLACEHOLDER_COND.sub("", sql).strip()
        sql = sql.replace("{start_date}", "").replace("{end_date}", "").strip()
        sql = re.sub(r"\bWHERE\s+(AND|OR)\s+", "WHERE ", sql, flags=re.IGNORECASE)
        sql = re.sub(r"\bWHERE\s*$", "", sql, flags=re.IGNORECASE)
        sql = re.sub(r"\b(AND|OR)\s+WHERE\s+", "WHERE ", sql, flags=re.IGNORECASE)

        if " WHERE " not in sql:
            sql = re.sub(r"\bAND\b", "WHERE", sql, count=1, flags=re.IGNORECASE)
            sql = re.sub(r"\bOR\b", "WHERE", sql, count=1, flags=re.IGNORECASE)
    return sql


def _build_chart_payload(result: dict) -> ChartPayload | None:
    if result.get("chart_type") == "table":
        return None
    return ChartPayload(
        chart_type=result.get("chart_type", ""),
        x_col=result.get("x_col", ""),
        y_col=result.get("y_col", ""),
        title=result.get("title", ""),
        plotly_json=result.get("plotly_json"),
    )


_INPUT_BLACKLIST = re.compile(
    r"(DROP\s+TABLE|DROP\s+DATABASE|DELETE\s+FROM|TRUNCATE\s+TABLE|ALTER\s+TABLE|INSERT\s+INTO|UPDATE\s+\w+\s+SET|CREATE\s+TABLE|EXEC\w*|删掉|删除|清空|删除所有)",
    re.IGNORECASE,
)


def _check_input_safe(query: str) -> str | None:
    if _INPUT_BLACKLIST.search(query):
        return "输入内容包含危险的 SQL 操作关键词，只允许查询操作"
    return None


def handle_query(request: QueryRequest) -> QueryResponse:
    start = time.perf_counter()
    config = Settings()
    try:
        return _execute_with_retry(request, start, config, max_attempts=1)
    except Exception as e:
        logger.exception("handle_query unexpected error")
        elapsed = int((time.perf_counter() - start) * 1000)
        return QueryResponse(success=False, elapsed_ms=elapsed, error=f"服务器内部错误: {e}")


def handle_query_with_retry(request: QueryRequest) -> QueryResponse:
    start = time.perf_counter()
    config = Settings()
    try:
        return _execute_with_retry(request, start, config, max_attempts=2)
    except Exception as e:
        logger.exception("handle_query_with_retry unexpected error")
        elapsed = int((time.perf_counter() - start) * 1000)
        return QueryResponse(success=False, elapsed_ms=elapsed, error=f"服务器内部错误: {e}")


def _execute_with_retry(
    request: QueryRequest,
    start: float,
    config: Settings,
    max_attempts: int,
) -> QueryResponse:

    # ── step 0: 输入安全校验 ──
    err = _check_input_safe(request.query)
    if err:
        logger.warning("  step 0: input rejected: %s", request.query[:60])
        return QueryResponse(success=False, elapsed_ms=0, error=err)

    # ── step 1-4: 准备上下文（schema + 时间 + Few-Shot） ──
    logger.info("  step 1: get schema")
    schema_text = get_schema_text()
    if not schema_text:
        return QueryResponse(success=False, elapsed_ms=0, error="无法获取数据库 Schema，请检查数据库连接")

    time_range = parse_time_range(request.query)
    if time_range:
        logger.info("  step 2: time_range=%s ~ %s (%s)", time_range.start_date, time_range.end_date, time_range.description)
        clean_query = strip_time_phrases(request.query)
    else:
        logger.info("  step 2: time_range=None (no time pattern matched)")
        clean_query = request.query

    few_shot_text = _knowledge.find_few_shots(request.query)
    definitions_text = _knowledge.find_definitions(request.query)
    logger.info("  step 3/4: few_shot=%dchars definitions=%dchars", len(few_shot_text), len(definitions_text))

    # ── step 5-8: LLM → SQL → 执行（最多 max_attempts 次） ──
    last_parsed: LLMResponse | None = None

    for attempt in range(1, max_attempts + 1):
        logger.info("  step 5: LLM generate_sql (attempt %d/%d)...", attempt, max_attempts)

        try:
            client = LLMClient(config)
            raw_sql = client.generate_sql(
                user_query=clean_query,
                schema_text=schema_text,
                few_shot_text=few_shot_text,
                definitions_text=definitions_text,
                time_desc=time_range.description if time_range else None,
            )
        except LLMException as e:
            elapsed = int((time.perf_counter() - start) * 1000)
            return QueryResponse(success=False, elapsed_ms=elapsed, error=str(e))

        logger.info("  step 6: parse LLM response (%d chars)", len(raw_sql))
        parsed = parse_llm_response(raw_sql)
        if parsed.error:
            elapsed = int((time.perf_counter() - start) * 1000)
            logger.warning("  step 6 fail: %s", parsed.error)
            return QueryResponse(success=False, elapsed_ms=elapsed, error=parsed.error)

        last_parsed = parsed
        sql = _strip_placeholders(parsed.sql or "", time_range)
        logger.info("  step 7/8: final SQL=%s", sql[:200])

        result = execute_sql(sql, time_range, config)
        if result.success:
            logger.info("  step 8 OK: %d rows", result.row_count)
            break

        logger.warning("  step 8 fail (attempt %d/%d): %s", attempt, max_attempts, result.error)

    # ── 全部尝试失败 ──
    if not result.success:
        elapsed = int(result.elapsed_seconds * 1000)
        return QueryResponse(
            success=False,
            sql=last_parsed.sql if last_parsed else None,
            elapsed_ms=elapsed,
            sql_elapsed_ms=elapsed,
            error=result.error,
        )

    # ── step 9-10: 图表推荐 + 构建响应 ──
    import pandas as pd

    df = pd.DataFrame(result.rows)
    chart_result = recommend_chart(df)
    logger.info("  step 9/10: chart_type=%s", chart_result.get("chart_type", "?"))
    data_payload = DataPayload(
        columns=result.columns,
        rows=_safe(result.rows),
        total_rows=result.row_count,
    )

    chart_payload = _build_chart_payload(chart_result)
    if chart_payload and chart_payload.plotly_json:
        chart_payload.plotly_json = _clean_plotly(chart_payload.plotly_json)

    elapsed = int((time.perf_counter() - start) * 1000)
    return QueryResponse(
        success=True,
        sql=last_parsed.sql if last_parsed else None,
        explanation=last_parsed.explanation if last_parsed else None,
        data=data_payload,
        chart=chart_payload,
        elapsed_ms=elapsed,
        sql_elapsed_ms=int(result.elapsed_seconds * 1000),
    )


def stream_query(request: QueryRequest) -> Generator[str, None, None]:
    """流式查询：逐阶段 yield NDJSON 行，前端可实时显示当前步骤。"""
    start = time.perf_counter()
    config = Settings()

    def _emit(typ: str, **kw) -> str:
        return json.dumps({"type": typ, **kw}, ensure_ascii=False) + "\n"

    # ── step 0 ──
    err = _check_input_safe(request.query)
    if err:
        yield _emit("error", message=err)
        return

    # ── step 1 ──
    yield _emit("step", current=1, total=5, message="正在获取数据库 Schema...")
    schema_text = get_schema_text()
    if not schema_text:
        yield _emit("error", message="无法获取数据库 Schema，请检查数据库连接")
        return

    # ── step 2 ──
    yield _emit("step", current=2, total=5, message="正在分析时间范围 & 查询上下文...")
    time_range = parse_time_range(request.query)
    if time_range:
        clean_query = strip_time_phrases(request.query)
    else:
        clean_query = request.query
    few_shot_text = _knowledge.find_few_shots(request.query)
    definitions_text = _knowledge.find_definitions(request.query)

    # ── step 3: LLM（单次尝试，不重试） ──
    yield _emit("step", current=3, total=5, message="🤔 AI 正在思考 SQL 语句...")
    last_parsed: LLMResponse | None = None
    try:
        client = LLMClient(config)
        raw_sql = client.generate_sql(
            user_query=clean_query,
            schema_text=schema_text,
            few_shot_text=few_shot_text,
            definitions_text=definitions_text,
            time_desc=time_range.description if time_range else None,
        )
    except LLMException as e:
        elapsed = int((time.perf_counter() - start) * 1000)
        yield _emit("error", message=str(e), elapsed_ms=elapsed)
        return

    parsed = parse_llm_response(raw_sql)
    if parsed.error:
        elapsed = int((time.perf_counter() - start) * 1000)
        yield _emit("error", message=parsed.error, elapsed_ms=elapsed)
        return

    last_parsed = parsed
    sql = _strip_placeholders(parsed.sql or "", time_range)

    # ── step 4 ──
    yield _emit("step", current=4, total=5, message="⚡ 正在执行 SQL 查询...")
    result = execute_sql(sql, time_range, config)
    if not result.success:
        elapsed = int(result.elapsed_seconds * 1000)
        yield _emit("error", message=result.error, sql=last_parsed.sql, elapsed_ms=elapsed, sql_elapsed_ms=elapsed)
        return

    # ── step 5 ──
    yield _emit("step", current=5, total=5, message="📊 正在生成可视化图表...")
    import pandas as pd

    df = pd.DataFrame(result.rows)
    chart_result = recommend_chart(df)
    data_payload = DataPayload(
        columns=result.columns,
        rows=_safe(result.rows),
        total_rows=result.row_count,
    )
    chart_payload = _build_chart_payload(chart_result)
    if chart_payload and chart_payload.plotly_json:
        chart_payload.plotly_json = _clean_plotly(chart_payload.plotly_json)

    elapsed = int((time.perf_counter() - start) * 1000)
    yield _emit(
        "result",
        success=True,
        sql=last_parsed.sql,
        explanation=last_parsed.explanation if last_parsed else None,
        data=data_payload.model_dump() if data_payload else None,
        chart=chart_payload.model_dump() if chart_payload else None,
        elapsed_ms=elapsed,
        sql_elapsed_ms=int(result.elapsed_seconds * 1000),
    )
