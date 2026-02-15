"""JoinGuard core — SQL JOIN fan-out risk analyzer."""
import sqlglot
from sqlglot import exp
from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class JoinRisk:
    left_table: str
    right_table: str
    join_type: str
    left_key: Optional[str] = None
    right_key: Optional[str] = None
    risk: str = "warning"
    reason: str = ""


def extract_joins(sql: str) -> List[JoinRisk]:
    """Statically analyze SQL for risky JOINs."""
    tree = sqlglot.parse_one(sql)
    from_node = tree.find(exp.From)
    base_t = from_node.find(exp.Table) if from_node else None
    base = base_t.name if base_t else "unknown"
    results = []
    for node in tree.find_all(exp.Join):
        side = node.side or ""
        kind = node.kind or ""
        jtype = f"{side} {kind}".strip().upper() or "INNER"
        rt = node.find(exp.Table)
        right = rt.name if rt else "unknown"
        eq = node.find(exp.EQ)
        lk, rk = None, None
        if eq:
            cols = list(eq.find_all(exp.Column))
            if len(cols) >= 2:
                if cols[0].table == right:
                    lk, rk = cols[1].sql(), cols[0].sql()
                else:
                    lk, rk = cols[0].sql(), cols[1].sql()
        if "CROSS" in jtype:
            risk, reason = "danger", "CROSS JOIN \u2192 cartesian product"
        elif not eq:
            risk, reason = "danger", "No ON clause \u2192 implicit cross join"
        else:
            risk, reason = "warning", "Key uniqueness unknown (static mode)"
        results.append(JoinRisk(base, right, jtype, lk, rk, risk, reason))
    return results


def check_with_duckdb(sql: str, setup_sql: str = "") -> List[JoinRisk]:
    """Runtime cardinality analysis via DuckDB."""
    import duckdb
    joins = extract_joins(sql)
    if not joins:
        return joins
    con = duckdb.connect(":memory:")
    for stmt in setup_sql.split(";"):
        if stmt.strip():
            con.execute(stmt.strip())
    for j in joins:
        if "CROSS" in j.join_type or not j.left_key or not j.right_key:
            continue
        try:
            lc = j.left_key.split(".")[-1]
            rc = j.right_key.split(".")[-1]
            lu = _is_unique(con, j.left_table, lc)
            ru = _is_unique(con, j.right_table, rc)
            if lu and ru:
                j.risk, j.reason = "safe", "1:1 join \u2014 both keys unique"
            elif lu or ru:
                side = "left" if lu else "right"
                j.risk, j.reason = "safe", f"1:N join \u2014 {side} key unique"
            else:
                ratio = _fanout(con, j.left_table, lc, j.right_table, rc)
                if ratio > 10:
                    j.risk, j.reason = "danger", f"M:N fan-out {ratio:.1f}x"
                elif ratio > 2:
                    j.risk, j.reason = "warning", f"M:N fan-out {ratio:.1f}x"
                else:
                    j.risk, j.reason = "safe", f"M:N fan-out {ratio:.1f}x (low)"
        except Exception as e:
            j.reason = f"Check failed: {e}"
    con.close()
    return joins


def _is_unique(con, table: str, col: str) -> bool:
    r = con.execute(f"SELECT COUNT({col})=COUNT(DISTINCT {col}) FROM {table}").fetchone()
    return bool(r and r[0])


def _fanout(con, lt, lc, rt, rc) -> float:
    n = con.execute(f"SELECT COUNT(*) FROM {lt}").fetchone()[0]
    if n == 0:
        return 0.0
    jn = con.execute(f"SELECT COUNT(*) FROM {lt} a JOIN {rt} b ON a.{lc}=b.{rc}").fetchone()[0]
    return jn / n
