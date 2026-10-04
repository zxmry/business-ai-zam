# AI Business Intelligence Assistant

Upload a CSV or Excel file and analyse it in your browser. Profile data quality, build charts with clicks, write SQL, ask questions in plain English, and export a report.

## Features
| Page | What it does | Needs API credit? |
|---|---|---|
| **Overview** | Row/column counts, date range, data-quality issues (duplicates, missing values, outliers), per-column profile with mini histograms | No |
| **Explore** | Point-and-click analysis: sum/average/count by category and over time, filters, top N, bar/line/area/pie charts. Shows the SQL it writes | No |
| **SQL** | Write read-only SQL, schema browser, query history, saved queries (Ctrl+Enter runs) | No |
| **Ask AI** | Plain-English questions; AI writes and runs the SQL, then explains the result. Without credit, a demo mode shows the experience using real numbers from the sample data | Yes (demo: no) |
| **Report** | Pin results from any tab, add notes, reorder, export to Markdown, HTML or Excel | No |

Also: multi-sheet Excel (each sheet becomes a table), automatic date detection, messy column-name cleanup, remove/clear tables, light/dark theme follows your system.

## Run
```bash
uv sync
uv run streamlit run app.py
```
Click **Load sample data** to try it. For live AI, copy `.env.example` to `.env` and add an `ANTHROPIC_API_KEY` from an account with credit.

## Test (no API key needed)
```bash
uv run pytest
```
Tests also run on GitHub on every push (`.github/workflows/test.yml`).

## Design
"Ivory & Ink": ivory paper, ink text, oxblood and brass accents, Newsreader serif headings with Geist body text, top navigation. A "Midnight" dark variant follows your system setting. Theme lives in `.streamlit/config.toml`; logo in `assets/`.

## Files
- `app.py` — entry point: logo, sidebar data library, top navigation
- `app_pages/` — one file per page: `overview.py`, `explorer.py`, `sql_lab.py`, `ask_ai.py`, `report_builder.py`
- `state.py` — session state, shared actions, page header and landing page
- `ui.py` — shared UI pieces: charts, result cards, number formatting, pin to report
- `data.py` — loads files into DuckDB, cleans columns, read-only SQL guard
- `quality.py` — data profiling and quality checks
- `explore.py` — click-to-SQL query builder and saved queries
- `report.py` — Markdown / HTML / Excel export
- `ai.py` — AI tool-use loop (question → `run_sql` → answer)
- `demo.py` — demo answers for the sample data
- `test_core.py`, `test_features.py`, `test_app.py` — tests

## Safety
- SQL is limited to a single `SELECT`; the database cannot read or write files on disk.
- With live AI on, column names, sample rows and query results are sent to the AI API. Do not upload data you may not share with a third party.
