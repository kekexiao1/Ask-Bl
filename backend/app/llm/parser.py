import re
from dataclasses import dataclass, field

_FENCED_BLOCK = re.compile(
    r"```(?:sql)?\s*\n?(.*?)\n?```", re.DOTALL | re.IGNORECASE
)
_THINK_BLOCK = re.compile(r"<think>.*?</think>", re.DOTALL)
_SQL_LABEL = re.compile(r"^(?:SQL|sql|Sql)[:\s]*(.*)", re.DOTALL)
_ERROR_PREFIX = re.compile(r"^\s*ERROR\s*[:：]\s*(.+)", re.DOTALL)


@dataclass
class LLMResponse:
    sql: str | None = None
    explanation: str | None = None
    error: str | None = None
    raw: str = field(default="", repr=False)


def _strip_think(text: str) -> str:
    return _THINK_BLOCK.sub("", text).strip()


def _pick_last_text_block(parts: list[str]) -> str | None:
    for p in reversed(parts):
        p = p.strip()
        if p:
            return p
    return None


def parse_llm_response(raw: str) -> LLMResponse:
    cleaned = _strip_think(raw)

    fenced = _FENCED_BLOCK.findall(cleaned)
    if fenced:
        sql = fenced[0].strip()
        before_after = _FENCED_BLOCK.split(cleaned)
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

    if m := _ERROR_PREFIX.match(sql or ""):
        return LLMResponse(error=m.group(1).strip(), raw=raw)

    if sql and not sql.upper().startswith(("SELECT", "WITH")):
        return LLMResponse(error=f"生成的语句不是 SELECT 查询: {sql[:100]}", raw=raw)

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
