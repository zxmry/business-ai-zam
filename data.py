"""Data layer: load CSV/Excel into DuckDB, describe it, run read-only SQL."""
import re
from pathlib import Path

import duckdb
import pandas as pd

MAX_ROWS = 200
DATE_LIKE = re.compile(r"^\d{1,4}[-/.]\d{1,2}[-/.]\d{1,4}")


class Database:
    def __init__(self):
        self.con = duckdb.connect(":memory:")
        # Block SQL from reading/writing files on disk. Data comes in only via pandas below.
        self.con.execute("SET enable_external_access=false")
        self.tables: list[str] = []

    def load(self, name_or_path, source=None) -> list[str]:
        """Load a CSV/XLSX and return the new table names (one per non-empty Excel sheet).
        `source` = path or file-like (Streamlit upload); the name gives the table name."""
        name = str(name_or_path)
        src = source if source is not None else name
        stem, suffix = Path(name).stem, Path(name).suffix.lower()
        if suffix == ".csv":
            frames = {stem: pd.read_csv(src)}
        elif suffix in (".xlsx", ".xls"):
            sheets = pd.read_excel(src, sheet_name=None)  # every sheet becomes its own table
            if len(sheets) == 1:
                frames = {stem: next(iter(sheets.values()))}
            else:
                frames = {f"{stem}_{sheet}": df for sheet, df in sheets.items()}
        else:
            raise ValueError(f"Unsupported file type '{suffix}'. Use .csv or .xlsx.")
        frames = {k: df for k, df in frames.items() if not df.empty}
        if not frames:
            raise ValueError(f"'{Path(name).name}' has no rows.")
        return [self._add(k, df) for k, df in frames.items()]

    def _add(self, raw_name: str, df: pd.DataFrame) -> str:
        table = self._unique(re.sub(r"\W+", "_", raw_name).strip("_").lower() or "data")
        df = _clean(df)
        self.con.register("_incoming", df)
        self.con.execute(f'CREATE TABLE "{table}" AS SELECT * FROM _incoming')
        self.con.unregister("_incoming")
        self.tables.append(table)
        return table

    def _unique(self, base: str) -> str:
        if base[0].isdigit():
            base = "t_" + base
        name, i = base, 2
        while name in self.tables:
            name, i = f"{base}_{i}", i + 1
        return name

    def remove(self, table: str):
        self.con.execute(f'DROP TABLE IF EXISTS "{table}"')
        self.tables.remove(table)

    def row_count(self, table: str) -> int:
        return self.con.execute(f'SELECT count(*) FROM "{table}"').fetchone()[0]

    def column_kinds(self, table: str) -> dict[str, str]:
        """Column name -> 'number' | 'date' | 'text'."""
        out = {}
        for name, typ, *_ in self.con.execute(f'DESCRIBE "{table}"').fetchall():
            t = typ.upper()
            if t.startswith(("DATE", "TIMESTAMP")):
                out[name] = "date"
            elif t.startswith(("TINYINT", "SMALLINT", "INTEGER", "BIGINT", "HUGEINT", "UTINYINT",
                               "USMALLINT", "UINTEGER", "UBIGINT", "FLOAT", "DOUBLE", "DECIMAL", "REAL")):
                out[name] = "number"
            else:
                out[name] = "text"
        return out

    def table_df(self, table: str) -> pd.DataFrame:
        return self.con.execute(f'SELECT * FROM "{table}"').df()

    def distinct_values(self, table: str, column: str, limit: int = 50) -> list:
        """Distinct values, or [] if there are more than `limit` (too many for a picker)."""
        rows = self.con.execute(
            f'SELECT DISTINCT "{column}" FROM "{table}" WHERE "{column}" IS NOT NULL '
            f'ORDER BY 1 LIMIT {limit + 1}').fetchall()
        return [] if len(rows) > limit else [r[0] for r in rows]

    def schema_summary(self, sample_rows: int = 5) -> str:
        if not self.tables:
            return "(no tables loaded)"
        parts = []
        for t in self.tables:
            cols = self.con.execute(f'DESCRIBE "{t}"').fetchall()
            sample = self.con.execute(f'SELECT * FROM "{t}" LIMIT {sample_rows}').df()
            parts.append(
                f'Table "{t}" ({self.row_count(t)} rows)\nColumns: '
                + ", ".join(f'"{c[0]}" {c[1]}' for c in cols)
                + f"\nSample rows:\n{sample.to_string(index=False)}"
            )
        return "\n\n".join(parts)

    def preview(self, table: str, n: int = 10) -> pd.DataFrame:
        return self.con.execute(f'SELECT * FROM "{table}" LIMIT {int(n)}').df()

    def run_readonly_sql(self, sql: str, max_rows: int = MAX_ROWS) -> pd.DataFrame:
        """Run exactly one SELECT statement. Raises ValueError for anything else."""
        try:
            stmts = self.con.extract_statements(sql)
        except duckdb.Error as e:
            raise ValueError(f"SQL error: {e}") from e
        if len(stmts) != 1:
            raise ValueError("Send exactly one SQL statement.")
        if stmts[0].type != duckdb.StatementType.SELECT:
            raise ValueError("Only SELECT queries are allowed.")
        try:
            return self.con.execute(sql).fetch_df().head(max_rows)
        except duckdb.Error as e:
            raise ValueError(f"SQL error: {e}") from e


def _clean(df: pd.DataFrame) -> pd.DataFrame:
    """Fix blank/duplicate column names and turn date-looking text columns into real dates."""
    df = df.copy()
    names, seen = [], set()
    for i, c in enumerate(df.columns):
        n = str(c).strip()
        if not n or n.startswith("Unnamed:"):
            n = f"column_{i + 1}"
        base, k = n, 2
        while n.lower() in seen:
            n, k = f"{base}_{k}", k + 1
        seen.add(n.lower())
        names.append(n)
    df.columns = names
    for c in df.columns:
        if pd.api.types.is_string_dtype(df[c]) or df[c].dtype == object:
            s = df[c].dropna().astype(str)
            if len(s) and s.str.match(DATE_LIKE).mean() > 0.9:
                parsed = pd.to_datetime(df[c], errors="coerce", format="mixed")
                if parsed.notna().sum() >= 0.9 * len(s):
                    df[c] = parsed
    return df
