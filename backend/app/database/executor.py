import logging
import re
import time
from concurrent.futures import ThreadPoolExecutor, TimeoutError
from dataclasses import dataclass, field
from typing import Any

logger = logging.getLogger("askbi.executor")

from sqlalchemy import text

from ..config import Settings
from .engine import get_engine

_BLACKLIST = re.compile(
    r"\b(DROP|INSERT|UPDATE|DELETE|ALTER|TRUNCATE|EXEC|CREATE|REPLACE)\b",
    re.IGNORECASE,
)
_LIMIT_PATTERN = re.compile(r"\bLIMIT\s+\d+(\s*OFFSET\s+\d+)?", re.IGNORECASE)
_READ_ONLY_PATTERN = re.compile(r"^\s*(SELECT|WITH)\s", re.IGNORECASE)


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
    # 硬性约束：无论 SQL 中是否已有 LIMIT，都强制替换为系统限制
    sql = _LIMIT_PATTERN.sub("", sql.rstrip().rstrip(";"))
    return sql.rstrip() + f" LIMIT {max_rows}"


def _check_read_only(sql: str) -> None:
    if not _READ_ONLY_PATTERN.match(sql):
        raise PermissionError("只允许 SELECT 查询")


def _check_blacklist(sql: str) -> None:
    if _BLACKLIST.search(sql):
        raise PermissionError("SQL 包含不允许的关键词")


def _run_query(sql: str, config: Settings) -> QueryResult:
    engine = get_engine()
    logger.info("    executing: %s", sql[:200])
    with engine.connect() as conn:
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
        config = Settings()

    start = time.perf_counter()

    try:
        sql = _replace_placeholders(sql, time_range)
        sql = _inject_limit(sql, config.sql_max_rows)

        if config.sql_read_only:
            _check_read_only(sql)
        _check_blacklist(sql)

        with ThreadPoolExecutor(max_workers=1) as pool:
            future = pool.submit(_run_query, sql, config)
            result = future.result(timeout=config.sql_timeout_seconds)

        result.elapsed_seconds = round(time.perf_counter() - start, 3)
        return result

    except TimeoutError:
        elapsed = round(time.perf_counter() - start, 3)
        return QueryResult(
            success=False,
            elapsed_seconds=elapsed,
            error=f"查询超时（限制 {config.sql_timeout_seconds}s）",
        )
    except PermissionError as e:
        elapsed = round(time.perf_counter() - start, 3)
        return QueryResult(success=False, elapsed_seconds=elapsed, error=str(e))
    except ValueError as e:
        elapsed = round(time.perf_counter() - start, 3)
        return QueryResult(success=False, elapsed_seconds=elapsed, error=str(e))
    except Exception as e:
        elapsed = round(time.perf_counter() - start, 3)
        return QueryResult(
            success=False,
            elapsed_seconds=elapsed,
            error=f"SQL 执行错误: {e}",
        )
