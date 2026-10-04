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


def goto(at, page):
    return at.switch_page(f"app_pages/{page}.py").run()


def test_landing_then_sample(app):
    assert "Your numbers, in plain sight." in [t.value for t in app.title]
    at = click(app, "Begin with sample data")
    assert not at.exception
    assert at.session_state.db.tables == ["sales"]
    assert [m.label for m in at.metric][:2] == ["Rows", "Columns"]
    assert at.metric[0].value == "500"


def test_every_page_renders(app):
    at = click(app, "Load sample data")
    for page in ("overview", "explorer", "sql_lab", "ask_ai", "report_builder"):
        at = goto(at, page)
        assert not at.exception, page


def test_demo_answer_and_pin(app):
    at = goto(click(app, "Load sample data"), "ask_ai")
    at = click(at, "Which region brings in the most revenue?")
    assert not at.exception
    assert "brings in the most revenue" in at.session_state.chat[-1]["text"]
    at = next(b for b in at.button if b.key and b.key.startswith("pin_chat_")).click().run()
    assert len(at.session_state.report) == 1 and not at.exception
    at = goto(at, "report_builder")
    assert not at.exception and "FINDING 01" in [c.value for c in at.caption]


def test_sql_runs_and_blocks_writes(app):
    at = goto(click(app, "Load sample data"), "sql_lab")
    at.text_area(key="sql_text").set_value("SELECT region, count(*) AS n FROM sales GROUP BY 1").run()
    at = click(at, "Run")
    assert not at.exception and at.session_state.sql_last.startswith("SELECT region")
    at.text_area(key="sql_text").set_value("DROP TABLE sales").run()
    at = click(at, "Run")
    assert any("Only SELECT" in e.value for e in at.error)
    assert at.session_state.db.tables == ["sales"]


def test_explore_defaults_and_controls(app):
    at = goto(click(app, "Load sample data"), "explorer")
    assert at.selectbox(key="ex_group").value == "region"
    assert at.selectbox(key="ex_measure").value == "revenue"
    at.selectbox(key="ex_date").set_value("order_date").run()
    at.number_input(key="ex_top").set_value(2).run()
    assert not at.exception
    assert "Sum of revenue by region per month" in [s.value for s in at.subheader]


def test_explore_choices_survive_page_switch(app):
    at = goto(click(app, "Load sample data"), "explorer")
    at.selectbox(key="ex_group").set_value("product").run()
    at = goto(goto(at, "overview"), "explorer")
    assert at.selectbox(key="ex_group").value == "product"


def test_remove_table(app):
    at = click(app, "Load sample data")
    at = next(b for b in at.button if b.key == "rm_sales").click().run()
    assert at.session_state.db.tables == [] and not at.exception
