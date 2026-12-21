import sqlite3
from pathlib import Path

Path("data").mkdir(exist_ok=True)
db_path = Path("data/sales.db")
if db_path.exists():
    db_path.unlink()

conn = sqlite3.connect(db_path)
cur = conn.cursor()
cur.executescript("""
CREATE TABLE customers (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    tier TEXT NOT NULL,
    region TEXT NOT NULL
);
CREATE TABLE orders (
    id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL,
    amount_usd REAL NOT NULL,
    status TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (customer_id) REFERENCES customers(id)
);
INSERT INTO customers VALUES
    (1, 'Northstar Labs', 'Enterprise', 'US'),
    (2, 'Kestrel Retail', 'Growth', 'EU'),
    (3, 'Arbor Freight', 'Enterprise', 'IN'),
    (4, 'Solstice Media', 'Starter', 'US');
INSERT INTO orders VALUES
    (101, 1, 48000, 'paid', '2026-10-12'),
    (102, 1, 12500, 'pending', '2026-11-04'),
    (103, 2, 19200, 'paid', '2026-11-18'),
    (104, 3, 64000, 'paid', '2026-12-02'),
    (105, 4, 3200, 'refunded', '2026-12-09');
""")
conn.commit()
conn.close()
print("Seeded data/sales.db")