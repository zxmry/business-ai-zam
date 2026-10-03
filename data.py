"""Data layer: load CSV/Excel into DuckDB, describe it, run read-only SQL."""
import re
from pathlib import Path

import duckdb
import pandas as pd

MAX_ROWS = 200


class Database:
    def __init__(self):
        self.con = duckdb.connect(":memory:")
        # Block SQL from reading/writing files on disk. Data comes in only via pandas below.
        self.con.execute("SET enable_external_access=false")
        self.tables: list[str] = []

    def load(self, name_or_path, source=None) -> str:
        """Load a CSV/XLSX. `source` = path or file-like (Streamlit upload); name gives the table name."""
        name = str(name_or_path)
        src = source if source is not None else name
        suffix = Path(name).suffix.lower()
        if suffix == ".csv":
            df = pd.read_csv(src)
        elif suffix in (".xlsx", ".xls"):
            df = pd.read_excel(src)
        else:
            raise ValueError(f"Unsupported file type '{suffix}'. Use .csv or .xlsx.")
        if df.empty:
            raise ValueError(f"'{Path(name).name}' has no rows.")
        table = self._unique(re.sub(r"\W+", "_", Path(name).stem).strip("_").lower() or "data")
        df.columns = [str(c).strip() for c in df.columns]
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

    def schema_summary(self, sample_rows: int = 5) -> str:
        if not self.tables:
            return "(no tables loaded)"
        parts = []
        for t in self.tables:
            n = self.con.execute(f'SELECT count(*) FROM "{t}"').fetchone()[0]
            cols = self.con.execute(f'DESCRIBE "{t}"').fetchall()
            sample = self.con.execute(f'SELECT * FROM "{t}" LIMIT {sample_rows}').df()
            parts.append(
                f'Table "{t}" ({n} rows)\nColumns: '
                + ", ".join(f'"{c[0]}" {c[1]}' for c in cols)
                + f"\nSample rows:\n{sample.to_string(index=False)}"
            )
        return "\n\n".join(parts)

    def preview(self, table: str, n: int = 10) -> pd.DataFrame:
        return self.con.execute(f'SELECT * FROM "{table}" LIMIT {int(n)}').df()

    def run_readonly_sql(self, sql: str) -> pd.DataFrame:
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
            return self.con.execute(sql).fetch_df().head(MAX_ROWS)
        except duckdb.Error as e:
            raise ValueError(f"SQL error: {e}") from e
