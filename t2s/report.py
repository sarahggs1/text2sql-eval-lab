"""Client-style evaluation report: executive summary, figures and the detail behind them."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from tabulate import tabulate  # noqa: E402

from .evaluate import consistency, diagnosis_accuracy, paired_test, summary  # noqa: E402

COLORS = ["#c2410c", "#4f74a8", "#1F4E79"]
INK, MUTED = "#1f2937", "#9ca3af"
ERRORS = ["schema", "join", "aggregation", "filter", "boundary", "ordering", "invalid_sql", "other"]
ERROR_TEXT = {"schema": "invented column or table", "join": "join on the wrong key", "aggregation": "wrong aggregate",
              "filter": "missing condition", "boundary": "off-by-one boundary (> vs >=)", "ordering": "wrong sort order",
              "invalid_sql": "query does not run", "other": "other"}


def pct(x, d=0):
    return f"{100 * x:.{d}f} %"


def figures(df: pd.DataFrame, s: pd.DataFrame, out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": MUTED})
    fig, ax = plt.subplots(figsize=(7.2, 3.8))
    diffs = ["easy", "medium", "hard"]
    w = 0.26
    for k, row in s.reset_index(drop=True).iterrows():
        vals = [row[f"acc_{d}"] * 100 for d in diffs]
        x = np.arange(3) + (k - 1) * w
        ax.bar(x, vals, w, color=COLORS[k], label=row["system"])
        for xi, v in zip(x, vals):
            ax.text(xi, v + 1.5, f"{v:.0f}", ha="center", fontsize=8)
    ax.set_xticks(range(3), ["easy (10 questions)", "medium (10)", "hard (10)"])
    ax.set(ylabel="Execution accuracy (%)", ylim=(0, 110), title="Accuracy by question difficulty")
    ax.legend(frameon=False, fontsize=8.5, loc="lower left")
    fig.tight_layout(); fig.savefig(out / "accuracy_by_difficulty.png", dpi=150); plt.close(fig)

    fig, ax = plt.subplots(figsize=(9.0, 3.2))
    wrong = df[~df.correct]
    left = np.zeros(len(s))
    names = list(s.system)
    cmap = plt.get_cmap("tab10")
    for k, e in enumerate(ERRORS):
        counts = np.array([((wrong.system == n) & (wrong.error_type == e)).sum() for n in names])
        if counts.sum() == 0:
            continue
        ax.barh(names, counts, left=left, color=cmap(k), label=ERROR_TEXT[e])
        left += counts
    ax.set(xlabel="Wrong answers (out of 60 per system)", title="What goes wrong")
    ax.invert_yaxis()
    ax.legend(frameon=False, fontsize=7.5, loc="center left", bbox_to_anchor=(1.01, 0.5))
    fig.tight_layout(); fig.savefig(out / "error_taxonomy.png", dpi=150); plt.close(fig)

    fig, ax = plt.subplots(figsize=(5.6, 3.6))
    for k, row in s.reset_index(drop=True).iterrows():
        ax.errorbar(row["cost_per_1000"], 100 * row["accuracy"],
                    yerr=[[100 * (row["accuracy"] - row["ci_low"])], [100 * (row["ci_high"] - row["accuracy"])]],
                    fmt="o", color=COLORS[k], capsize=4, ms=8)
        ax.annotate(row["system"], (row["cost_per_1000"], 100 * row["accuracy"]), xytext=(8, -4), textcoords="offset points", fontsize=8.5)
    ax.set(xlabel="Cost per 1,000 questions (€, illustrative)", ylabel="Execution accuracy (%)", ylim=(0, 105),
           title="Accuracy (95 % CI) versus cost")
    ax.set_xlim(0, s.cost_per_1000.max() * 1.6)
    fig.tight_layout(); fig.savefig(out / "accuracy_vs_cost.png", dpi=150); plt.close(fig)


def compare_lines(best, second, test) -> list[str]:
    head = (f"- **Recommended: {best.system}.** It answers {pct(best.accuracy)} of the questions correctly "
            f"(95 % CI {pct(best.ci_low)} – {pct(best.ci_high)}), against {pct(second.accuracy)} for {second.system}. ")
    n = test["only_a"] + test["only_b"]
    if test["p_value"] < 0.05:
        head += (f"The difference is significant: on the {n} answers where they disagree, {best.system} is right "
                 f"{test['only_a']} times and {second.system} {test['only_b']} times (exact McNemar test, p = {test['p_value']:.3f}).")
    else:
        head += (f"With 30 questions the difference is not yet significant: on the {n} answers where they disagree, "
                 f"{best.system} is right {test['only_a']} times and {second.system} {test['only_b']} times "
                 f"(exact McNemar test, p = {test['p_value']:.2f}); a larger test set is needed before a final decision.")
    cost = (f"- **It costs more**: {best.cost_per_1000:.2f} € per 1,000 questions and {best.latency_p90_s:.1f} s at the 90th "
            f"percentile, versus {second.cost_per_1000:.2f} € and {second.latency_p90_s:.1f} s: the trade-off depends on how "
            "costly a wrong figure is for the client.")
    return [head, cost]


def markdown(df: pd.DataFrame, s: pd.DataFrame) -> str:
    ranked = s.sort_values("accuracy", ascending=False)
    best = ranked.iloc[0]
    second = ranked.iloc[1] if len(ranked) > 1 else None
    test = paired_test(df, best.system, second.system) if second is not None else None
    cons = consistency(df)
    worst_skill = (df[df.system == best.system].groupby("skill").correct.mean().sort_values())
    top_err = df[(df.system == best.system) & ~df.correct].error_type.value_counts()
    table = [[r.system, f"{pct(r.accuracy)} ({pct(r.ci_low)} – {pct(r.ci_high)})", pct(r.acc_easy), pct(r.acc_medium),
              pct(r.acc_hard), pct(r.valid_sql), pct(cons[r.system]), f"{r.cost_per_1000:.2f} €", f"{r.latency_p90_s:.1f} s",
              r.top_errors] for r in s.itertuples()]
    examples = df[(df.system == best.system) & ~df.correct].drop_duplicates("qid").head(4)
    from .benchmark import BENCHMARK
    q = {it.qid: it for it in BENCHMARK}
    ex_lines = []
    for r in examples.itertuples():
        ex_lines += [f"**{r.qid}: {q[r.qid].question}** ({ERROR_TEXT.get(r.error_type, r.error_type)})", "",
                     f"- expected: `{q[r.qid].sql}`", f"- predicted: `{r.sql}`", ""]
    return "\n".join([
        "# Text-to-SQL evaluation report", "",
        "Three candidate systems answering 30 business questions on an e-commerce database, each question asked "
        "with two paraphrases (60 answers per system). Answers are scored by **executing** the SQL and comparing the "
        "result with the expected one. The systems' outputs are simulated (see the README).", "",
        "## Executive summary", "",
        *(compare_lines(best, second, test) if second is not None else
          [f"- **{best.system}** answers {pct(best.accuracy)} of the questions correctly (95 % CI {pct(best.ci_low)} – {pct(best.ci_high)})."]),
        f"- **Where it still fails**: hard questions ({pct(best.acc_hard)} correct), mostly on "
        f"{', '.join(ERROR_TEXT[e] for e in top_err.index[:2])}. Weakest skill: {worst_skill.index[0]} "
        f"({pct(worst_skill.iloc[0])}).",
        f"- **Robustness**: the same question asked two ways gets the same outcome in {pct(cons[best.system])} of cases.",
        f"- **Next steps**: add prompt examples targeting {ERROR_TEXT[top_err.index[0]] if len(top_err) else 'the remaining errors'} "
        f"and {worst_skill.index[0]} questions, show the generated SQL to users for hard questions, and extend the test set "
        "(30 questions give wide intervals).", "",
        "## Results", "",
        tabulate(table, headers=["System", "Accuracy (95 % CI)", "Easy", "Medium", "Hard", "Valid SQL", "Consistent",
                                 "Cost / 1,000", "Latency p90", "Main errors"], tablefmt="github"), "",
        "![Accuracy by difficulty](figures/accuracy_by_difficulty.png)", "",
        "![Error taxonomy](figures/error_taxonomy.png)", "",
        "![Accuracy versus cost](figures/accuracy_vs_cost.png)", "",
        "## How errors are classified", "",
        f"Each wrong answer is classified automatically by comparing the predicted and expected SQL (unknown column, "
        f"join keys, aggregates, number of conditions, comparison operators, sort order). On this data the automatic "
        f"diagnosis matches the injected error in {pct(diagnosis_accuracy(df))} of cases; the rest are mostly "
        "broken queries counted as \"does not run\".", "",
        f"## Examples of errors ({best.system})", "", *ex_lines])


def write(df: pd.DataFrame, out: Path) -> pd.DataFrame:
    s = summary(df)
    figures(df, s, out / "figures")
    (out / "report.md").write_text(markdown(df, s), encoding="utf-8")
    df.to_csv(out / "scored_predictions.csv", index=False)
    return s
