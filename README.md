# AI Business Intelligence Assistant

Upload CSV/Excel, ask questions in plain English. Claude writes SQL, DuckDB runs it, you get an answer, table, chart and the SQL used.

## Run
```bash
cp .env.example .env      # then put your key in .env (console.anthropic.com)
uv sync
uv run streamlit run app.py
```
Click **Load sample data** in the sidebar to try it.

## Test (no API key needed)
```bash
uv run pytest
```

## Files
- `data.py` — load files into DuckDB, schema summary, read-only SQL guard
- `ai.py` — Claude tool-use loop (question -> `run_sql` -> answer), follow-ups, overview
- `app.py` — Streamlit UI
- `test_core.py` — tests (Claude is faked)

## Privacy
Column names, sample rows and query results are sent to the Claude API. Do not upload data you may not share with a third party.
