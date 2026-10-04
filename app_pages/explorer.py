import streamlit as st

import explore
import state
import ui

state.require_data()
db = state.db()
state.header("Explore", "Ask with clicks", "Choose a measure, a dimension and a period. The chart and the SQL follow.")
t = state.pick_table("ex_table")
kinds = db.column_kinds(t)
# money-like columns first and id-like columns last, so the default measure is worth summing
nums = sorted((c for c, k in kinds.items() if k == "number"), key=lambda c: (
    c.lower() == "id" or c.lower().endswith(("_id", " id")),
    not any(w in c.lower() for w in ("revenue", "sales", "amount", "total", "profit", "value"))))
texts = [c for c, k in kinds.items() if k == "text"]
dates = [c for c, k in kinds.items() if k == "date"]
NONE = "(none)"

state.valid("ex_agg", list(explore.AGGS))
agg = st.session_state.ex_agg
measure_opts = list(kinds) if agg == "Count unique" else [NONE] + nums if agg == "Count" else nums
state.valid("ex_measure", measure_opts)
state.valid("ex_group", [NONE] + texts, texts[0] if texts else NONE)
state.valid("ex_date", [NONE] + dates)
state.valid("ex_grain", list(explore.GRAINS), "month")
st.session_state.setdefault("ex_chart", "bar")
st.session_state.setdefault("ex_top", 0)

with st.container(border=True):
    c1, c2, c3, c4 = st.columns(4)
    agg = c1.selectbox("Calculate", list(explore.AGGS), key="ex_agg")
    measure = c2.selectbox("Of column", measure_opts, key="ex_measure", help="Count with (none) counts rows.")
    measure = None if measure in (None, NONE) else measure
    group = c3.selectbox("Split by", [NONE] + texts, key="ex_group")
    group = None if group == NONE else group
    date_col = c4.selectbox("Over time", [NONE] + dates, key="ex_date")
    date_col = None if date_col == NONE else date_col
    with st.container(horizontal=True, vertical_alignment="bottom"):
        grain = st.segmented_control("Time grain", explore.GRAINS, key="ex_grain", disabled=not date_col)
        kind = st.segmented_control("Chart", list(ui.CHARTS), key="ex_chart",
                                    format_func=lambda k: f"{ui.CHARTS[k]} {k}")
        top_n = st.number_input("Top N (0 = all)", 0, 1000, key="ex_top", width=160)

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
        lo, hi = db.run_readonly_sql(
            f"SELECT min({explore.q(date_col)}), max({explore.q(date_col)}) FROM {explore.q(t)}").iloc[0]
        if hi is not None and lo == lo:
            picked = fcols[i % 3].date_input(f"{date_col} range", (lo.date(), hi.date()), key=f"ex_dr_{t}")
            i += 1
            if isinstance(picked, (tuple, list)) and len(picked) == 2:
                date_range = picked
    if measure in nums:
        lo, hi = db.run_readonly_sql(
            f"SELECT min({explore.q(measure)}), max({explore.q(measure)}) FROM {explore.q(t)}").iloc[0]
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
    st.space("small")
    st.subheader(title)
    ui.result({"title": title, "sql": sql, "df": df, "chart": kind or "none"}, key="explore")
except ValueError as e:
    st.warning(str(e), icon=":material/warning:")
