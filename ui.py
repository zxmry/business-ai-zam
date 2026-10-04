"""Shared UI pieces: number formatting, charts, result cards, pin-to-report."""
import altair as alt
import pandas as pd
import streamlit as st

CHARTS = {"bar": ":material/bar_chart:", "line": ":material/show_chart:",
          "area": ":material/area_chart:", "pie": ":material/pie_chart:"}


def fmt_num(x) -> str:
    if x is None or pd.isna(x):
        return "-"
    x = float(x)
    for unit, div in (("B", 1e9), ("M", 1e6), ("K", 1e3)):
        if abs(x) >= div:
            return f"{x / div:,.1f}{unit}"
    return f"{x:,.0f}" if x == int(x) else f"{x:,.2f}"


def number_config(df: pd.DataFrame) -> dict:
    return {c: st.column_config.NumberColumn(format="localized")
            for c in df.select_dtypes("number").columns if "id" not in c.lower()}


def table(df: pd.DataFrame, alt_text: str, **kw):
    st.dataframe(df, hide_index=True, column_config=number_config(df), alt=alt_text, placeholder="–", **kw)


def chart(df: pd.DataFrame, kind: str):
    """Draw df as `kind`. x = first column; long format (x, group, value) is coloured by group."""
    if kind not in CHARTS or df is None or df.shape[1] < 2 or df.empty:
        return
    x = df.columns[0]
    nums = [c for c in df.columns[1:] if pd.api.types.is_numeric_dtype(df[c])]
    if not nums:
        return
    others = [c for c in df.columns[1:] if c not in nums]
    color = others[0] if len(others) == 1 and len(nums) == 1 else None
    y = nums[0] if color or len(nums) == 1 else nums
    label = f"{kind} chart of {', '.join([y] if isinstance(y, str) else y)} by {x}"
    if kind == "pie":
        pie = alt.Chart(df).mark_arc(innerRadius=50).encode(
            theta=alt.Theta(nums[0], type="quantitative"),
            color=alt.Color(x, type="nominal"),
            tooltip=[x, nums[0]])
        st.altair_chart(pie, alt=label)
        return
    if kind == "bar":  # keep the query's order (e.g. biggest first) instead of alphabetical
        st.bar_chart(df, x=x, y=y, color=color, sort=False, alt=label)
    else:
        {"line": st.line_chart, "area": st.area_chart}[kind](df, x=x, y=y, color=color, alt=label)


def pin(res: dict):
    ss = st.session_state
    ss.next_id += 1
    ss.report.append({"id": ss.next_id, "title": res.get("title") or "Result", "note": "",
                      "text": res.get("text", ""), "sql": res.get("sql"),
                      "df": res.get("df"), "chart": res.get("chart", "none")})
    st.toast("Pinned to report", icon=":material/push_pin:")


def text(md: str):
    """Markdown with literal dollar signs (Streamlit treats $...$ as LaTeX math)."""
    st.markdown(md.replace("$", r"\$"))


def result(res: dict, key: str):
    """Answer text, chart, table, SQL and actions for one result."""
    if res.get("text"):
        text(res["text"])
    df = res.get("df")
    if df is not None and not df.empty:
        chart(df, res.get("chart", "none"))
        table(df, alt_text=res.get("title") or "Result table")
    elif df is not None:
        st.caption("Query returned no rows.")
    if res.get("sql"):
        with st.expander("SQL used", icon=":material/code:"):
            st.code(res["sql"], language="sql")
    if df is not None and not df.empty:
        with st.container(horizontal=True):
            st.download_button("CSV", df.to_csv(index=False), "result.csv", key=f"csv_{key}",
                               icon=":material/download:", on_click="ignore", type="tertiary")
            st.button("Pin to report", key=f"pin_{key}", icon=":material/push_pin:",
                      on_click=pin, args=(res,), type="tertiary")
