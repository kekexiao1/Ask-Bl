import asyncio
import logging

from ..database.schema import get_schema_text
from ..knowledge.loader import KnowledgeLoader
from ..llm.time_parser import parse_time_range, strip_time_phrases
from .state import QueryState

logger = logging.getLogger("askbi.agent.context")


async def _get_schema() -> str:
    return get_schema_text()


async def _get_knowledge(query: str) -> tuple[str, str, str]:
    loader = KnowledgeLoader.get_instance()
    loop = asyncio.get_event_loop()
    few_shot = await loop.run_in_executor(None, loader.find_few_shots, query)
    definitions = await loop.run_in_executor(None, loader.find_definitions, query)
    return few_shot, definitions, ""


def build_context_sync(state: QueryState) -> dict:
    """同步版 ContextBuilder，用于 LangGraph 同步图。"""
    query = state.get("user_query", "")
    logger.info("building context for: %s", query[:80])

    schema_text = get_schema_text()
    if not schema_text:
        return {"messages": [{"type": "error", "message": "无法获取数据库 Schema"}]}

    time_range = parse_time_range(query)
    clean_query = strip_time_phrases(query) if time_range else query

    loader = KnowledgeLoader.get_instance()
    few_shot_text = loader.find_few_shots(query)
    definitions_text = loader.find_definitions(query)

    logger.info("context ready: schema=%dchars time=%s few_shot=%dchars defs=%dchars",
                len(schema_text),
                time_range.description if time_range else "None",
                len(few_shot_text), len(definitions_text))

    return {
        "schema_text": schema_text,
        "time_range": time_range,
        "clean_query": clean_query,
        "few_shot_text": few_shot_text,
        "definitions_text": definitions_text,
        "messages": [{
            "type": "step", "current": 2, "total": 0,
            "message": "正在加载 Schema & 知识库...",
        }],
    }


async def build_context(state: QueryState) -> dict:
    """异步 ContextBuilder，并行拉取 Schema + 知识库。"""
    query = state.get("user_query", "")

    schema, (few_shot, definitions, _) = await asyncio.gather(
        _get_schema(),
        _get_knowledge(query),
    )

    if not schema:
        return {"messages": [{"type": "error", "message": "无法获取数据库 Schema"}]}

    time_range = parse_time_range(query)
    clean_query = strip_time_phrases(query) if time_range else query

    logger.info("context ready: schema=%dchars time=%s",
                len(schema), time_range.description if time_range else "None")

    return {
        "schema_text": schema,
        "time_range": time_range,
        "clean_query": clean_query,
        "few_shot_text": few_shot,
        "definitions_text": definitions,
        "messages": [{
            "type": "step", "current": 2, "total": 0,
            "message": "正在加载 Schema & 知识库...",
        }],
    }
