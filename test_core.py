"""Run: uv run pytest. No API key needed; Claude is faked."""
from types import SimpleNamespace as NS

import pytest

from ai import Analyst
from data import Database

CSV = "sample_data/sales.csv"


@pytest.fixture
def db():
    d = Database()
    d.load(CSV)
    return d


def test_load_and_query(db):
    assert db.tables == ["sales"]
    df = db.run_readonly_sql("SELECT count(*) AS n, sum(revenue) AS r FROM sales")
    assert df.n[0] == 500 and df.r[0] > 0


def test_duplicate_name_gets_suffix(db):
    assert db.load(CSV) == ["sales_2"]


def test_rejects_unsupported_and_empty(tmp_path, db):
    p = tmp_path / "x.txt"; p.write_text("hi")
    with pytest.raises(ValueError):
        db.load(str(p))
    e = tmp_path / "e.csv"; e.write_text("a,b\n")
    with pytest.raises(ValueError):
        db.load(str(e))


@pytest.mark.parametrize("sql", [
    "DROP TABLE sales", "DELETE FROM sales", "SELECT 1; DROP TABLE sales",
    "COPY sales TO '/tmp/x.csv'", "ATTACH '/tmp/y.db'",
])
def test_guard_blocks_writes(db, sql):
    with pytest.raises(ValueError):
        db.run_readonly_sql(sql)
    assert db.run_readonly_sql("SELECT count(*) AS n FROM sales").n[0] == 500


def test_cannot_read_disk_files(db):
    with pytest.raises(ValueError):
        db.run_readonly_sql("SELECT * FROM read_csv('/etc/hosts')")


def test_row_cap(db):
    assert len(db.run_readonly_sql("SELECT * FROM sales")) == 200


def test_schema_summary(db):
    s = db.schema_summary()
    assert 'Table "sales" (500 rows)' in s and '"revenue"' in s


class FakeClient:
    """Scripted replies: first a bad query, then a good one, then the final answer."""
    def __init__(self):
        self.calls = 0
        self.messages = self
        self.sqls = ["SELECT nope FROM sales", "SELECT count(*) AS n FROM sales"]

    def create(self, **kw):
        self.calls += 1
        if self.calls <= 2:
            blk = NS(type="tool_use", id=f"t{self.calls}", name="run_sql", input={"sql": self.sqls[self.calls - 1]})
            return NS(stop_reason="tool_use", content=[blk])
        return NS(stop_reason="end_turn", content=[NS(type="text", text="There are 500 orders.\nCHART: none")])


def test_tool_loop_recovers_from_sql_error(db):
    fake = FakeClient()
    an = Analyst(db, fake)
    a = an.ask("how many orders?")
    assert a.text == "There are 500 orders." and a.chart == "none"
    assert a.sql.endswith("count(*) AS n FROM sales") and a.df.n[0] == 500
    # first tool result went back to the model as an error
    errs = [r for m in an.history if m["role"] == "user" and isinstance(m["content"], list)
            for r in m["content"] if r.get("is_error")]
    assert len(errs) == 1


def test_followup_keeps_history(db):
    fake = FakeClient(); fake.calls = 2  # go straight to final answer
    an = Analyst(db, fake)
    an.ask("q1"); an.ask("q2")
    assert [m["role"] for m in an.history] == ["user", "assistant", "user", "assistant"]
