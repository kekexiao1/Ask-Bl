"""测试 SQL 执行器的安全校验与 LIMIT 注入逻辑。"""

import pytest

from app.database.executor import _inject_limit, _check_read_only_ast


# ── _inject_limit ────────────────────────────────────

def test_no_limit_appended():
    r = _inject_limit("SELECT * FROM users", 1000)
    assert r == "SELECT * FROM users LIMIT 1000"


def test_limit_under_max_kept():
    r = _inject_limit("SELECT * FROM users LIMIT 5", 1000)
    assert r == "SELECT * FROM users LIMIT 5"


def test_limit_equal_max_kept():
    r = _inject_limit("SELECT * FROM users LIMIT 1000", 1000)
    assert r == "SELECT * FROM users LIMIT 1000"


def test_limit_over_max_capped():
    r = _inject_limit("SELECT * FROM users LIMIT 2000", 1000)
    assert r == "SELECT * FROM users LIMIT 1000"


def test_limit_lowercase():
    r = _inject_limit("SELECT * FROM users limit 5", 1000)
    assert r == "SELECT * FROM users LIMIT 5"


def test_limit_with_offset_kept():
    r = _inject_limit("SELECT * FROM users LIMIT 5 OFFSET 10", 1000)
    assert r == "SELECT * FROM users LIMIT 5 OFFSET 10"


def test_limit_with_offset_capped():
    r = _inject_limit("SELECT * FROM users LIMIT 2000 OFFSET 10", 1000)
    assert r == "SELECT * FROM users LIMIT 1000 OFFSET 10"


def test_limit_comma_syntax_kept():
    r = _inject_limit("SELECT * FROM users LIMIT 5, 10", 1000)
    assert r == "SELECT * FROM users LIMIT 10 OFFSET 5"


def test_limit_comma_syntax_capped():
    r = _inject_limit("SELECT * FROM users LIMIT 5, 2000", 1000)
    assert r == "SELECT * FROM users LIMIT 1000 OFFSET 5"


def test_semicolon_stripped():
    r = _inject_limit("SELECT * FROM users;", 1000)
    assert r == "SELECT * FROM users LIMIT 1000"


def test_with_cte_no_limit():
    r = _inject_limit("WITH t AS (SELECT 1) SELECT * FROM t", 500)
    assert r == "WITH t AS (SELECT 1) SELECT * FROM t LIMIT 500"


def test_subquery_containing_limit_not_confused():
    r = _inject_limit("SELECT * FROM (SELECT id FROM t LIMIT 10) sub", 1000)
    assert r == "SELECT * FROM (SELECT id FROM t LIMIT 10) AS sub LIMIT 1000"


# ── _check_read_only_ast ────────────────────────────

def test_select_passes():
    _check_read_only_ast("SELECT * FROM users")


def test_with_cte_passes():
    _check_read_only_ast("WITH t AS (SELECT 1) SELECT * FROM t")


def test_leading_whitespace_ok():
    _check_read_only_ast("  SELECT * FROM users")


def test_trailing_semicolon_ok():
    _check_read_only_ast("SELECT * FROM users;")


@pytest.mark.parametrize("sql", [
    "DROP TABLE users",
    "INSERT INTO users VALUES (1)",
    "UPDATE users SET name='x'",
    "DELETE FROM users",
    "ALTER TABLE users ADD COLUMN x INT",
    "TRUNCATE TABLE users",
    "CREATE TABLE t (id INT)",
    "REPLACE INTO users VALUES (1, 'x')",
])
def test_ddl_dml_rejected(sql):
    with pytest.raises(PermissionError):
        _check_read_only_ast(sql)


def test_multi_statement_rejected():
    with pytest.raises(PermissionError):
        _check_read_only_ast("SELECT 1; DROP TABLE users")


def test_keyword_in_string_allowed():
    _check_read_only_ast("SELECT * FROM users WHERE name = 'DROP TABLE'")


def test_ast_limit_injection_with_offset():
    r = _inject_limit("SELECT * FROM users LIMIT 2000 OFFSET 10", 1000)
    assert r == "SELECT * FROM users LIMIT 1000 OFFSET 10"


def test_ast_limit_injection_with_comma_syntax():
    r = _inject_limit("SELECT * FROM users LIMIT 5, 2000", 1000)
    assert r == "SELECT * FROM users LIMIT 1000 OFFSET 5"


def test_ast_limit_injection_on_with_query():
    r = _inject_limit("WITH t AS (SELECT 1) SELECT * FROM t", 500)
    assert r == "WITH t AS (SELECT 1) SELECT * FROM t LIMIT 500"
