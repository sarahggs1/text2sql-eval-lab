# Text-to-SQL evaluation report

Three candidate systems answering 30 business questions on an e-commerce database, each question asked with two paraphrases (60 answers per system). Answers are scored by **executing** the SQL and comparing the result with the expected one. The systems' outputs are simulated (see the README).

## Executive summary

- **Recommended: schema+examples+self-check.** It answers 87 % of the questions correctly (95 % CI 78 % – 95 %), against 77 % for schema-in-prompt. With 30 questions the difference is not yet significant: on the 16 answers where they disagree, schema+examples+self-check is right 11 times and schema-in-prompt 5 times (exact McNemar test, p = 0.21); a larger test set is needed before a final decision.
- **It costs more**: 7.40 € per 1,000 questions and 6.0 s at the 90th percentile, versus 3.10 € and 2.4 s: the trade-off depends on how costly a wrong figure is for the client.
- **Where it still fails**: hard questions (70 % correct), mostly on wrong aggregate, invented column or table. Weakest skill: dates (75 %).
- **Robustness**: the same question asked two ways gets the same outcome in 73 % of cases.
- **Next steps**: add prompt examples targeting wrong aggregate and dates questions, show the generated SQL to users for hard questions, and extend the test set (30 questions give wide intervals).

## Results

| System                     | Accuracy (95 % CI)   | Easy   | Medium   | Hard   | Valid SQL   | Consistent   | Cost / 1,000   | Latency p90   | Main errors                             |
|----------------------------|----------------------|--------|----------|--------|-------------|--------------|----------------|---------------|-----------------------------------------|
| zero-shot                  | 65 % (50 % – 78 %)   | 90 %   | 70 %     | 35 %   | 90 %        | 70 %         | 1.20 €         | 1.7 s         | aggregation (7), filter (5), schema (4) |
| schema-in-prompt           | 77 % (68 % – 85 %)   | 95 %   | 80 %     | 55 %   | 92 %        | 53 %         | 3.10 €         | 2.4 s         | schema (5), aggregation (3), join (3)   |
| schema+examples+self-check | 87 % (78 % – 95 %)   | 100 %  | 90 %     | 70 %   | 97 %        | 73 %         | 7.40 €         | 6.0 s         | aggregation (3), schema (2), filter (1) |

![Accuracy by difficulty](figures/accuracy_by_difficulty.png)

![Error taxonomy](figures/error_taxonomy.png)

![Accuracy versus cost](figures/accuracy_vs_cost.png)

## How errors are classified

Each wrong answer is classified automatically by comparing the predicted and expected SQL (unknown column, join keys, aggregates, number of conditions, comparison operators, sort order). On this data the automatic diagnosis matches the injected error in 86 % of cases; the rest are mostly broken queries counted as "does not run".

## Examples of errors (schema+examples+self-check)

**Q13: What is the total revenue of delivered orders?** (wrong aggregate)

- expected: `SELECT SUM(oi.quantity * oi.unit_price) FROM order_items oi JOIN orders o ON o.order_id = oi.order_id WHERE o.status = 'delivered'`
- predicted: `SELECT COUNT(oi.quantity * oi.unit_price) FROM order_items oi JOIN orders o ON o.order_id = oi.order_id WHERE o.status = 'delivered'`

**Q14: What is the delivered revenue per product category?** (invented column or table)

- expected: `SELECT p.category, SUM(oi.quantity * oi.unit_price) FROM order_items oi JOIN orders o ON o.order_id = oi.order_id JOIN products p ON p.product_id = oi.product_id WHERE o.status = 'delivered' GROUP BY p.category`
- predicted: `SELECT p.category, SUM(oi.quantity * oi.price_eur) FROM order_items oi JOIN orders o ON o.order_id = oi.order_id JOIN products p ON p.product_id = oi.product_id WHERE o.status = 'delivered' GROUP BY p.category`

**Q22: What is the best-selling product, in quantity, of each category?** (invented column or table)

- expected: `SELECT category, name FROM (SELECT p.category, p.name, ROW_NUMBER() OVER (PARTITION BY p.category ORDER BY SUM(oi.quantity) DESC, p.product_id) AS rk FROM order_items oi JOIN products p ON p.product_id = oi.product_id GROUP BY p.product_id) WHERE rk = 1`
- predicted: `SELECT category_name, name FROM (SELECT p.category, p.name, ROW_NUMBER() OVER (PARTITION BY p.category ORDER BY SUM(oi.quantity) DESC, p.product_id) AS rk FROM order_items oi JOIN products p ON p.product_id = oi.product_id GROUP BY p.product_id) WHERE rk = 1`

**Q24: Which month had the highest delivered revenue?** (missing condition)

- expected: `SELECT strftime('%Y-%m', o.order_date) AS m, SUM(oi.quantity * oi.unit_price) AS r FROM orders o JOIN order_items oi ON oi.order_id = o.order_id WHERE o.status = 'delivered' GROUP BY m ORDER BY r DESC LIMIT 1`
- predicted: `SELECT strftime('%Y-%m', o.order_date) AS m, SUM(oi.quantity * oi.unit_price) AS r FROM orders o JOIN order_items oi ON oi.order_id = o.order_id GROUP BY m ORDER BY r DESC LIMIT 1`
