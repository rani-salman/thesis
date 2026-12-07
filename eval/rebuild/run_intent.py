"""Run the User Intent Generator once on the frozen 500-utterance set.
python -m eval.rebuild.run_intent   (needs OPENAI_API_KEY and access to api.openai.com)
"""
import json
import subprocess
from datetime import datetime, timezone

from eval.rebuild.common import ROOT, OUT_DIR, require_openai
from eval.rebuild.scoring import slot_correct
from src.arabic_nlp import ArabicNLPManager
from config.settings import MODEL_CONFIG

SLOTS = ["Brand", "Colour", "Price", "RAM", "Camera"]


def main(out_name="intent_run1.json"):
    data = json.load(open(OUT_DIR / "intent_500.json", encoding="utf-8"))
    nlp = ArabicNLPManager()
    require_openai(nlp.openai_client)
    # Count calls that fell back to rules (API error or empty reply), so they are visible in the results
    fallbacks = []
    _rb = nlp._rule_based_intent_extraction
    nlp._rule_based_intent_extraction = lambda m: (fallbacks.append(m), _rb(m))[1]
    rows = []
    for o in data["objects"]:
        pred = nlp.extract_intent(o["utterance"])
        ok = {s: bool(slot_correct(s, o["ground_truth"][s], pred.get(s))) for s in SLOTS}
        rows.append({"id": o["id"], "price_format": o["ground_truth"]["Price"]["op"],
                     "camera_kind": o["ground_truth"]["Camera"]["kind"], "pred": pred, "correct": ok})
    n = len(rows)
    summary = {s: f"{sum(r['correct'][s] for r in rows)}/{n}" for s in SLOTS}
    summary["rule_based_fallbacks"] = len(fallbacks)
    summary["mean_slot_accuracy"] = round(sum(sum(r["correct"].values()) for r in rows) / (n * len(SLOTS)), 4)
    summary["exact_match"] = f"{sum(all(r['correct'].values()) for r in rows)}/{n}"
    summary["price_by_format"] = {f: f"{sum(r['correct']['Price'] for r in rows if r['price_format'] == f)}/"
                                     f"{sum(r['price_format'] == f for r in rows)}" for f in ["lt", "gt", "approx", "exact", "max"]}
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    out = ROOT / "eval/rebuild/results" / out_name
    json.dump({"run_at": datetime.now(timezone.utc).isoformat(), "code_commit": commit,
               "model": MODEL_CONFIG["openai_model"], "temperature": MODEL_CONFIG["temperature"],
               "summary": summary, "rows": rows}, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    import sys
    main(*sys.argv[1:2])
