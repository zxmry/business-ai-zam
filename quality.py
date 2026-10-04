"""Offline data profiling: KPIs, per-column profile, data-quality issues. No AI."""
import pandas as pd


def kpis(df: pd.DataFrame) -> dict:
    cells = df.size or 1
    dates = df.select_dtypes("datetime")
    date_range = None
    if not dates.empty:
        col = dates.columns[0]
        date_range = (col, dates[col].min(), dates[col].max())
    return {
        "rows": len(df),
        "columns": df.shape[1],
        "missing_pct": 100 * df.isna().sum().sum() / cells,
        "duplicates": int(df.duplicated().sum()),
        "date_range": date_range,
    }


def column_profile(df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for c in df.columns:
        s = df[c]
        num = pd.api.types.is_numeric_dtype(s) and not pd.api.types.is_bool_dtype(s)
        top = s.mode(dropna=True)
        rows.append({
            "column": c,
            "type": "number" if num else "date" if pd.api.types.is_datetime64_any_dtype(s) else "text",
            "missing %": round(100 * s.isna().mean(), 1),
            "unique": int(s.nunique()),
            "top value": str(top.iloc[0]) if len(top) else "",
            "min": s.min() if num else None,
            "max": s.max() if num else None,
            "mean": round(float(s.mean()), 2) if num else None,
            "distribution": s.dropna().value_counts(bins=10, sort=False).tolist() if num and s.nunique() > 1 else None,
        })
    return pd.DataFrame(rows)


def outlier_count(s: pd.Series) -> int:
    """Values outside 1.5 x IQR (the standard box-plot rule)."""
    s = s.dropna()
    if s.nunique() < 5:
        return 0
    q1, q3 = s.quantile([0.25, 0.75])
    iqr = q3 - q1
    return int(((s < q1 - 1.5 * iqr) | (s > q3 + 1.5 * iqr)).sum())


def issues(df: pd.DataFrame) -> list[tuple[str, str]]:
    """List of (severity, message). severity: 'warning' | 'info'."""
    out = []
    dup = int(df.duplicated().sum())
    if dup:
        out.append(("warning", f"{dup:,} duplicate rows."))
    for c in df.columns:
        s = df[c]
        miss = s.isna().mean()
        if miss > 0.2:
            out.append(("warning", f"`{c}` is {miss:.0%} empty."))
        elif miss > 0:
            out.append(("info", f"`{c}` has {int(s.isna().sum()):,} empty values."))
        if s.nunique(dropna=True) == 1 and len(s) > 1:
            out.append(("info", f"`{c}` has the same value in every row."))
        if pd.api.types.is_numeric_dtype(s) and not pd.api.types.is_bool_dtype(s):
            n = outlier_count(s)
            if n:
                out.append(("info", f"`{c}` has {n:,} outliers (outside 1.5 x IQR)."))
    return out
