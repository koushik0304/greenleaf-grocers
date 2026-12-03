import pytest

from app import create_app
from app.database import get_db
from app.models import create_user, save_product


@pytest.fixture
def app(tmp_path):
    """Every test gets its own throwaway database."""
    app = create_app({"DATABASE": str(tmp_path / "test.db"), "TESTING": True,
                      "CSRF_ENABLED": False})
    with app.app_context():
        db = get_db()
        create_user(db, "admin", "admin-pass", "admin")
        create_user(db, "cashier", "cashier-pass", "cashier")
        for name, price, stock in [("Milk", "50", "10"), ("Rice", "200", "5")]:
            save_product(db, {"name": name, "category": "Food", "unit_price": price,
                              "stock_qty": stock, "reorder_level": "3"})
    return app


@pytest.fixture
def db(app):
    with app.app_context():
        yield get_db()


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def login(client):
    def do(role="admin", password=None):
        return client.post("/login", data={"username": role,
                                           "password": password or f"{role}-pass"})
    return do
