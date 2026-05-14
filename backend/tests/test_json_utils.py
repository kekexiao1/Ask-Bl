import sys
sys.path.insert(0, "D:/python/agents/AskBI/backend")

from app.agents.json_utils import extract_json

# Test 1: json fence
r = extract_json('```json\n{"a": 1}\n```')
assert r == {"a": 1}, f"Failed fence: {r}"

# Test 2: bare json
r = extract_json('答案是 {"a": 1}')
assert r == {"a": 1}, f"Failed bare: {r}"

# Test 3: trailing comma
r = extract_json('{"a": 1,}')
assert r == {"a": 1}, f"Failed trailing comma: {r}"

# Test 4: plain fence
r = extract_json('```\n{"a": 1}\n```')
assert r == {"a": 1}, f"Failed plain fence: {r}"

# Test 5: complex nested
r = extract_json('```json\n{"steps": [{"index": 1, "name": "test"}], "count": 3}\n```')
assert r["count"] == 3, f"Failed complex: {r}"

# Test 6: graph still works
from app.agents.graph import create_graph
g = create_graph()
assert g is not None

# Test 7: all active agents import
from app.agents.generator import generate_sql
from app.agents.reviewer import review_sql
from app.agents.interpreter import interpret_result
from app.agents.executor import run_sql
from app.agents.context import build_context_sync

print("All tests passed!")
