import sys
sys.path.insert(0, "D:/python/agents/AskBI/backend")

from app.agents.graph import create_graph, get_graph
from app.agents.state import QueryState


def test_graph_compiles():
    g = create_graph()
    assert g is not None
    node_names = list(g.nodes.keys())
    assert "set_defaults" in node_names
    assert "build_context" in node_names
    assert "generate_sql" in node_names
    assert "review_sql" in node_names
    assert "run_sql" in node_names
    assert "interpret_result" in node_names
    assert "compose_response_success" in node_names
    assert "compose_response_error" in node_names


def test_graph_singleton():
    g1 = get_graph()
    g2 = get_graph()
    assert g1 is g2


def test_routing_direct_sql():
    from app.agents.graph import _is_direct_sql
    assert _is_direct_sql("SELECT * FROM users")
    assert _is_direct_sql("  SELECT 1  ")
    assert _is_direct_sql("WITH cte AS (SELECT 1)")
    assert not _is_direct_sql("查询销售额最高的产品")
    assert not _is_direct_sql("")
    assert not _is_direct_sql("   ")


def test_routing_entry():
    from app.agents.graph import route_entry
    assert route_entry({"user_query": "SELECT * FROM users", "messages": []}) == "run_sql_direct"
    assert route_entry({"user_query": "查询销售额", "messages": []}) == "build_context"


def test_defaults():
    from app.agents.graph import set_defaults
    result = set_defaults({})
    assert result["gen_attempt"] == 0
    assert result["max_gen_attempts"] == 2
    assert result["exec_attempt"] == 0
    assert result["max_exec_attempts"] == 2
    assert result["messages"] == []
    assert result["error_category"] == ""


def test_no_classifier_in_graph():
    g = create_graph()
    node_names = list(g.nodes.keys())
    assert "classify_intent" not in node_names
    assert "plan_multi_step" not in node_names
    assert "analyze_error" not in node_names


def test_direct_sql_review_rejects_non_select():
    from app.agents.graph import review_direct_sql

    result = review_direct_sql({"generated_sql": "DROP TABLE users"})
    assert result["review_decision"] == "REJECT"
    assert result["review_issues"]
    assert result["review_issues"][0]["type"] in {"unsafe_sql", "dangerous_sql"}


def test_reviewer_failure_is_fail_closed(monkeypatch):
    from app.agents import reviewer as reviewer_mod

    class DummyClient:
        def __init__(self, _config):
            pass

        def generate(self, _messages):
            raise RuntimeError("boom")

    monkeypatch.setattr(reviewer_mod, "LLMClient", DummyClient)

    result = reviewer_mod.review_sql({
        "generated_sql": "SELECT 1",
        "schema_text": "",
        "clean_query": "query",
        "user_query": "query",
    })
    assert result["review_decision"] == "REJECT"
    assert result["review_issues"][0]["type"] == "reviewer_failure"


def test_error_category_classification():
    from app.agents.error_classifier import categorize_sql_issue

    assert categorize_sql_issue("Unknown column dept_name") == "field"
    assert categorize_sql_issue("DATE_SUB is not allowed") == "time"
    assert categorize_sql_issue("missing join condition") == "join"
    assert categorize_sql_issue("COUNT DISTINCT is required") == "aggregation"
