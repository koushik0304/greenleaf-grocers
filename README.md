# GreenLeaf Grocers: Inventory & Sales Management

A Flask and SQLite web application for products, stock, billing and sales reports.

## Setup
Requires Python 3.10 or newer.

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python seed_data.py                # 60 products, about 900 sales over 6 months
python run.py                      # open http://127.0.0.1:5000
```

Use `python seed_data.py --reset` to rebuild the data. This deletes the existing database.

| Role | Username | Password | Access |
|---|---|---|---|
| Admin | admin | admin123 | Dashboard, products, billing, reports |
| Cashier | cashier | cashier123 | Billing and own bills only |

These are demo passwords. Change them before any real use.

## Streamlit version
```bash
streamlit run streamlit_app.py
```
It uses the same database and business logic. On first run it creates the sample data.
The screenshots below show the Flask version.

## Features
- Role-based login with hashed passwords and CSRF protection
- Add, edit, delete, search and filter products; CSV import and export
- Multi-item bills with discount, barcode entry and automatic stock deduction
- Bill printing (save as PDF from the print dialog) and CSV download
- Low-stock and near-expiry alerts
- Daily, monthly, top-product, category, slow-moving, low-stock and expiry reports
- Date range selector, revenue/quantity views, CSV export, 7-day forecast

## CSV import format
Required columns: `name,category,unit_price,stock_qty,reorder_level`.
Optional: `expiry_date` (YYYY-MM-DD), `barcode`. Existing names are updated.
If any row is invalid, nothing is imported.

## Tests
```bash
python -m pytest -v
```
Results are in [docs/TEST_REPORT.md](docs/TEST_REPORT.md).

## Docker (optional, not tested)
```bash
docker build -t greenleaf .
docker run -p 5000:5000 greenleaf
```
This runs Flask's development server with demo data, so use it for demos only.

## Structure
```
app/__init__.py   application setup, CSRF, error pages
app/database.py   schema and connections
app/models.py     users, products, billing
app/routes.py     web routes
app/reports.py    pandas analytics and charts
app/utils.py      validation, CSV, access control
tests/            pytest suite (temporary database per test)
seed_data.py      sample data generator
```

## Screenshots

### Login
![Login](docs/screenshots/login.png)

### Dashboard
![Dashboard](docs/screenshots/dashboard.png)

### Products
![Products](docs/screenshots/products.png)

### Billing
![Billing](docs/screenshots/billing.png)

### Bill
![Bill](docs/screenshots/bill.png)

### Daily sales
![Daily sales](docs/screenshots/report_daily.png)

### Monthly sales
![Monthly sales](docs/screenshots/report_monthly.png)

### Top products
![Top products](docs/screenshots/report_top.png)

### Category share
![Category share](docs/screenshots/report_category.png)

### Forecast
![Forecast](docs/screenshots/report_forecast.png)
