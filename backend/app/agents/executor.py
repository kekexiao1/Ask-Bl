import logging

from ..database.executor import execute_sql as _exec_sql
from ..config import get_settings
from .error_classifier import categorize_sql_issue
from .state import QueryState

logger = logging.getLogger("askbi.agent.executor")


def run_sql(state: QueryState) -> dict:
    sql = state.get("generated_sql", "")
    time_range = state.get("time_range")
    config = get_settings()

    logger.info("executor running SQL (%d chars)", len(sql))

    result = _exec_sql(sql, time_range, config)

    if result.success:
        logger.info("executor SUCCESS: %d rows %.3fs", result.row_count, result.elapsed_seconds)
        return {
            "execution_success": True,
            "exec_result_columns": result.columns,
            "exec_result_rows": result.rows,
            "exec_result_row_count": result.row_count,
            "exec_result_elapsed": result.elapsed_seconds,
            "exec_error": "",
            "messages": [{
                "type": "step", "current": 4, "total": 0,
                "message": f"SQL 执行成功，返回 {result.row_count} 行",
            }],
        }

    logger.warning("executor FAILED: %s", result.error)
    attempt = state.get("exec_attempt", 0) + 1
    error_text = result.error or "未知错误"
    error_category = categorize_sql_issue(error_text)
    return {
        "execution_success": False,
        "exec_error": error_text,
        "error_fix_suggestion": error_text,
        "error_category": error_category,
        "exec_attempt": attempt,
        "exec_result_elapsed": result.elapsed_seconds,
        "messages": [{
            "type": "step", "current": 4, "total": 0,
            "message": f"SQL 执行失败: {error_text[:80]}, 正在修复...",
        }],
    }
