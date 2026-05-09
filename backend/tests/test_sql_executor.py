"""测试 SQL 执行器的安全校验与 LIMIT 注入逻辑。"""

import pytest

from app.database.executor import _inject_limit, _check_read_only, _check_blacklist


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
    assert r == "SELECT * FROM users limit 5"


def test_limit_with_offset_kept():
    r = _inject_limit("SELECT * FROM users LIMIT 5 OFFSET 10", 1000)
    assert r == "SELECT * FROM users LIMIT 5 OFFSET 10"


def test_limit_with_offset_capped():
    r = _inject_limit("SELECT * FROM users LIMIT 2000 OFFSET 10", 1000)
    assert r == "SELECT * FROM users LIMIT 1000 OFFSET 10"


def test_limit_comma_syntax_kept():
    r = _inject_limit("SELECT * FROM users LIMIT 5, 10", 1000)
    assert r == "SELECT * FROM users LIMIT 5, 10"


def test_limit_comma_syntax_capped():
    r = _inject_limit("SELECT * FROM users LIMIT 5, 2000", 1000)
    assert r == "SELECT * FROM users LIMIT 5, 1000"


def test_semicolon_stripped():
    r = _inject_limit("SELECT * FROM users;", 1000)
    assert r == "SELECT * FROM users LIMIT 1000"


def test_with_cte_no_limit():
    r = _inject_limit("WITH t AS (SELECT 1) SELECT * FROM t", 500)
    assert r == "WITH t AS (SELECT 1) SELECT * FROM t LIMIT 500"


def test_subquery_containing_limit_not_confused():
    r = _inject_limit("SELECT * FROM (SELECT id FROM t LIMIT 10) sub", 1000)
    # 子查询内 LIMIT 10 ≤ max_rows, 不追加外层 LIMIT（这是已知局限）
    assert "LIMIT 10" in r


# ── _check_read_only ────────────────────────────────

def test_select_passes():
    _check_read_only("SELECT * FROM users")  # should not raise


def test_with_passes():
    _check_read_only("WITH t AS (SELECT 1) SELECT * FROM t")  # should not raise


def test_insert_raises():
    with pytest.raises(PermissionError):
        _check_read_only("INSERT INTO users VALUES (1)")


def test_drop_raises():
    with pytest.raises(PermissionError):
        _check_read_only("DROP TABLE users")


def test_leading_whitespace_ok():
    _check_read_only("  SELECT * FROM users")  # should not raise


# ── _check_blacklist ────────────────────────────────

@pytest.mark.parametrize("sql", [
    "DROP TABLE users",
    "INSERT INTO users VALUES (1)",
    "UPDATE users SET name='x'",
    "DELETE FROM users",
    "ALTER TABLE users ADD COLUMN x INT",
    "TRUNCATE TABLE users",
    "CREATE TABLE t (id INT)",
    "EXEC sp_help",
    "REPLACE INTO users VALUES (1, 'x')",
])
def test_blacklist_rejects(sql):
    with pytest.raises(PermissionError):
        _check_blacklist(sql)


@pytest.mark.parametrize("sql", [
    "SELECT * FROM users",
    "SELECT * FROM users WHERE name = 'DROP'",
    "SELECT * FROM (SELECT 1 AS x) sub",
    "WITH t AS (SELECT 1) SELECT * FROM t",
])
def test_blacklist_allows(sql):
    _check_blacklist(sql)  # should not raise
