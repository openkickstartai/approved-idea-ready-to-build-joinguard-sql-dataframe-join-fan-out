#!/usr/bin/env python3
"""JoinGuard CLI \u2014 \U0001f6e1\ufe0f catch dangerous fan-out joins."""
from pathlib import Path
import typer
from joinguard import extract_joins, check_with_duckdb

app = typer.Typer(help="\U0001f6e1\ufe0f JoinGuard \u2014 SQL JOIN fan-out detector", add_completion=False)
ICONS = {"safe": "\u2705", "warning": "\u26a0\ufe0f ", "danger": "\U0001f534"}
COLORS = {"safe": "green", "warning": "yellow", "danger": "red"}


@app.command()
def scan(
    sql: str = typer.Argument(..., help="SQL query string or path to .sql file"),
    setup: str = typer.Option("", "--setup", "-s", help="DDL/DML to prepare tables"),
    strict: bool = typer.Option(False, "--strict", help="Exit 1 on warning or danger"),
    runtime: bool = typer.Option(False, "--runtime", "-r", help="DuckDB cardinality check"),
):
    """Analyze SQL JOINs for fan-out risk."""
    try:
        p = Path(sql)
        query = p.read_text() if p.is_file() else sql
    except (OSError, ValueError):
        query = sql
    joins = check_with_duckdb(query, setup) if runtime else extract_joins(query)
    if not joins:
        typer.secho("\U0001f50d No JOINs detected.", fg="cyan")
        raise typer.Exit(0)
    fail = False
    typer.secho(f"{'Status':<6} {'Type':<12} {'Tables':<30} Reason", bold=True)
    typer.secho("\u2500" * 72)
    for j in joins:
        icon = ICONS[j.risk]
        tables = f"{j.left_table} \u27f7 {j.right_table}"
        typer.secho(f"{icon:<6} {j.join_type:<12} {tables:<30} {j.reason}", fg=COLORS[j.risk])
        if j.risk in ("warning", "danger"):
            fail = True
    if strict and fail:
        typer.secho("\n\U0001f4a5 Strict mode: risky JOINs found!", fg="red", bold=True)
        raise typer.Exit(1)


if __name__ == "__main__":
    app()
