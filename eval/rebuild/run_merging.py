"""Run the Persona Tracker merging set once (200 cases).

Each case is a fresh conversation. Every buyer turn goes through the same steps as
EnhancedArabicEcommerceChatbot.process_message: extract_intent, update_buyer_persona,
extract_slots, then PersonaTracker.merge_turn (before 2026-12-07 run3: {established, intent, slots}). The final
current_slots are compared with the ground truth on Brand, Colour, Price, RAM.
Image steps pass the step's image_attributes ({"Brand", "Colour"}) as the image agent's
output, so the Persona Tracker is tested in isolation from the image agent (run4 onward;
before run4 the pipeline had no image input and image steps reached it as text only).
python -m eval.rebuild.run_merging
"""
import json
import subprocess
from datetime import datetime, timezone

from eval.rebuild.common import ROOT, OUT_DIR, require_openai
from eval.rebuild.scoring import slot_correct
from src.arabic_nlp import ArabicNLPManager
from src.enhanced_chatbot_pipeline import PersonaTracker
from config.settings import MODEL_CONFIG

SLOTS = ["Brand", "Colour", "Price", "RAM"]


def run_case(nlp, case):
    tracker = PersonaTracker()
    current = {}
    for s in case["steps"]:
        text = s["text"]
        intent = nlp.extract_intent(text)
        tracker.update_buyer_persona(case["id"], {k: v for k, v in intent.items() if isinstance(v, str)}, text)
        slots = nlp.extract_slots(text)
        if s["type"] == "image":  # the image agent's output, given directly (agent tested in isolation)
            tracker.add_image_attributes(case["id"], s["image_attributes"])
        current = tracker.merge_turn(case["id"], intent, slots, resolver=nlp.resolve_image_conflict,
                                     user_message=text)  # same calls as process_message
    return current


def main(out_name="merging_run1.json", subset=None):
    data = json.load(open(OUT_DIR / "merging_200.json", encoding="utf-8"))
    nlp = ArabicNLPManager()
    require_openai(nlp.openai_client)
    # Count calls that fell back to rules (API error or empty reply), so they are visible in the results
    fallbacks = []
    _rb = nlp._rule_based_intent_extraction
    nlp._rule_based_intent_extraction = lambda m: (fallbacks.append(m), _rb(m))[1]
    # extract_slots is rule-based by design and goes through the same function: do not count it
    nlp._rule_based_slot_extraction = _rb
    rows = []
    keep = None
    if subset:  # "dev10" = the fixed 10% sample; "heldout90" = everything else
        dev = set(json.load(open(OUT_DIR / "dev10_ids.json", encoding="utf-8"))["merging"])
        keep = dev if subset == "dev10" else None
        drop = dev if subset == "heldout90" else set()
    for c in data["cases"]:
        if (keep is not None and c["id"] not in keep) or (subset == "heldout90" and c["id"] in drop):
            continue
        final = run_case(nlp, c)
        ok = {k: bool(slot_correct(k, v, final.get(k))) for k, v in c["ground_truth"].items()}
        rows.append({"id": c["id"], "type": c["type"], "final": final, "correct": ok, "exact": all(ok.values())})
    summary = {t: f"{sum(r['exact'] for r in rows if r['type'] == t)}/{sum(r['type'] == t for r in rows)}"
               for t in ["slot_change", "slot_addition", "text_image_conflict", "mixed"]}
    summary["rule_based_fallbacks"] = len(fallbacks)
    summary["overall_exact"] = f"{sum(r['exact'] for r in rows)}/{len(rows)}"
    summary["per_slot"] = {k: f"{sum(r['correct'].get(k, False) for r in rows)}/{len(rows)}" for k in SLOTS}
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    json.dump({"subset": subset, "run_at": datetime.now(timezone.utc).isoformat(), "code_commit": commit,
               "model": MODEL_CONFIG["openai_model"], "summary": summary, "rows": rows},
              open(ROOT / "eval/rebuild/results" / out_name, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    import sys
    # usage: python -m eval.rebuild.run_X [out_file] [dev10|heldout90]
    main(*sys.argv[1:3])
