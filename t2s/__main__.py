"""python -m t2s [-o report] [--predictions my_system.csv]

Without --predictions, evaluates the three simulated systems. A predictions CSV needs the columns
system, qid, paraphrase, sql (cost and latency are optional)."""

import argparse
from pathlib import Path

import pandas as pd

from .db import build
from .evaluate import score
from .report import write
from .systems import SYSTEMS, predict


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Evaluate text-to-SQL systems")
    ap.add_argument("-o", "--out", default="report")
    ap.add_argument("--predictions", help="CSV of predictions from a real system")
    args = ap.parse_args(argv)
    if args.predictions:
        preds = pd.read_csv(args.predictions)
        for col, default in (("cost", 0.0), ("latency", 0.0), ("injected", None)):
            if col not in preds:
                preds[col] = default
        preds = preds.to_dict("records")
    else:
        preds = [p for s in SYSTEMS for p in predict(s)]
    s = write(score(build(), preds), Path(args.out))
    for r in s.itertuples():
        print(f"{r.system:28s} accuracy {r.accuracy:.0%} (95 % CI {r.ci_low:.0%}-{r.ci_high:.0%})")
    print(f"-> {Path(args.out) / 'report.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
