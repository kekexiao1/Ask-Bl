import datetime
import json
import logging
import math
import re
import time
from dataclasses import dataclass
from typing import Any, Generator

import numpy as np
from fastapi.encoders import jsonable_encoder

from ..config import Settings, get_settings
from ..conversation.store import ConversationStore
from ..database.executor import QueryResult, execute_sql
from ..database.schema import get_schema_text
from ..knowledge.loader import KnowledgeLoader
from ..llm.client import LLMClient, LLMException
from ..llm.parser import LLMResponse, parse_llm_response
from ..llm.time_parser import TimeRange, parse_time_range, strip_time_phrases
from ..visualization.router import recommend_chart
from .schemas import ChartPayload, DataPayload, QueryRequest, QueryResponse

logger = logging.getLogger("askbi.query")

# ── 全局会话存储 ─────────────────────────
_conversation_store = ConversationStore()

_PLACEHOLDER_COND = re.compile(
    r"(?:WHERE|AND|OR)\s+\S+\s*(?:>=|<=|>|<|=)\s*\{\w+\}",
    re.IGNORECASE,
)

_knowledge = KnowledgeLoader.get_instance()

# ── 审计日志 ────────────────────────────
_audit = logging.getLogger("askbi.audit")


def _audit_log(query: str, sql: str | None, elapsed_ms: int, row_count: int,
               success: bool, error: str | None) -> None:
    _audit.info("query=%r sql=%r elapsed=%dms rows=%d ok=%s err=%s",
                query[:120], (sql or "")[:200], elapsed_ms, row_count, success, error or "")


# ── 公共辅助函数 ─────────────────────────


@dataclass
class _QueryContext:
    schema_text: str
    time_range: TimeRange | None
    clean_query: str
    few_shot_text: str
    definitions_text: str


def _safe(obj: Any) -> Any:
    return jsonable_encoder(obj)


def _clean_plotly(obj: Any) -> Any:
    """Recursively clean Plotly figure dict: convert numpy/datetime/NaN to JSON-safe types."""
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
    if isinstance(obj, (datetime.datetime, datetime.date)):
        return obj.isoformat()
    if hasattr(obj, "isoformat"):
        return obj.isoformat()
    return obj


def _strip_placeholders(sql: str, time_range: TimeRange | None) -> str:
    if time_range is None and ("{start_date}" in sql or "{end_date}" in sql):
        sql = _PLACEHOLDER_COND.sub("", sql).strip()
        sql = sql.replace("{start_date}", "").replace("{end_date}", "").strip()
        sql = re.sub(r"\bWHERE\s+(AND|OR)\s+", "WHERE ", sql, flags=re.IGNORECASE)
        sql = re.sub(r"\bWHERE\s*$", "", sql, flags=re.IGNORECASE)
        sql = re.sub(r"\b(AND|OR)\s+WHERE\s+", "WHERE ", sql, flags=re.IGNORECASE)
        if " WHERE " not in sql:
            sql = re.sub(r"\bAND\b", "WHERE", sql, count=1, flags=re.IGNORECASE)
            sql = re.sub(r"\bOR\b", "WHERE", sql, count=1, flags=re.IGNORECASE)
    sql = _knowledge.resolve_entities(sql)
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


def _prepare_context(query: str) -> tuple[str | None, _QueryContext | None]:
    """Steps 0-4: 输入校验 + schema + 时间解析 + Few-Shot + 数据字典。
    """
    err = _check_input_safe(query)
    if err:
        logger.warning("  input rejected: %s", query[:60])
        return err, None

    schema_text = get_schema_text()
    if not schema_text:
        return "无法获取数据库 Schema，请检查数据库连接", None

    time_range = parse_time_range(query)
    clean_query = strip_time_phrases(query) if time_range else query

    few_shot_text = _knowledge.find_few_shots(query)
    definitions_text = _knowledge.find_definitions(query)

    ctx = _QueryContext(
        schema_text=schema_text,
        time_range=time_range,
        clean_query=clean_query,
        few_shot_text=few_shot_text,
        definitions_text=definitions_text,
    )
    return None, ctx


def _call_llm_once(config: Settings, ctx: _QueryContext) -> tuple[str | None, LLMResponse | None]:
    """Steps 5-6: 单次 LLM 调用 + 解析。返回 (error, parsed)。"""
    try:
        client = LLMClient(config)
        raw_sql = client.generate_sql(
            user_query=ctx.clean_query,
            schema_text=ctx.schema_text,
            few_shot_text=ctx.few_shot_text,
            definitions_text=ctx.definitions_text,
            time_desc=ctx.time_range.description if ctx.time_range else None,
        )
    except LLMException as e:
        return str(e), None

    parsed = parse_llm_response(raw_sql)
    if parsed.error:
        return parsed.error, None
    return None, parsed


def _call_llm_multiturn(
    config: Settings,
    ctx: _QueryContext,
    conversation_history: list[dict],
) -> tuple[str | None, LLMResponse | None]:
    """多轮对话版：在 LLM 调用中注入对话历史，让 LLM 理解追问上下文。"""
    try:
        client = LLMClient(config)
        raw_sql = client.generate_sql_multiturn(
            user_query=ctx.clean_query,
            schema_text=ctx.schema_text,
            conversation_history=conversation_history,
            few_shot_text=ctx.few_shot_text,
            definitions_text=ctx.definitions_text,
            time_desc=ctx.time_range.description if ctx.time_range else None,
        )
    except LLMException as e:
        return str(e), None

    parsed = parse_llm_response(raw_sql)
    if parsed.error:
        return parsed.error, None
    return None, parsed


def _build_result_summary_from_payload(data: DataPayload | None) -> str:
    """从 DataPayload 生成简短的结果摘要（不超过 200 字符）。

    如果结果行数 <= 5，取完整的前几行值描述；
    如果结果行数 > 5，取前 3 行 + "等共 N 行"。
    """
    if data is None or not data.rows:
        return f"查询完成，返回了 {data.total_rows if data else 0} 行数据"

    rows = data.rows
    columns = data.columns
    row_count = data.total_rows

    max_display = 5 if row_count <= 5 else 3
    display_rows = rows[:max_display]

    # 每行只取前 3 列的值作为关键信息
    row_texts: list[str] = []
    for row in display_rows:
        vals = [str(row.get(c, "")) for c in columns[:3] if c in row]
        row_texts.append("、".join(vals))

    summary = f"返回了 {row_count} 行"
    if row_texts:
        summary += "：" + "；".join(row_texts)
    if row_count > 5:
        summary += " 等"

    if len(summary) > 200:
        summary = summary[:197] + "..."
    return summary


def _build_response_payloads(result: QueryResult) -> tuple[DataPayload, ChartPayload | None]:
    """Steps 9-10: 从查询结果构建 data + chart payload。"""
    import pandas as pd

    data_payload = DataPayload(
        columns=result.columns,
        rows=_safe(result.rows),
        total_rows=result.row_count,
    )

    df = pd.DataFrame(result.rows)
    chart_box = recommend_chart(df)
    chart_payload = _build_chart_payload(chart_box)
    if chart_payload and chart_payload.plotly_json:
        chart_payload.plotly_json = _clean_plotly(chart_payload.plotly_json)
    return data_payload, chart_payload


# ── 非流式查询 ──────────────────────────


def _save_turn(session_id: str, query: str, resp: QueryResponse) -> str | None:
    """将成功的一轮对话保存到会话存储，返回 result_summary。"""
    if not session_id or not resp.success or resp.data is None:
        return None
    summary = _build_result_summary_from_payload(resp.data)
    assistant_msg = {
        "sql": resp.sql,
        "explanation": resp.explanation,
        "chart_type": resp.chart.chart_type if resp.chart else "table",
        "result_summary": summary,
    }
    _conversation_store.append_turn(session_id, query, assistant_msg)
    return summary


def handle_query(request: QueryRequest) -> QueryResponse:
    start = time.perf_counter()
    config = get_settings()

    # 获取会话历史（多轮对话支持）
    history = _conversation_store.get_history(request.session_id)
    logger.info("  session=%s history_turns=%d",
                request.session_id[:8] if request.session_id else "none",
                len(history) // 2 if history else 0)

    resp = _execute_with_retry(
        request, start, config, max_attempts=1,
        conversation_history=history,
    )

    # 成功时保存本轮对话
    summary = _save_turn(request.session_id, request.query, resp)
    if summary:
        resp.history_summary = summary

    _audit_log(
        query=request.query, sql=resp.sql,
        elapsed_ms=resp.elapsed_ms,
        row_count=resp.data.total_rows if resp.data else 0,
        success=resp.success, error=resp.error,
    )
    return resp


def handle_query_with_retry(request: QueryRequest) -> QueryResponse:
    start = time.perf_counter()
    config = get_settings()

    # 获取会话历史（多轮对话支持）
    history = _conversation_store.get_history(request.session_id)
    logger.info("  session=%s history_turns=%d (retry)",
                request.session_id[:8] if request.session_id else "none",
                len(history) // 2 if history else 0)

    resp = _execute_with_retry(
        request, start, config, max_attempts=2,
        conversation_history=history,
    )

    # 成功时保存本轮对话
    summary = _save_turn(request.session_id, request.query, resp)
    if summary:
        resp.history_summary = summary

    _audit_log(
        query=request.query, sql=resp.sql,
        elapsed_ms=resp.elapsed_ms,
        row_count=resp.data.total_rows if resp.data else 0,
        success=resp.success, error=resp.error,
    )
    return resp


def _execute_with_retry(
    request: QueryRequest,
    start: float,
    config: Settings,
    max_attempts: int,
    conversation_history: list[dict] | None = None,
) -> QueryResponse:

    # ── steps 0-4: 准备上下文 ──
    err, ctx = _prepare_context(request.query)
    if err:
        return QueryResponse(success=False, elapsed_ms=0, error=err)

    logger.info("  ctx ready: time_range=%s few_shot=%dchars defs=%dchars history=%s",
                ctx.time_range.description if ctx.time_range else "None",
                len(ctx.few_shot_text), len(ctx.definitions_text),
                f"{len(conversation_history)//2}turns" if conversation_history else "None")

    # ── steps 5-8: LLM → SQL → 执行（最多 max_attempts 次） ──
    last_parsed: LLMResponse | None = None
    result: QueryResult | None = None

    for attempt in range(1, max_attempts + 1):
        logger.info("  LLM attempt %d/%d%s...", attempt, max_attempts,
                    " (multiturn)" if conversation_history else "")
        if conversation_history:
            err, parsed = _call_llm_multiturn(config, ctx, conversation_history)
        else:
            err, parsed = _call_llm_once(config, ctx)
        if err:
            elapsed = int((time.perf_counter() - start) * 1000)
            logger.warning("  LLM fail: %s", err)
            return QueryResponse(success=False, elapsed_ms=elapsed, error=err)

        last_parsed = parsed
        sql = _strip_placeholders(parsed.sql or "", ctx.time_range)
        logger.info("  SQL: %s", sql[:200])

        result = execute_sql(sql, ctx.time_range, config)
        if result.success:
            logger.info("  SQL OK: %d rows", result.row_count)
            break
        logger.warning("  SQL fail (attempt %d/%d): %s", attempt, max_attempts, result.error)

    # ── 全部尝试失败 ──
    if not result or not result.success:
        elapsed = int(result.elapsed_seconds * 1000) if result else 0
        return QueryResponse(
            success=False,
            sql=last_parsed.sql if last_parsed else None,
            elapsed_ms=elapsed,
            sql_elapsed_ms=elapsed,
            error=result.error if result else "查询执行失败",
        )

    # ── steps 9-10: 图表 + 响应 ──
    data_payload, chart_payload = _build_response_payloads(result)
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


# ── 流式查询 ────────────────────────────


def stream_query(request: QueryRequest) -> Generator[str, None, None]:
    start = time.perf_counter()
    config = get_settings()

    # 获取会话历史（多轮对话支持）
    history = _conversation_store.get_history(request.session_id)
    logger.info("  stream session=%s history_turns=%d",
                request.session_id[:8] if request.session_id else "none",
                len(history) // 2 if history else 0)

    def _emit(typ: str, **kw) -> str:
        return json.dumps(
            _safe({"type": typ, **kw}),
            ensure_ascii=False,
        ) + "\n"

    # ── steps 0-4 ──
    yield _emit("step", current=1, total=5, message="正在分析问题 & 获取 Schema...")
    err, ctx = _prepare_context(request.query)
    if err:
        yield _emit("error", message=err)
        return

    # ── step 3: LLM ──
    yield _emit("step", current=3, total=5, message="AI 正在思考 SQL 语句...")
    if history:
        err, parsed = _call_llm_multiturn(config, ctx, history)
    else:
        err, parsed = _call_llm_once(config, ctx)
    if err:
        yield _emit("error", message=err, elapsed_ms=int((time.perf_counter() - start) * 1000))
        return

    sql = _strip_placeholders(parsed.sql or "", ctx.time_range)

    # ── step 4: 执行 ──
    yield _emit("step", current=4, total=5, message="正在执行 SQL 查询...")
    result = execute_sql(sql, ctx.time_range, config)
    if not result.success:
        elapsed = int(result.elapsed_seconds * 1000)
        yield _emit("error", message=result.error, sql=parsed.sql,
                    elapsed_ms=elapsed, sql_elapsed_ms=elapsed)
        return

    # ── step 5: 图表 ──
    yield _emit("step", current=5, total=5, message="正在生成可视化图表...")
    data_payload, chart_payload = _build_response_payloads(result)

    # ── 保存到会话存储 ──
    summary = _build_result_summary_from_payload(data_payload)
    assistant_msg = {
        "sql": parsed.sql,
        "explanation": parsed.explanation if parsed.explanation else None,
        "chart_type": chart_payload.chart_type if chart_payload else "table",
        "result_summary": summary,
    }
    _conversation_store.append_turn(request.session_id, request.query, assistant_msg)

    elapsed = int((time.perf_counter() - start) * 1000)
    yield _emit(
        "result",
        success=True,
        sql=parsed.sql,
        explanation=parsed.explanation if parsed.explanation else None,
        data=data_payload.model_dump() if data_payload else None,
        chart=chart_payload.model_dump() if chart_payload else None,
        elapsed_ms=elapsed,
        sql_elapsed_ms=int(result.elapsed_seconds * 1000),
        history_summary=summary,
    )

    _audit_log(query=request.query, sql=parsed.sql, elapsed_ms=elapsed,
               row_count=result.row_count, success=True, error=None)
