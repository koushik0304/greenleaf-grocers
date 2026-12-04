# Project Report: GreenLeaf Grocers

## 1. Problem
Paper registers and spreadsheets led to stock-outs, expiry losses, billing errors and no record of who sold what. The application keeps products, stock and sales in one database.

## 2. Design
Flask routes call plain functions in `models.py` (writes and rules) and `reports.py` (pandas analytics). SQLite is used through `sqlite3`.

### ER diagram
```mermaid
erDiagram
    USERS ||--o{ SALES : creates
    SALES ||--|{ SALE_ITEMS : contains
    PRODUCTS ||--o{ SALE_ITEMS : "sold as"
    SUPPLIERS ||--o{ PRODUCTS : supplies
    USERS { int user_id PK
        string username
        string password_hash
        string role }
    PRODUCTS { int product_id PK
        string name
        string category
        real unit_price
        int stock_qty
        int reorder_level
        date expiry_date
        int supplier_id FK
        string barcode
        int active }
    SUPPLIERS { int supplier_id PK
        string name
        string phone
        string email }
    SALES { int sale_id PK
        date sale_date
        time sale_time
        int user_id FK
        real discount_pct
        real total_amount }
    SALE_ITEMS { int sale_item_id PK
        int sale_id FK
        int product_id FK
        int quantity
        real price }
```

### Normalization
- Each column holds one value, and bill lines are in `sale_items` (1NF).
- Every non-key column depends on the whole single-column key (2NF).
- Product and user details are referenced by ID, not copied (3NF).
- Two deliberate exceptions keep history: `sale_items.price` stores the price at the time of sale, and `sales.total_amount` stores the billed total.
- `category` is a text column. A separate table would be the next step if categories gained their own attributes.

## 3. Key decisions
| Decision | Reason |
|---|---|
| One transaction per bill | A failed line leaves no partial bill or stock change |
| Stock update only if enough stock remains | Prevents overselling |
| Soft delete for products | Old bills stay readable |
| All-or-nothing CSV import | No half-imported files |
| Revenue net of discount | Reports agree with bills |

## 4. Metrics
- **Average bill value:** revenue / number of bills.
- **Stock turnover:** units sold / (current stock + half of units sold). Stock history is not stored, so average inventory is an estimate.
- **Slow-moving:** 5 or fewer units sold in the last 30 days.
- **Forecast:** average revenue for the same weekday over the previous 8 weeks. Its accuracy has not been evaluated, and the data is synthetic.

## 5. Challenges
- Keeping stock correct when one item on a bill fails.
- Deleting products without breaking past sales.
- Rejecting inputs such as negative quantities, impossible dates and `nan`.

## 6. Learnings
- Database constraints back up application validation.
- Transactions matter wherever several tables change together.
- Keeping business logic out of routes makes it easier to test.

## 7. Limitations and future work
No supplier management screen, user management screen, email alerts or login rate limiting. The billing form clears its lines after a rejected bill. A real deployment needs a production server, HTTPS and a fixed secret key.
