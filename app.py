"""Entry point and router. Run: uv run streamlit run app.py"""
import streamlit as st
from dotenv import load_dotenv

load_dotenv()
import state  # noqa: E402  (reads the API key, so it must come after load_dotenv)

st.set_page_config(page_title="Business Intelligence", page_icon="assets/mark.svg", layout="wide")
st.logo("assets/logo.svg", icon_image="assets/mark.svg", size="large")
state.init()
ss, db = state.ss, state.db()

# ---------- sidebar: the data library ----------
with st.sidebar:
    st.caption("LIBRARY")
    files = st.file_uploader("Add CSV or Excel", type=["csv", "xlsx", "xls"], accept_multiple_files=True)
    current = {(f.name, f.size) for f in files or []}
    ss.seen &= current  # forget files removed from the uploader, so re-adding them reloads
    for f in files or []:
        if (f.name, f.size) in ss.seen:
            continue
        ss.seen.add((f.name, f.size))
        try:
            names = db.load(f.name, f)
            st.toast(f"Loaded {', '.join(names)}", icon=":material/check_circle:")
        except Exception as e:
            st.error(f"{f.name}: {e}", icon=":material/error:")
    st.button("Load sample data", icon=":material/dataset:", on_click=state.load_sample, width="stretch")

    if db.tables:
        st.space("small")
        st.caption("TABLES")
        for t in db.tables:
            with st.container(horizontal=True, vertical_alignment="center"):
                st.markdown(f"{t} :gray[· {db.row_count(t):,} rows]")
                st.button("Remove", key=f"rm_{t}", icon=":material/close:", type="tertiary",
                          on_click=state.remove_table, args=(t,), help=f"Remove {t}")
        st.button("Clear all", icon=":material/delete_sweep:", on_click=state.clear_all, type="tertiary")

    st.space("medium")
    st.caption("ASSISTANT")
    if not state.HAS_KEY:
        st.markdown(":gray[:material/key_off: Offline: no API key]")
    elif ss.ai_paused:
        st.markdown(":orange[:material/pause_circle: Paused: no API credit]")
    else:
        st.markdown(":green[:material/check_circle: Ready]")

# ---------- pages ----------
page = st.navigation([
    st.Page("app_pages/overview.py", title="Overview", icon=":material/dashboard:", default=True),
    st.Page("app_pages/explorer.py", title="Explore", icon=":material/query_stats:"),
    st.Page("app_pages/sql_lab.py", title="SQL", icon=":material/code:"),
    st.Page("app_pages/ask_ai.py", title="Ask AI", icon=":material/forum:"),
    st.Page("app_pages/report_builder.py", title=f"Report · {len(ss.report)}", icon=":material/article:",
            url_path="report"),
], position="top")
page.run()
