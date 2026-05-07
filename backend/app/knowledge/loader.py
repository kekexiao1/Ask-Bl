import csv
import re
from pathlib import Path

import yaml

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
        self.reload()

    def reload(self) -> None:
        with open(self._dict_path, encoding="utf-8") as f:
            raw = yaml.safe_load(f)
        self._dictionary = raw.get("metrics", []) if raw else []
        self._entities = raw.get("entities", []) if raw else []

        with open(self._few_shot_path, encoding="utf-8") as f:
            reader = csv.DictReader(f)
            self._few_shots = list(reader)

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

    def find_few_shots(self, query: str, top_k: int = 3) -> str:
        # TODO 考虑用向量数据库存few shot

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
        return "\n".join(lines)
