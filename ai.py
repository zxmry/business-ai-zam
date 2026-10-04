"""AI core: Claude turns a question into SQL (tool use), runs it, explains the result."""
import json
from dataclasses import dataclass, field

import anthropic
import pandas as pd

from data import Database

MODEL = "claude-sonnet-5-5"
MAX_TOOL_CALLS = 5
MAX_TOOL_CHARS = 20_000  # cap what we send back to Claude, to control cost

SYSTEM = """You are a careful business data analyst. The user has uploaded data into DuckDB tables.
Answer their questions by calling the run_sql tool (DuckDB SQL, SELECT only), then explain the result.

Rules:
- Use only the tables and columns listed below. Quote identifiers with double quotes.
- If a query errors, read the error, fix the SQL, and try again.
- Base every number in your answer on query results. Never guess or invent figures.
- State assumptions (e.g. how you interpreted "last quarter") in one short line.
- Keep answers short and plain: lead with the answer, then 1-3 supporting points.
- If the question cannot be answered from the data, say so.
- The final result table is shown to the user automatically; do not repeat all rows in text.
- End your final answer with a line exactly like: CHART: bar | line | none
  (bar for category comparisons, line for trends over time, none otherwise).

Data:
{schema}"""

TOOLS = [
    {
        "name": "run_sql",
        "description": "Run one read-only DuckDB SELECT query on the loaded tables. Returns up to 200 rows as JSON.",
        "input_schema": {
            "type": "object",
            "properties": {"sql": {"type": "string", "description": "A single SELECT statement."}},
            "required": ["sql"],
            "additionalProperties": False,
        },
        "strict": True,
    }
]


@dataclass
class Answer:
    text: str
    sql: str | None = None
    df: pd.DataFrame | None = None
    chart: str = "none"
    error: str | None = None


@dataclass
class Analyst:
    db: Database
    client: anthropic.Anthropic = field(default_factory=anthropic.Anthropic)
    history: list = field(default_factory=list)  # full message list, so follow-ups work

    def ask(self, question: str) -> Answer:
        start = len(self.history)
        try:
            return self._ask(question)
        except Exception:
            del self.history[start:]  # drop the half-finished turn so the next question starts clean
            raise

    def _ask(self, question: str) -> Answer:
        self.history.append({"role": "user", "content": question})
        system = SYSTEM.format(schema=self.db.schema_summary())
        last_sql, last_df = None, None
        for _ in range(MAX_TOOL_CALLS + 1):
            resp = self.client.messages.create(
                model=MODEL, max_tokens=16000, system=system, tools=TOOLS,
                tool_choice={"type": "auto"}, messages=self.history,
                output_config={"effort": "medium"},
            )
            # Keep content unchanged (includes thinking blocks) so tool turns stay valid.
            self.history.append({"role": "assistant", "content": resp.content})
            if resp.stop_reason == "refusal":
                return Answer("Claude declined to answer this request.", last_sql, last_df)
            if resp.stop_reason != "tool_use":
                text = "".join(b.text for b in resp.content if b.type == "text").strip()
                text, chart = _split_chart(text)
                return Answer(text or "(no answer)", last_sql, last_df, chart)
            results = []
            for b in resp.content:
                if b.type != "tool_use":
                    continue
                sql = b.input.get("sql", "")
                try:
                    df = self.db.run_readonly_sql(sql)
                    last_sql, last_df = sql, df
                    out = json.dumps(df.to_dict("records"), default=str)[:MAX_TOOL_CHARS]
                    results.append({"type": "tool_result", "tool_use_id": b.id, "content": out})
                except ValueError as e:
                    results.append({"type": "tool_result", "tool_use_id": b.id,
                                    "content": str(e), "is_error": True})
            self.history.append({"role": "user", "content": results})
        return Answer("I could not get a working query in time. Try rephrasing the question.",
                      last_sql, last_df)

    def overview(self) -> tuple[str, list[str]]:
        """Short data overview + 5 suggested questions."""
        resp = self.client.messages.create(
            model=MODEL, max_tokens=2000,
            output_config={"effort": "low", "format": {"type": "json_schema", "schema": {
                "type": "object",
                "properties": {"overview": {"type": "string"},
                               "questions": {"type": "array", "items": {"type": "string"}}},
                "required": ["overview", "questions"], "additionalProperties": False}}},
            messages=[{"role": "user", "content":
                       "Here is a dataset. Write a 2-3 sentence plain-English overview and exactly 5 "
                       "useful business questions answerable from it.\n\n" + self.db.schema_summary()}],
        )
        text = "".join(b.text for b in resp.content if b.type == "text")
        data = json.loads(text)
        return data["overview"], data["questions"][:5]


def is_credit_error(e: Exception) -> bool:
    """True when the account has no API credit (HTTP 400 'credit balance is too low')."""
    return isinstance(e, anthropic.BadRequestError) and "credit balance" in str(e).lower()


def _split_chart(text: str) -> tuple[str, str]:
    lines = text.rstrip().split("\n")
    if lines and lines[-1].strip().upper().startswith("CHART:"):
        kind = lines[-1].split(":", 1)[1].strip().lower()
        return "\n".join(lines[:-1]).strip(), kind if kind in ("bar", "line") else "none"
    return text, "none"
