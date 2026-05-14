import json
import re

_JSON_BLOCK = re.compile(r"```(?:json)?\s*\n?(.*?)\n?```", re.DOTALL | re.IGNORECASE)
_TRAILING_COMMA = re.compile(r",(\s*[}\]])")
_SINGLE_QUOTE_KEY = re.compile(r"'([^']*)'(\s*):")
_PAREN_JSON = re.compile(r"```json\s*\n?(.*?)\n?```", re.DOTALL | re.IGNORECASE)


def extract_json(text: str) -> dict:
    """从 LLM 响应中鲁棒提取 JSON。依次尝试：

    1. ```json 代码块
    2. ``` 普通代码块
    3. 裸 JSON 对象（匹配第一个 { ... } 对）
    """
    # 优先匹配 ```json
    m = _PAREN_JSON.search(text)
    if m:
        return _safe_loads(m.group(1).strip())

    # 其次 ``` 普通块
    m = _JSON_BLOCK.search(text)
    if m:
        return _safe_loads(m.group(1).strip())

    # 兜底：在文本中搜索 JSON 对象
    brace_start = text.find("{")
    if brace_start == -1:
        raise ValueError(f"响应中未找到 JSON 对象")

    depth = 0
    in_string = False
    escape = False
    for i in range(brace_start, len(text)):
        ch = text[i]
        if escape:
            escape = False
            continue
        if ch == "\\":
            escape = True
            continue
        if ch == '"':
            in_string = not in_string
            continue
        if in_string:
            continue
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                candidate = text[brace_start : i + 1]
                return _safe_loads(candidate)

    raise ValueError("JSON 对象未闭合")


def _safe_loads(raw: str) -> dict:
    """容错解析 JSON，处理 LLM 常见输出瑕疵。"""
    # 1. 移除技术
    raw = raw.strip()
    # 2. 移除尾随逗号（{... ,} 或 [... ,]）
    raw = _TRAILING_COMMA.sub(r"\1", raw)
    # 3. 尝试直接解析
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        pass
    # 4. 修复单引号 key（{'key': val} → {"key": val）
    raw = _SINGLE_QUOTE_KEY.sub(r'"\1"\2:', raw)
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        pass
    raise
