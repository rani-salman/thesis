"""Run the Dialogue Planning Agent once on the 100 frozen contexts.

Calls EnhancedArabicEcommerceChatbot._enhanced_dialogue_planning (gpt-4o + rule checks)
with the state recorded in each context: buyer slots, products shown, counter-offer made,
clarifications asked. products_count is computed as the pipeline does (exact filter,
else top-5 ranked matches). seller_state.conversation_history holds the earlier turns,
so the pipeline's first-turn rule applies as it would live.
Scored: SHOW_PRODUCTS counts as SHOW_PRODUCT; MAKE_OFFER and TERMINATE are errors.
python -m eval.rebuild.run_planner
"""
import json
import subprocess
from collections import Counter
from datetime import datetime, timezone

from eval.rebuild.common import ROOT, OUT_DIR, require_openai
from src.enhanced_chatbot_pipeline import EnhancedArabicEcommerceChatbot
from src.action_space import ActionType

ACTIONS = ["ASK_CLARIFY", "SHOW_PRODUCT", "COUNTER_OFFER", "CLOSE_DEAL"]


def main(out_name="planner_run1.json", subset=None):
    data = json.load(open(OUT_DIR / "planner_100.json", encoding="utf-8"))
    bot = EnhancedArabicEcommerceChatbot(use_florence=False)
    require_openai(bot.nlp_manager.openai_client)
    rows = []
    keep = None
    if subset:  # "dev10" = the fixed 10% sample; "heldout90" = everything else
        dev = set(json.load(open(OUT_DIR / "dev10_ids.json", encoding="utf-8"))["planner"])
        keep = dev if subset == "dev10" else None
        drop = dev if subset == "heldout90" else set()
    for c in data["contexts"]:
        if (keep is not None and c["id"] not in keep) or (subset == "heldout90" and c["id"] in drop):
            continue
        st = c["state"]
        slots = {k: str(v) for k, v in st["buyer_slots"].items()}
        filt = dict(st["buyer_slots"])
        exact = bot.data_manager.filter_products(filt) if filt else []
        ranked = bot.data_manager.get_ranked_matches(filt, top_n=5, min_match_ratio=0.5) if filt else []
        products_count = len(exact if exact else ranked)
        history = [t["text"] for t in c["turns"][:-1]]
        seller_state = {"conversation_history": history, "clarification_count": st["clarification_count"],
                        "counter_offer_made": st["counter_offer_made"], "current_strategy": "information_gathering"}
        buyer_persona = {"communication_style": "neutral", "urgency_level": "medium", "price_sensitivity": "medium"}
        res = bot._enhanced_dialogue_planning(slots, products_count, buyer_persona, seller_state,
                                              c["turns"][-1]["text"], products_shown=st["products_shown"])
        # Corrections returned by the validator carry only the Arabic label, so map it the same way the pipeline does
        at = str(res.get("action_type") or ActionType.from_arabic(res.get("action", "")).value)
        pred = "SHOW_PRODUCT" if "SHOW_PRODUCTS" in at else next((a for a in ACTIONS + ["MAKE_OFFER", "TERMINATE"] if a in at), at)
        rows.append({"id": c["id"], "target": c["target_action"], "pred": pred, "raw": res,
                     "products_count": products_count, "correct": pred == c["target_action"]})
    summary = {a: f"{sum(r['correct'] for r in rows if r['target'] == a)}/{sum(r['target'] == a for r in rows)}" for a in ACTIONS}
    summary["overall"] = f"{sum(r['correct'] for r in rows)}/{len(rows)}"
    summary["confusion"] = {a: dict(Counter(r["pred"] for r in rows if r["target"] == a)) for a in ACTIONS}
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    json.dump({"subset": subset, "run_at": datetime.now(timezone.utc).isoformat(), "code_commit": commit,
               "label_check": "not done (the author asked to run without it)", "summary": summary, "rows": rows},
              open(ROOT / "eval/rebuild/results" / out_name, "w", encoding="utf-8"), ensure_ascii=False, indent=2, default=str)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    import sys
    # usage: python -m eval.rebuild.run_X [out_file] [dev10|heldout90]
    main(*sys.argv[1:3])
