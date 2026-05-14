import logging
import re

from ..config import get_settings
from ..llm.client import LLMClient, LLMException
from ..llm.parser import parse_llm_response
from .prompts import GENERATOR_SYSTEM
from .state import QueryState

logger = logging.getLogger("askbi.agent.generator")


def _format_feedback(issues: list[dict]) -> str:
    if not issues:
        return ""
    lines = ["\n=== 上次审查反馈 ===\n以下问题需要修复："]
    for i, iss in enumerate(issues, 1):
        severity = "错误" if iss.get("severity") == "error" else "警告"
        lines.append(f"{i}. [{severity}] {iss.get('detail','')} → {iss.get('suggestion','')}")
    return "\n".join(lines)


def _format_few_shot(few_shot_text: str) -> str:
    if not few_shot_text:
        return ""
    return f"\n{few_shot_text}"


def generate_sql(state: QueryState) -> dict:
    config = get_settings()
    client = LLMClient(config)

    system = GENERATOR_SYSTEM.format(
        schema_text=state.get("schema_text", ""),
        few_shot_text=_format_few_shot(state.get("few_shot_text", "")),
        definitions_text=state.get("definitions_text", ""),
        entity_mappings=state.get("entity_mappings", ""),
    )

    feedback = _format_feedback(state.get("review_issues", []))
    error_hint = state.get("error_fix_suggestion", "")

    extra = ""
    if feedback:
        extra += feedback
    if error_hint:
        extra += f"\n\n=== 上次执行错误修复建议 ===\n{error_hint}"

    clean_query = state.get("clean_query", "") or state.get("user_query", "")
    time_range = state.get("time_range")
    time_desc = time_range.description if time_range else None

    user_parts = []
    if time_desc:
        user_parts.append(f"【时间范围（已解析，禁止重算）】\n{time_desc}\n请使用 {{start_date}} 和 {{end_date}}，禁止日期函数。")
    user_parts.append(f"用户问题：{clean_query}")
    if extra:
        user_parts.append(extra)
    user_msg = "\n\n".join(user_parts)

    attempt = state.get("gen_attempt", 0) + 1
    logger.info("generating SQL attempt=%d query=%s", attempt, clean_query[:80])

    try:
        raw = client.generate([
            {"role": "system", "content": system},
            {"role": "user", "content": user_msg},
        ])
        parsed = parse_llm_response(raw)
    except LLMException as e:
        return {
            "generated_sql": "",
            "sql_explanation": str(e),
            "gen_attempt": attempt,
            "messages": [{"type": "error", "message": f"LLM 调用失败: {e}"}],
        }

    if parsed.error:
        logger.warning("generator returned error: %s", parsed.error)
        return {
            "generated_sql": "",
            "sql_explanation": parsed.error,
            "gen_attempt": attempt,
            "messages": [{"type": "error", "message": parsed.error}],
        }

    logger.info("generated SQL (%d chars): %s", len(parsed.sql or ""),
                (parsed.sql or "")[:100])

    return {
        "generated_sql": parsed.sql or "",
        "sql_explanation": parsed.explanation or "",
        "gen_attempt": attempt,
        "messages": [{
            "type": "step", "current": 3, "total": 0,
            "message": "AI 正在生成 SQL...",
        }],
    }
