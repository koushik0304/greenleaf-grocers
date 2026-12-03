"""Business logic: users, products and billing. Functions take a sqlite3 connection."""
import csv
import sqlite3
from datetime import date, datetime

from werkzeug.security import check_password_hash, generate_password_hash

from .utils import ValidationError, parse_date, parse_float, parse_int

PRODUCT_FIELDS = ["name", "category", "unit_price", "stock_qty",
                  "reorder_level", "expiry_date", "barcode"]


def create_user(db, username, password, role):
    with db:
        db.execute("INSERT INTO users (username, password_hash, role) VALUES (?,?,?)",
                   (username, generate_password_hash(password), role))


def authenticate(db, username, password):
    user = db.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
    if user and check_password_hash(user["password_hash"], password):
        return user
    return None


def clean_product(data):
    name = (data.get("name") or "").strip()
    category = (data.get("category") or "").strip()
    if not name or not category:
        raise ValidationError("Name and category are required.")
    return {
        "name": name[:100],
        "category": category[:50],
        "unit_price": round(parse_float(data.get("unit_price"), "Unit price", 0.01), 2),
        "stock_qty": parse_int(data.get("stock_qty"), "Stock quantity"),
        "reorder_level": parse_int(data.get("reorder_level"), "Reorder level"),
        "expiry_date": parse_date(data.get("expiry_date"), "Expiry date"),
        "barcode": (data.get("barcode") or "").strip() or None,
    }


def _write_product(db, product, product_id=None):
    values = [product[f] for f in PRODUCT_FIELDS]
    if product_id is None:
        marks = ",".join("?" * len(PRODUCT_FIELDS))
        db.execute(f"INSERT INTO products ({','.join(PRODUCT_FIELDS)}) VALUES ({marks})", values)
    else:
        sets = ",".join(f"{f}=?" for f in PRODUCT_FIELDS)
        db.execute(f"UPDATE products SET {sets} WHERE product_id=?", values + [product_id])


def save_product(db, data, product_id=None):
    product = clean_product(data)
    try:
        with db:
            _write_product(db, product, product_id)
    except sqlite3.IntegrityError:
        raise ValidationError("A product with this name or barcode already exists "
                              "(deleted products keep their name).")


def delete_product(db, product_id):
    # Soft delete keeps past bills and reports intact.
    with db:
        db.execute("UPDATE products SET active = 0 WHERE product_id = ?", (product_id,))


def search_products(db, text="", category="", status=""):
    sql, args = "SELECT * FROM products WHERE active = 1", []
    if text:
        sql += " AND (name LIKE ? OR barcode = ?)"
        args += [f"%{text}%", text]
    if category:
        sql += " AND category = ?"
        args.append(category)
    if status == "low":
        sql += " AND stock_qty <= reorder_level"
    return db.execute(sql + " ORDER BY name", args).fetchall()


def categories(db):
    rows = db.execute("SELECT DISTINCT category FROM products WHERE active=1 ORDER BY 1")
    return [r[0] for r in rows]


def import_products(db, text):
    """All-or-nothing CSV import. Existing names are updated. Returns row count."""
    reader = csv.DictReader(text.splitlines())
    required = set(PRODUCT_FIELDS) - {"expiry_date", "barcode"}
    if not reader.fieldnames or not required <= set(reader.fieldnames):
        raise ValidationError("CSV must have columns: " + ", ".join(sorted(required)))
    count = 0
    try:
        with db:
            for line, row in enumerate(reader, start=2):
                try:
                    product = clean_product(row)
                except ValidationError as error:
                    raise ValidationError(f"Line {line}: {error}")
                old = db.execute("SELECT * FROM products WHERE name = ?",
                                 (product["name"],)).fetchone()
                if old:
                    for field in ("expiry_date", "barcode"):
                        if field not in reader.fieldnames:
                            product[field] = old[field]
                    _write_product(db, product, old["product_id"])
                    db.execute("UPDATE products SET active=1 WHERE product_id=?",
                               (old["product_id"],))
                else:
                    _write_product(db, product)
                count += 1
    except sqlite3.IntegrityError:
        raise ValidationError("Import failed: duplicate barcode.")
    if not count:
        raise ValidationError("The CSV file has no data rows.")
    return count


def create_sale(db, user_id, items, discount_pct=0, when=None):
    """items: list of (product_id, quantity). Atomic: all lines succeed or none."""
    discount = parse_float(discount_pct or 0, "Discount", 0, 100)
    wanted = {}
    for product_id, quantity in items:
        pid = parse_int(product_id, "Product", 1)
        wanted[pid] = wanted.get(pid, 0) + parse_int(quantity, "Quantity", 1)
    if not wanted:
        raise ValidationError("Add at least one item to the bill.")
    when = when or datetime.now()
    with db:
        cur = db.execute(
            "INSERT INTO sales (sale_date, sale_time, user_id, discount_pct, total_amount) "
            "VALUES (?,?,?,?,0)",
            (when.date().isoformat(), when.strftime("%H:%M:%S"), user_id, discount))
        sale_id, subtotal = cur.lastrowid, 0
        for pid, qty in wanted.items():
            p = db.execute("SELECT * FROM products WHERE product_id=? AND active=1",
                           (pid,)).fetchone()
            if not p:
                raise ValidationError("Product not found.")
            if p["expiry_date"] and p["expiry_date"] < date.today().isoformat():
                raise ValidationError(f"{p['name']} has expired and cannot be sold.")
            # Conditional update prevents overselling when two bills run at once.
            updated = db.execute(
                "UPDATE products SET stock_qty = stock_qty - ? "
                "WHERE product_id = ? AND stock_qty >= ?", (qty, pid, qty))
            if updated.rowcount == 0:
                raise ValidationError(
                    f"Only {p['stock_qty']} of {p['name']} in stock (requested {qty}).")
            db.execute("INSERT INTO sale_items (sale_id, product_id, quantity, price) "
                       "VALUES (?,?,?,?)", (sale_id, pid, qty, p["unit_price"]))
            subtotal += p["unit_price"] * qty
        total = round(subtotal * (1 - discount / 100), 2)
        db.execute("UPDATE sales SET total_amount=? WHERE sale_id=?", (total, sale_id))
    return sale_id


def get_sale(db, sale_id):
    sale = db.execute("SELECT s.*, u.username FROM sales s JOIN users u USING(user_id) "
                      "WHERE sale_id=?", (sale_id,)).fetchone()
    items = db.execute("SELECT p.name, i.quantity, i.price, i.quantity*i.price AS amount "
                       "FROM sale_items i JOIN products p USING(product_id) "
                       "WHERE sale_id=?", (sale_id,)).fetchall()
    return sale, items
