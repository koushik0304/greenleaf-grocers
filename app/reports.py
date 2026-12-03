"""pandas analytics and matplotlib charts."""
import base64
import io
from datetime import date, timedelta

import pandas as pd
from matplotlib.figure import Figure


def load_items(db, start, end):
    """One row per sale line; revenue is net of the bill discount."""
    return pd.read_sql_query(
        "SELECT s.sale_id, s.sale_date, p.product_id, p.name, p.category, i.quantity, "
        "i.quantity * i.price * (1 - s.discount_pct/100.0) AS revenue "
        "FROM sale_items i JOIN sales s USING(sale_id) JOIN products p USING(product_id) "
        "WHERE s.sale_date BETWEEN ? AND ?", db, params=(start, end))


def load_sales(db, start, end):
    return pd.read_sql_query(
        "SELECT sale_id, sale_date, total_amount FROM sales WHERE sale_date BETWEEN ? AND ?",
        db, params=(start, end))


def _period_report(db, start, end, width, label):
    sales, items = load_sales(db, start, end), load_items(db, start, end)
    if sales.empty:
        return pd.DataFrame(columns=[label, "bills", "units", "revenue"])
    sales[label] = sales.sale_date.str[:width]
    items[label] = items.sale_date.str[:width]
    out = sales.groupby(label).agg(bills=("sale_id", "count"), revenue=("total_amount", "sum"))
    out["units"] = items.groupby(label).quantity.sum()
    return out.reset_index()[[label, "bills", "units", "revenue"]].round(2)


def daily_sales(db, start, end):
    return _period_report(db, start, end, 10, "date")


def monthly_sales(db, start, end):
    return _period_report(db, start, end, 7, "month")


def top_products(db, start, end, by="revenue", limit=10):
    items = load_items(db, start, end)
    out = items.groupby(["product_id", "name"], as_index=False)[["quantity", "revenue"]].sum()
    return out.sort_values(by, ascending=False).head(limit)[
        ["name", "quantity", "revenue"]].round(2)


def category_share(db, start, end, by="revenue"):
    items = load_items(db, start, end)
    out = items.groupby("category", as_index=False)[["quantity", "revenue"]].sum()
    total = out[by].sum()
    out["share_pct"] = (out[by] / total * 100) if total else 0.0
    return out.sort_values(by, ascending=False).round(2)


def low_stock(db):
    return pd.read_sql_query(
        "SELECT name, category, stock_qty, reorder_level FROM products "
        "WHERE active=1 AND stock_qty <= reorder_level ORDER BY stock_qty", db)


def expiring(db, days=15, today=None):
    """In-stock items already expired or expiring within `days`."""
    limit = ((today or date.today()) + timedelta(days=days)).isoformat()
    return pd.read_sql_query(
        "SELECT name, category, stock_qty, expiry_date FROM products "
        "WHERE active=1 AND stock_qty > 0 AND expiry_date <= ? ORDER BY expiry_date",
        db, params=(limit,))


def slow_moving(db, days=30, threshold=5, today=None):
    """Active products with `threshold` or fewer units sold in the last `days`."""
    since = ((today or date.today()) - timedelta(days=days - 1)).isoformat()
    return pd.read_sql_query(
        "SELECT p.name, p.category, p.stock_qty, COALESCE(SUM(i.quantity),0) AS units_sold "
        "FROM products p LEFT JOIN (SELECT si.product_id, si.quantity FROM sale_items si "
        "JOIN sales s USING(sale_id) WHERE s.sale_date >= ?) i USING(product_id) "
        "WHERE p.active=1 GROUP BY p.product_id HAVING units_sold <= ? ORDER BY units_sold",
        db, params=(since, threshold))


def kpis(db, start, end):
    sales, items = load_sales(db, start, end), load_items(db, start, end)
    revenue = float(sales.total_amount.sum())
    stock = db.execute("SELECT COALESCE(SUM(stock_qty),0) FROM products WHERE active=1"
                       ).fetchone()[0]
    sold = int(items.quantity.sum())
    # Average inventory is estimated as current stock plus half of the units sold.
    average_stock = stock + sold / 2
    share = category_share(db, start, end)
    return {
        "revenue": round(revenue, 2),
        "bills": len(sales),
        "average_bill": round(revenue / len(sales), 2) if len(sales) else 0,
        "turnover": round(sold / average_stock, 2) if average_stock else 0,
        "low_stock": len(low_stock(db)),
        "top_category": share.iloc[0].category if len(share) else "-",
        "top_share": float(share.iloc[0].share_pct) if len(share) else 0,
    }


def forecast(db, days=7, history=56, today=None):
    """Next-days revenue: average of the same weekday over the last 8 full weeks."""
    today = today or date.today()
    index = pd.date_range(end=today - timedelta(days=1), periods=history)
    sales = load_sales(db, index[0].date().isoformat(), index[-1].date().isoformat())
    series = sales.groupby("sale_date").total_amount.sum()
    series.index = pd.to_datetime(series.index)
    series = series.reindex(index, fill_value=0)
    weekday = series.groupby(series.index.dayofweek).mean()
    future = pd.date_range(start=today, periods=days)
    return pd.DataFrame({"date": future.strftime("%Y-%m-%d"),
                         "forecast_revenue": [round(float(weekday[d.dayofweek]), 2)
                                              for d in future]})


def chart(labels, values, title, ylabel, kind="bar"):
    """Return a PNG data URI, or None when there is nothing to plot."""
    if not len(values):
        return None
    fig = Figure(figsize=(8, 3.6), layout="constrained")
    ax = fig.subplots()
    labels = [str(v) for v in labels]
    if kind == "line":
        ax.plot(labels, values, color="#2e7d32", marker="o", markersize=3)
        ax.set_xticks(range(0, len(labels), max(1, len(labels) // 8)))
        ax.tick_params(axis="x", rotation=30)
        ax.set_ylim(bottom=0)
        ax.set_ylabel(ylabel)
    else:
        ax.barh(labels, values, color="#2e7d32")
        ax.invert_yaxis()
        ax.set_xlabel(ylabel)
    ax.set_title(title)
    ax.spines[["top", "right"]].set_visible(False)
    buffer = io.BytesIO()
    fig.savefig(buffer, format="png", dpi=120)
    return "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode()
