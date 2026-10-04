import anthropic
import streamlit as st

import demo
import state
import ui
from ai import is_credit_error

state.require_data()
db, ss = state.db(), state.ss
state.header("Ask AI", "Ask in plain English", "The assistant writes the SQL, runs it on your data and explains the answer.")


def add_demo(question):
    a = demo.answer(db, question)
    ss.chat.append({"id": state.new_id(), "role": "user", "text": question})
    ss.chat.append({"id": state.new_id(), "role": "assistant", "demo": True, "title": question, **a})


def ask_live(question):
    ss.chat.append({"id": state.new_id(), "role": "user", "text": question})
    msg = {"id": state.new_id(), "role": "assistant", "title": question}
    try:
        a = ss.analyst.ask(question)
        msg.update(text=a.text, sql=a.sql, df=a.df, chart=a.chart)
    except anthropic.AuthenticationError:
        msg["text"] = ":red[API key rejected.] Check ANTHROPIC_API_KEY in `.env`."
    except Exception as e:
        if is_credit_error(e):
            state.pause_ai()
            msg["text"] = ":orange[AI paused: your API account has no credit.] Add credit, then restart the app."
        else:
            msg["text"] = f":red[AI error:] {e}"
    ss.chat.append(msg)


ai_ready = state.HAS_KEY and not ss.ai_paused
if not ai_ready:
    reason = "No API key in `.env`." if not state.HAS_KEY else "Your API account has no credit."
    with st.container(border=True):
        st.markdown(f"**Live AI is off.** {reason} Overview, Explore, SQL and Report all work without it. "
                    "Try the demo below: real numbers from the sample data, pre-written wording.")
        if demo.available(db):
            with st.container(horizontal=True):
                for qn, *_ in demo.DEMOS:
                    st.button(qn, key=f"demo_{qn}", on_click=add_demo, args=(qn,), icon=":material/play_arrow:")
        else:
            st.button("Load sample data for the demo", icon=":material/dataset:", on_click=state.load_sample,
                      key="sample_demo")
else:
    if not ss.suggestions and st.button("Suggest questions", icon=":material/lightbulb:"):
        try:
            with st.spinner("Reading your data..."):
                ss.suggestions = ss.analyst.overview()[1]
        except Exception as e:
            if is_credit_error(e):
                state.pause_ai()
                st.rerun()
            st.warning(f"Could not get suggestions: {e}")
    if ss.suggestions:
        with st.container(horizontal=True):
            for i, qn in enumerate(ss.suggestions):
                st.button(qn, key=f"sugg_{i}", on_click=lambda qn=qn: ss.update(pending=qn))

for m in ss.chat:
    with st.chat_message(m["role"], avatar=":material/person:" if m["role"] == "user" else "assets/mark.svg"):
        if m.get("demo"):
            st.caption("DEMO · computed from sample data, not live AI")
        if m["role"] == "user":
            st.markdown(m["text"])
        else:
            ui.result(m, key=f"chat_{m['id']}")
if ss.chat:
    st.button("Clear conversation", icon=":material/delete_sweep:", type="tertiary",
              on_click=lambda: ss.update(chat=[]))

question = st.chat_input("Ask a question about your data", disabled=not ai_ready) or ss.pending
ss.pending = None
if question and ai_ready:
    with st.spinner("Analysing..."):
        ask_live(question)
    st.rerun()
