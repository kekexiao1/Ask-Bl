import csv
import logging
import re
import threading
from pathlib import Path

import yaml

logger = logging.getLogger("askbi.knowledge")

_KNOWLEDGE_DIR = Path(__file__).resolve().parent
_DEFAULT_DICT = _KNOWLEDGE_DIR / "data_dictionary.yaml"
_DEFAULT_FEW_SHOT = _KNOWLEDGE_DIR / "few_shot_library.csv"
_SIMILARITY_THRESHOLD = 0.1


def _tokenize(text: str) -> set[str]:
    text = text.lower()
    tokens: set[str] = set()
    tokens.update(re.findall(r"[a-z0-9]+", text))
    for seq in re.findall(r"[\u4e00-\u9fff]+", text):
        for ch in seq:
            tokens.add(ch)
        if len(seq) >= 2:
            for i in range(len(seq) - 1):
                tokens.add(seq[i : i + 2])
    return tokens


def _jaccard(a: set[str], b: set[str]) -> float:
    union = a | b
    if not union:
        return 0.0
    return len(a & b) / len(union)


class KnowledgeLoader:
    _instance: "KnowledgeLoader | None" = None
    _lock = threading.Lock()

    @classmethod
    def get_instance(cls) -> "KnowledgeLoader":
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = cls()
        return cls._instance

    def __init__(
        self,
        dict_path: str | Path | None = None,
        few_shot_path: str | Path | None = None,
    ) -> None:
        self._dict_path = Path(dict_path or _DEFAULT_DICT)
        self._few_shot_path = Path(few_shot_path or _DEFAULT_FEW_SHOT)
        self._dictionary: list[dict] = []
        self._entities: list[dict] = []
        self._few_shots: list[dict] = []
        self._vector_index = None
        self.reload()

    def reload(self) -> None:
        with open(self._dict_path, encoding="utf-8") as f:
            raw = yaml.safe_load(f)
        self._dictionary = raw.get("metrics", []) if raw else []
        self._entities = raw.get("entities", []) if raw else []

        with open(self._few_shot_path, encoding="utf-8") as f:
            reader = csv.DictReader(f)
            self._few_shots = list(reader)

    def init_vector_index(self) -> None:
        with self._lock:
            if self._vector_index is not None:
                return
            self.reload()
            from .embedding_index import FewShotVectorIndex

            try:
                idx = FewShotVectorIndex()
                if self._few_shots:
                    idx.build_index(self._few_shots)
                self._vector_index = idx
                logger.info("向量索引就绪: shots=%d", len(self._few_shots))
            except Exception as e:
                logger.warning("向量索引初始化失败，回退到 Jaccard 匹配: %s", e)

    def find_definitions(self, query: str) -> str:
        if not self._dictionary and not self._entities:
            return ""
        q_tokens = _tokenize(query)
        lines: list[str] = []

        # 指标定义匹配
        for m in self._dictionary:
            kw_tokens = _tokenize(" ".join(m.get("keywords", [])))
            if q_tokens & kw_tokens:
                lines.append(f"- {m['name']}：{m['definition']}")

        for entity in self._entities:
            table = entity["table"]
            name_col = entity["name_column"]
            id_col = entity["id_column"]
            for val in entity.get("values", []):
                val_tokens = _tokenize(val["name"])
                if q_tokens & val_tokens:
                    lines.append(
                        f"- 实体映射：{table}.{name_col}「{val['name']}」→ {table}.{id_col}={val['id']}"
                    )

        if not lines:
            return ""
        return "相关指标定义：\n" + "\n".join(lines)

    def resolve_entities(self, sql: str) -> str:
        """将 SQL 中形如 name_col='实体名' 的条件替换为 id_col=数值。

        例如 dept_name='华东销售大区' → departments.id=6，
             d.dept_name = '华东销售大区' → d.id = 6。
        """
        if not self._entities or not sql:
            return sql
        for entity in self._entities:
            name_col = entity["name_column"]
            id_col = entity["id_column"]
            tbl = entity["table"]
            for val in entity.get("values", []):
                name = val["name"]
                eid = val["id"]
                pat = re.compile(
                    rf"([\w.]+\.)?{re.escape(name_col)}\s*=\s*'{re.escape(name)}'",
                    re.IGNORECASE,
                )
                sql = pat.sub(
                    lambda m: f"{m.group(1) or tbl + '.'}{id_col} = {eid}",
                    sql,
                )
        return sql

    def find_few_shots(self, query: str, top_k: int = 5) -> str:
        
        if self._vector_index is None:
            self.init_vector_index()
        # ── 优先使用向量检索 ──
        if self._vector_index is not None:
            try:
                row_ids = self._vector_index.search(query, top_k)
                lines = ["参考示例："]
                for rid in row_ids:
                    if rid < len(self._few_shots):
                        fs = self._few_shots[rid]
                        lines.append(f"# 问题：「{fs['question']}」")
                        lines.append(f"# 对应 SQL：{fs['sql']}")
                        lines.append("")
                if len(lines) > 1:
                    result = "\n".join(lines)
                    logger.info("向量检索命中 %d 条:\n%s", len(row_ids), result)
                    return result
                logger.info("向量检索未命中，回退到 Jaccard")
            except Exception as e:
                logger.warning("向量检索失败，回退到 Jaccard: %s", e)

        # ── fallback: Jaccard 关键词匹配 ──
        if not self._few_shots:
            return ""
        q_tokens = _tokenize(query)
        scored: list[tuple[float, dict]] = []
        for fs in self._few_shots:
            fs_tokens = _tokenize(fs.get("question", ""))
            sim = _jaccard(q_tokens, fs_tokens)
            if sim >= _SIMILARITY_THRESHOLD:
                scored.append((sim, fs))
        scored.sort(key=lambda x: x[0], reverse=True)
        best = scored[:top_k]
        if not best:
            return ""
        lines = ["参考示例："]
        for _, fs in best:
            lines.append(f"# 问题：「{fs['question']}」")
            lines.append(f"# 对应 SQL：{fs['sql']}")
            lines.append("")
        result = "\n".join(lines)
        logger.info("Jaccard 命中 %d 条:\n%s", len(best), result)
        return result
