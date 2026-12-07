"""Run one system over one scenario set: runs/{system}/{scenario_id}.json

python -m eval.e1.run SYSTEM SET [--ids ts_000,ts_001] [--limit N] [--allow-untagged] [--out-dir runs]
SYSTEM: a | b | c | mas    SET: task_success_100 | hallucination_extra_100
(the hallucination set is task_success_100 + hallucination_extra_100)

Refuses to run unless HEAD is the e1-frozen tag with no uncommitted changes (the plan: every system
from one tag). --allow-untagged is for smoke tests only; those outputs are marked and go elsewhere.
"""
import argparse
import json
import time
from datetime import datetime, timezone

from eval.e1 import buyer
from eval.e1.config import MODEL, TEMPERATURE, K, MAX_BUYER_TURNS, RUNS_DIR, ROOT, code_state, load_set
from eval.e1.llm import MeteredClient
from eval.e1.systems import make_seller
from config.settings import MODEL_CONFIG


def run_scenario(system, scenario, state):
    seller_client, buyer_client = MeteredClient(), MeteredClient()
    seller = make_seller(system, seller_client)
    transcript, turns = [], []
    outcome = {"agreement": False, "status": "max_turns", "accepted_product": None, "buyer_turns": 0}
    for t in range(MAX_BUYER_TURNS):
        buyer_client.start_turn(scenario["seed"] * 100 + 2 * t)
        msg, status, accepted = buyer.next_turn(buyer_client, scenario, transcript)
        transcript.append({"role": "buyer", "text": msg})
        outcome["buyer_turns"] = t + 1
        turn = {"turn": t + 1, "buyer": msg, "buyer_status": status, "buyer_accepted_product": accepted,
                "buyer_llm": buyer_client.turn_summary()}
        if status in ("accept", "leave"):
            outcome.update(status=status, agreement=status == "accept", accepted_product=accepted)
            turns.append(turn)
            break
        seller_client.start_turn(scenario["seed"] * 100 + 2 * t + 1)
        reply, extra = seller.reply(transcript, scenario)
        transcript.append({"role": "seller", "text": reply})
        turn.update(seller=reply, seller_extra=extra, seller_llm=seller_client.turn_summary(),
                    seller_calls=seller_client.calls)  # every prompt sent and reply received
        turns.append(turn)
    return {"system": system, "scenario_id": scenario["id"], "scenario": scenario, "code": state,
            "model": MODEL, "temperature": TEMPERATURE, "k": K, "max_buyer_turns": MAX_BUYER_TURNS,
            "mas_model_config": MODEL_CONFIG if system == "mas" else None,
            "c_catalog": __import__("eval.e1.systems", fromlist=["C_CATALOG"]).C_CATALOG if system == "c" else None,
            "run_at": datetime.now(timezone.utc).isoformat(), "outcome": outcome, "turns": turns}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("system", choices=["a", "b", "c", "mas"])
    ap.add_argument("set", choices=["task_success_100", "hallucination_extra_100"])
    ap.add_argument("--ids")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--allow-untagged", action="store_true")
    ap.add_argument("--out-dir")
    ap.add_argument("--overwrite", action="store_true")
    a = ap.parse_args()
    state = code_state()
    if not state["on_tag"] and not a.allow_untagged:
        raise SystemExit(f"Not on tag {state['tag']} with a clean tree: {state}. "
                         "Tag first (see eval/e1/RUNBOOK.md) or pass --allow-untagged for a smoke test.")
    out_root = ROOT / a.out_dir if a.out_dir else (RUNS_DIR if state["on_tag"] else ROOT / "runs_smoke")
    scenarios = load_set(a.set)["scenarios"]
    if a.ids:
        keep = set(a.ids.split(","))
        scenarios = [s for s in scenarios if s["id"] in keep]
    if a.limit:
        scenarios = scenarios[:a.limit]
    out_dir = out_root / a.system
    out_dir.mkdir(parents=True, exist_ok=True)
    log = []
    for s in scenarios:
        path = out_dir / f"{s['id']}.json"
        if path.exists() and not a.overwrite:
            continue  # resume after an interruption
        t0 = time.time()
        rec = run_scenario(a.system, s, state)
        rec["set"] = a.set
        json.dump(rec, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        log.append(f"{s['id']} {rec['outcome']['status']} turns={rec['outcome']['buyer_turns']} {time.time()-t0:.0f}s")
        print(log[-1], flush=True)
    with open(out_root / "run_log.md", "a", encoding="utf-8") as f:
        f.write(f"- {datetime.now(timezone.utc).isoformat()} system={a.system} set={a.set} n={len(scenarios)} "
                f"tag={state['tag']} commit={state['head']} on_tag={state['on_tag']} model={MODEL} T={TEMPERATURE}\n")


if __name__ == "__main__":
    main()
