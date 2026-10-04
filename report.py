"""Report export: Markdown, single-file HTML, Excel. Items are dicts: title, note, sql, df."""
import html
import io

import pandas as pd


def to_markdown(items) -> str:
    out = ["# Analysis report\n"]
    for it in items:
        out.append(f"## {it['title']}\n")
        if it.get("note"):
            out.append(it["note"] + "\n")
        if it.get("text"):
            out.append(it["text"] + "\n")
        if it.get("df") is not None:
            out.append(_md_table(it["df"].head(50)) + "\n")
        if it.get("sql"):
            out.append(f"```sql\n{it['sql']}\n```\n")
    return "\n".join(out)


def _md_table(df: pd.DataFrame) -> str:
    cell = lambda v: "" if pd.isna(v) else str(v).replace("|", "\\|")
    rows = [list(map(str, df.columns)), ["---"] * df.shape[1]]
    rows += [[cell(v) for v in r] for r in df.itertuples(index=False)]
    return "\n".join("| " + " | ".join(r) + " |" for r in rows)


def to_html(items) -> str:
    parts = []
    for it in items:
        parts.append(f"<section><h2>{html.escape(it['title'])}</h2>")
        for key in ("note", "text"):
            if it.get(key):
                parts.append(f"<p>{html.escape(it[key])}</p>")
        if it.get("df") is not None:
            parts.append(it["df"].head(200).to_html(index=False, border=0, na_rep=""))
        if it.get("sql"):
            parts.append(f"<pre>{html.escape(it['sql'])}</pre>")
        parts.append("</section>")
    return f"""<!doctype html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Analysis report</title>
<style>
body{{font-family:system-ui,sans-serif;max-width:960px;margin:2rem auto;padding:0 16px;color:#111}}
section{{border:1px solid #ddd;border-radius:8px;padding:1rem;margin:1rem 0;overflow-x:auto}}
table{{border-collapse:collapse;width:100%;font-size:14px}}
th,td{{padding:4px 8px;border-bottom:1px solid #eee;text-align:left}}
pre{{background:#f5f5f5;padding:8px;border-radius:6px;white-space:pre-wrap}}
</style></head><body><h1>Analysis report</h1>{''.join(parts)}</body></html>"""


def to_excel(items) -> bytes:
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as xw:
        used = set()
        for i, it in enumerate(items, 1):
            if it.get("df") is None:
                continue
            name = "".join(ch for ch in it["title"] if ch not in r'[]:*?/\\')[:28] or f"Result {i}"
            while name in used:
                name = f"{name[:25]}_{i}"
            used.add(name)
            df = it["df"].copy()
            for c in df.select_dtypes("datetimetz").columns:  # Excel cannot store time zones
                df[c] = df[c].dt.tz_localize(None)
            df.to_excel(xw, sheet_name=name, index=False)
    return buf.getvalue()
