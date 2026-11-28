"""Interactive dashboard: streamlit run app.py"""

import pandas as pd
import streamlit as st

from t2s.benchmark import BENCHMARK
from t2s.db import build
from t2s.evaluate import consistency, score, summary
from t2s.report import ERROR_TEXT
from t2s.systems import SYSTEMS, predict

st.set_page_config(page_title="Text-to-SQL Evaluation", layout="wide")


@st.cache_data
def load():
    return score(build(), [p for s in SYSTEMS for p in predict(s)])


df = load()
s = summary(df)
st.title("Text-to-SQL evaluation")
st.caption("30 business questions × 2 paraphrases · execution accuracy · simulated system outputs")
cols = st.columns(len(s))
for c, r in zip(cols, s.itertuples()):
    c.metric(r.system, f"{r.accuracy:.0%}")
    c.caption(f"95 % CI {r.ci_low:.0%} – {r.ci_high:.0%} · hard questions {r.acc_hard:.0%}")

left, right = st.columns([1, 1])
with left:
    st.subheader("Accuracy by difficulty")
    acc = s.set_index("system")[["acc_easy", "acc_medium", "acc_hard"]] * 100
    acc.columns = ["1 easy", "2 medium", "3 hard"]
    st.bar_chart(acc.T, stack=False, y_label="accuracy (%)")
with right:
    st.subheader("Error types")
    err = df[~df.correct].assign(error=lambda d: d.error_type.map(ERROR_TEXT))
    st.bar_chart(pd.crosstab(err.error, err.system), stack=False, horizontal=True, x_label="wrong answers")

st.subheader("Explore the answers")
system = st.selectbox("System", list(s.system), index=len(s) - 1)
difficulty = st.multiselect("Difficulty", ["easy", "medium", "hard"], default=["medium", "hard"])
only_wrong = st.checkbox("Only wrong answers", value=True)
q = {it.qid: it for it in BENCHMARK}
view = df[(df.system == system) & df.difficulty.isin(difficulty)]
if only_wrong:
    view = view[~view.correct]
st.dataframe(pd.DataFrame({"question": view.qid.map(lambda x: q[x].question), "paraphrase": view.paraphrase,
                           "correct": view.correct, "error": view.error_type.map(ERROR_TEXT), "predicted SQL": view.sql,
                           "expected SQL": view.qid.map(lambda x: q[x].sql)}), hide_index=True, use_container_width=True)
st.caption(f"Consistency across paraphrases: {consistency(df)[system]:.0%}")
