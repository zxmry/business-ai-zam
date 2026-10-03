# AI Business Intelligence Assistant — Project Plan

## Goal
A local web app. You upload business data (CSV / Excel), ask questions in plain English
("What were top 5 products by revenue last quarter?"), and get back an answer, a table,
a chart, and a short explanation. Claude writes the SQL; DuckDB runs it on your data.

## Stack (and why)
| Part | Choice | Why |
|---|---|---|
| Language | Python 3.12 | Standard for data + AI work, easiest to learn |
| UI | Streamlit | Web UI in pure Python: chat, upload, tables, charts built in |
| Data engine | DuckDB | Runs SQL directly on CSV/Excel, no server to install |
| AI | Claude API (`anthropic` SDK), model `claude-sonnet-5-5` | Strong at SQL + analysis, tool use built in |
| Charts | Streamlit native charts | No extra library |
| Packages | `uv` | Fast installs, one lockfile |

## Files (target: small)
```
Business_AI/
  app.py          # Streamlit UI: upload, chat, results, export
  data.py         # Load files into DuckDB, describe schema, run read-only SQL
  ai.py           # Claude tool-use loop: question -> SQL -> result -> answer
  test_core.py    # One test file: SQL guard, loader, tool loop with fake client
  sample_data/sales.csv
  pyproject.toml
  .env.example    # ANTHROPIC_API_KEY=
  README.md       # How to run, how it works
```

## How it works (request flow)
1. User uploads `sales.csv`. `data.py` loads it into an in-memory DuckDB table.
2. `data.py` builds a schema summary (columns, types, 5 sample rows).
3. User asks a question. `ai.py` sends question + schema to Claude with one tool: `run_sql`.
4. Claude calls `run_sql`. `data.py` rejects anything not a single `SELECT`/`WITH` query, runs it, returns rows (capped at 200).
5. On SQL error, the error goes back to Claude; it fixes and retries (max 5 tool calls).
6. Claude returns the final answer + suggested chart type. `app.py` shows answer, table, chart, and the SQL used.

## Phases

### Phase 0 — Setup (~15 min)
- Install `uv`, create project, add deps: `streamlit duckdb anthropic pandas openpyxl python-dotenv pytest`.
- Get an Anthropic API key from console.anthropic.com; put it in `.env` (never commit it).
- `git init`, `.gitignore` with `.env`, `.venv`, `__pycache__`.
- **Done when:** `uv run streamlit hello` opens in browser.

### Phase 1 — Data layer (`data.py`)
- `load_file(path_or_upload) -> table_name`: CSV and XLSX into DuckDB; table name from file name.
- `schema_summary() -> str`: all tables, columns, types, 5 sample rows.
- `run_readonly_sql(sql) -> DataFrame`: allow only one `SELECT`/`WITH` statement; row cap; clear error text.
- **Done when:** tests load `sample_data/sales.csv`, run a SELECT, and reject `DROP TABLE`.

### Phase 2 — AI core (`ai.py`)
- System prompt: role (business analyst), schema, rules (use only given tables, explain results plainly, state assumptions).
- Tool loop with `run_sql`; send errors back for self-correction; cap iterations.
- Return `{answer, sql, dataframe, chart_hint}`.
- Keep chat history so follow-ups work ("now break that down by region").
- **Done when:** test with a fake client passes; a real question on sample data returns a correct number.

### Phase 3 — UI (`app.py`)
- Sidebar: file uploader (multi-file), list of loaded tables with preview.
- Main: chat (`st.chat_input` / `st.chat_message`), each reply shows answer, table, chart, expandable SQL.
- Missing API key: clear message, not a crash.
- **Done when:** upload, ask, see chart, ask follow-up — all in browser.

### Phase 4 — Insights
- On upload: Claude produces a short data overview + 5 suggested questions (clickable).
- **Done when:** fresh upload shows overview and buttons that run the questions.

### Phase 5 — Export
- Download any result table as CSV.
- Download the whole conversation as a Markdown report (questions, answers, SQL).
- **Done when:** both downloads open correctly.

### Phase 6 — Verify
- `uv run pytest` green.
- Manual run of 10 real questions on sample data; check numbers against hand-computed values.
- Edge cases: empty file, bad Excel, huge file (100k+ rows), question unrelated to data, SQL injection attempt in the question.

### Phase 7 — Handoff + teaching
After you review and change things, a guided walkthrough in this order:
1. Running it: `uv`, virtual envs, `.env`, Streamlit dev loop.
2. `data.py`: SQL basics, DuckDB, why the read-only guard matters.
3. `ai.py`: Claude Messages API, system prompts, tool use, the agent loop, token cost.
4. `app.py`: Streamlit rerun model, session state, widgets.
5. Tests: what each test protects.
6. How to extend: new data sources, new tools, deployment.
Each step: read the code together, then a small exercise you do yourself.

## Out of scope for v1 (add later when needed)
- Login / multiple users — add when someone other than you uses it.
- Live database connectors (Postgres, Google Sheets, BigQuery) — DuckDB can attach these later with small changes.
- Cloud deployment — Streamlit Community Cloud or a small VM when ready to share.
- Scheduled reports / alerts.

## Risks
- **Wrong SQL, confident answer.** Mitigation: always show SQL and the table; sample-data checks in Phase 6.
- **API cost.** Mitigation: row cap, iteration cap, schema summary instead of full data.
- **Data privacy.** Schema + sample rows + query results go to the Claude API. Do not upload data you are not allowed to share with a third-party API.
