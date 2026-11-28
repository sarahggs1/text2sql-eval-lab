import pandas as pd
import pytest

from t2s.benchmark import BENCHMARK
from t2s.db import build
from t2s.evaluate import (accuracy_ci, consistency, diagnose, diagnosis_accuracy, paired_test, run, same_result,
                          score, summary)
from t2s.report import write
from t2s.systems import MUTATIONS, SYSTEMS, predict

CON = build()
DF = score(CON, [p for s in SYSTEMS for p in predict(s)])


def test_every_gold_query_runs_and_returns_rows():
    assert len(BENCHMARK) == 30
    for it in BENCHMARK:
        rows, err = run(CON, it.sql)
        assert err is None and rows, it.qid


def test_database_is_reproducible():
    assert build().execute("SELECT SUM(quantity) FROM order_items").fetchone() == \
        CON.execute("SELECT SUM(quantity) FROM order_items").fetchone()


def test_execution_match_ignores_order_only_when_allowed():
    assert same_result([(1,), (2,)], [(2,), (1,)], "SELECT x FROM t")
    assert not same_result([(1,), (2,)], [(2,), (1,)], "SELECT x FROM t ORDER BY x")
    assert same_result([(0.1 + 0.2,)], [(0.3,)], "SELECT x FROM t")      # float noise is not an error
    assert not same_result([(1,)], None, "SELECT x FROM t")


def test_a_semantically_equivalent_query_is_counted_correct():
    gold = "SELECT COUNT(*) FROM customers WHERE country = 'France'"
    pred = "SELECT COUNT(customer_id) FROM customers WHERE country IN ('France')"
    assert same_result(run(CON, gold)[0], run(CON, pred)[0], gold)


@pytest.mark.parametrize("kind", list(MUTATIONS))
def test_each_injected_error_is_diagnosed(kind):
    found = 0
    for it in BENCHMARK:
        bad = MUTATIONS[kind](it.sql)
        if not bad or bad == it.sql:
            continue
        rows, err = run(CON, bad)
        if same_result(run(CON, it.sql)[0], rows, it.sql):
            continue        # the error happens not to change the answer
        found += 1
        if diagnose(it.sql, bad, err) == kind:
            return
    assert found == 0, f"no {kind} error was diagnosed correctly"


def test_diagnosis_matches_injected_errors_most_of_the_time():
    assert diagnosis_accuracy(DF) > 0.75


def test_systems_are_ranked_as_designed_and_intervals_contain_the_estimate():
    s = summary(DF).set_index("system")
    assert s.loc["schema+examples+self-check", "accuracy"] > s.loc["zero-shot", "accuracy"]
    for r in s.itertuples():
        assert r.ci_low <= r.accuracy <= r.ci_high
        assert r.acc_hard <= r.acc_easy


def test_paired_test_and_consistency():
    t = paired_test(DF, "schema+examples+self-check", "zero-shot")
    assert t["only_a"] > t["only_b"] and 0 <= t["p_value"] <= 1
    c = consistency(DF)
    assert ((c >= 0) & (c <= 1)).all()


def test_bootstrap_interval_is_wider_with_fewer_questions():
    full = accuracy_ci(DF[DF.system == "zero-shot"])
    few = accuracy_ci(DF[(DF.system == "zero-shot") & DF.qid.isin([it.qid for it in BENCHMARK[::3]])])  # 10 questions, all levels
    assert (few[2] - few[1]) > (full[2] - full[1])


def test_report(tmp_path):
    s = write(DF, tmp_path)
    text = (tmp_path / "report.md").read_text(encoding="utf-8")
    for section in ["## Executive summary", "## Results", "## How errors are classified"]:
        assert section in text
    assert (tmp_path / "scored_predictions.csv").exists() and len(s) == 3
    for f in ["accuracy_by_difficulty.png", "error_taxonomy.png", "accuracy_vs_cost.png"]:
        assert (tmp_path / "figures" / f).exists()


def test_real_predictions_csv_through_the_cli(tmp_path):
    from t2s.__main__ import main
    preds = pd.DataFrame([{"system": "my-llm", "qid": it.qid, "paraphrase": 0, "sql": it.sql} for it in BENCHMARK])
    preds.to_csv(tmp_path / "p.csv", index=False)
    assert main(["--predictions", str(tmp_path / "p.csv"), "-o", str(tmp_path / "out")]) == 0
    scored = pd.read_csv(tmp_path / "out" / "scored_predictions.csv")
    assert scored.correct.all()
