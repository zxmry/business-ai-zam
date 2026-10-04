"""Headless UI tests with Streamlit AppTest. No API key, no browser."""
import pytest
from streamlit.testing.v1 import AppTest


@pytest.fixture
def app(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "")  # AI off; load_dotenv will not override a set var
    at = AppTest.from_file("app.py", default_timeout=30).run()
    assert not at.exception
    return at


def click(at, label):
    next(b for b in at.button if b.label == label).click()
    return at.run()


def test_empty_state_then_sample(app):
    assert any("Start with your data" in s.value for s in app.subheader)
    at = click(app, "Load sample data")
    assert not at.exception
    assert at.session_state.db.tables == ["sales"]
    assert [m.label for m in at.metric][:2] == ["Rows", "Columns"]
    assert at.metric[0].value == "500"


def test_demo_answer_and_pin_and_export(app):
    at = click(app, "Load sample data")
    at = click(at, "Which region brings in the most revenue?")
    assert not at.exception
    assert "brings in the most revenue" in at.session_state.chat[-1]["text"]
    at = next(b for b in at.button if b.key and b.key.startswith("pin_chat_")).click().run()
    assert len(at.session_state.report) == 1 and not at.exception


def test_sql_tab_runs_and_blocks_writes(app):
    at = click(app, "Load sample data")
    at.text_area(key="sql_text").set_value("SELECT region, count(*) AS n FROM sales GROUP BY 1").run()
    at = click(at, "Run")
    assert not at.exception and at.session_state.sql_last.startswith("SELECT region")
    at.text_area(key="sql_text").set_value("DROP TABLE sales").run()
    at = click(at, "Run")
    assert any("Only SELECT" in e.value for e in at.error)
    assert at.session_state.db.tables == ["sales"]


def test_explore_controls(app):
    at = click(app, "Load sample data")
    assert at.selectbox(key="ex_group").value == "region"  # sensible default split
    at.selectbox(key="ex_date").set_value("order_date").run()
    at.number_input(key="ex_top").set_value(2).run()
    assert not at.exception
    assert "Sum of revenue by region per month" in [s.value for s in at.subheader]


def test_remove_table(app):
    at = click(app, "Load sample data")
    at = next(b for b in at.button if b.key == "rm_sales").click().run()
    assert at.session_state.db.tables == [] and not at.exception
