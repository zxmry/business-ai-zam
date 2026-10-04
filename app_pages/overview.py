import streamlit as st

import state
import ui

state.require_data()
db = state.db()
state.header("Overview", "The shape of your data", "Size, coverage and quality at a glance.")
t = state.pick_table("ov_table")
k, prof, found = state.profile(t)

with st.container(horizontal=True):
    st.metric("Rows", f"{k['rows']:,}", border=True)
    st.metric("Columns", k["columns"], border=True)
    st.metric("Missing cells", f"{k['missing_pct']:.1f}%", border=True)
    st.metric("Duplicate rows", f"{k['duplicates']:,}", border=True)
    if k["date_range"]:
        col, lo, hi = k["date_range"]
        st.metric(f"Period ({col})", f"{lo:%b %Y} – {hi:%b %Y}", border=True,
                  help=f"{lo:%d %b %Y} to {hi:%d %b %Y}")

st.space("small")
left, right = st.columns([2, 1], gap="large")
with left:
    st.subheader("Columns")
    st.dataframe(prof, hide_index=True, alt=f"Column profile of {t}", placeholder="–", column_config={
        "missing %": st.column_config.ProgressColumn(min_value=0, max_value=100, format="%.1f%%"),
        "min": st.column_config.NumberColumn(format="localized"),
        "max": st.column_config.NumberColumn(format="localized"),
        "mean": st.column_config.NumberColumn(format="localized"),
        "distribution": st.column_config.BarChartColumn(help="Histogram, 10 bins"),
    })
with right:
    st.subheader("Quality notes")
    if not found:
        st.markdown(":green[:material/check_circle:] No issues found.")
    for sev, msg in found:
        icon = ":orange[:material/warning:]" if sev == "warning" else ":gray[:material/info:]"
        st.markdown(f"{icon} {msg}")

with st.expander("Preview the first 100 rows", icon=":material/table:"):
    ui.table(db.preview(t, 100), alt_text=f"First 100 rows of {t}")
