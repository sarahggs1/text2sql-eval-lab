"""Execution-based evaluation, automatic error diagnosis, statistics and paired comparison."""

from __future__ import annotations

import re
import sqlite3
from collections import Counter

import numpy as np
import pandas as pd
from scipy.stats import binomtest

from .benchmark import BENCHMARK


def run(con: sqlite3.Connection, sql: str):
    try:
        return con.execute(sql).fetchall(), None
    except sqlite3.Error as e:
        return None, str(e)


def _norm(rows, ordered: bool):
    def cell(v):
        return round(v, 6) if isinstance(v, float) else v
    rows = [tuple(cell(v) for v in r) for r in rows]
    return rows if ordered else sorted(rows, key=repr)


def same_result(gold_rows, pred_rows, gold_sql: str) -> bool:
    """Execution match: same rows, ignoring order unless the gold query imposes one."""
    if pred_rows is None:
        return False
    return _norm(gold_rows, "ORDER BY" in gold_sql) == _norm(pred_rows, "ORDER BY" in gold_sql)


def _parts(sql: str) -> dict:
    s = sql.upper()
    return {"agg": sorted(re.findall(r"\b(SUM|AVG|COUNT|MIN|MAX)\(", s)),
            "ops": sorted(re.findall(r"(>=|<=|<>|!=|=|<|>)", s)),
            "conds": len(re.findall(r"\bWHERE\b|\bAND\b", s)),
            "dirs": re.findall(r"\b(ASC|DESC)\b", s),
            "joins": sorted(re.findall(r"ON\s+\w+\.\w+\s*=\s*\w+\.\w+", s))}


def diagnose(gold: str, pred: str, error: str | None) -> str:
    """Name the most likely cause of a wrong answer from the two queries (no access to the truth)."""
    if error:
        return "schema" if "no such column" in error or "no such table" in error else "invalid_sql"
    g, p = _parts(gold), _parts(pred)
    if g["joins"] != p["joins"]:
        return "join"
    if g["agg"] != p["agg"]:
        return "aggregation"
    if g["conds"] != p["conds"]:
        return "filter"
    if g["dirs"] != p["dirs"]:
        return "ordering"
    if g["ops"] != p["ops"]:
        return "boundary"
    return "other"


def score(con: sqlite3.Connection, predictions: list[dict]) -> pd.DataFrame:
    gold = {it.qid: it for it in BENCHMARK}
    gold_rows = {qid: run(con, it.sql)[0] for qid, it in gold.items()}
    rows = []
    for p in predictions:
        it = gold[p["qid"]]
        res, err = run(con, p["sql"])
        ok = same_result(gold_rows[p["qid"]], res, it.sql)
        rows.append({**p, "difficulty": it.difficulty, "skill": it.skill, "valid": err is None, "correct": ok,
                     "error_type": None if ok else diagnose(it.sql, p["sql"], err)})
    return pd.DataFrame(rows)


def accuracy_ci(df: pd.DataFrame, reps: int = 2000, seed: int = 0) -> tuple[float, float, float]:
    """Execution accuracy with a bootstrap interval that resamples questions (paraphrases of one
    question are not independent)."""
    rng = np.random.default_rng(seed)
    per_q = df.groupby("qid")["correct"].agg(["sum", "count"])
    s, n = per_q["sum"].to_numpy(), per_q["count"].to_numpy()
    idx = rng.integers(0, len(s), size=(reps, len(s)))
    boots = s[idx].sum(1) / n[idx].sum(1)
    return float(s.sum() / n.sum()), float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))


def paired_test(df: pd.DataFrame, a: str, b: str) -> dict:
    """Exact McNemar test on the items where the two systems disagree."""
    x = df[df.system == a].set_index(["qid", "paraphrase"])["correct"]
    y = df[df.system == b].set_index(["qid", "paraphrase"])["correct"]
    only_a, only_b = int((x & ~y).sum()), int((~x & y).sum())
    p = binomtest(only_a, only_a + only_b, 0.5).pvalue if only_a + only_b else 1.0
    return {"a": a, "b": b, "only_a": only_a, "only_b": only_b, "p_value": float(p)}


def consistency(df: pd.DataFrame) -> pd.Series:
    """Share of questions answered the same way (both right or both wrong) across paraphrases."""
    g = df.groupby(["system", "qid"])["correct"].nunique()
    return (g == 1).groupby(level=0).mean()


def diagnosis_accuracy(df: pd.DataFrame) -> float:
    """How often the automatic diagnosis names the injected error (wrong answers only)."""
    wrong = df[~df.correct & df.injected.notna()]
    return float((wrong.error_type == wrong.injected).mean()) if len(wrong) else float("nan")


def summary(df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for name, g in df.groupby("system", sort=False):
        acc, lo, hi = accuracy_ci(g)
        rows.append({"system": name, "accuracy": acc, "ci_low": lo, "ci_high": hi, "valid_sql": g.valid.mean(),
                     **{f"acc_{d}": g[g.difficulty == d].correct.mean() for d in ("easy", "medium", "hard")},
                     "cost_per_1000": 1000 * g.cost.mean(), "latency_p90_s": float(np.percentile(g.latency, 90)),
                     "top_errors": ", ".join(f"{k} ({v})" for k, v in Counter(g.error_type.dropna()).most_common(3))})
    return pd.DataFrame(rows)
