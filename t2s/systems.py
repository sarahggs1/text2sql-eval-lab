"""Simulated predictions of three text-to-SQL systems, so the evaluation can be shown end to end
without an API key. Each system answers each question twice (two paraphrases). A wrong answer is the
gold query with one realistic error injected; the injected type is kept to validate the automatic
error diagnosis. To evaluate a real system, replace this file with its predictions (CSV)."""

from __future__ import annotations

import re
import zlib
from dataclasses import dataclass

import numpy as np

from .benchmark import BENCHMARK, Item


def _agg(sql):
    for a, b in (("SUM(", "COUNT("), ("AVG(", "SUM("), ("COUNT(*)", "COUNT(DISTINCT customer_id)")):
        if a in sql:
            return sql.replace(a, b, 1)


def _filter(sql):
    m = re.search(r" AND [^)]*?(?= GROUP BY| ORDER BY| LIMIT| HAVING|\)|$)", sql)
    if m:
        return sql[:m.start()] + sql[m.end():]
    m = re.search(r" WHERE [^)]*?(?= GROUP BY| ORDER BY| LIMIT| HAVING|\)|$)", sql)
    if m:
        return sql[:m.start()] + sql[m.end():]


def _boundary(sql):
    for a, b in ((" >= ", " > "), (" < ", " <= "), (" > ", " >= ")):
        if a in sql:
            return sql.replace(a, b, 1)


def _ordering(sql):
    if " DESC" in sql:
        return sql.replace(" DESC", " ASC", 1)


def _schema(sql):
    for a, b in (("order_date", "created_at"), ("country", "country_code"), ("unit_price", "price_eur"), ("category", "category_name")):
        if a in sql:
            return sql.replace(a, b, 1)


_ALIAS_COLS = {"oi": ["order_id", "product_id"], "o": ["order_id", "customer_id"], "c": ["customer_id"], "p": ["product_id"]}


def _join(sql):
    """Join on the wrong key: a real column, so the query runs but answers another question."""
    for m in re.finditer(r"ON (\w+)\.(\w+) = (\w+)\.(\w+)", sql):
        a, x, b, y = m.groups()
        for alias, col, other in ((b, y, f"{a}.{x} = {b}."), (a, x, None)):
            alt = [c for c in _ALIAS_COLS.get(alias, []) if c != col]
            if alt and other:
                return sql.replace(m.group(0), f"ON {other}{alt[0]}", 1)
            if alt:
                return sql.replace(m.group(0), f"ON {a}.{alt[0]} = {b}.{y}", 1)


MUTATIONS = {"aggregation": _agg, "filter": _filter, "boundary": _boundary, "ordering": _ordering,
             "schema": _schema, "join": _join}


@dataclass(frozen=True)
class System:
    name: str
    error_rate: dict          # difficulty -> probability of an error
    error_mix: dict           # error type -> weight
    cost_per_query: float     # euros, illustrative
    latency_s: float


SYSTEMS = [
    System("zero-shot", {"easy": .15, "medium": .40, "hard": .65},
           {"schema": 4, "filter": 2, "join": 2, "aggregation": 2, "boundary": 2, "ordering": 1}, 0.0012, 1.1),
    System("schema-in-prompt", {"easy": .07, "medium": .25, "hard": .50},
           {"schema": 1, "filter": 2, "join": 3, "aggregation": 2, "boundary": 3, "ordering": 1}, 0.0031, 1.6),
    System("schema+examples+self-check", {"easy": .05, "medium": .14, "hard": .33},
           {"schema": .5, "filter": 2, "join": 2, "aggregation": 1, "boundary": 3, "ordering": 1}, 0.0074, 3.4),
]


def predict(system: System, items: list[Item] = BENCHMARK, paraphrases: int = 2, seed: int = 0) -> list[dict]:
    rng = np.random.default_rng(zlib.crc32(system.name.encode()) + seed)  # stable across runs
    out = []
    for it in items:
        for k in range(paraphrases):
            sql, injected = it.sql, None
            if rng.random() < system.error_rate[it.difficulty]:
                kinds = list(system.error_mix)
                w = np.array([system.error_mix[x] for x in kinds], float)
                for kind in rng.choice(kinds, size=len(kinds), replace=False, p=w / w.sum()):
                    mutated = MUTATIONS[kind](it.sql)
                    if mutated and mutated != it.sql:
                        sql, injected = mutated, str(kind)
                        break
            out.append({"system": system.name, "qid": it.qid, "paraphrase": k, "sql": sql, "injected": injected,
                        "cost": system.cost_per_query, "latency": float(rng.gamma(4, system.latency_s / 4))})
    return out
