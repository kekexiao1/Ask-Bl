import re
from dataclasses import dataclass, field

_SQL_FENCE = re.compile(r"```sql\s*\n?(.*?)\n?```", re.DOTALL | re.IGNORECASE)
_ANALYSIS_FENCE = re.compile(r"```analysis\s*\n?(.*?)\n?```", re.DOTALL | re.IGNORECASE)
_PLAIN_FENCE = re.compile(r"```\s*\n?(.*?)\n?```", re.DOTALL)
_THINK_BLOCK = re.compile(r"<think>.*?</think>", re.DOTALL)
_SQL_LABEL = re.compile(r"^(?:SQL|sql|Sql)[:\s]*(.*)", re.DOTALL)
_ERROR_PREFIX = re.compile(r"\bERROR\s*[:：]\s*(.+)", re.DOTALL)


@dataclass
class LLMResponse:
    sql: str | None = None
    explanation: str | None = None
    error: str | None = None
    raw: str = field(default="", repr=False)


def _strip_think(text: str) -> str:
    return _THINK_BLOCK.sub("", text).strip()


def _strip_sql_comments(sql: str) -> str:
    sql = re.sub(r"--[^\n]*", "", sql)
    sql = re.sub(r"/\*.*?\*/", "", sql, flags=re.DOTALL)
    return sql.strip()


def _pick_last_text_block(parts: list[str]) -> str | None:
    for p in reversed(parts):
        p = p.strip()
        if p:
            return p
    return None


def _check_error_in(text: str) -> str | None:
    m = _ERROR_PREFIX.search(text)
    if m:
        return m.group(1).strip()
    return None


def parse_llm_response(raw: str) -> LLMResponse:
    # check for ERROR anywhere in the raw text first
    if err := _check_error_in(raw):
        return LLMResponse(error=err, raw=raw)

    cleaned = _strip_think(raw)

    sql_blocks = _SQL_FENCE.findall(cleaned)
    if sql_blocks:
        sql = sql_blocks[0].strip()
        analysis_blocks = _ANALYSIS_FENCE.findall(cleaned)
        explanation = analysis_blocks[0].strip() if analysis_blocks else None
    else:
        plain_blocks = _PLAIN_FENCE.findall(cleaned)
        if plain_blocks:
            sql = plain_blocks[0].strip()
            before_after = _PLAIN_FENCE.split(cleaned)
            explanation = _pick_last_text_block(before_after)
        elif m := _SQL_LABEL.match(cleaned):
            sql = m.group(1).strip()
            explanation = None
        else:
            sql = cleaned
            explanation = None

    if sql:
        sql = sql.strip().rstrip(";").strip()
    else:
        return LLMResponse(error="LLM 返回内容为空，无法提取 SQL", raw=raw)

    sql = _strip_sql_comments(sql)
    if not sql:
        return LLMResponse(error="生成的语句不是 SELECT 查询，已取消", raw=raw)

    if not sql.upper().startswith(("SELECT", "WITH")):
        return LLMResponse(error="生成的语句不是 SELECT 查询，已取消", raw=raw)

    return LLMResponse(sql=sql, explanation=explanation, raw=raw)


_SELECT_PATTERN = re.compile(r"^\s*(SELECT|WITH)\s", re.IGNORECASE)
_BLACKLIST_STMT = re.compile(
    r"\b(DROP|INSERT|UPDATE|DELETE|ALTER|TRUNCATE|EXEC|CREATE|REPLACE)\b",
    re.IGNORECASE,
)


def validate_sql_syntax(sql: str) -> bool:
    if not sql or not sql.strip():
        return False
    if not _SELECT_PATTERN.match(sql):
        return False
    if _BLACKLIST_STMT.search(sql):
        return False
    return True
