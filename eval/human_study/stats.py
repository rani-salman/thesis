"""Aggregate statistics of the human evaluator study (reads the form export; writes only aggregates).

python eval/human_study/stats.py "Agentic LLM Negotiation bot evaluation (Responses).csv"
The export holds raters' names and e-mail addresses: keep it out of any public repository.
"""
import csv
import json
import statistics as st
import sys

import numpy as np

CRITERIA = ["Relevance", "Fluency", "Persuasiveness", "Specificity", "Engagement"]


def load(path):
    rows = list(csv.DictReader(open(path, encoding="utf-8", newline="")))
    data = {}  # criterion -> matrix [rater][dialogue] (nan = blank)
    for c in CRITERIA:
        cols = [c] + [f"{c} {i}" for i in range(2, 26)]
        m = np.full((len(rows), 25), np.nan)
        for r, row in enumerate(rows):
            for d, col in enumerate(cols):
                v = (row.get(col) or "").strip()
                if v:
                    m[r, d] = float(v)
        data[c] = m
    return len(rows), data


def icc2(m):
    """ICC(2,1) and ICC(2,k), two-way random effects, absolute agreement (Shrout & Fleiss), on
    dialogues x raters with complete rows only."""
    x = m.T[~np.isnan(m.T).any(axis=1)]  # dialogues x raters
    n, k = x.shape
    gm = x.mean()
    ssr = k * ((x.mean(axis=1) - gm) ** 2).sum()
    ssc = n * ((x.mean(axis=0) - gm) ** 2).sum()
    sse = ((x - gm) ** 2).sum() - ssr - ssc
    msr, msc, mse = ssr / (n - 1), ssc / (k - 1), sse / ((n - 1) * (k - 1))
    icc1 = (msr - mse) / (msr + (k - 1) * mse + k * (msc - mse) / n)
    icck = (msr - mse) / (msr + (msc - mse) / n)
    return icc1, icck, n, k


def main(path):
    n_raters, data = load(path)
    out = {"raters": n_raters, "dialogues": 25, "criteria": {}}
    for c, m in data.items():
        vals = m[~np.isnan(m)]
        rater_means = [np.nanmean(row) for row in m if not np.isnan(row).all()]
        rwg, within = [], []
        for d in range(m.shape[1]):
            col = m[:, d][~np.isnan(m[:, d])]
            if len(col) > 1:
                rwg.append(max(0.0, 1 - np.var(col, ddof=1) / 2.0))
            med = np.median(col)
            within.extend(abs(col - med) <= 1)
        icc1, icck, n_d, k = icc2(m)
        out["criteria"][c] = {
            "n_ratings": int(vals.size), "mean": round(float(vals.mean()), 2),
            "rater_mean_sd": round(float(st.stdev(rater_means)), 2),
            "rater_mean_range": [round(float(min(rater_means)), 2), round(float(max(rater_means)), 2)],
            "rwg_mean": round(float(np.mean(rwg)), 2), "within_1_of_median": round(float(np.mean(within)), 3),
            "icc2_1": round(float(icc1), 2), "icc2_k": round(float(icck), 2), "icc_dialogues_complete": n_d,
        }
    out["blank_ratings"] = int(sum(np.isnan(m).sum() for m in data.values()))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main(sys.argv[1])
