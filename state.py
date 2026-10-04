"""Session state and shared actions used by the entry file and every page."""
import os

import anthropic
import streamlit as st

import quality
from ai import Analyst
from data import Database

ss = st.session_state
HAS_KEY = bool(os.getenv("ANTHROPIC_API_KEY"))

# Widget keys whose values should survive switching pages (Streamlit drops widget state
# for widgets that are not on the current page; re-assigning keeps it).
PERSIST = ("ov_table", "ex_table", "ex_agg", "ex_measure", "ex_group", "ex_date", "ex_grain",
           "ex_chart", "ex_top", "sql_text", "sql_chart")


@st.cache_resource
def ai_status() -> dict:
    """Shared by all sessions until restart: once the API says 'no credit', stay paused."""
    return {"paused": False}


def init():
    if "db" not in ss:
        ss.db = Database()
        ss.seen = set()        # (name, size) of uploads already loaded
        ss.profiles = {}       # table -> (kpis, profile, issues), computed once
        ss.chat = []           # Ask AI messages
        ss.report = []         # pinned results
        ss.next_id = 0
        ss.sql_history = []
        ss.ai_paused = False   # set when the API says "credit balance too low"
        ss.suggestions = []
        ss.pending = None
    if ai_status()["paused"]:
        ss.ai_paused = True
    if HAS_KEY and "analyst" not in ss:
        ss.analyst = Analyst(ss.db, anthropic.Anthropic())
    for k in PERSIST:
        if k in ss:
            ss[k] = ss[k]


def db() -> Database:
    return ss.db


def new_id() -> int:
    ss.next_id += 1
    return ss.next_id


def pause_ai():
    ss.ai_paused = ai_status()["paused"] = True


def load_sample():
    if "sales" not in ss.db.tables:
        ss.db.load("sample_data/sales.csv")
        st.toast("Sample data loaded", icon=":material/check_circle:")


def remove_table(t):
    ss.db.remove(t)
    ss.profiles.pop(t, None)


def clear_all():
    for t in list(ss.db.tables):
        remove_table(t)
    ss.chat, ss.report, ss.suggestions = [], [], []
    if HAS_KEY:
        ss.analyst = Analyst(ss.db, anthropic.Anthropic())


def profile(t):
    if t not in ss.profiles:
        df = ss.db.table_df(t)
        ss.profiles[t] = (quality.kpis(df), quality.column_profile(df), quality.issues(df))
    return ss.profiles[t]


def valid(key, options, default=None):
    """Make sure a persisted widget value is still one of `options`; otherwise use `default`."""
    if ss.get(key) not in options:
        ss[key] = default if default in options else (options[0] if options else None)


def header(kicker: str, title: str, lede: str = ""):
    st.caption(kicker.upper())
    st.title(title)
    if lede:
        st.markdown(f":gray[{lede}]")


def pick_table(key: str) -> str:
    tables = ss.db.tables
    if len(tables) == 1:
        return tables[0]
    valid(key, tables)
    return st.selectbox("Table", tables, key=key)


def require_data():
    """Landing page shown on every page until a table is loaded."""
    if ss.db.tables:
        return
    st.caption("BUSINESS INTELLIGENCE · PRIVATE WORKSPACE")
    st.title("Your numbers, in plain sight.")
    st.markdown(":gray[Bring a spreadsheet. Leave with a profile of its quality, the answers you "
                "were looking for, and a report you can hand to anyone.]")
    with st.container(horizontal=True, vertical_alignment="center"):
        st.button("Begin with sample data", key="sample_landing", type="primary",
                  icon=":material/arrow_forward:", icon_position="right", on_click=load_sample)
        st.caption("or upload a CSV or Excel file from the panel on the left")
    st.space("large")
    for col, (title, body) in zip(st.columns(3, gap="large"), [
        ("I. Profile", "Every column measured: types, gaps, duplicates and outliers, the moment a file arrives."),
        ("II. Explore", "Totals, averages and trends by any dimension. Point, click, read the chart and the SQL behind it."),
        ("III. Report", "Pin what matters, annotate it, and export to Excel, HTML or Markdown."),
    ]):
        with col:
            st.subheader(title)
            st.markdown(f":gray[{body}]")
    st.stop()
