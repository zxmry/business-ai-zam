"""Point-and-click query builder (no AI) and saved SQL queries."""
import datetime as dt
import json
from pathlib import Path

AGGS = {"Sum": "SUM", "Average": "AVG", "Count": "COUNT", "Count unique": "COUNT_DISTINCT",
        "Min": "MIN", "Max": "MAX"}
GRAINS = ("day", "week", "month", "quarter", "year")
SAVED_FILE = Path(__file__).with_name("saved_queries.json")


def q(name: str) -> str:
    """Quote an identifier for DuckDB."""
    return '"' + str(name).replace('"', '""') + '"'


def lit(v) -> str:
    """SQL literal for a filter value."""
    if isinstance(v, bool):
        return "TRUE" if v else "FALSE"
    if isinstance(v, (int, float)):
        return repr(v)
    if isinstance(v, (dt.date, dt.datetime)):
        return f"'{v.isoformat()}'"
    return "'" + str(v).replace("'", "''") + "'"


def build_sql(table, agg="Sum", measure=None, group=None, date_col=None, grain=None,
              filters=None, date_range=None, num_range=None, top_n=None) -> str:
    """Build one SELECT. Output columns: [period], [group], value.

    filters: {column: [values]}; date_range: (start, end) on date_col;
    num_range: (column, lo, hi); top_n: keep the N biggest groups.
    """
    fn = AGGS[agg]
    if fn == "COUNT" and not measure:
        value = "COUNT(*)"
    elif fn == "COUNT_DISTINCT":
        value = f"COUNT(DISTINCT {q(measure)})"
    else:
        if not measure:
            raise ValueError(f"{agg} needs a column.")
        value = f"{fn}({q(measure)})"
    label = q(f"{agg.lower()} of {measure}" if measure else "count")

    where = []
    for col, vals in (filters or {}).items():
        if vals:
            where.append(f"{q(col)} IN ({', '.join(lit(v) for v in vals)})")
    if date_col and date_range:
        start, end = date_range
        where.append(f"{q(date_col)} >= {lit(start)} AND {q(date_col)} < {lit(end)}::DATE + 1")
    if num_range:
        col, lo, hi = num_range
        where.append(f"{q(col)} BETWEEN {lit(lo)} AND {lit(hi)}")

    sel, keys = [], []
    if date_col and grain:
        sel.append(f"date_trunc('{grain}', {q(date_col)}) AS period")
        keys.append("period")
    if group:
        sel.append(q(group))
        keys.append(q(group))
    if group and top_n and keys[0] == "period":
        # top N groups overall, then the trend for just those groups
        top = f"SELECT {q(group)} FROM {q(table)}{_where(where)} GROUP BY 1 ORDER BY {value} DESC LIMIT {int(top_n)}"
        where = where + [f"{q(group)} IN ({top})"]
    sql = f"SELECT {', '.join(sel + [f'{value} AS {label}'])}\nFROM {q(table)}{_where(where)}"
    if keys:
        sql += f"\nGROUP BY {', '.join(keys)}"
        if keys[0] == "period":
            sql += f"\nORDER BY {', '.join(keys)}"
        else:
            sql += f"\nORDER BY {label} DESC"
            if top_n:
                sql += f"\nLIMIT {int(top_n)}"
    return sql


def _where(conds) -> str:
    return "\nWHERE " + "\n  AND ".join(conds) if conds else ""


def load_saved() -> dict[str, str]:
    try:
        return json.loads(SAVED_FILE.read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def save_query(name: str, sql: str):
    saved = load_saved()
    saved[name] = sql
    SAVED_FILE.write_text(json.dumps(saved, indent=2))


def delete_query(name: str):
    saved = load_saved()
    saved.pop(name, None)
    SAVED_FILE.write_text(json.dumps(saved, indent=2))
