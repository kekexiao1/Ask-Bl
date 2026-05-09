"""测试 LLM 响应解析器 parse_llm_response 的各种边界。"""

from app.llm.parser import parse_llm_response, validate_sql_syntax


def test_extract_sql_from_sql_fence():
    r = parse_llm_response("```sql\nSELECT * FROM users\n```\n这是结果")
    assert r.sql == "SELECT * FROM users"
    assert r.explanation is None
    assert r.error is None


def test_extract_sql_with_analysis():
    raw = """```analysis
涉及表：users（1行=1个用户）
```
```sql
SELECT id, name FROM users
```"""
    r = parse_llm_response(raw)
    assert r.sql == "SELECT id, name FROM users"
    assert r.explanation is not None
    assert "users" in r.explanation


def test_extract_sql_from_plain_fence():
    r = parse_llm_response("```\nSELECT count(*) FROM orders\n```")
    assert r.sql == "SELECT count(*) FROM orders"


def test_extract_sql_from_label():
    r = parse_llm_response("SQL: SELECT id FROM products")
    assert r.sql == "SELECT id FROM products"


def test_no_fence_whole_text_as_sql():
    r = parse_llm_response("SELECT * FROM categories")
    assert r.sql == "SELECT * FROM categories"


def test_error_prefix():
    r = parse_llm_response("ERROR: 数据库中缺少相关字段")
    assert r.sql is None
    assert r.error == "数据库中缺少相关字段"


def test_error_with_chinese_colon():
    r = parse_llm_response("ERROR：找不到表 users")
    assert r.error == "找不到表 users"


def test_error_inside_sql_fence():
    r = parse_llm_response("```sql\nSELECT * FROM users\n```\nERROR: 表不存在")
    assert r.error == "表不存在"


def test_sql_comment_stripped():
    r = parse_llm_response("SELECT id, name FROM users -- 这是注释")
    assert r.sql == "SELECT id, name FROM users"


def test_multiline_comment_stripped():
    r = parse_llm_response("SELECT /*注释*/ id FROM users")
    assert r.sql == "SELECT  id FROM users"  # 注释移除后留空格


def test_think_block_stripped():
    r = parse_llm_response("<think>让我想想</think>```sql\nSELECT 1\n```")
    assert r.sql == "SELECT 1"


def test_empty_input():
    r = parse_llm_response("")
    assert r.error is not None


def test_only_comment():
    r = parse_llm_response("-- 这是一条注释")
    assert r.error is not None


def test_not_select_query():
    r = parse_llm_response("DROP TABLE users")
    assert r.error is not None


def test_with_cte():
    r = parse_llm_response("WITH cte AS (SELECT 1) SELECT * FROM cte")
    assert r.sql is not None
    assert r.sql.upper().startswith("WITH")


def test_semicolon_stripped():
    r = parse_llm_response("SELECT * FROM users;")
    assert r.sql == "SELECT * FROM users"
    assert not r.sql.endswith(";")


def test_case_insensitive_fence():
    r = parse_llm_response("```SQL\nSELECT 1\n```")
    assert r.sql == "SELECT 1"


def test_validate_sql_syntax():
    assert validate_sql_syntax("SELECT 1") is True
    assert validate_sql_syntax("WITH t AS (SELECT 1) SELECT * FROM t") is True
    assert validate_sql_syntax("DROP TABLE users") is False
    assert validate_sql_syntax("") is False
    assert validate_sql_syntax("   ") is False
    assert validate_sql_syntax("INSERT INTO t VALUES (1)") is False
