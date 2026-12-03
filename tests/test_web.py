import io

import pytest

from app import create_app
from app.database import get_db


def test_login_success_and_failure(client, login):
    assert b"Wrong username or password" in login(password="nope").data
    assert login().status_code == 302
    assert client.get("/").status_code == 200


def test_password_is_hashed(db):
    stored = db.execute("SELECT password_hash FROM users WHERE username='admin'").fetchone()[0]
    assert "admin-pass" not in stored


def test_pages_require_login(client):
    assert "/login" in client.get("/products").headers["Location"]


@pytest.mark.parametrize("url", ["/products", "/reports", "/products/export", "/products/new"])
def test_cashier_is_blocked_from_admin_pages(client, login, url):
    login("cashier")
    assert client.get(url).status_code == 403


def test_cashier_can_bill_and_download(client, login):
    login("cashier")
    response = client.post("/billing", data={"product_id": ["1"], "quantity": ["2"],
                                             "discount": "0"})
    assert response.headers["Location"].endswith("/bill/1")
    assert b"100.00" in client.get("/bill/1").data
    assert b"TOTAL" in client.get("/bill/1.csv").data


@pytest.mark.parametrize("name", ["daily", "monthly", "top", "category", "low_stock",
                                  "expiry", "slow", "forecast"])
def test_every_report_renders_and_exports(client, login, name):
    login()
    client.post("/billing", data={"product_id": ["1"], "quantity": ["1"]})
    for view in ("revenue", "quantity"):
        assert client.get(f"/reports?report={name}&view={view}").status_code == 200
    assert client.get(f"/reports?report={name}&format=csv").mimetype == "text/csv"


def test_bad_input_shows_message_not_crash(client, login):
    login()
    assert b"valid date" in client.get("/reports?start=banana").data
    response = client.post("/billing", data={"product_id": ["abc"], "quantity": ["x"]})
    assert response.status_code == 200 and b"whole number" in response.data
    response = client.post("/products/import", follow_redirects=True,
                           data={"file": (io.BytesIO(b"\xff\xfe\x00"), "x.csv")})
    assert b"UTF-8" in response.data


def test_csv_export_neutralises_formulas(client, login):
    login()
    client.post("/products/new", data={"name": "=1+1", "category": "X", "unit_price": "1",
                                       "stock_qty": "1", "reorder_level": "0"})
    assert b"'=1+1" in client.get("/products/export").data


def test_post_without_csrf_token_is_rejected(tmp_path):
    app = create_app({"DATABASE": str(tmp_path / "csrf.db")})
    assert app.test_client().post("/login", data={}).status_code == 400
