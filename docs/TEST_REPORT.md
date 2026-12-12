# Test Report

Run date: 2026-12-04 | Command: `python -m pytest -v`

Coverage: billing logic, stock deduction, validation, login, access control, CSV import, reports and the Streamlit interface.
The Flask tests use temporary databases. The Streamlit tests use the local sample database.

```
============================= test session starts ==============================
platform linux -- Python 3.13.18, pytest-9.1.1, pluggy-1.6.0 -- python
rootdir: .
configfile: pytest.ini
testpaths: tests
plugins: anyio-4.15.1, platformdirs-4.13.5
collecting ... collected 41 items

tests/test_billing.py::test_total_with_discount PASSED                   [  2%]
tests/test_billing.py::test_stock_is_deducted PASSED                     [  4%]
tests/test_billing.py::test_cannot_oversell_and_nothing_changes PASSED   [  7%]
tests/test_billing.py::test_duplicate_lines_are_combined PASSED          [  9%]
tests/test_billing.py::test_bad_quantity_rejected[-1] PASSED             [ 12%]
tests/test_billing.py::test_bad_quantity_rejected[0] PASSED              [ 14%]
tests/test_billing.py::test_bad_quantity_rejected[abc] PASSED            [ 17%]
tests/test_billing.py::test_bad_quantity_rejected[1.5] PASSED            [ 19%]
tests/test_billing.py::test_bad_discount_rejected[-5] PASSED             [ 21%]
tests/test_billing.py::test_bad_discount_rejected[101] PASSED            [ 24%]
tests/test_billing.py::test_bad_discount_rejected[nan] PASSED            [ 26%]
tests/test_billing.py::test_expired_product_rejected PASSED              [ 29%]
tests/test_billing.py::test_bad_product_rejected[expiry_date-2026-02-30] PASSED [ 31%]
tests/test_billing.py::test_bad_product_rejected[unit_price--1] PASSED   [ 34%]
tests/test_billing.py::test_bad_product_rejected[stock_qty--2] PASSED    [ 36%]
tests/test_billing.py::test_bad_product_rejected[name- ] PASSED          [ 39%]
tests/test_billing.py::test_csv_import_is_all_or_nothing PASSED          [ 41%]
tests/test_billing.py::test_reports_and_kpis PASSED                      [ 43%]
tests/test_billing.py::test_empty_reports_do_not_crash PASSED            [ 46%]
tests/test_streamlit.py::test_admin_can_open_every_page PASSED           [ 48%]
tests/test_streamlit.py::test_cashier_only_sees_billing_and_can_bill PASSED [ 51%]
tests/test_streamlit.py::test_wrong_password PASSED                      [ 53%]
tests/test_web.py::test_login_success_and_failure PASSED                 [ 56%]
tests/test_web.py::test_password_is_hashed PASSED                        [ 58%]
tests/test_web.py::test_pages_require_login PASSED                       [ 60%]
tests/test_web.py::test_cashier_is_blocked_from_admin_pages[/products] PASSED [ 63%]
tests/test_web.py::test_cashier_is_blocked_from_admin_pages[/reports] PASSED [ 65%]
tests/test_web.py::test_cashier_is_blocked_from_admin_pages[/products/export] PASSED [ 68%]
tests/test_web.py::test_cashier_is_blocked_from_admin_pages[/products/new] PASSED [ 70%]
tests/test_web.py::test_cashier_can_bill_and_download PASSED             [ 73%]
tests/test_web.py::test_every_report_renders_and_exports[daily] PASSED   [ 75%]
tests/test_web.py::test_every_report_renders_and_exports[monthly] PASSED [ 78%]
tests/test_web.py::test_every_report_renders_and_exports[top] PASSED     [ 80%]
tests/test_web.py::test_every_report_renders_and_exports[category] PASSED [ 82%]
tests/test_web.py::test_every_report_renders_and_exports[low_stock] PASSED [ 85%]
tests/test_web.py::test_every_report_renders_and_exports[expiry] PASSED  [ 87%]
tests/test_web.py::test_every_report_renders_and_exports[slow] PASSED    [ 90%]
tests/test_web.py::test_every_report_renders_and_exports[forecast] PASSED [ 92%]
tests/test_web.py::test_bad_input_shows_message_not_crash PASSED         [ 95%]
tests/test_web.py::test_csv_export_neutralises_formulas PASSED           [ 97%]
tests/test_web.py::test_post_without_csrf_token_is_rejected PASSED       [100%]

============================= 41 passed in 10.49s ==============================
```
