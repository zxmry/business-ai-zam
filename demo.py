"""Demo mode: shows what Ask AI looks like, using answers computed from the sample data.
Numbers are real (run through DuckDB); only the wording is pre-written. Not live AI."""

DEMO_TABLE = "sales"
REQUIRED = {"region", "product", "category", "quantity", "revenue", "order_date"}


def _region(df):
    top, total = df.iloc[0], df["revenue"].sum()
    return (f"**{top['region']}** brings in the most revenue: ${top['revenue']:,.0f}, "
            f"{top['revenue'] / total:.0%} of the ${total:,.0f} total. "
            f"Lowest is {df.iloc[-1]['region']} at ${df.iloc[-1]['revenue']:,.0f}.")


def _trend(df):
    best, worst = df.loc[df["revenue"].idxmax()], df.loc[df["revenue"].idxmin()]
    return (f"Best month was **{best['month']:%B %Y}** (${best['revenue']:,.0f}); "
            f"weakest was {worst['month']:%B %Y} (${worst['revenue']:,.0f}). "
            f"Average month: ${df['revenue'].mean():,.0f}.")


def _products(df):
    items = ", ".join(f"{r['product']} ({int(r['units']):,})" for _, r in df.iterrows())
    return f"Top 3 products by units sold: {items}."


def _aov(df):
    top = df.iloc[0]
    return (f"**{top['category']}** has the highest average order value at ${top['avg_order_value']:,.0f}. "
            "Stationery orders are small, so a few large electronics orders drive most revenue.")


def _orders(df):
    return (f"{df.iloc[0]['region']} placed the most orders ({int(df.iloc[0]['orders']):,}); "
            f"{df.iloc[-1]['region']} the fewest ({int(df.iloc[-1]['orders']):,}). Total: {int(df['orders'].sum()):,}.")


DEMOS = [
    ("Which region brings in the most revenue?",
     'SELECT region, SUM(revenue) AS revenue FROM sales GROUP BY region ORDER BY revenue DESC', _region, "bar"),
    ("How did monthly revenue trend?",
     "SELECT date_trunc('month', order_date) AS month, SUM(revenue) AS revenue FROM sales GROUP BY 1 ORDER BY 1",
     _trend, "line"),
    ("What are the top 3 products by units sold?",
     "SELECT product, SUM(quantity) AS units FROM sales GROUP BY product ORDER BY units DESC LIMIT 3",
     _products, "bar"),
    ("What is the average order value by category?",
     "SELECT category, ROUND(AVG(revenue), 2) AS avg_order_value FROM sales GROUP BY category ORDER BY 2 DESC",
     _aov, "bar"),
    ("How many orders did each region place?",
     "SELECT region, COUNT(*) AS orders FROM sales GROUP BY region ORDER BY orders DESC", _orders, "bar"),
]


def available(db) -> bool:
    return DEMO_TABLE in db.tables and REQUIRED <= set(db.column_kinds(DEMO_TABLE))


def answer(db, question: str) -> dict:
    sql, fmt, chart = next((s, f, c) for qn, s, f, c in DEMOS if qn == question)
    df = db.run_readonly_sql(sql)
    return {"text": fmt(df), "sql": sql, "df": df, "chart": chart}
