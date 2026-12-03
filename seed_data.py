"""Create greenleaf.db with sample users, suppliers, 60 products and ~900 sales."""
import os
import random
import sys
from datetime import date, datetime, timedelta

from app import create_app
from app.database import get_db
from app.models import create_user

CATALOG = {
    "Dairy": [("Milk 1L", 62), ("Curd 500g", 40), ("Paneer 200g", 90), ("Butter 100g", 60),
              ("Cheese Slices", 140), ("Ghee 500ml", 340), ("Buttermilk 500ml", 20),
              ("Fresh Cream 250ml", 75), ("Flavoured Yogurt", 35), ("Lassi 200ml", 25)],
    "Fruits & Vegetables": [("Tomato 1kg", 40), ("Onion 1kg", 35), ("Potato 1kg", 30),
              ("Banana Dozen", 60), ("Apple 1kg", 180), ("Carrot 500g", 30), ("Spinach Bunch", 20),
              ("Orange 1kg", 90), ("Cucumber 500g", 25), ("Lemon 250g", 30)],
    "Grains & Staples": [("Basmati Rice 5kg", 550), ("Wheat Atta 5kg", 260), ("Toor Dal 1kg", 160),
              ("Moong Dal 1kg", 140), ("Sugar 1kg", 46), ("Salt 1kg", 25), ("Poha 500g", 40),
              ("Rava 500g", 35), ("Besan 500g", 60), ("Sunflower Oil 1L", 145)],
    "Beverages": [("Tea 250g", 150), ("Coffee 100g", 190), ("Orange Juice 1L", 120),
              ("Mango Drink 600ml", 40), ("Cola 750ml", 40), ("Soda 750ml", 20),
              ("Water Bottle 1L", 20), ("Green Tea Bags", 180), ("Malt Drink 500g", 270),
              ("Coconut Water", 45)],
    "Snacks": [("Potato Chips", 20), ("Glucose Biscuits", 10), ("Cream Biscuits", 30),
              ("Namkeen Mix 400g", 95), ("Instant Noodles", 14), ("Chocolate Bar", 50),
              ("Bread Loaf", 45), ("Rusk 300g", 50), ("Peanut Chikki", 40), ("Popcorn", 35)],
    "Household": [("Detergent 1kg", 120), ("Dishwash Bar", 20), ("Floor Cleaner 1L", 180),
              ("Toothpaste 150g", 95), ("Bath Soap", 38), ("Shampoo 180ml", 160),
              ("Garbage Bags", 80), ("Matchbox Pack", 12), ("Tissue Roll", 55),
              ("Mosquito Refill", 85)],
}
SHELF_DAYS = {"Dairy": (3, 40), "Fruits & Vegetables": (3, 20), "Grains & Staples": (90, 360),
              "Beverages": (60, 365), "Snacks": (10, 180), "Household": None}


def seed(days=180, today=None):
    random.seed(42)
    today = today or date.today()
    db = get_db()
    # Demo passwords for local testing only.
    create_user(db, "admin", "admin123", "admin")
    create_user(db, "cashier", "cashier123", "cashier")
    with db:
        for i, name in enumerate(["Sunrise Dairy", "FarmFresh Produce", "Metro Wholesale",
                                  "CityLine Distributors"], start=1):
            db.execute("INSERT INTO suppliers VALUES (?,?,?,?)",
                       (i, name, f"90000000{i:02d}", f"orders{i}@example.com"))
        products = []
        pid = 0
        for category, items in CATALOG.items():
            for name, price in items:
                pid += 1
                reorder = random.randint(10, 25)
                stock = random.randint(2, reorder) if pid % 8 == 0 else random.randint(40, 200)
                shelf = SHELF_DAYS[category]
                expiry = (today + timedelta(days=random.randint(*shelf))).isoformat() if shelf else None
                db.execute("INSERT INTO products VALUES (?,?,?,?,?,?,?,?,?,1)",
                           (pid, name, category, price, stock, reorder, expiry,
                            random.randint(1, 4), f"890{pid:07d}"))
                products.append((pid, price))
        # Uneven popularity gives clear best sellers and slow movers.
        weights = [0.03 if p % 11 == 0 else random.uniform(0.5, 4) for p, _ in products]
        for offset in range(days - 1, -1, -1):
            day = today - timedelta(days=offset)
            count = random.randint(3, 6) + (2 if day.weekday() >= 5 else 0)
            times = sorted(random.randint(8 * 60, 21 * 60) for _ in range(count))
            for minutes in times:
                when = datetime.combine(day, datetime.min.time()) + timedelta(minutes=minutes)
                if when > datetime.now():
                    continue
                chosen = dict(random.choices(products, weights=weights, k=random.randint(1, 6)))
                lines = [(p, random.randint(1, 4), price) for p, price in chosen.items()]
                discount = random.choice([0, 0, 0, 0, 5, 10])
                total = round(sum(q * pr for _, q, pr in lines) * (1 - discount / 100), 2)
                sale = db.execute(
                    "INSERT INTO sales (sale_date,sale_time,user_id,discount_pct,total_amount) "
                    "VALUES (?,?,?,?,?)", (day.isoformat(), when.strftime("%H:%M:%S"),
                                           random.choice([1, 2, 2, 2]), discount, total))
                db.executemany("INSERT INTO sale_items (sale_id,product_id,quantity,price) "
                               "VALUES (?,?,?,?)", [(sale.lastrowid, *line) for line in lines])


if __name__ == "__main__":
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "greenleaf.db")
    if os.path.exists(path):
        if "--reset" not in sys.argv:
            sys.exit("greenleaf.db already exists. Run: python seed_data.py --reset")
        os.remove(path)
    with create_app().app_context():
        seed()
        db = get_db()
        for table in ("products", "sales", "sale_items"):
            print(table, db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0])
