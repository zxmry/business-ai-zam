"""Streamlit UI. Run: uv run streamlit run app.py"""
import os

import anthropic
import streamlit as st
from dotenv import load_dotenv

from ai import Analyst
from data import Database

load_dotenv()
st.set_page_config(page_title="AI Business Intelligence Assistant", layout="wide")
st.title("AI Business Intelligence Assistant")

if not os.getenv("ANTHROPIC_API_KEY"):
    st.error("No API key. Copy `.env.example` to `.env`, add your ANTHROPIC_API_KEY, then restart.")
    st.stop()

ss = st.session_state
if "db" not in ss:
    ss.db = Database()
    ss.analyst = Analyst(ss.db, anthropic.Anthropic())
    ss.seen = set()      # uploaded files already loaded
    ss.chat = []         # rendered messages: dicts with role, text, sql, df, chart
    ss.overview = None   # (text, questions)
    ss.pending = None    # question queued by a suggestion button


def show(m):
    st.markdown(m["text"])
    df = m.get("df")
    if df is not None and not df.empty:
        st.dataframe(df, width="stretch")
        if m.get("chart") in ("bar", "line") and df.shape[1] >= 2:
            chart_df = df.set_index(df.columns[0]).select_dtypes("number")
            if not chart_df.empty:
                (st.bar_chart if m["chart"] == "bar" else st.line_chart)(chart_df)
        st.download_button("Download CSV", df.to_csv(index=False), "result.csv", key=f"dl{id(m)}")
    if m.get("sql"):
        with st.expander("SQL used"):
            st.code(m["sql"], language="sql")


def report() -> str:
    out = ["# Analysis report\n"]
    for m in ss.chat:
        if m["role"] == "user":
            out.append(f"## Q: {m['text']}\n")
        else:
            out.append(m["text"] + "\n")
            if m.get("sql"):
                out.append(f"```sql\n{m['sql']}\n```\n")
    return "\n".join(out)


with st.sidebar:
    st.header("Data")
    files = st.file_uploader("Upload CSV or Excel", type=["csv", "xlsx", "xls"], accept_multiple_files=True)
    new = False
    for f in files or []:
        key = (f.name, f.size)
        if key in ss.seen:
            continue
        ss.seen.add(key)
        try:
            ss.db.load(f.name, f)
            new = True
        except Exception as e:
            st.error(f"{f.name}: {e}")
    if st.button("Load sample data"):
        if "sales" not in ss.db.tables:
            ss.db.load("sample_data/sales.csv")
            new = True
    for t in ss.db.tables:
        with st.expander(f"Table: {t}"):
            st.dataframe(ss.db.preview(t), width="stretch")
    if ss.chat:
        st.download_button("Download report (.md)", report(), "report.md")

if new and ss.db.tables:
    try:
        with st.spinner("Reading your data..."):
            ss.overview = ss.analyst.overview()
    except Exception as e:
        ss.overview = None
        st.warning(f"Could not generate overview: {e}")

if not ss.db.tables:
    st.info("Upload a CSV or Excel file in the sidebar, or click **Load sample data**.")
    st.stop()

if ss.overview:
    st.caption(ss.overview[0])
    cols = st.columns(len(ss.overview[1]))
    for i, q in enumerate(ss.overview[1]):
        if cols[i].button(q, key=f"sugg{i}"):
            ss.pending = q

for m in ss.chat:
    with st.chat_message(m["role"]):
        show(m)

question = st.chat_input("Ask a question about your data") or ss.pending
ss.pending = None
if question:
    ss.chat.append({"role": "user", "text": question})
    with st.chat_message("user"):
        st.markdown(question)
    with st.chat_message("assistant"):
        try:
            with st.spinner("Analysing..."):
                a = ss.analyst.ask(question)
            m = {"role": "assistant", "text": a.text, "sql": a.sql, "df": a.df, "chart": a.chart}
        except anthropic.AuthenticationError:
            m = {"role": "assistant", "text": "API key rejected. Check ANTHROPIC_API_KEY in `.env`."}
        except anthropic.APIError as e:
            m = {"role": "assistant", "text": f"API error: {e}"}
        show(m)
    ss.chat.append(m)
