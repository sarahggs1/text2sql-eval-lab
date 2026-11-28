"""A small, reproducible e-commerce database in SQLite (fictitious data)."""

from __future__ import annotations

import sqlite3
from datetime import date, timedelta

import numpy as np

COUNTRIES = ["France", "Germany", "Spain", "Italy", "Belgium", "Netherlands"]
CATEGORIES = ["Books", "Electronics", "Home", "Sports", "Beauty", "Toys"]
STATUSES = ["delivered", "cancelled", "returned"]

SCHEMA = """
CREATE TABLE customers (customer_id INTEGER PRIMARY KEY, name TEXT, country TEXT, signup_date TEXT, segment TEXT);
CREATE TABLE products (product_id INTEGER PRIMARY KEY, name TEXT, category TEXT, price REAL);
CREATE TABLE orders (order_id INTEGER PRIMARY KEY, customer_id INTEGER REFERENCES customers, order_date TEXT, status TEXT);
CREATE TABLE order_items (order_id INTEGER REFERENCES orders, product_id INTEGER REFERENCES products, quantity INTEGER, unit_price REAL);
"""


def build(seed: int = 0) -> sqlite3.Connection:
    rng = np.random.default_rng(seed)
    con = sqlite3.connect(":memory:")
    con.executescript(SCHEMA)
    start = date(2025, 1, 1)
    customers = []
    for i in range(1, 301):
        signup = start - timedelta(days=int(rng.integers(0, 400)))
        customers.append((i, f"Customer {i:03d}", str(rng.choice(COUNTRIES, p=[.3, .25, .15, .12, .1, .08])),
                          signup.isoformat(), "business" if rng.random() < 0.25 else "consumer"))
    con.executemany("INSERT INTO customers VALUES (?,?,?,?,?)", customers)
    products = []
    for i in range(1, 61):
        cat = CATEGORIES[(i - 1) % len(CATEGORIES)]
        products.append((i, f"{cat} item {i:02d}", cat, round(float(rng.lognormal(3.6, 0.8)), 2)))
    con.executemany("INSERT INTO products VALUES (?,?,?,?)", products)
    price = {p[0]: p[3] for p in products}
    orders, items = [], []
    active = rng.choice(np.arange(1, 301), size=270, replace=False)       # 30 customers never order
    for oid in range(1, 2001):
        cid = int(rng.choice(active))
        d = start + timedelta(days=int(rng.integers(0, 546)))            # 2025-01-01 .. 2026-06-30
        orders.append((oid, cid, d.isoformat(), str(rng.choice(STATUSES, p=[.84, .08, .08]))))
        for pid in rng.choice(np.arange(1, 61), size=int(rng.integers(1, 5)), replace=False):
            items.append((oid, int(pid), int(rng.integers(1, 4)), price[int(pid)]))
    con.executemany("INSERT INTO orders VALUES (?,?,?,?)", orders)
    con.executemany("INSERT INTO order_items VALUES (?,?,?,?)", items)
    con.commit()
    return con
