import streamlit as st

import report
import state
import ui

state.require_data()
ss = state.ss
state.header("Report", "Your findings, in order", "Pin results from any page, add a note, arrange, then export.")


def move(i, step):
    j = i + step
    if 0 <= j < len(ss.report):
        ss.report[i], ss.report[j] = ss.report[j], ss.report[i]


if not ss.report:
    st.markdown(":gray[Nothing pinned yet. Use **Pin to report** under any result in Explore, SQL or Ask AI.]")
    st.stop()

with st.container(horizontal=True):
    st.download_button("Excel", report.to_excel(ss.report), "report.xlsx", type="primary",
                       icon=":material/download:", on_click="ignore")
    st.download_button("HTML", report.to_html(ss.report), "report.html",
                       icon=":material/download:", on_click="ignore")
    st.download_button("Markdown", report.to_markdown(ss.report), "report.md",
                       icon=":material/download:", on_click="ignore")

for i, it in enumerate(ss.report):
    st.space("small")
    with st.container(border=True):
        st.caption(f"FINDING {i + 1:02d}")
        with st.container(horizontal=True, vertical_alignment="bottom"):
            it["title"] = st.text_input("Title", it["title"], key=f"rt_{it['id']}")
            st.button("Up", key=f"up_{it['id']}", icon=":material/arrow_upward:", type="tertiary",
                      on_click=move, args=(i, -1), disabled=i == 0)
            st.button("Down", key=f"dn_{it['id']}", icon=":material/arrow_downward:", type="tertiary",
                      on_click=move, args=(i, 1), disabled=i == len(ss.report) - 1)
            st.button("Remove", key=f"rr_{it['id']}", icon=":material/close:", type="tertiary",
                      on_click=lambda i=i: ss.report.pop(i))
        it["note"] = st.text_area("Note", it["note"], key=f"rn_{it['id']}", height=68,
                                  placeholder="Add your interpretation")
        if it.get("text"):
            ui.text(it["text"])
        if it.get("df") is not None:
            ui.chart(it["df"], it.get("chart", "none"))
            ui.table(it["df"], alt_text=it["title"])
