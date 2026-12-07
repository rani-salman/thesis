"""Run the frozen Product Matching set once (SPEC.md §2.3 metrics).

Recall@10: the sampled target phone is among the top-10 candidates.
Best: constraint-satisfaction score of the top candidate. Mean: average over the top-10.
Queries with no candidates count as a miss with Best = Mean = 0.
python -m eval.rebuild.run_product_matching
"""
import json
import subprocess
from datetime import datetime, timezone

from eval.rebuild.common import ROOT, OUT_DIR
from src.data_manager import ProductDataManager

TOP_N, MIN_RATIO = 10, 0.5


def main(set_name="product_matching_200.json", out_name="product_matching_run.json"):
    sets = json.load(open(OUT_DIR / set_name, encoding="utf-8"))
    dm = ProductDataManager(device_type="phone")
    rows = []
    for q in sets["queries"]:
        ranked = dm.get_ranked_matches(q["filters"], top_n=TOP_N, min_match_ratio=MIN_RATIO)
        scores = [r["_match_score"] for r in ranked]
        hit = any(r["brand"] == q["target"]["brand"] and r["model"] == q["target"]["model"] for r in ranked)
        rows.append({"id": q["id"], "setting": q["setting"], "returned": len(ranked), "hit": hit,
                     "best": max(scores) if scores else 0.0, "mean": sum(scores) / len(scores) if scores else 0.0,
                     "top": [[r["brand"], r["model"], r["price"], r["_match_score"]] for r in ranked]})
    summary = {}
    for s in ["exact", "partial", "conflicting", "budget", "overall"]:
        rs = [r for r in rows if s == "overall" or r["setting"] == s]
        summary[s] = {"recall@10": f"{sum(r['hit'] for r in rs)}/{len(rs)}",
                      "best": round(sum(r["best"] for r in rs) / len(rs), 3),
                      "mean": round(sum(r["mean"] for r in rs) / len(rs), 3),
                      "no_candidates": sum(r["returned"] == 0 for r in rs)}
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    out = ROOT / "eval" / "rebuild" / "results" / out_name
    out.parent.mkdir(parents=True, exist_ok=True)
    json.dump({"set": set_name, "run_at": datetime.now(timezone.utc).isoformat(), "code_commit": commit, "top_n": TOP_N,
               "min_match_ratio": MIN_RATIO, "summary": summary, "rows": rows},
              open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    import sys
    # usage: python -m eval.rebuild.run_product_matching [set_file out_file]
    main(*sys.argv[1:3]) if len(sys.argv) >= 3 else main()
