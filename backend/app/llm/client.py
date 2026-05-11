import logging

from openai import APIError, OpenAI, RateLimitError

from ..config import Settings, get_settings
from .prompts import build_system_prompt, build_user_prompt, build_multiturn_system_prompt

logger = logging.getLogger("askbi.llm")


class LLMException(Exception):
    pass


class LLMClient:
    def __init__(self, config: Settings | None = None) -> None:
        cfg = config or get_settings()
        self._model = cfg.llm_model
        self._temperature = cfg.llm_temperature
        self._client = OpenAI(
            api_key=cfg.llm_api_key,
            base_url=cfg.llm_api_base,
        )

    def generate(self, messages: list[dict]) -> str:
        for attempt in range(2):
            try:
                logger.info("    LLM call model=%s attempt=%d len=%d", self._model, attempt + 1, sum(len(m.get("content","")) for m in messages))
                resp = self._client.chat.completions.create(
                    model=self._model,
                    messages=messages,
                    temperature=self._temperature,
                    timeout=90,
                )
                content = resp.choices[0].message.content
                if content is None:
                    raise LLMException("LLM 返回内容为空")
                logger.info("    LLM response (%d chars): %s", len(content), content[:100].replace("\n"," "))
                return content
            except RateLimitError:
                if attempt == 1:
                    raise LLMException("LLM API 调用频率超限，请稍后重试")
            except APIError as e:
                if attempt == 1:
                    raise LLMException(f"LLM API 调用失败: {e}")
            except LLMException:
                raise

    def generate_sql(
        self,
        user_query: str,
        schema_text: str,
        few_shot_text: str = "",
        definitions_text: str = "",
        time_desc: str | None = None,
    ) -> str:
        system = build_system_prompt(schema_text, few_shot_text, definitions_text)
        user = build_user_prompt(user_query, time_desc)
        messages = [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ]
        return self.generate(messages)

    def generate_sql_multiturn(
        self,
        user_query: str,
        schema_text: str,
        conversation_history: list[dict],
        few_shot_text: str = "",
        definitions_text: str = "",
        time_desc: str | None = None,
    ) -> str:
        """多轮对话版：在 system prompt 中注入完整对话历史，让 LLM 理解追问上下文。"""
        system = build_multiturn_system_prompt(
            schema_text=schema_text,
            conversation_history=conversation_history,
            few_shot_text=few_shot_text,
            definitions_text=definitions_text,
        )
        user = build_user_prompt(user_query, time_desc)
        messages = [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ]
        logger.info("    multiturn history=%d turns total_msg_len=%d",
                    len(conversation_history) // 2,
                    sum(len(m.get("content", "")) for m in messages))
        return self.generate(messages)
