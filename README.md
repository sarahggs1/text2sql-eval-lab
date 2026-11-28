# Text-to-SQL Eval Lab

How well does a text-to-SQL assistant really work, where does it fail, and which version should a
client deploy? This project evaluates three candidate systems the way a data scientist would for a
client: **execution accuracy with confidence intervals**, an **automatic error taxonomy**, robustness to
**paraphrases**, a **paired significance test**, the **cost / latency trade-off**, and a client-ready
report with a dashboard.

> The database (an e-commerce shop: customers, products, orders, order items) is fictitious and generated
> with a fixed seed. The three systems' answers are **simulated**: a wrong answer is the expected query with
> one realistic error injected (invented column, wrong join key, wrong aggregate, missing condition,
> off-by-one boundary, wrong sort order). Any real system can be evaluated instead from a CSV of its predictions.

![Dashboard](docs/screenshots/dashboard.png)

## The evaluation ([full report](docs/example_report/report.md))

| System | Accuracy (95 % CI) | Easy | Medium | Hard | Cost / 1,000 questions |
|---|---|---|---|---|---|
| zero-shot | 65 % (50 – 78 %) | 90 % | 70 % | 35 % | 1.20 € |
| schema in the prompt | 77 % (68 – 85 %) | 95 % | 80 % | 55 % | 3.10 € |
| schema + examples + self-check | **87 %** (78 – 95 %) | 100 % | 90 % | 70 % | 7.40 € |

What the numbers do and do not say:

- **The best system is not proven better than the second one yet.** On the 16 answers where they disagree,
  it is right 11 times and the other 5 times: an exact McNemar test gives p = 0.21. With 30 questions,
  the intervals overlap; the right recommendation is "likely better, extend the test set before committing".
- **Accuracy collapses on hard questions** (35 – 70 %), so a single average hides where users will be misled.
- **The same question asked two ways** gets the same outcome only 53 – 73 % of the time: robustness to wording
  is a metric of its own.
- **Errors change with the system**: the zero-shot system mostly picks the wrong aggregate or drops a
  condition; the best system's remaining errors are mostly wrong aggregates, which is where the next prompt
  improvement should focus.

| | |
|---|---|
| ![Accuracy by difficulty](docs/example_report/figures/accuracy_by_difficulty.png) | ![Accuracy versus cost](docs/example_report/figures/accuracy_vs_cost.png) |

![Error taxonomy](docs/example_report/figures/error_taxonomy.png)

## Method

| Step | How |
|---|---|
| Correctness | **execution match**: run both queries, compare the result sets (order ignored unless the question asks for an order, float tolerance), so equivalent SQL written differently counts as correct |
| Confidence intervals | bootstrap that resamples **questions**, since two paraphrases of one question are not independent |
| Comparing two systems | exact McNemar test on the paired answers where the systems disagree |
| Error taxonomy | automatic diagnosis from the predicted and expected SQL (unknown column, join keys, aggregates, number of conditions, operators, sort order); it matches the injected error in 88 % of cases |
| Robustness | each question asked twice; share of questions with the same outcome |
| Trade-offs | cost per 1,000 questions and 90th-percentile latency (illustrative values) |

## Use with a real system

```bash
python -m t2s --predictions my_system.csv -o report    # columns: system, qid, paraphrase, sql [, cost, latency]
```

## Run

```bash
pip install -r requirements.txt
python -m t2s -o report        # simulated systems, report and figures
streamlit run app.py           # dashboard: filter by system and difficulty, inspect each wrong answer
python -m pytest -q
```

## Limits

- 30 questions on one schema: enough to show the method, too few for a final decision (as the report says).
- Simulated errors are cleaner than real LLM mistakes, which can combine several errors in one query.

## License

MIT
