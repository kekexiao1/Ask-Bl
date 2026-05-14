import json
import logging
import math
import time
from decimal import Decimal
from typing import Any, Generator

import numpy as np

from ..conversation import shared_store as _conversation_store
from .schemas import ChartPayload, DataPayload, QueryRequest, QueryResponse


def _json_default(obj: Any) -> Any:
    """json.dumps 的 default 回调，处理一切不可序列化类型。"""
    if hasattr(obj, "isoformat"):
        return obj.isoformat()
    if isinstance(obj, Decimal):
        return float(obj) if obj % 1 else int(obj)
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating,)):
        f = float(obj)
        return None if (math.isnan(f) or math.isinf(f)) else f
    if isinstance(obj, np.ndarray):
        return obj.tolist()
    if isinstance(obj, bytes):
        return obj.decode("utf-8", errors="replace")
    if isinstance(obj, (set, frozenset)):
        return list(obj)
    return str(obj)

logger = logging.getLogger("askbi.query")
_audit = logging.getLogger("askbi.audit")


def _audit_log(query: str, sql: str | None, elapsed_ms: int, row_count: int,
               success: bool, error: str | None) -> None:
    _audit.info("query=%r sql=%r elapsed=%dms rows=%d ok=%s err=%s",
                query[:120], (sql or "")[:200], elapsed_ms, row_count, success, error or "")


def _build_result_summary_from_payload(data: DataPayload | None) -> str:
    if data is None or not data.rows:
        return f"查询完成，返回了 {data.total_rows if data else 0} 行数据"
    rows = data.rows
    columns = data.columns
    row_count = data.total_rows
    max_display = 5 if row_count <= 5 else 3
    display_rows = rows[:max_display]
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


def _run_graph(request: QueryRequest, start: float) -> tuple[dict, float]:
    from ..agents.graph import get_graph
    graph = get_graph()
    initial_state = {
        "user_query": request.query,
        "session_id": request.session_id,
        "conversation_history": _conversation_store.get_history(request.session_id),
    }
    result = graph.invoke(initial_state)
    elapsed = int((time.perf_counter() - start) * 1000)
    return result, elapsed


def _graph_result_to_response(result: dict, elapsed_ms: int) -> QueryResponse:
    if result.get("response_success", False):
        data = result.get("response_data")
        chart = result.get("response_chart")
        return QueryResponse(
            success=True,
            sql=result.get("response_sql", ""),
            explanation=result.get("response_explanation", ""),
            data=data,
            chart=chart,
            elapsed_ms=elapsed_ms,
            sql_elapsed_ms=int((result.get("exec_result_elapsed", 0)) * 1000),
            history_summary=result.get("response_history_summary", ""),
        )
    return QueryResponse(
        success=False,
        sql=result.get("response_sql"),
        elapsed_ms=elapsed_ms,
        error=result.get("response_error", result.get("exec_error", "")) or "查询失败",
    )


def _save_turn_and_audit(request: QueryRequest, resp: QueryResponse, result: dict) -> None:
    if resp.success and resp.data:
        summary = _build_result_summary_from_payload(resp.data)
        assistant_msg = {
            "sql": resp.sql,
            "explanation": resp.explanation,
            "chart_type": resp.chart.chart_type if resp.chart else "table",
            "result_summary": summary,
        }
        _conversation_store.append_turn(request.session_id, request.query, assistant_msg)
        resp.history_summary = summary

    _audit_log(
        query=request.query, sql=resp.sql,
        elapsed_ms=resp.elapsed_ms,
        row_count=resp.data.total_rows if resp.data else 0,
        success=resp.success, error=resp.error,
    )


def handle_query(request: QueryRequest) -> QueryResponse:
    start = time.perf_counter()
    history = _conversation_store.get_history(request.session_id)
    logger.info("→ query: %s (session=%s history=%dturns)",
                request.query[:80],
                request.session_id[:8] if request.session_id else "none",
                len(history) // 2 if history else 0)

    result, elapsed = _run_graph(request, start)
    resp = _graph_result_to_response(result, elapsed)
    _save_turn_and_audit(request, resp, result)

    status = "OK" if resp.success else "ERR"
    logger.info("← query: %s | %s | %dms", status, resp.sql or resp.error, resp.elapsed_ms)
    return resp


def _emit(typ: str, **kw) -> str:
    return json.dumps({"type": typ, **kw}, ensure_ascii=False, default=_json_default) + "\n"


def stream_query(request: QueryRequest) -> Generator[str, None, None]:
    start = time.perf_counter()
    history = _conversation_store.get_history(request.session_id)
    logger.info("→ query/stream: %s (session=%s history=%dturns)",
                request.query[:80],
                request.session_id[:8] if request.session_id else "none",
                len(history) // 2 if history else 0)

    yield _emit("step", current=1, total=5, message="正在启动多 Agent 分析流程...")

    result, elapsed = _run_graph(request, start)

    for msg in result.get("messages", []):
        yield _emit(msg.get("type", "step"),
                    current=msg.get("current", 0),
                    total=msg.get("total", 0),
                    message=msg.get("message", ""))

    resp = _graph_result_to_response(result, elapsed)
    _save_turn_and_audit(request, resp, result)

    yield _emit(
        "result",
        success=resp.success,
        sql=resp.sql,
        explanation=resp.explanation,
        data=resp.data.model_dump() if resp.data else None,
        chart=resp.chart.model_dump() if resp.chart else None,
        elapsed_ms=elapsed,
        sql_elapsed_ms=resp.sql_elapsed_ms,
        history_summary=resp.history_summary,
        error=resp.error,
    )
