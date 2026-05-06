import logging
import math
import re
import time
from typing import Any

import numpy as np
from fastapi.encoders import jsonable_encoder

from ..config import Settings
from ..database.executor import execute_sql
from ..database.schema import get_schema_text
from ..knowledge.loader import KnowledgeLoader
from ..llm.client import LLMClient, LLMException
from ..llm.parser import parse_llm_response
from ..llm.time_parser import parse_time_range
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
        # fix dangling AND/OR after WHERE was removed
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
    r"(DROP\s+TABLE|DROP\s+DATABASE|DELETE\s+FROM|TRUNCATE\s+TABLE|ALTER\s+TABLE|INSERT\s+INTO|UPDATE\s+\w+\s+SET|CREATE\s+TABLE|EXEC\w*)",
    re.IGNORECASE,
)


def _check_input_safe(query: str) -> str | None:
    if _INPUT_BLACKLIST.search(query):
        return "输入内容包含危险的 SQL 操作关键词，只允许查询操作"
    return None


def handle_query(request: QueryRequest) -> QueryResponse:
    start = time.perf_counter()
    config = Settings()

    if err := _check_input_safe(request.query):
        logger.warning("  step 0: input rejected: %s", request.query[:60])
        return QueryResponse(success=False, elapsed_ms=0, error=err)

    logger.info("  step 1: get schema")
    schema_text = get_schema_text()
    if not schema_text:
        return QueryResponse(
            success=False, elapsed_ms=0, error="无法获取数据库 Schema，请检查数据库连接"
        )

    time_range = parse_time_range(request.query)
    if time_range:
        logger.info("  step 2: time_range=%s ~ %s (%s)", time_range.start_date, time_range.end_date, time_range.description)
    else:
        logger.info("  step 2: time_range=None (no time pattern matched)")

    few_shot_text = _knowledge.find_few_shots(request.query)
    definitions_text = _knowledge.find_definitions(request.query)
    logger.info("  step 3/4: few_shot=%dchars definitions=%dchars", len(few_shot_text), len(definitions_text))

    try:
        client = LLMClient(config)
        logger.info("  step 5: LLM generate_sql...")
        raw_sql = client.generate_sql(
            user_query=request.query,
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

    sql = _strip_placeholders(parsed.sql or "", time_range)
    logger.info("  step 7/8: final SQL=%s", sql[:200])

    result = execute_sql(sql, time_range, config)
    if not result.success:
        elapsed = int((time.perf_counter() - start) * 1000)
        logger.warning("  step 8 fail: %s", result.error)
        return QueryResponse(
            success=False, sql=parsed.sql, elapsed_ms=elapsed, error=result.error
        )
    logger.info("  step 8 OK: %d rows", result.row_count)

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
        sql=parsed.sql,
        explanation=parsed.explanation,
        data=data_payload,
        chart=chart_payload,
        elapsed_ms=elapsed,
    )


def handle_query_with_retry(request: QueryRequest) -> QueryResponse:
    start = time.perf_counter()
    config = Settings()

    schema_text = get_schema_text()
    if not schema_text:
        return QueryResponse(
            success=False, elapsed_ms=0, error="无法获取数据库 Schema"
        )

    time_range = parse_time_range(request.query)
    few_shot_text = _knowledge.find_few_shots(request.query)
    definitions_text = _knowledge.find_definitions(request.query)

    try:
        client = LLMClient(config)
        raw_sql = client.generate_sql(
            user_query=request.query,
            schema_text=schema_text,
            few_shot_text=few_shot_text,
            definitions_text=definitions_text,
            time_desc=time_range.description if time_range else None,
        )
    except LLMException as e:
        elapsed = int((time.perf_counter() - start) * 1000)
        return QueryResponse(success=False, elapsed_ms=elapsed, error=str(e))

    parsed = parse_llm_response(raw_sql)
    if parsed.error:
        elapsed = int((time.perf_counter() - start) * 1000)
        return QueryResponse(success=False, elapsed_ms=elapsed, error=parsed.error)

    sql = _strip_placeholders(parsed.sql or "", time_range)
    result = execute_sql(sql, time_range, config)

    if not result.success:
        try:
            client = LLMClient(config)
            raw_sql2 = client.generate_sql(
                user_query=request.query,
                schema_text=schema_text,
                few_shot_text=few_shot_text,
                definitions_text=definitions_text,
                time_desc=time_range.description if time_range else None,
            )
        except LLMException as e:
            elapsed = int((time.perf_counter() - start) * 1000)
            return QueryResponse(success=False, elapsed_ms=elapsed, error=str(e))

        parsed2 = parse_llm_response(raw_sql2)
        if parsed2.error:
            elapsed = int((time.perf_counter() - start) * 1000)
            return QueryResponse(success=False, elapsed_ms=elapsed, error=parsed2.error)

        sql2 = _strip_placeholders(parsed2.sql or "", time_range)
        result = execute_sql(sql2, time_range, config)

    if not result.success:
        elapsed = int((time.perf_counter() - start) * 1000)
        return QueryResponse(
            success=False,
            sql=parsed.sql,
            elapsed_ms=elapsed,
            error=result.error,
        )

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
    return QueryResponse(
        success=True,
        sql=parsed.sql,
        explanation=parsed.explanation,
        data=data_payload,
        chart=chart_payload,
        elapsed_ms=elapsed,
    )
