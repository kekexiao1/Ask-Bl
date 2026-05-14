import json
import logging

from ..config import Settings, get_settings
from ..llm.client import LLMClient, LLMException
from .json_utils import extract_json
from .prompts import REVIEWER_SYSTEM
from .state import QueryState

logger = logging.getLogger("askbi.agent.reviewer")


def _get_reviewer_config() -> Settings:
    cfg = get_settings()
    if cfg.llm_reviewer_model:
        return Settings(
            llm_model=cfg.llm_reviewer_model,
            llm_api_key=cfg.llm_api_key,
            llm_api_base=cfg.llm_api_base,
            llm_temperature=cfg.llm_temperature,
        )
    return cfg


def review_sql(state: QueryState) -> dict:
    sql = state.get("generated_sql", "")
    if not sql:
        return {
            "review_decision": "REJECT",
            "review_issues": [{
                "severity": "error", "type": "empty_sql",
                "detail": "SQL 为空",
                "suggestion": "请重新生成",
            }],
            "messages": [],
        }

    config = _get_reviewer_config()
    client = LLMClient(config)

    system = REVIEWER_SYSTEM.format(
        schema_text=state.get("schema_text", "")[:3000],
        user_query=state.get("clean_query", "") or state.get("user_query", ""),
        sql=sql,
    )

    logger.info("reviewing SQL (%d chars)", len(sql))

    try:
        raw = client.generate([
            {"role": "system", "content": system},
            {"role": "user", "content": f"请审查以上 SQL，输出 JSON 格式的审查结果。"},
        ])
        parsed = extract_json(raw)
    except (LLMException, ValueError, json.JSONDecodeError) as e:
        logger.warning("reviewer failed: %s, approve by default", e)
        return {
            "review_decision": "APPROVE",
            "review_issues": [],
            "messages": [],
        }

    decision = parsed.get("decision", "APPROVE").upper()
    issues = parsed.get("issues", [])

    error_count = sum(1 for i in issues if i.get("severity") == "error")
    logger.info("review decision=%s errors=%d warnings=%d",
                decision, error_count, len(issues) - error_count)

    msg = []
    if decision == "REJECT":
        issue_text = "; ".join(
            f"{i.get('detail','')}" for i in issues if i.get("severity") == "error"
        )[:200]
        msg = [{
            "type": "step", "current": 3, "total": 0,
            "message": f"SQL 审查未通过，正在修复：{issue_text}",
        }]
    elif decision == "WARN":
        msg = [{"type": "step", "current": 3, "total": 0,
                "message": "SQL 审查通过（有警告）"}]

    return {
        "review_decision": decision,
        "review_issues": issues,
        "messages": msg,
    }
