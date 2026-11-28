"""30 business questions with gold SQL, difficulty and the skill each one tests."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Item:
    qid: str
    question: str
    sql: str
    difficulty: str        # easy, medium, hard
    skill: str             # filter, aggregation, join, dates, ranking, nested


REV = "oi.quantity * oi.unit_price"
_ITEMS = [
    ("How many customers are there?", "SELECT COUNT(*) FROM customers", "easy", "aggregation"),
    ("How many customers are based in France?", "SELECT COUNT(*) FROM customers WHERE country = 'France'", "easy", "filter"),
    ("List the products of the Books category.", "SELECT name FROM products WHERE category = 'Books'", "easy", "filter"),
    ("What is the average product price?", "SELECT AVG(price) FROM products", "easy", "aggregation"),
    ("How many orders were cancelled?", "SELECT COUNT(*) FROM orders WHERE status = 'cancelled'", "easy", "filter"),
    ("What is the most expensive product?", "SELECT name FROM products ORDER BY price DESC LIMIT 1", "easy", "ranking"),
    ("How many orders were placed in 2025?",
     "SELECT COUNT(*) FROM orders WHERE order_date >= '2025-01-01' AND order_date < '2026-01-01'", "easy", "dates"),
    ("How many products cost more than 100 euros?", "SELECT COUNT(*) FROM products WHERE price > 100", "easy", "filter"),
    ("How many business customers are there?", "SELECT COUNT(*) FROM customers WHERE segment = 'business'", "easy", "filter"),
    ("Which countries do our customers come from?", "SELECT DISTINCT country FROM customers", "easy", "filter"),
    ("How many orders are there per status?", "SELECT status, COUNT(*) FROM orders GROUP BY status", "medium", "aggregation"),
    ("How many customers per country, largest first?",
     "SELECT country, COUNT(*) AS n FROM customers GROUP BY country ORDER BY n DESC", "medium", "ranking"),
    ("What is the total revenue of delivered orders?",
     f"SELECT SUM({REV}) FROM order_items oi JOIN orders o ON o.order_id = oi.order_id WHERE o.status = 'delivered'", "medium", "join"),
    ("What is the delivered revenue per product category?",
     f"SELECT p.category, SUM({REV}) FROM order_items oi JOIN orders o ON o.order_id = oi.order_id "
     "JOIN products p ON p.product_id = oi.product_id WHERE o.status = 'delivered' GROUP BY p.category", "medium", "join"),
    ("How many items does an order contain on average?",
     "SELECT AVG(n) FROM (SELECT order_id, SUM(quantity) AS n FROM order_items GROUP BY order_id)", "medium", "nested"),
    ("Who are the 5 customers with the most orders?",
     "SELECT c.name, COUNT(*) AS n FROM orders o JOIN customers c ON c.customer_id = o.customer_id "
     "GROUP BY c.customer_id ORDER BY n DESC, c.customer_id LIMIT 5", "medium", "ranking"),
    ("How many orders were placed each month of 2025?",
     "SELECT strftime('%Y-%m', order_date) AS m, COUNT(*) FROM orders WHERE order_date >= '2025-01-01' "
     "AND order_date < '2026-01-01' GROUP BY m ORDER BY m", "medium", "dates"),
    ("How many different customers ordered in 2026?",
     "SELECT COUNT(DISTINCT customer_id) FROM orders WHERE order_date >= '2026-01-01'", "medium", "dates"),
    ("What is the average value of a delivered order?",
     f"SELECT AVG(v) FROM (SELECT o.order_id, SUM({REV}) AS v FROM orders o JOIN order_items oi ON oi.order_id = o.order_id "
     "WHERE o.status = 'delivered' GROUP BY o.order_id)", "medium", "nested"),
    ("What share of orders is returned in each country?",
     "SELECT c.country, AVG(o.status = 'returned') FROM orders o JOIN customers c ON c.customer_id = o.customer_id "
     "GROUP BY c.country", "medium", "join"),
    ("Which customers have never placed an order?",
     "SELECT name FROM customers WHERE customer_id NOT IN (SELECT customer_id FROM orders)", "hard", "nested"),
    ("What is the best-selling product, in quantity, of each category?",
     "SELECT category, name FROM (SELECT p.category, p.name, ROW_NUMBER() OVER (PARTITION BY p.category "
     "ORDER BY SUM(oi.quantity) DESC, p.product_id) AS rk FROM order_items oi JOIN products p ON p.product_id = oi.product_id "
     "GROUP BY p.product_id) WHERE rk = 1", "hard", "ranking"),
    ("Which customers spent more than 1,000 euros on delivered orders?",
     f"SELECT c.name FROM customers c JOIN orders o ON o.customer_id = c.customer_id JOIN order_items oi ON oi.order_id = o.order_id "
     f"WHERE o.status = 'delivered' GROUP BY c.customer_id HAVING SUM({REV}) > 1000", "hard", "join"),
    ("Which month had the highest delivered revenue?",
     f"SELECT strftime('%Y-%m', o.order_date) AS m, SUM({REV}) AS r FROM orders o JOIN order_items oi ON oi.order_id = o.order_id "
     "WHERE o.status = 'delivered' GROUP BY m ORDER BY r DESC LIMIT 1", "hard", "dates"),
    ("What share of revenue comes from the top 10 products?",
     "SELECT SUM(r) * 1.0 / (SELECT SUM(quantity * unit_price) FROM order_items) FROM (SELECT product_id, "
     "SUM(quantity * unit_price) AS r FROM order_items GROUP BY product_id ORDER BY r DESC LIMIT 10)", "hard", "nested"),
    ("How many customers placed more than 10 orders?",
     "SELECT COUNT(*) FROM (SELECT customer_id FROM orders GROUP BY customer_id HAVING COUNT(*) > 10)", "hard", "nested"),
    ("How many days pass on average between signup and first order?",
     "SELECT AVG(julianday(x.f) - julianday(c.signup_date)) FROM customers c JOIN (SELECT customer_id, MIN(order_date) AS f "
     "FROM orders GROUP BY customer_id) x ON x.customer_id = c.customer_id", "hard", "dates"),
    ("Which German business customers bought a product priced over 200 euros?",
     "SELECT DISTINCT c.name FROM customers c JOIN orders o ON o.customer_id = c.customer_id JOIN order_items oi "
     "ON oi.order_id = o.order_id JOIN products p ON p.product_id = oi.product_id WHERE c.segment = 'business' "
     "AND c.country = 'Germany' AND p.price > 200", "hard", "join"),
    ("How much did delivered revenue grow between the first half of 2025 and the first half of 2026?",
     f"SELECT (SUM(CASE WHEN o.order_date >= '2026-01-01' THEN {REV} END) - SUM(CASE WHEN o.order_date < '2025-07-01' THEN {REV} END)) "
     f"* 1.0 / SUM(CASE WHEN o.order_date < '2025-07-01' THEN {REV} END) FROM orders o JOIN order_items oi ON oi.order_id = o.order_id "
     "WHERE o.status = 'delivered'", "hard", "dates"),
    ("What is the cancellation rate of business customers compared with consumers?",
     "SELECT c.segment, AVG(o.status = 'cancelled') FROM orders o JOIN customers c ON c.customer_id = o.customer_id "
     "GROUP BY c.segment", "hard", "join"),
]

BENCHMARK = [Item(f"Q{i + 1:02d}", q, sql, d, s) for i, (q, sql, d, s) in enumerate(_ITEMS)]
