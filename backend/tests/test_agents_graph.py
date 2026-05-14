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


def test_no_classifier_in_graph():
    g = create_graph()
    node_names = list(g.nodes.keys())
    assert "classify_intent" not in node_names
    assert "plan_multi_step" not in node_names
    assert "analyze_error" not in node_names
