import logging
import re
import time
from dataclasses import dataclass, field
from typing import Any

logger = logging.getLogger("askbi.executor")

from sqlalchemy import text

from ..config import Settings, get_settings
from .engine import get_engine

_BLACKLIST = re.compile(
    r"\b(DROP|INSERT|UPDATE|DELETE|ALTER|TRUNCATE|EXEC|CREATE|REPLACE)\b",
    re.IGNORECASE,
)
# 捕获 LIMIT n / LIMIT n OFFSET m / LIMIT m, n
_LIMIT_PARSE = re.compile(
    r"\bLIMIT\s+(\d+)(?:\s*,\s*(\d+))?(?:\s+OFFSET\s+(\d+))?",
    re.IGNORECASE,
)
_READ_ONLY_PATTERN = re.compile(r"^\s*(SELECT|WITH)\s", re.IGNORECASE)


_MAX_EXECUTION_TIME_ERROR = re.compile(
    r"maximum statement execution time|query execution was interrupted",
    re.IGNORECASE,
)


@dataclass
class TimeRange:
    start_date: str
    end_date: str


@dataclass
class QueryResult:
    success: bool = True
    columns: list[str] = field(default_factory=list)
    rows: list[dict[str, Any]] = field(default_factory=list)
    row_count: int = 0
    elapsed_seconds: float = 0.0
    error: str | None = None


def _replace_placeholders(sql: str, time_range: TimeRange | None) -> str:
    if time_range is None:
        if "{start_date}" in sql or "{end_date}" in sql:
            raise ValueError("SQL contains date placeholders but no time_range provided")
        return sql
    updated = sql.replace("{start_date}", f"'{time_range.start_date}'").replace(
        "{end_date}", f"'{time_range.end_date}'"
    )
    return updated


def _inject_limit(sql: str, max_rows: int) -> str:
    m = _LIMIT_PARSE.search(sql)
    if m:
        limit_val = int(m.group(2) if m.group(2) else m.group(1))
        if limit_val <= max_rows:
            return sql
        prefix = sql[: m.start()]
        suffix = sql[m.end() :]
        if m.group(2):
            return f"{prefix}LIMIT {m.group(1)}, {max_rows}{suffix}"
        if m.group(3):
            return f"{prefix}LIMIT {max_rows} OFFSET {m.group(3)}{suffix}"
        return f"{prefix}LIMIT {max_rows}{suffix}"
    return sql.rstrip().rstrip(";") + f" LIMIT {max_rows}"


def _check_read_only(sql: str) -> None:
    if not _READ_ONLY_PATTERN.match(sql):
        raise PermissionError("只允许 SELECT 查询")


# 去掉字符串字面量和反引号标识符后检查黑名单
# 覆盖：转义引号 \'、SQL 标准 ''、反引号标识符
_STR_LITERAL = re.compile(
    r"""'(?:[^'\\]|\\.|'')*'|"(?:[^"\\]|\\.|"")*"|`(?:[^`\\]|\\.|``)*`""",
    re.DOTALL,
)


def _check_blacklist(sql: str) -> None:
    stripped = _STR_LITERAL.sub("", sql)
    if _BLACKLIST.search(stripped):
        raise PermissionError("SQL 包含不允许的关键词")


def _run_query(sql: str, config: Settings) -> QueryResult:
    engine = get_engine()
    logger.info("    executing: %s", sql[:200])
    with engine.connect() as conn:
        timeout_ms = config.sql_timeout_seconds * 1000
        conn.execute(text(f"SET SESSION MAX_EXECUTION_TIME = {timeout_ms}"))
        result = conn.execute(text(sql))
        columns = list(result.keys())
        rows = [dict(row._mapping) for row in result.fetchmany(config.sql_max_rows)]
    logger.info("    fetched %d rows, %d cols", len(rows), len(columns))
    return QueryResult(columns=columns, rows=rows, row_count=len(rows))


def execute_sql(
    sql: str,
    time_range: TimeRange | None = None,
    config: Settings | None = None,
) -> QueryResult:
    if config is None:
        config = get_settings()

    start = time.perf_counter()

    try:
        sql = _replace_placeholders(sql, time_range)
        sql = _inject_limit(sql, config.sql_max_rows)

        if config.sql_read_only:
            _check_read_only(sql)
        _check_blacklist(sql)

        result = _run_query(sql, config)

        result.elapsed_seconds = round(time.perf_counter() - start, 3)
        return result

    except PermissionError as e:
        elapsed = round(time.perf_counter() - start, 3)
        return QueryResult(success=False, elapsed_seconds=elapsed, error=str(e))
    except ValueError as e:
        elapsed = round(time.perf_counter() - start, 3)
        return QueryResult(success=False, elapsed_seconds=elapsed, error=str(e))
    except Exception as e:
        elapsed = round(time.perf_counter() - start, 3)
        err_str = str(e)
        if _MAX_EXECUTION_TIME_ERROR.search(err_str):
            error = f"查询超时（限制 {config.sql_timeout_seconds}s）"
        else:
            error = f"SQL 执行错误: {e}"
        return QueryResult(success=False, elapsed_seconds=elapsed, error=error)
