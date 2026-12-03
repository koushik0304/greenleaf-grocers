from datetime import date

import pytest

from app import models, reports
from app.utils import ValidationError


def stock(db, pid):
    return db.execute("SELECT stock_qty FROM products WHERE product_id=?", (pid,)).fetchone()[0]


def count(db, table):
    return db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]


def test_total_with_discount(db):
    sale_id = models.create_sale(db, 1, [(1, 2), (2, 1)], 10)
    assert models.get_sale(db, sale_id)[0]["total_amount"] == 270.0


def test_stock_is_deducted(db):
    models.create_sale(db, 1, [(1, 4)])
    assert stock(db, 1) == 6


def test_cannot_oversell_and_nothing_changes(db):
    with pytest.raises(ValidationError, match="Only 5"):
        models.create_sale(db, 1, [(1, 2), (2, 6)])
    assert (stock(db, 1), stock(db, 2), count(db, "sales"), count(db, "sale_items")) == (10, 5, 0, 0)


def test_duplicate_lines_are_combined(db):
    with pytest.raises(ValidationError):
        models.create_sale(db, 1, [(2, 3), (2, 3)])
    assert stock(db, 2) == 5


@pytest.mark.parametrize("quantity", [-1, 0, "abc", "1.5"])
def test_bad_quantity_rejected(db, quantity):
    with pytest.raises(ValidationError):
        models.create_sale(db, 1, [(1, quantity)])


@pytest.mark.parametrize("discount", [-5, 101, "nan"])
def test_bad_discount_rejected(db, discount):
    with pytest.raises(ValidationError):
        models.create_sale(db, 1, [(1, 1)], discount)


def test_expired_product_rejected(db):
    with db:
        db.execute("UPDATE products SET expiry_date='2000-01-01' WHERE product_id=1")
    with pytest.raises(ValidationError, match="expired"):
        models.create_sale(db, 1, [(1, 1)])


@pytest.mark.parametrize("field,value", [("expiry_date", "2026-02-30"), ("unit_price", "-1"),
                                         ("stock_qty", "-2"), ("name", " ")])
def test_bad_product_rejected(db, field, value):
    data = {"name": "Tea", "category": "Drinks", "unit_price": "10",
            "stock_qty": "1", "reorder_level": "1", field: value}
    with pytest.raises(ValidationError):
        models.save_product(db, data)


def test_csv_import_is_all_or_nothing(db):
    header = "name,category,unit_price,stock_qty,reorder_level\n"
    with pytest.raises(ValidationError, match="Line 3"):
        models.import_products(db, header + "Tea,Drinks,10,5,1\nJam,Food,-4,5,1\n")
    assert count(db, "products") == 2
    assert models.import_products(db, header + "Tea,Drinks,10,5,1\nMilk,Food,55,20,3\n") == 2
    assert count(db, "products") == 3 and stock(db, 1) == 20


def test_reports_and_kpis(db):
    models.create_sale(db, 1, [(1, 8)])
    today = date.today().isoformat()
    k = reports.kpis(db, today, today)
    assert (k["revenue"], k["bills"], k["average_bill"], k["low_stock"]) == (400, 1, 400, 1)
    assert k["top_share"] == 100
    assert reports.daily_sales(db, today, today).units.iloc[0] == 8
    assert reports.top_products(db, today, today).name.iloc[0] == "Milk"
    assert list(reports.slow_moving(db).name) == ["Rice"]
    assert len(reports.forecast(db)) == 7


def test_empty_reports_do_not_crash(db):
    assert reports.daily_sales(db, "2000-01-01", "2000-01-02").empty
    assert reports.kpis(db, "2000-01-01", "2000-01-02")["average_bill"] == 0
