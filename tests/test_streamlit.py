from streamlit.testing.v1 import AppTest


def sign_in(username, password):
    at = AppTest.from_file("../streamlit_app.py", default_timeout=60).run()
    at.text_input[0].input(username)
    at.text_input[1].input(password)
    at.button[0].click().run()
    return at


def test_admin_can_open_every_page():
    at = sign_in("admin", "admin123")
    for page in ["Dashboard", "Products", "Billing", "Reports"]:
        at.sidebar.radio[0].set_value(page).run()
        assert not at.exception
    for report in at.selectbox[0].options:
        at.selectbox[0].set_value(report).run()
        assert not at.exception


def test_cashier_only_sees_billing_and_can_bill():
    at = sign_in("cashier", "cashier123")
    assert at.sidebar.radio[0].options == ["Billing"]
    next(b for b in at.button if b.label == "Add item").click().run()
    next(b for b in at.button if b.label == "Create bill").click().run()
    assert not at.exception and "created" in at.success[0].value


def test_wrong_password():
    assert "Wrong" in sign_in("admin", "nope").error[0].value
