"""Tests for JoinGuard — 6 test cases covering static + runtime analysis."""
from joinguard import extract_joins, check_with_duckdb


def test_inner_join_static():
    sql = "SELECT * FROM orders JOIN customers ON orders.cid = customers.id"
    joins = extract_joins(sql)
    assert len(joins) == 1
    assert joins[0].left_table == "orders"
    assert joins[0].right_table == "customers"
    assert joins[0].join_type == "INNER"
    assert joins[0].risk == "warning"


def test_cross_join_danger():
    sql = "SELECT * FROM a CROSS JOIN b"
    joins = extract_joins(sql)
    assert len(joins) == 1
    assert joins[0].risk == "danger"
    assert "CROSS" in joins[0].reason


def test_no_joins_returns_empty():
    sql = "SELECT * FROM users WHERE id = 1"
    assert extract_joins(sql) == []


def test_multiple_joins_with_left():
    sql = """SELECT * FROM orders
             JOIN customers ON orders.cid = customers.id
             LEFT JOIN items ON orders.iid = items.id"""
    joins = extract_joins(sql)
    assert len(joins) == 2
    assert "LEFT" in joins[1].join_type


def test_runtime_one_to_one_safe():
    setup = (
        "CREATE TABLE users(id INT, name VARCHAR);"
        "INSERT INTO users VALUES (1,'a'),(2,'b'),(3,'c');"
        "CREATE TABLE profiles(uid INT, bio VARCHAR);"
        "INSERT INTO profiles VALUES (1,'x'),(2,'y'),(3,'z')"
    )
    sql = "SELECT * FROM users JOIN profiles ON users.id = profiles.uid"
    joins = check_with_duckdb(sql, setup)
    assert len(joins) == 1
    assert joins[0].risk == "safe"
    assert "1:1" in joins[0].reason


def test_runtime_mn_fanout_warning():
    setup = (
        "CREATE TABLE t1(id INT);"
        "INSERT INTO t1 VALUES (1),(1),(2);"
        "CREATE TABLE t2(id INT);"
        "INSERT INTO t2 VALUES (1),(1),(1),(1),(1),(1),(1),(1),(1),(1),(1),(2)"
    )
    sql = "SELECT * FROM t1 JOIN t2 ON t1.id = t2.id"
    joins = check_with_duckdb(sql, setup)
    assert len(joins) == 1
    assert joins[0].risk in ("warning", "danger")
    assert "M:N" in joins[0].reason
