"""Tests for the offline features: cleaning, profiling, query builder, saved queries, report, demo."""
import io

import anthropic
import httpx2 as httpx
import pandas as pd
import pytest

import demo
import explore
import quality
import report
from ai import is_credit_error
from data import Database

CSV = "sample_data/sales.csv"


@pytest.fixture
def db():
    d = Database()
    d.load(CSV)
    return d


# ---- data cleaning ----
def test_text_dates_become_dates(db):
    assert db.column_kinds("sales")["order_date"] == "date"


def test_messy_columns_are_fixed(tmp_path):
    p = tmp_path / "messy.csv"
    p.write_text("Name,name, ,amount\na,b,c,1\n")
    d = Database()
    d.load(str(p))
    assert list(d.column_kinds("messy")) == ["Name", "name_2", "column_3", "amount"]


def test_excel_sheets_become_tables(tmp_path):
    p = tmp_path / "book.xlsx"
    with pd.ExcelWriter(p) as xw:
        pd.DataFrame({"a": [1, 2]}).to_excel(xw, sheet_name="Jan", index=False)
        pd.DataFrame({"a": [3]}).to_excel(xw, sheet_name="Feb", index=False)
        pd.DataFrame().to_excel(xw, sheet_name="Empty", index=False)
    d = Database()
    assert d.load(str(p)) == ["book_jan", "book_feb"]


def test_old_xls_format_is_readable():
    import xlrd  # noqa: F401  (pandas needs it for .xls; the uploader accepts .xls)


def test_remove(db):
    db.remove("sales")
    assert db.tables == []


# ---- profiling ----
def test_quality_flags_problems():
    df = pd.DataFrame({"x": [1, 2, 3, 4, 5, 6, 1000], "c": ["k"] * 7, "m": [1, None, None, None, 2, 3, 4]})
    df = pd.concat([df, df.iloc[[0]]])
    msgs = " ".join(m for _, m in quality.issues(df))
    assert "1 duplicate rows" in msgs and "`m` is 38% empty" in msgs
    assert "same value in every row" in msgs and "outliers" in msgs
    k = quality.kpis(df)
    assert k["rows"] == 8 and k["duplicates"] == 1


def test_profile_sample(db):
    prof = quality.column_profile(db.table_df("sales")).set_index("column")
    assert prof.loc["region", "unique"] == 4 and prof.loc["revenue", "type"] == "number"


# ---- query builder ----
def test_build_sql_matches_hand_computed(db):
    df = db.table_df("sales")
    got = db.run_readonly_sql(explore.build_sql("sales", "Sum", "revenue", "region"))
    want = df.groupby("region")["revenue"].sum().sort_values(ascending=False)
    assert got.iloc[0, 0] == want.index[0] and got.iloc[0, 1] == want.iloc[0]


def test_build_sql_count_rows_with_filter(db):
    got = db.run_readonly_sql(explore.build_sql("sales", "Count", None, filters={"region": ["North"]}))
    assert got.iloc[0, 0] == (db.table_df("sales").region == "North").sum()


def test_build_sql_top_n_over_time(db):
    sql = explore.build_sql("sales", "Sum", "revenue", "product", "order_date", "quarter", top_n=2)
    got = db.run_readonly_sql(sql)
    assert got["product"].nunique() == 2 and list(got.columns)[0] == "period"


def test_filter_values_are_escaped(db):
    sql = explore.build_sql("sales", "Count", None, filters={"region": ["x'); DROP TABLE sales; --"]})
    assert db.run_readonly_sql(sql).iloc[0, 0] == 0
    assert db.tables == ["sales"]


def test_sum_without_column_is_an_error():
    with pytest.raises(ValueError):
        explore.build_sql("sales", "Sum", None)


def test_saved_queries(tmp_path, monkeypatch):
    monkeypatch.setattr(explore, "SAVED_FILE", tmp_path / "s.json")
    explore.save_query("q1", "SELECT 1")
    assert explore.load_saved() == {"q1": "SELECT 1"}
    explore.delete_query("q1")
    assert explore.load_saved() == {}


# ---- report ----
def test_report_exports(db):
    df = db.run_readonly_sql("SELECT region, sum(revenue) AS r FROM sales GROUP BY 1")
    items = [{"title": "Rev | by region", "note": "<b>n</b>", "sql": "SELECT 1", "df": df}]
    md = report.to_markdown(items)
    assert "## Rev | by region" in md and "| region | r |" in md
    h = report.to_html(items)
    assert "&lt;b&gt;n&lt;/b&gt;" in h and "<table" in h
    xl = pd.read_excel(io.BytesIO(report.to_excel(items)), sheet_name=None)
    assert len(next(iter(xl.values()))) == 4


# ---- demo and AI helpers ----
def test_demo_answers_use_real_numbers(db):
    assert demo.available(db)
    a = demo.answer(db, demo.DEMOS[0][0])
    top = db.table_df("sales").groupby("region")["revenue"].sum().idxmax()
    assert f"**{top}**" in a["text"]


def test_credit_error_detection():
    req = httpx.Request("POST", "https://api.anthropic.com/v1/messages")
    resp = httpx.Response(400, request=req)
    e = anthropic.BadRequestError("Your credit balance is too low to access the Anthropic API.",
                                  response=resp, body=None)
    assert is_credit_error(e)
    assert not is_credit_error(ValueError("credit balance"))
