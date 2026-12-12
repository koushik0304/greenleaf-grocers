"""Streamlit interface for GreenLeaf Grocers. Run: streamlit run streamlit_app.py"""
from datetime import date, timedelta

import pandas as pd
import streamlit as st

from app import create_app, models, reports
from app.database import connect, get_db
from app.utils import ValidationError, csv_response
from seed_data import seed

st.set_page_config(page_title="GreenLeaf Grocers", layout="wide")


@st.cache_resource
def setup():
    """Create the database, with sample data on first run. Returns its path."""
    flask_app = create_app()
    with flask_app.app_context():
        if not get_db().execute("SELECT 1 FROM users LIMIT 1").fetchone():
            seed()
    return flask_app.config["DATABASE"]


def to_csv(frame):
    return csv_response("x.csv", list(frame.columns), frame.values.tolist()).get_data()


def login(db):
    st.title("GreenLeaf Grocers")
    with st.form("login"):
        username = st.text_input("Username")
        password = st.text_input("Password", type="password")
        if st.form_submit_button("Log in"):
            user = models.authenticate(db, username.strip(), password)
            if user:
                st.session_state.user = {k: user[k] for k in ("user_id", "username", "role")}
                st.rerun()
            st.error("Wrong username or password.")
    st.caption("Demo logins: admin / admin123, cashier / cashier123")


def dashboard(db):
    st.header("Dashboard (last 30 days)")
    today = date.today()
    k = reports.kpis(db, (today - timedelta(days=29)).isoformat(), today.isoformat())
    cols = st.columns([1.5, 1, 1, 1, 1.3])
    cols[0].metric("Total revenue", f"Rs {k['revenue']:,.0f}")
    cols[1].metric("Average bill", f"Rs {k['average_bill']:,.0f}")
    cols[2].metric("Stock turnover", k["turnover"])
    cols[3].metric("Low-stock items", k["low_stock"])
    cols[4].metric(f"Top: {k['top_category']}", f"{k['top_share']:.1f}%")
    st.subheader("Low-stock alerts")
    st.dataframe(reports.low_stock(db), hide_index=True)
    st.subheader("Expired or expiring within 15 days")
    st.dataframe(reports.expiring(db), hide_index=True)


def products(db):
    st.header("Products")
    left, right = st.columns(2)
    query = left.text_input("Search name or barcode")
    category = right.selectbox("Category", ["All"] + models.categories(db))
    rows = models.search_products(db, query.strip(), "" if category == "All" else category)
    fields = models.PRODUCT_FIELDS
    st.dataframe(pd.DataFrame([[r[f] for f in fields] for r in rows], columns=fields), hide_index=True)
    everything = pd.DataFrame([[r[f] for f in fields] for r in models.search_products(db)], columns=fields)
    st.download_button("Export CSV", to_csv(everything), "products.csv", "text/csv")

    st.subheader("Add or edit")
    by_id = {r["product_id"]: dict(r) for r in models.search_products(db)}
    pid = st.selectbox("Product", [None] + list(by_id),
                       format_func=lambda i: "New product" if i is None else by_id[i]["name"])
    current = by_id.get(pid, {})
    with st.form(f"product-{pid}"):
        data = {f: st.text_input(f.replace("_", " ").capitalize() + (" (YYYY-MM-DD)" if f == "expiry_date" else ""),
                                 value="" if current.get(f) is None else str(current[f]), key=f"{f}-{pid}")
                for f in fields}
        if st.form_submit_button("Save"):
            try:
                models.save_product(db, data, pid)
                st.session_state.notice = "Product saved."
                st.rerun()
            except ValidationError as error:
                st.error(str(error))
    if pid and st.button("Delete this product"):
        models.delete_product(db, pid)
        st.session_state.notice = "Product deleted."
        st.rerun()

    st.subheader("Import CSV")
    upload = st.file_uploader("CSV file", type="csv")
    if upload and st.button("Import"):
        try:
            count = models.import_products(db, upload.getvalue().decode("utf-8-sig"))
            st.session_state.notice = f"Imported {count} products."
            st.rerun()
        except UnicodeDecodeError:
            st.error("The file must be a UTF-8 CSV.")
        except ValidationError as error:
            st.error(str(error))


def billing(db):
    st.header("Billing")
    cart = st.session_state.setdefault("cart", {})
    today = date.today().isoformat()
    items = {r["product_id"]: dict(r) for r in models.search_products(db)
             if r["stock_qty"] > 0 and (not r["expiry_date"] or r["expiry_date"] >= today)}
    with st.form("add", clear_on_submit=True):
        pid = st.selectbox("Product", list(items), format_func=lambda i:
                           f"{items[i]['name']} - Rs {items[i]['unit_price']:.2f}")
        qty = st.number_input("Quantity", min_value=1, step=1)
        if st.form_submit_button("Add item") and pid:
            cart[pid] = cart.get(pid, 0) + int(qty)
    for gone in [p for p in cart if p not in items]:
        del cart[gone]
    if cart:
        lines = pd.DataFrame([[items[p]["name"], q, items[p]["unit_price"], q * items[p]["unit_price"]]
                              for p, q in cart.items()], columns=["Item", "Qty", "Price", "Amount"])
        st.dataframe(lines, hide_index=True)
        discount = st.number_input("Discount %", 0.0, 100.0, 0.0)
        st.subheader(f"Total: Rs {lines.Amount.sum() * (1 - discount / 100):,.2f}")
        left, right = st.columns(2)
        if left.button("Create bill", type="primary"):
            try:
                st.session_state.last_bill = models.create_sale(
                    db, st.session_state.user["user_id"], list(cart.items()), discount)
                cart.clear()
                st.rerun()
            except ValidationError as error:
                st.error(str(error))
        if right.button("Clear bill"):
            cart.clear()
            st.rerun()
    if "last_bill" in st.session_state:
        sale, sold = models.get_sale(db, st.session_state.last_bill)
        st.success(f"Bill #{sale['sale_id']} created. Total Rs {sale['total_amount']:,.2f}. Stock updated.")
        bill = pd.DataFrame([dict(r) for r in sold])
        st.dataframe(bill, hide_index=True)
        footer = pd.DataFrame([{"name": "Discount %", "amount": sale["discount_pct"]},
                               {"name": "TOTAL", "amount": sale["total_amount"]}])
        st.download_button("Download bill (CSV)", to_csv(pd.concat([bill, footer]).fillna("")),
                           f"bill_{sale['sale_id']}.csv", "text/csv")


def report_page(db):
    st.header("Reports")
    names = {"Daily Sales": "daily", "Monthly Sales": "monthly", "Top 10 Products": "top",
             "Category Share": "category", "Low Stock": "low", "Expiry (15 days)": "expiry",
             "Slow Moving (30 days)": "slow", "7-Day Forecast": "forecast"}
    title = st.selectbox("Report", list(names))
    name = names[title]
    left, middle, right = st.columns(3)
    start = left.date_input("From", date.today() - timedelta(days=180 if name == "monthly" else 29))
    end = middle.date_input("To", date.today())
    view = right.radio("Chart view", ["Revenue", "Quantity"], horizontal=True)
    if start > end:
        st.error("Start date must not be after end date.")
        return
    s, e = start.isoformat(), end.isoformat()
    by = "quantity" if view == "Quantity" else "revenue"
    chart = None
    if name in ("daily", "monthly"):
        table = getattr(reports, f"{name}_sales")(db, s, e)
        key = "date" if name == "daily" else "month"
        chart = (key, "units" if view == "Quantity" else "revenue", st.line_chart)
    elif name in ("top", "category"):
        table = (reports.top_products if name == "top" else reports.category_share)(db, s, e, by=by)
        chart = ("name" if name == "top" else "category", by, st.bar_chart)
    elif name == "forecast":
        table = reports.forecast(db)
        chart = ("date", "forecast_revenue", st.line_chart)
    else:
        table = {"low": reports.low_stock, "expiry": reports.expiring, "slow": reports.slow_moving}[name](db)
    if table.empty:
        st.info("No data for this selection.")
        return
    if chart:
        chart[2](table, x=chart[0], y=chart[1])
    st.dataframe(table, hide_index=True)
    st.download_button("Export CSV", to_csv(table), f"{name}.csv", "text/csv")


def main():
    db = connect(setup())
    try:
        if "user" not in st.session_state:
            login(db)
            return
        user = st.session_state.user
        pages = {"Billing": billing}
        if user["role"] == "admin":
            pages = {"Dashboard": dashboard, "Products": products, "Billing": billing, "Reports": report_page}
        st.sidebar.title("GreenLeaf Grocers")
        st.sidebar.write(f"{user['username']} ({user['role']})")
        choice = st.sidebar.radio("Menu", list(pages))
        if st.sidebar.button("Log out"):
            st.session_state.clear()
            st.rerun()
        if "notice" in st.session_state:
            st.success(st.session_state.pop("notice"))
        pages[choice](db)
    finally:
        db.close()


main()
