import streamlit as st

import explore
import state
import ui

state.require_data()
db, ss = state.db(), state.ss
state.header("SQL", "Write it yourself", "Read-only DuckDB SQL. One SELECT at a time; nothing you run can change the data.")


def load_saved_query(name):
    ss.sql_text = explore.load_saved().get(name, ss.sql_text)


def save_current():
    name = (ss.get("sql_save_name") or "").strip()
    if name:
        explore.save_query(name, ss.sql_text)
        st.toast(f"Saved '{name}'", icon=":material/save:")


editor, side = st.columns([3, 1], gap="large")
with side:
    st.caption("SCHEMA")
    for t in db.tables:
        with st.expander(t, icon=":material/table:"):
            st.markdown("\n".join(f"- `{c}` :gray[{k}]" for c, k in db.column_kinds(t).items()))
    saved = explore.load_saved()
    st.caption("SAVED")
    if not saved:
        st.markdown(":gray[Nothing saved yet.]")
    for name in saved:
        with st.container(horizontal=True, vertical_alignment="center"):
            st.button(name, key=f"ld_{name}", on_click=load_saved_query, args=(name,),
                      type="tertiary", icon=":material/bookmark:")
            st.button("Delete", key=f"del_{name}", icon=":material/close:", type="tertiary",
                      on_click=explore.delete_query, args=(name,))
    if ss.sql_history:
        st.caption("RECENT")
        for i, h in enumerate(ss.sql_history[:8]):
            st.button(h[:40] + ("…" if len(h) > 40 else ""), key=f"hist_{i}", type="tertiary",
                      on_click=lambda h=h: ss.update(sql_text=h), help=h)
with editor:
    ss.setdefault("sql_text", f'SELECT *\nFROM "{db.tables[0]}"\nLIMIT 100')
    st.text_area("Query", key="sql_text", height=180)
    with st.container(horizontal=True, vertical_alignment="bottom"):
        run = st.button("Run", type="primary", icon=":material/play_arrow:", shortcut="ctrl+enter")
        st.text_input("Save as", key="sql_save_name", placeholder="Query name", width=220)
        st.button("Save", icon=":material/bookmark_add:", on_click=save_current)
        sql_chart = st.segmented_control("Chart", list(ui.CHARTS), key="sql_chart",
                                         format_func=lambda k: f"{ui.CHARTS[k]} {k}")
    st.caption("Ctrl+Enter runs the query. Results are capped at 1,000 rows.")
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
