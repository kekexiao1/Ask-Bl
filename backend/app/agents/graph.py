import logging
import re
import time
from typing import Literal

from langgraph.graph import StateGraph, END

from .state import QueryState
from .context import build_context_sync
from .generator import generate_sql
from .reviewer import review_sql
from .executor import run_sql
from .interpreter import interpret_result
from ..database.executor import _check_read_only_ast
from .error_classifier import categorize_sql_issue

logger = logging.getLogger("askbi.agent.graph")

_MAX_GEN_ATTEMPTS = 2
_MAX_EXEC_ATTEMPTS = 2


def _is_direct_sql(query: str) -> bool:
    if not query or not query.strip():
        return False
    q = query.strip().upper()
    return q.startswith("SELECT") or q.startswith("WITH")


def route_entry(state: QueryState) -> Literal["run_sql_direct", "build_context"]:
    query = state.get("user_query", "")
    if _is_direct_sql(query):
        logger.info("route: direct SQL input")
        return "run_sql_direct"
    logger.info("route: natural language → multi-agent")
    return "build_context"


def route_after_review(state: QueryState) -> Literal["run_sql", "generate_sql", "compose_response_rejected"]:
    decision = state.get("review_decision", "APPROVE")
    attempt = state.get("gen_attempt", 0)
    max_attempts = state.get("max_gen_attempts", _MAX_GEN_ATTEMPTS)

    if decision in ("APPROVE", "WARN"):
        return "run_sql"
    if decision == "REJECT" and attempt < max_attempts:
        logger.info("route: review REJECT → retry (attempt %d/%d)", attempt, max_attempts)
        return "generate_sql"
    logger.warning("route: review REJECT → max retries")
    return "compose_response_rejected"


def route_after_exec(state: QueryState) -> Literal["interpret_result", "generate_sql", "compose_response_error"]:
    if state.get("execution_success", False):
        return "interpret_result"
    attempt = state.get("exec_attempt", 0)
    max_attempts = state.get("max_exec_attempts", _MAX_EXEC_ATTEMPTS)
    if attempt < max_attempts:
        logger.info("route: exec failure → retry (attempt %d/%d)", attempt, max_attempts)
        return "generate_sql"
    return "compose_response_error"


def set_defaults(state: QueryState) -> dict:
    return {
        "gen_attempt": 0,
        "max_gen_attempts": _MAX_GEN_ATTEMPTS,
        "exec_attempt": 0,
        "max_exec_attempts": _MAX_EXEC_ATTEMPTS,
        "review_decision": "",
        "review_issues": [],
        "error_category": "",
        "execution_success": False,
        "exec_error": "",
        "messages": [],
    }


def compose_response_success(state: QueryState) -> dict:
    from ..api.schemas import DataPayload, ChartPayload
    import datetime as dt
    import math
    import numpy as np

    rows = state.get("exec_result_rows", [])
    columns = state.get("exec_result_columns", [])
    row_count = state.get("exec_result_row_count", 0)

    data_payload = DataPayload(columns=columns, rows=rows, total_rows=row_count)

    chart_payload = None
    chart_config = state.get("chart_config")
    if chart_config and chart_config.get("plotly_json"):
        def _clean(obj):
            if isinstance(obj, dict):
                return {k: _clean(v) for k, v in obj.items()}
            if isinstance(obj, list):
                return [_clean(v) for v in obj]
            if isinstance(obj, (np.integer,)):
                return int(obj)
            if isinstance(obj, (np.floating,)):
                f = float(obj)
                return None if (math.isnan(f) or math.isinf(f)) else f
            if isinstance(obj, (dt.datetime, dt.date)):
                return obj.isoformat()
            return obj

        chart_payload = ChartPayload(
            chart_type=chart_config.get("chart_type", ""),
            x_col=chart_config.get("x_col", ""),
            y_col=chart_config.get("y_col", ""),
            title=chart_config.get("title", ""),
            plotly_json=_clean(chart_config.get("plotly_json", {})),
        )

    explanation = state.get("sql_explanation", "") or ""
    summary = state.get("summary", "")
    if summary:
        if explanation:
            explanation += "\n\n" + summary
        else:
            explanation = summary

    history_summary = summary or f"返回了 {row_count} 行数据"

    return {
        "response_success": True,
        "response_sql": state.get("generated_sql", ""),
        "response_explanation": explanation,
        "response_data": data_payload,
        "response_chart": chart_payload,
        "response_history_summary": history_summary,
        "messages": [{"type": "complete", "success": True}],
    }


def compose_response_error(state: QueryState) -> dict:
    err = state.get("exec_error", "") or "查询执行失败"
    return {
        "response_success": False,
        "response_sql": state.get("generated_sql", ""),
        "response_error": err,
        "messages": [{"type": "error", "message": err}],
    }


def compose_response_rejected(state: QueryState) -> dict:
    issues = state.get("review_issues", [])
    err_details = "; ".join(
        i.get("detail", "") for i in issues if i.get("severity") == "error"
    )[:300] or "SQL 审查未通过"
    return {
        "response_success": False,
        "response_sql": state.get("generated_sql", ""),
        "response_error": f"SQL 审查未通过（已重试 {state.get('gen_attempt', 0)} 次）: {err_details}",
        "messages": [{"type": "error", "message": err_details}],
    }


def _error_category_from_text(text: str) -> str:
    return categorize_sql_issue(text)


# ── 直接 SQL 分支 ──

def parse_direct_sql(state: QueryState) -> dict:
    sql = state.get("user_query", "").strip().rstrip(";").strip()
    return {
        "generated_sql": sql,
        "sql_explanation": "",
        "clean_query": sql,
        "messages": [{"type": "step", "current": 1, "total": 0,
                      "message": "检测到直接 SQL 输入"}],
    }


def review_direct_sql(state: QueryState) -> dict:
    sql = state.get("generated_sql", "")
    try:
        _check_read_only_ast(sql)
    except PermissionError as e:
        return {
            "review_decision": "REJECT",
            "review_issues": [{
                "severity": "error",
                "type": "unsafe_sql",
                "detail": str(e),
                "suggestion": "仅允许单条只读 SELECT / WITH 查询",
            }],
            "error_category": _error_category_from_text(str(e)),
        }

    sql_upper = sql.upper()
    dangerous = re.search(
        r"\b(DROP\s+TABLE|DROP\s+DATABASE|DELETE\s+FROM|TRUNCATE\s+TABLE"
        r"|ALTER\s+TABLE|INSERT\s+INTO|UPDATE\s+\w+\s+SET|CREATE\s+TABLE)\b",
        sql_upper,
    )
    if dangerous:
        return {
            "review_decision": "REJECT",
            "review_issues": [{
                "severity": "error", "type": "dangerous_sql",
                "detail": f"危险操作: {dangerous.group(1)}",
                "suggestion": "仅允许 SELECT",
            }],
            "error_category": "other",
        }
    return {"review_decision": "APPROVE", "review_issues": [], "error_category": ""}


def route_after_direct_review(state: QueryState) -> Literal["run_sql", "compose_response_error"]:
    return "run_sql" if state.get("review_decision") == "APPROVE" else "compose_response_error"


def should_review(state: QueryState) -> Literal["review_sql", "run_sql"]:
    """Reviewer 可选：仅当配置 llm_reviewer_model 或显式启用时运行。"""
    from ..config import get_settings
    cfg = get_settings()
    if cfg.llm_reviewer_model:
        logger.info("route: reviewer enabled (model=%s)", cfg.llm_reviewer_model)
        return "review_sql"
    logger.info("route: reviewer disabled (no llm_reviewer_model configured)")
    return "run_sql"


# ── 构建图 ──

def create_graph() -> StateGraph:
    builder = StateGraph(QueryState)

    builder.add_node("set_defaults", set_defaults)
    builder.add_node("build_context", build_context_sync)
    builder.add_node("generate_sql", generate_sql)
    builder.add_node("review_sql", review_sql)
    builder.add_node("run_sql", run_sql)
    builder.add_node("interpret_result", interpret_result)
    builder.add_node("compose_response_success", compose_response_success)
    builder.add_node("compose_response_error", compose_response_error)
    builder.add_node("compose_response_rejected", compose_response_rejected)
    builder.add_node("parse_direct_sql", parse_direct_sql)
    builder.add_node("review_direct_sql", review_direct_sql)

    builder.set_entry_point("set_defaults")

    builder.add_conditional_edges("set_defaults", route_entry, {
        "run_sql_direct": "parse_direct_sql",
        "build_context": "build_context",
    })

    builder.add_edge("build_context", "generate_sql")

    # 生成后 → 可选审查
    builder.add_conditional_edges("generate_sql", should_review, {
        "review_sql": "review_sql",
        "run_sql": "run_sql",
    })

    builder.add_conditional_edges("review_sql", route_after_review, {
        "run_sql": "run_sql",
        "generate_sql": "generate_sql",
        "compose_response_rejected": "compose_response_rejected",
    })

    builder.add_conditional_edges("run_sql", route_after_exec, {
        "interpret_result": "interpret_result",
        "generate_sql": "generate_sql",
        "compose_response_error": "compose_response_error",
    })

    builder.add_edge("interpret_result", "compose_response_success")

    builder.add_edge("compose_response_success", END)
    builder.add_edge("compose_response_error", END)
    builder.add_edge("compose_response_rejected", END)

    builder.add_edge("parse_direct_sql", "review_direct_sql")
    builder.add_conditional_edges("review_direct_sql", route_after_direct_review, {
        "run_sql": "run_sql",
        "compose_response_error": "compose_response_error",
    })

    compiled = builder.compile()
    logger.info("LangGraph compiled (%d nodes)", len(compiled.nodes))
    return compiled


_graph: StateGraph | None = None


def get_graph() -> StateGraph:
    global _graph
    if _graph is None:
        _graph = create_graph()
    return _graph
