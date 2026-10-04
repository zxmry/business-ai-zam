# Roadmap — enhancements that need NO API credit

**Status (2026-10-04):** phases A–H done. Phase I waits for API credit.
Not done from H: README screenshots (add once the UI settles).

Rule for this roadmap: every item works with no API key and no credit.
The AI chat stays as it is and switches on when a key with credit is added.

## Idea
Right now the app is only useful with credit. Make it useful without it:
the AI chat becomes one tab among several, and the rest of the app does real work offline.

## Phase A — Foundation (do first, everything else builds on it)
- Handle "no key / no credit" gracefully: the app opens fully, the Ask AI tab shows a friendly
  banner instead of an error. Detect the 400 credit error and show "AI paused: add credit".
- Split `app.py` into tabs: **Overview · Explore · SQL · Ask AI · Report**.
- Move UI helpers (cards, charts) into `ui.py` so `app.py` stays short.
- Theme in `.streamlit/config.toml` (colours, font, dark/light).
- **Done when:** app runs with an empty `.env` and no screen shows an error.

## Phase B — Overview tab (no AI)
- KPI cards: row count, column count, date range, missing-value %.
- Auto data-quality report: nulls per column, duplicate rows, constant columns, outliers.
- Column profile: type, unique count, top values, min/max/mean, small histogram.
- **Done when:** loading sample data shows a full profile instantly.

## Phase C — Explore tab (no AI, point-and-click analysis)
- Pickers: table, metric (sum/avg/count), column to group by, date grain (day/week/month).
- Filters: date range, category multiselect, numeric range.
- Builds the SQL itself and runs it through the existing `run_readonly_sql` guard.
- Chart picker: bar, line, area, pie; sort and top-N controls.
- Show the generated SQL so the user can learn from it.
- **Done when:** "revenue by region by month, top 5" is answerable with clicks only.

## Phase D — SQL tab
- SQL editor with run button, results table, chart, CSV download.
- Query history and saved queries (stored in a local JSON file).
- Schema browser beside the editor (tables, columns, types).
- Same read-only guard as the AI path.
- **Done when:** user can write, save and re-run a query.

## Phase E — Demo mode (shows the AI experience without credit)
- A few pre-computed sample questions on `sales.csv` with answers, SQL and charts,
  clearly labelled "demo, not live AI".
- Lets you test the Ask AI layout and chat UI end to end.
- Optional later: free local model (Ollama) behind the same `Analyst` interface.
  Needs a decision when we get there: quality is lower than Claude.

## Phase F — UI/UX polish
- Empty states with guidance ("Upload a file or load sample data").
- Loading skeletons, success/error toasts, consistent spacing and icons.
- Sidebar: file list with remove button, row counts, "clear all".
- Chart styling: consistent colour palette, number formatting ($, %, thousands).
- Responsive layout check at phone width.
- Keyboard-friendly: Enter to run, focus on the input.

## Phase G — Report tab and export
- Pin any result (from Explore, SQL or AI) to a report; reorder and add notes.
- Export report as Markdown and a single self-contained HTML file.
- Excel export with one sheet per result.

## Phase H — Quality and structure
- Tests for every new feature (profile, query builder, saved queries, formatting).
- Edge cases: duplicate column names, spaces and symbols in names, huge files, Excel with
  several sheets (let the user pick sheets), dates stored as text.
- Add a CI check on GitHub that runs `uv run pytest`.
- Update README with screenshots.

## Phase I — When credit arrives (the original Phase 6)
- Verify AI answers against hand-computed numbers.
- Add the refusal fallback, streaming answers, cost counter in the sidebar.

## Order and size
| Order | Phase | Size |
|---|---|---|
| 1 | A Foundation | small |
| 2 | B Overview | small |
| 3 | C Explore | large (most value) |
| 4 | D SQL tab | medium |
| 5 | F Polish | medium |
| 6 | G Report | medium |
| 7 | E Demo mode | small |
| 8 | H Quality | medium |
| 9 | I Real AI checks | needs credit |

## Teaching hook
Each phase ends with a short lesson on what was built (tabs, caching, SQL generation,
testing), so the learning path continues while the app grows.
