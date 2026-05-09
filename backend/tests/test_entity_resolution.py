"""测试实体映射自动替换。"""

from app.knowledge.loader import KnowledgeLoader

kl = KnowledgeLoader()


def test_with_alias():
    sql = "SELECT COUNT(*) FROM users u WHERE u.dept_name = '华东销售大区'"
    result = kl.resolve_entities(sql)
    assert "u.id = 6" in result, f"Expected u.id=6 in: {result}"


def test_without_alias():
    sql = "SELECT COUNT(*) FROM users WHERE dept_name = '华东销售大区'"
    result = kl.resolve_entities(sql)
    assert "departments.id = 6" in result, f"Expected departments.id=6 in: {result}"


def test_no_entity_unchanged():
    sql = "SELECT * FROM users WHERE age > 18"
    assert kl.resolve_entities(sql) == sql


def test_multiple_entities():
    sql = ("SELECT d.dept_name, COUNT(u.id) FROM departments d JOIN users u ON d.id = u.dept_id "
           "WHERE d.dept_name = '华东销售大区' OR d.dept_name = '华南销售大区'")
    result = kl.resolve_entities(sql)
    assert "d.id = 6" in result, f"Missing d.id=6 in: {result}"
    assert "d.id = 7" in result, f"Missing d.id=7 in: {result}"


def test_entity_value_not_found():
    sql = "SELECT * FROM users WHERE name = '张三'"
    assert kl.resolve_entities(sql) == sql


def test_in_sql_not_in_value():
    sql = "SELECT dept_name FROM departments WHERE id = 6"
    assert kl.resolve_entities(sql) == sql


def test_combined_with_placeholders():
    sql = ("SELECT u.username, SUM(o.pay_amount) AS total "
           "FROM users u JOIN orders o ON u.id = o.user_id "
           "WHERE o.pay_time >= {start_date} AND o.pay_time < {end_date} "
           "AND u.dept_name = '华东销售大区' "
           "GROUP BY u.username")
    result = kl.resolve_entities(sql)
    assert "u.dept_name = '华东销售大区'" not in result
    assert "u.id = 6" in result
    assert "{start_date}" in result and "{end_date}" in result  # 不应干扰占位符
