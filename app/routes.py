"""HTTP routes."""
from datetime import date, timedelta

from flask import (Blueprint, abort, flash, redirect, render_template, request,
                   session, url_for)

from . import models, reports
from .database import get_db
from .utils import ValidationError, csv_response, date_range, role_required

bp = Blueprint("main", __name__)
admin_only = role_required("admin")
logged_in = role_required()


@bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        user = models.authenticate(get_db(), request.form.get("username", "").strip(),
                                   request.form.get("password", ""))
        if user:
            session.clear()
            session.update(user_id=user["user_id"], username=user["username"],
                           role=user["role"])
            return redirect(url_for("main.dashboard"))
        flash("Wrong username or password.")
    return render_template("login.html")


@bp.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect(url_for("main.login"))


@bp.route("/")
@logged_in
def dashboard():
    if session["role"] == "cashier":
        return redirect(url_for("main.billing"))
    db = get_db()
    start = (date.today() - timedelta(days=29)).isoformat()
    return render_template("dashboard.html", k=reports.kpis(db, start, date.today().isoformat()),
                           low=reports.low_stock(db), expiry=reports.expiring(db))


@bp.route("/products")
@admin_only
def products():
    db = get_db()
    q, category, status = (request.args.get(k, "").strip() for k in ("q", "category", "status"))
    return render_template("products.html", rows=models.search_products(db, q, category, status),
                           categories=models.categories(db), q=q, category=category,
                           status=status, today=date.today().isoformat())


@bp.route("/products/new", methods=["GET", "POST"])
@bp.route("/products/<int:product_id>/edit", methods=["GET", "POST"])
@admin_only
def product_form(product_id=None):
    db = get_db()
    product = {}
    if product_id:
        product = db.execute("SELECT * FROM products WHERE product_id=? AND active=1",
                             (product_id,)).fetchone()
        if not product:
            abort(404)
    if request.method == "POST":
        try:
            models.save_product(db, request.form, product_id)
            flash("Product saved.")
            return redirect(url_for("main.products"))
        except ValidationError as error:
            flash(str(error))
            product = request.form
    return render_template("product_form.html", p=dict(product), editing=bool(product_id))


@bp.route("/products/<int:product_id>/delete", methods=["POST"])
@admin_only
def product_delete(product_id):
    models.delete_product(get_db(), product_id)
    flash("Product deleted.")
    return redirect(url_for("main.products"))


@bp.route("/products/import", methods=["POST"])
@admin_only
def product_import():
    upload = request.files.get("file")
    try:
        if not upload or not upload.filename:
            raise ValidationError("Choose a CSV file first.")
        try:
            text = upload.read().decode("utf-8-sig")
        except UnicodeDecodeError:
            raise ValidationError("The file must be a UTF-8 CSV.")
        flash(f"Imported {models.import_products(get_db(), text)} products.")
    except ValidationError as error:
        flash(str(error))
    return redirect(url_for("main.products"))


@bp.route("/products/export")
@admin_only
def product_export():
    fields = models.PRODUCT_FIELDS
    rows = models.search_products(get_db())
    return csv_response("products.csv", fields, [[r[f] for f in fields] for r in rows])


@bp.route("/billing", methods=["GET", "POST"])
@logged_in
def billing():
    db = get_db()
    if request.method == "POST":
        items = [(p, q) for p, q in zip(request.form.getlist("product_id"),
                                        request.form.getlist("quantity")) if p]
        try:
            sale_id = models.create_sale(db, session["user_id"], items,
                                         request.form.get("discount"))
            return redirect(url_for("main.bill", sale_id=sale_id))
        except ValidationError as error:
            flash(str(error))
    today = date.today().isoformat()
    sellable = [dict(r) for r in models.search_products(db)
                if r["stock_qty"] > 0 and (not r["expiry_date"] or r["expiry_date"] >= today)]
    return render_template("billing.html", products=sellable)


def _own_sale(sale_id):
    sale, items = models.get_sale(get_db(), sale_id)
    if not sale:
        abort(404)
    if session["role"] != "admin" and sale["user_id"] != session["user_id"]:
        abort(403)
    return sale, items


@bp.route("/bill/<int:sale_id>")
@logged_in
def bill(sale_id):
    sale, items = _own_sale(sale_id)
    return render_template("bill.html", sale=sale, items=items,
                           subtotal=sum(i["amount"] for i in items))


@bp.route("/bill/<int:sale_id>.csv")
@logged_in
def bill_csv(sale_id):
    sale, items = _own_sale(sale_id)
    rows = [[i["name"], i["quantity"], i["price"], round(i["amount"], 2)] for i in items]
    rows += [["Discount %", "", "", sale["discount_pct"]],
             ["TOTAL", "", "", sale["total_amount"]]]
    return csv_response(f"bill_{sale_id}.csv", ["item", "quantity", "price", "amount"], rows)


REPORTS = {
    "daily": ("Daily Sales", reports.daily_sales),
    "monthly": ("Monthly Sales", reports.monthly_sales),
    "top": ("Top 10 Products", reports.top_products),
    "category": ("Category Share", reports.category_share),
    "low_stock": ("Low Stock", lambda db, s, e: reports.low_stock(db)),
    "expiry": ("Expiry (15 days)", lambda db, s, e: reports.expiring(db)),
    "slow": ("Slow Moving (30 days)", lambda db, s, e: reports.slow_moving(db)),
    "forecast": ("7-Day Forecast", lambda db, s, e: reports.forecast(db)),
}


def _build_report(name, start, end, view):
    db = get_db()
    if name in ("top", "category"):
        by = "quantity" if view == "quantity" else "revenue"
        return REPORTS[name][1](db, start, end, by=by)
    return REPORTS[name][1](db, start, end)


@bp.route("/reports")
@admin_only
def report_page():
    name = request.args.get("report", "daily")
    if name not in REPORTS:
        abort(404)
    view = "quantity" if request.args.get("view") == "quantity" else "revenue"
    default_start = date.today() - timedelta(days=29 if name != "monthly" else 180)
    try:
        start, end = date_range(request.args, default_start)
    except ValidationError as error:
        flash(str(error))
        start, end = default_start.isoformat(), date.today().isoformat()
    table = _build_report(name, start, end, view)
    column = "units" if view == "quantity" else "revenue"
    ylabel = "Units sold" if view == "quantity" else "Revenue (Rs)"
    image = None
    title = REPORTS[name][0]
    if name in ("daily", "monthly"):
        key = "date" if name == "daily" else "month"
        image = reports.chart(table[key], table[column], title, ylabel, "line")
    elif name in ("top", "category"):
        key = "name" if name == "top" else "category"
        image = reports.chart(table[key], table["quantity" if view == "quantity" else "revenue"],
                              title, ylabel)
    elif name == "forecast":
        image = reports.chart(table.date, table.forecast_revenue, title, "Revenue (Rs)", "line")
    if request.args.get("format") == "csv":
        return csv_response(f"{name}.csv", list(table.columns), table.values.tolist())
    return render_template("reports.html", reports=REPORTS, name=name, view=view, start=start,
                           end=end, image=image, columns=list(table.columns),
                           rows=table.values.tolist(),
                           k=reports.kpis(get_db(), start, end))
