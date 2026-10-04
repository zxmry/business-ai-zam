"""Streamlit UI. Run: uv run streamlit run app.py"""
import os

import anthropic
import streamlit as st
from dotenv import load_dotenv

import demo
import explore
import quality
import report
import ui
from ai import Analyst, is_credit_error
from data import Database

load_dotenv()
st.set_page_config(page_title="Business Intelligence", page_icon=":material/analytics:", layout="wide")

# ---------- state (one place) ----------
ss = st.session_state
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
db: Database = ss.db


@st.cache_resource
def ai_status() -> dict:
    """Shared by all sessions until restart: once the API says 'no credit', stay paused."""
    return {"paused": False}


if ai_status()["paused"]:
    ss.ai_paused = True
HAS_KEY = bool(os.getenv("ANTHROPIC_API_KEY"))
if HAS_KEY and "analyst" not in ss:
    ss.analyst = Analyst(db, anthropic.Anthropic())


def new_id() -> int:
    ss.next_id += 1
    return ss.next_id


def load_sample():
    if "sales" not in db.tables:
        db.load("sample_data/sales.csv")
        st.toast("Sample data loaded", icon=":material/check_circle:")


def remove_table(t):
    db.remove(t)
    ss.profiles.pop(t, None)


def clear_all():
    for t in list(db.tables):
        remove_table(t)
    ss.chat, ss.report, ss.suggestions = [], [], []
    if HAS_KEY:
        ss.analyst = Analyst(db, anthropic.Anthropic())


def profile(t):
    if t not in ss.profiles:
        df = db.table_df(t)
        ss.profiles[t] = (quality.kpis(df), quality.column_profile(df), quality.issues(df))
    return ss.profiles[t]


# ---------- sidebar: data ----------
with st.sidebar:
    st.header("Data", icon=":material/database:")
    files = st.file_uploader("Upload CSV or Excel", type=["csv", "xlsx", "xls"], accept_multiple_files=True)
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
    st.button("Load sample data", icon=":material/dataset:", on_click=load_sample, width="stretch")

    if db.tables:
        st.subheader("Tables")
        for t in db.tables:
            with st.container(horizontal=True, vertical_alignment="center"):
                st.markdown(f"**{t}** :gray[{db.row_count(t):,} rows]")
                st.button("Remove", key=f"rm_{t}", icon=":material/delete:", type="tertiary",
                          on_click=remove_table, args=(t,), help=f"Remove {t}")
        st.button("Clear all", icon=":material/delete_sweep:", on_click=clear_all, type="tertiary")

    st.space("small")
    if not HAS_KEY:
        st.badge("AI off: no API key", icon=":material/key_off:", color="gray")
    elif ss.ai_paused:
        st.badge("AI paused: no credit", icon=":material/pause_circle:", color="orange")
    else:
        st.badge("AI ready", icon=":material/check:", color="green")

# ---------- empty state ----------
st.title("Business Intelligence", icon=":material/analytics:")
st.caption("Analytics workspace · profile, explore, query and report on your business data")
if not db.tables:
    with st.container(border=True):
        st.subheader("Start with your data")
        st.markdown(
            "1. Upload a **CSV or Excel** file in the sidebar, or load the sample sales data.\n"
            "2. **Overview** profiles it and flags data-quality issues.\n"
            "3. **Explore** answers questions with clicks; **SQL** lets you write queries.\n"
            "4. **Ask AI** answers in plain English (needs API credit; a demo works without).\n"
            "5. Pin results and export them from **Report**.")
        st.button("Load sample data", key="sample_main", icon=":material/dataset:", type="primary",
                  on_click=load_sample)
    st.stop()

overview_tab, explore_tab, sql_tab, ai_tab, report_tab = st.tabs([
    ":material/dashboard: Overview", ":material/query_stats: Explore", ":material/code: SQL",
    ":material/chat: Ask AI", f":material/description: Report ({len(ss.report)})"])

# ---------- Overview ----------
with overview_tab:
    t = st.selectbox("Table", db.tables, key="ov_table") if len(db.tables) > 1 else db.tables[0]
    k, prof, found = profile(t)
    with st.container(horizontal=True):
        st.metric("Rows", f"{k['rows']:,}", border=True)
        st.metric("Columns", k["columns"], border=True)
        st.metric("Missing cells", f"{k['missing_pct']:.1f}%", border=True)
        st.metric("Duplicate rows", f"{k['duplicates']:,}", border=True)
        if k["date_range"]:
            col, lo, hi = k["date_range"]
            st.metric(f"Date range ({col})", f"{lo:%b %Y} – {hi:%b %Y}", border=True,
                      help=f"{lo:%d %b %Y} to {hi:%d %b %Y}")
    with st.container(border=True):
        st.subheader("Data quality", icon=":material/fact_check:")
        if not found:
            st.success("No issues found.", icon=":material/check_circle:")
        for sev, msg in found:
            st.markdown(f":{'orange' if sev == 'warning' else 'blue'}-badge[{sev}] {msg}")
    with st.container(border=True):
        st.subheader("Columns", icon=":material/view_column:")
        st.dataframe(prof, hide_index=True, alt=f"Column profile of {t}", placeholder="–", column_config={
            "missing %": st.column_config.ProgressColumn(min_value=0, max_value=100, format="%.1f%%"),
            "min": st.column_config.NumberColumn(format="localized"),
            "max": st.column_config.NumberColumn(format="localized"),
            "mean": st.column_config.NumberColumn(format="localized"),
            "distribution": st.column_config.BarChartColumn(help="Histogram, 10 bins"),
        })
    with st.expander("Preview rows", icon=":material/table:"):
        ui.table(db.preview(t, 100), alt_text=f"First 100 rows of {t}")

# ---------- Explore ----------
with explore_tab:
    t = st.selectbox("Table", db.tables, key="ex_table") if len(db.tables) > 1 else db.tables[0]
    kinds = db.column_kinds(t)
    # money-like columns first and id-like columns last, so the default measure is worth summing
    nums = sorted((c for c, k in kinds.items() if k == "number"), key=lambda c: (
        c.lower() == "id" or c.lower().endswith(("_id", " id")),
        not any(w in c.lower() for w in ("revenue", "sales", "amount", "total", "profit", "value"))))
    texts = [c for c, k in kinds.items() if k == "text"]
    dates = [c for c, k in kinds.items() if k == "date"]
    NONE = "(none)"

    with st.container(border=True):
        c1, c2, c3, c4 = st.columns(4)
        agg = c1.selectbox("Calculate", list(explore.AGGS), key="ex_agg")
        measure_opts = (list(kinds) if agg == "Count unique" else
                        [NONE] + nums if agg == "Count" else nums)
        measure = c2.selectbox("Of column", measure_opts, key="ex_measure",
                               help="Count with (none) counts rows.")
        measure = None if measure in (None, NONE) else measure
        group = c3.selectbox("Split by", [NONE] + texts, index=1 if texts else 0, key="ex_group")
        group = None if group == NONE else group
        date_col = c4.selectbox("Over time", [NONE] + dates, key="ex_date")
        date_col = None if date_col == NONE else date_col
        with st.container(horizontal=True, vertical_alignment="bottom"):
            grain = st.segmented_control("Time grain", explore.GRAINS, default="month",
                                         key="ex_grain", disabled=not date_col)
            kind = st.segmented_control("Chart", list(ui.CHARTS), default="line" if date_col else "bar",
                                        format_func=lambda k: f"{ui.CHARTS[k]} {k}", key="ex_chart")
            top_n = st.number_input("Top N (0 = all)", 0, 1000, 0, key="ex_top", width=160)

    with st.expander("Filters", icon=":material/filter_list:"):
        filters, date_range, num_range = {}, None, None
        fcols = st.columns(3)
        i = 0
        for c in texts:
            vals = db.distinct_values(t, c)
            if vals:
                filters[c] = fcols[i % 3].multiselect(c, vals, key=f"ex_f_{t}_{c}", placeholder="All")
                i += 1
        if date_col:
            lo, hi = db.run_readonly_sql(f'SELECT min({explore.q(date_col)}), max({explore.q(date_col)}) FROM {explore.q(t)}').iloc[0]
            if hi is not None and lo == lo:
                picked = fcols[i % 3].date_input(f"{date_col} range", (lo.date(), hi.date()), key=f"ex_dr_{t}")
                i += 1
                if isinstance(picked, (tuple, list)) and len(picked) == 2:
                    date_range = picked
        if measure in nums:
            lo, hi = db.run_readonly_sql(f'SELECT min({explore.q(measure)}), max({explore.q(measure)}) FROM {explore.q(t)}').iloc[0]
            if lo < hi:
                picked = fcols[i % 3].slider(f"{measure} range", float(lo), float(hi), (float(lo), float(hi)),
                                             key=f"ex_nr_{t}_{measure}")
                if picked != (float(lo), float(hi)):
                    num_range = (measure, *picked)

    try:
        sql = explore.build_sql(t, agg, measure, group, date_col, grain if date_col else None,
                                filters, date_range, num_range, top_n or None)
        df = db.run_readonly_sql(sql, max_rows=5000)
        title = f"{agg} of {measure or 'rows'}" + (f" by {group}" if group else "") + \
                (f" per {grain}" if date_col and grain else "")
        st.subheader(title)
        ui.result({"title": title, "sql": sql, "df": df, "chart": kind or "none"}, key="explore")
    except ValueError as e:
        st.warning(str(e), icon=":material/warning:")

# ---------- SQL ----------
def load_saved_query(name):
    ss.sql_text = explore.load_saved().get(name, ss.sql_text)


def save_current():
    name = (ss.get("sql_save_name") or "").strip()
    if name:
        explore.save_query(name, ss.sql_text)
        st.toast(f"Saved '{name}'", icon=":material/save:")


with sql_tab:
    editor, side = st.columns([3, 1])
    with side:
        st.markdown("**Tables**")
        for t in db.tables:
            with st.expander(t, icon=":material/table:"):
                st.markdown("\n".join(f"- `{c}` :gray[{k}]" for c, k in db.column_kinds(t).items()))
        saved = explore.load_saved()
        st.markdown("**Saved queries**")
        if not saved:
            st.caption("None yet.")
        for name in saved:
            with st.container(horizontal=True, vertical_alignment="center"):
                st.button(name, key=f"ld_{name}", on_click=load_saved_query, args=(name,),
                          type="tertiary", icon=":material/history:")
                st.button("Delete", key=f"del_{name}", icon=":material/close:", type="tertiary",
                          on_click=explore.delete_query, args=(name,))
        if ss.sql_history:
            st.markdown("**Recent**")
            for i, h in enumerate(ss.sql_history[:8]):
                st.button(h[:40] + ("…" if len(h) > 40 else ""), key=f"hist_{i}", type="tertiary",
                          on_click=lambda h=h: ss.update(sql_text=h), help=h)
    with editor:
        ss.setdefault("sql_text", f'SELECT *\nFROM "{db.tables[0]}"\nLIMIT 100')
        st.text_area("SQL (read-only, SELECT only)", key="sql_text", height=180)
        with st.container(horizontal=True, vertical_alignment="bottom"):
            run = st.button("Run", type="primary", icon=":material/play_arrow:", shortcut="ctrl+enter")
            st.text_input("Save as", key="sql_save_name", placeholder="Query name", width=220)
            st.button("Save", icon=":material/save:", on_click=save_current)
            sql_chart = st.segmented_control("Chart", list(ui.CHARTS), key="sql_chart",
                                             format_func=lambda k: f"{ui.CHARTS[k]} {k}")
        st.caption("Tip: Ctrl+Enter runs the query. Results are capped at 1,000 rows.")
        if run:
            ss.sql_last = ss.sql_text
            if ss.sql_text in ss.sql_history:
                ss.sql_history.remove(ss.sql_text)
            ss.sql_history.insert(0, ss.sql_text)
        if ss.get("sql_last"):
            try:
                df = db.run_readonly_sql(ss.sql_last, max_rows=1000)
                ui.result({"title": "SQL result", "sql": ss.sql_last, "df": df,
                           "chart": sql_chart or "none"}, key="sql")
            except ValueError as e:
                st.error(str(e), icon=":material/error:")

# ---------- Ask AI ----------
def add_demo(question):
    a = demo.answer(db, question)
    ss.chat.append({"id": new_id(), "role": "user", "text": question})
    ss.chat.append({"id": new_id(), "role": "assistant", "demo": True, "title": question, **a})


def ask_live(question):
    ss.chat.append({"id": new_id(), "role": "user", "text": question})
    msg = {"id": new_id(), "role": "assistant", "title": question}
    try:
        a = ss.analyst.ask(question)
        msg.update(text=a.text, sql=a.sql, df=a.df, chart=a.chart)
    except anthropic.AuthenticationError:
        msg["text"] = ":red[API key rejected.] Check ANTHROPIC_API_KEY in `.env`."
    except Exception as e:
        if is_credit_error(e):
            ss.ai_paused = ai_status()["paused"] = True
            msg["text"] = ":orange[AI paused: your API account has no credit.] Add credit, then restart the app."
        else:
            msg["text"] = f":red[AI error:] {e}"
    ss.chat.append(msg)


with ai_tab:
    ai_ready = HAS_KEY and not ss.ai_paused
    if not ai_ready:
        reason = ("No API key in `.env`." if not HAS_KEY else
                  "Your API account has no credit.")
        st.info(f"**Live AI is off.** {reason} Overview, Explore, SQL and Report all work without it. "
                "Below is a demo of the AI experience.", icon=":material/info:")
        if demo.available(db):
            with st.container(horizontal=True):
                for qn, *_ in demo.DEMOS:
                    st.button(qn, key=f"demo_{qn}", on_click=add_demo, args=(qn,), icon=":material/play_circle:")
        else:
            st.button("Load sample data for the demo", icon=":material/dataset:", on_click=load_sample,
                      key="sample_demo")
    else:
        if not ss.suggestions and st.button("Suggest questions", icon=":material/lightbulb:"):
            try:
                with st.spinner("Reading your data..."):
                    ss.suggestions = ss.analyst.overview()[1]
            except Exception as e:
                if is_credit_error(e):
                    ss.ai_paused = ai_status()["paused"] = True
                    st.rerun()
                st.warning(f"Could not get suggestions: {e}")
        if ss.suggestions:
            with st.container(horizontal=True):
                for i, qn in enumerate(ss.suggestions):
                    st.button(qn, key=f"sugg_{i}", on_click=lambda qn=qn: ss.update(pending=qn))

    for m in ss.chat:
        with st.chat_message(m["role"]):
            if m.get("demo"):
                st.badge("Demo: computed from sample data, not live AI", color="gray", icon=":material/science:")
            if m["role"] == "user":
                st.markdown(m["text"])
            else:
                ui.result(m, key=f"chat_{m['id']}")
    if ss.chat:
        st.button("Clear chat", icon=":material/delete_sweep:", type="tertiary",
                  on_click=lambda: ss.update(chat=[]))

    question = st.chat_input("Ask a question about your data", disabled=not ai_ready) or ss.pending
    ss.pending = None
    if question and ai_ready:
        with st.spinner("Analysing..."):
            ask_live(question)
        st.rerun()

# ---------- Report ----------
def move(i, step):
    j = i + step
    if 0 <= j < len(ss.report):
        ss.report[i], ss.report[j] = ss.report[j], ss.report[i]


with report_tab:
    if not ss.report:
        st.caption("Nothing pinned yet. Use **Pin to report** under any result in Explore, SQL or Ask AI.")
    else:
        with st.container(horizontal=True):
            st.download_button("Markdown", report.to_markdown(ss.report), "report.md",
                               icon=":material/download:", on_click="ignore")
            st.download_button("HTML", report.to_html(ss.report), "report.html",
                               icon=":material/download:", on_click="ignore")
            st.download_button("Excel", report.to_excel(ss.report), "report.xlsx",
                               icon=":material/download:", on_click="ignore")
        for i, it in enumerate(ss.report):
            with st.container(border=True):
                with st.container(horizontal=True, vertical_alignment="bottom"):
                    it["title"] = st.text_input("Title", it["title"], key=f"rt_{it['id']}")
                    st.button("Up", key=f"up_{it['id']}", icon=":material/arrow_upward:", type="tertiary",
                              on_click=move, args=(i, -1), disabled=i == 0)
                    st.button("Down", key=f"dn_{it['id']}", icon=":material/arrow_downward:", type="tertiary",
                              on_click=move, args=(i, 1), disabled=i == len(ss.report) - 1)
                    st.button("Remove", key=f"rr_{it['id']}", icon=":material/delete:", type="tertiary",
                              on_click=lambda i=i: ss.report.pop(i))
                it["note"] = st.text_area("Note", it["note"], key=f"rn_{it['id']}", height=68,
                                          placeholder="Add your interpretation")
                if it.get("text"):
                    ui.text(it["text"])
                if it.get("df") is not None:
                    ui.chart(it["df"], it.get("chart", "none"))
                    ui.table(it["df"], alt_text=it["title"])
