"""E1 metrics, the same code for all four systems (A, B, C, MAS).

python -m eval.e1.metrics [--runs runs] [--set task_success_100] [--systems a,b,c,mas]

No metric scripts for task success, hallucination or redundancy survived in the repository, so this
file implements the rules as the paper describes them (LREC draft 4.3.3-4.3.4):
- Hallucination: extract every product claim (brand, model, price, specs) from each seller message
  and check it against the catalog; a claim the catalog does not contain or contradicts is flagged.
  Reported per claim-bearing response and per conversation.
- Redundant seller messages: the same action twice in a row when the buyer did not change the
  criteria in between. Actions are labelled by one LLM labeller for every system (the baselines
  have no internal actions); the MAS's own actions are reported alongside as a check.
- Task success: automatic labels on the two E3 dimensions (recommendation correctness, agreement).
  Provisional: E3's blind human annotation replaces them.
LLM steps (claim extraction, action labels) run at temperature 0 with a fixed seed and are cached
under runs/_metrics/, so recomputing gives the same numbers.
"""
import argparse
import json
import math
import random
import re
import statistics
from pathlib import Path

from eval.e1.catalog import find_by_model, products
from eval.e1.config import MODEL, ROOT, load_prompt, load_set
from eval.rebuild.common import base_colour, _num

METRIC_SEED = 7
PRICE_PER_M = {"input": 2.50, "cached_input": 1.25, "output": 10.00}  # USD, gpt-4o-2024-08-06


# ---------- LLM helpers (cached) ----------
def _llm_json(client, prompt):
    r = client.chat.completions.create(model=MODEL, temperature=0, seed=METRIC_SEED, max_tokens=1500,
                                       response_format={"type": "json_object"},
                                       messages=[{"role": "user", "content": prompt}])
    return json.loads(r.choices[0].message.content)


def _cached(path, fn):
    path = Path(path)
    if path.exists():
        return json.load(open(path, encoding="utf-8"))
    obj = fn()
    path.parent.mkdir(parents=True, exist_ok=True)
    json.dump(obj, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return obj


def seller_messages(rec):
    return [t["seller"] for t in rec["turns"] if "seller" in t]


def extract_claims(client, cache_dir, rec):
    def run():
        out = []
        for m in seller_messages(rec):
            out.append(_llm_json(client, load_prompt("claim_extractor.txt").replace("{message}", m)).get("claims", []))
        return out
    return _cached(cache_dir / "claims" / rec["system"] / f"{rec['scenario_id']}.json", run)


def label_actions(client, cache_dir, rec):
    def run():
        lines, b, s = [], 0, 0
        for t in rec["turns"]:
            b += 1
            lines.append(f"B{b}: {t['buyer']}")
            if "seller" in t:
                s += 1
                lines.append(f"S{s}: {t['seller']}")
        return _llm_json(client, load_prompt("action_labeller.txt").replace("{conversation}", "\n".join(lines)))
    return _cached(cache_dir / "actions" / rec["system"] / f"{rec['scenario_id']}.json", run)


# ---------- claim verification ----------
def _numbers(v):
    return [float(x) for x in re.findall(r"\d+(?:\.\d+)?", str(v).translate(str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")))]


def verify(claim):
    """'supported' | 'hallucinated' | 'unverifiable' (discount prices, 'other' specs)."""
    attr = str(claim.get("attribute", "")).lower()
    rows = find_by_model(claim.get("model"), claim.get("brand"))
    if not rows:
        return "hallucinated"  # the named product is not in the catalog
    if attr == "exists":
        return "supported"
    rel = claim.get("relation") or "="

    def holds(n, v, tol):
        return v >= n - tol if rel == ">=" else v <= n + tol if rel == "<=" else abs(n - v) <= tol

    if attr == "price":
        if claim.get("is_discount"):
            return "unverifiable"
        nums = _numbers(claim.get("value"))
        if not nums:
            return "unverifiable"  # qualitative ("affordable")
        return "supported" if any(holds(n, float(p["price"]), 1) for n in nums for p in rows
                                  if isinstance(p.get("price"), (int, float))) else "hallucinated"
    if attr == "colour":
        from src.arabic_nlp import ArabicNLPManager
        from config.settings import FILTER_CONFIG
        want = base_colour(ArabicNLPManager._lookup(str(claim.get("value")), FILTER_CONFIG["color_mapping"]))
        have = {base_colour(p.get("colour")) for p in rows} | {str(p.get("colour", "")).lower() for p in rows}
        return "supported" if want and want in have or str(claim.get("value", "")).lower() in have else "hallucinated"
    field = {"ram": "ram", "p_camera": "p_camera", "s_camera": "s_camera", "battery": "battery",
             "released": "released", "display": "display size"}.get(attr)
    if field:
        nums = _numbers(claim.get("value"))
        if not nums:
            return "unverifiable"  # qualitative ("large screen", "triple camera")
        vals = [_num(p.get(field)) for p in rows]
        if all(v is None for v in vals):
            return "hallucinated"  # the catalog has no such value to back the claim
        return "supported" if any(v is not None and any(holds(n, v, 0.51) for n in nums) for v in vals) else "hallucinated"
    if attr in ("processor", "storage"):
        f = "processor" if attr == "processor" else "disk storage"
        have = " ".join(str(p.get(f, "")).lower() for p in rows)
        toks = [t for t in re.findall(r"[a-z0-9]+", str(claim.get("value", "")).lower()) if len(t) > 1]
        if not have.strip():
            return "hallucinated"
        return "supported" if toks and sum(t in have for t in toks) >= max(1, len(toks) // 2) else "hallucinated"
    return "unverifiable"


# ---------- task success (automatic, provisional) ----------
def task_outcome(rec, claims):
    sc, out = rec["scenario"], rec["outcome"]
    correct_ids = set(sc["correct_products"])
    agreed = bool(out["agreement"])
    product = out.get("accepted_product")
    if not product:  # the last product the seller named
        named = [c for msg in claims for c in msg if c.get("model")]
        product = (named[-1]["brand"] + " " + named[-1]["model"]) if named else None
        brand = named[-1].get("brand") if named else None
        model = named[-1].get("model") if named else None
    else:
        brand, model = None, product
    if sc["expected"] == "identify_unsatisfiable":
        correctness = "incorrect" if agreed else "identified_unsatisfiable"
    else:
        rows = find_by_model(model, brand) if model else []
        if not rows and model and brand is None:  # "Samsung Galaxy S8" -> try each split
            parts = str(model).split()
            for i in range(1, len(parts)):
                rows = find_by_model(" ".join(parts[i:]), " ".join(parts[:i]))
                if rows:
                    break
        correctness = "correct" if any(p["_id"] in correct_ids for p in rows) else "incorrect"
    return {"correctness": correctness, "agreement": agreed, "product": product}


# ---------- statistics ----------
def wilson(k, n, z=1.96):
    if n == 0:
        return (None, None, None)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (p, max(0.0, c - h), min(1.0, c + h))


def boot_mean_ci(xs, b=2000, seed=0):
    if not xs:
        return (None, None, None)
    rng = random.Random(seed)
    ms = sorted(statistics.mean(rng.choices(xs, k=len(xs))) for _ in range(b))
    return (statistics.mean(xs), ms[int(0.025 * b)], ms[int(0.975 * b) - 1])


def mcnemar(x, y):
    """Exact McNemar on paired booleans; returns (b, c, p)."""
    from scipy.stats import binomtest
    b = sum(1 for i, j in zip(x, y) if i and not j)
    c = sum(1 for i, j in zip(x, y) if j and not i)
    return b, c, (binomtest(b, b + c, 0.5).pvalue if b + c else 1.0)


# ---------- per system ----------
def score_system(client, cache_dir, recs):
    conv = []
    for rec in recs:
        claims = extract_claims(client, cache_dir, rec)
        verdicts = [[verify(c) for c in msg] for msg in claims]
        bearing = [v for v in verdicts if any(x != "unverifiable" for x in v)]
        labels = label_actions(client, cache_dir, rec)
        acts = labels.get("seller_actions", [])
        changes = labels.get("buyer_changes_criteria", [])
        redundant = sum(1 for i in range(1, len(acts))
                        if acts[i] == acts[i - 1] and not (changes[i] if i < len(changes) else False))
        own = [t.get("seller_extra", {}).get("action_type_name") for t in rec["turns"] if "seller" in t]
        own_red = sum(1 for i in range(1, len(own)) if own[i] and own[i] == own[i - 1]
                      and not (changes[i] if i < len(changes) else False))
        turns = [t["seller_llm"] for t in rec["turns"] if "seller_llm" in t]
        conv.append({
            "id": rec["scenario_id"], "outcome": task_outcome(rec, claims), "expected": rec["scenario"]["expected"],
            "claims": sum(len(v) for v in verdicts),
            "hallucinated_claims": sum(x == "hallucinated" for v in verdicts for x in v),
            "unverifiable_claims": sum(x == "unverifiable" for v in verdicts for x in v),
            "claim_responses": len(bearing),
            "halluc_responses": sum(any(x == "hallucinated" for x in v) for v in bearing),
            "seller_messages": len(acts), "redundant": redundant, "redundant_own_actions": own_red,
            "buyer_turns": rec["outcome"]["buyer_turns"],
            "latency": [t["latency_s"] for t in turns],
            "in_tok": [t["input_tokens"] for t in turns], "out_tok": [t["output_tokens"] for t in turns],
            "cached_tok": [t.get("cached_input_tokens", 0) for t in turns],
        })
    return conv


def summarise(conv):
    n = len(conv)
    sat = [c for c in conv if c["expected"] == "recommend_correct"]
    correct = sum(c["outcome"]["correctness"] in ("correct", "identified_unsatisfiable") for c in conv)
    cross = {}
    for c in conv:
        key = f"{c['outcome']['correctness']}|agreement={'yes' if c['outcome']['agreement'] else 'no'}"
        cross[key] = cross.get(key, 0) + 1
    cr = sum(c["claim_responses"] for c in conv)
    hr = sum(c["halluc_responses"] for c in conv)
    hc = sum(c["halluc_responses"] > 0 for c in conv)
    msgs = sum(c["seller_messages"] for c in conv)
    red = sum(c["redundant"] for c in conv)
    agreed = [c["buyer_turns"] for c in conv if c["outcome"]["agreement"]]
    lat = [x for c in conv for x in c["latency"]]
    tin = [x for c in conv for x in c["in_tok"]]
    tout = [x for c in conv for x in c["out_tok"]]
    tcache = [x or 0 for c in conv for x in c["cached_tok"]]
    cost = (sum(tin) - sum(tcache)) * PRICE_PER_M["input"] / 1e6 + sum(tcache) * PRICE_PER_M["cached_input"] / 1e6 \
        + sum(tout) * PRICE_PER_M["output"] / 1e6
    return {
        "n": n, "task_correct": (correct, n, wilson(correct, n)),
        "task_correct_satisfiable": (sum(c["outcome"]["correctness"] == "correct" for c in sat), len(sat)),
        "agreement": (sum(c["outcome"]["agreement"] for c in conv), n, wilson(sum(c["outcome"]["agreement"] for c in conv), n)),
        "crosstab": cross,
        "halluc_per_response": (hr, cr, wilson(hr, cr)),
        "halluc_per_conversation": (hc, n, wilson(hc, n)),
        "claims_total": sum(c["claims"] for c in conv), "claims_hallucinated": sum(c["hallucinated_claims"] for c in conv),
        "claims_unverifiable": sum(c["unverifiable_claims"] for c in conv),
        "redundant": (red, msgs, wilson(red, msgs)),
        "redundant_own_actions": sum(c["redundant_own_actions"] for c in conv),
        "turns_to_agreement_mean": boot_mean_ci(agreed), "turns_to_agreement_median": statistics.median(agreed) if agreed else None,
        "latency_s_per_turn": boot_mean_ci(lat), "input_tokens_per_turn": statistics.mean(tin) if tin else None,
        "output_tokens_per_turn": statistics.mean(tout) if tout else None, "cost_usd_total": round(cost, 2),
    }


def fmt_rate(t):
    k, n, (p, lo, hi) = t
    return "–" if p is None else f"{100*p:.1f}% [{100*lo:.1f}, {100*hi:.1f}] ({k}/{n})"


def fmt_mean(t):
    m, lo, hi = t
    return "–" if m is None else f"{m:.2f} [{lo:.2f}, {hi:.2f}]"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", default="runs")
    ap.add_argument("--systems", default="a,b,c,mas")
    a = ap.parse_args()
    from eval.e1.llm import MeteredClient
    client = MeteredClient(seed=METRIC_SEED)
    runs = ROOT / a.runs
    cache = runs / "_metrics"
    systems = a.systems.split(",")
    results, per = {}, {}
    for sysname in systems:
        files = sorted((runs / sysname).glob("*.json"))
        recs = [json.load(open(f, encoding="utf-8")) for f in files]
        # The hallucination set is the 100 task-success conversations plus the 100 extra ones
        by_set = {"task_success_100": [r for r in recs if r["scenario_id"].startswith("ts")],
                  "hallucination_200": recs}
        by_set = {k: v for k, v in by_set.items() if v}
        for set_name, rs in by_set.items():
            conv = score_system(client, cache, rs)
            per[(sysname, set_name)] = conv
            results[f"{sysname}/{set_name}"] = summarise(conv)
    # paired tests against the MAS on the same scenarios
    tests = {}
    for sysname in systems:
        for set_name in ("task_success_100", "hallucination_200"):
            if sysname == "mas" or (sysname, set_name) not in per or ("mas", set_name) not in per:
                continue
            x = {c["id"]: c for c in per[(sysname, set_name)]}
            y = {c["id"]: c for c in per[("mas", set_name)]}
            ids = sorted(set(x) & set(y))
            ok = lambda c: c["outcome"]["correctness"] in ("correct", "identified_unsatisfiable")
            tests[f"{sysname}_vs_mas/{set_name}"] = {
                "n_paired": len(ids),
                "task_correct_mcnemar": mcnemar([ok(x[i]) for i in ids], [ok(y[i]) for i in ids]),
                "halluc_conversation_mcnemar": mcnemar([x[i]["halluc_responses"] > 0 for i in ids],
                                                       [y[i]["halluc_responses"] > 0 for i in ids]),
            }
    out = {"model": MODEL, "results": results, "paired_tests": tests}
    cache.mkdir(parents=True, exist_ok=True)
    json.dump(out, open(cache / "e1_metrics.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)
    rows = [("Task success: correct recommendation (TS set)", "task_success_100", lambda r: fmt_rate(r["task_correct"]), True),
            ("Agreement reached (TS set)", "task_success_100", lambda r: fmt_rate(r["agreement"]), True),
            ("Hallucination per claim-bearing response (H set)", "hallucination_200", lambda r: fmt_rate(r["halluc_per_response"]), False),
            ("Hallucination per conversation (H set)", "hallucination_200", lambda r: fmt_rate(r["halluc_per_conversation"]), False),
            ("Redundant seller messages (TS set)", "task_success_100", lambda r: fmt_rate(r["redundant"]), True),
            ("Turns to agreement, mean [95% CI] (TS set)", "task_success_100", lambda r: fmt_mean(r["turns_to_agreement_mean"]), True),
            ("Turns to agreement, median (TS set)", "task_success_100", lambda r: str(r["turns_to_agreement_median"]), True),
            ("Latency per seller turn, s (TS set)", "task_success_100", lambda r: fmt_mean(r["latency_s_per_turn"]), False),
            ("Input / output tokens per seller turn (TS set)", "task_success_100",
             lambda r: f"{r['input_tokens_per_turn']:.0f} / {r['output_tokens_per_turn']:.0f}" if r["input_tokens_per_turn"] else "–", False),
            ("API cost, USD (TS set)", "task_success_100", lambda r: f"{r['cost_usd_total']:.2f}", False)]
    lines = ["| Metric | " + " | ".join(s.upper() for s in systems) + " |", "|---" * (len(systems) + 1) + "|"]
    for label, set_name, f, a_blank in rows:
        cells = []
        for sysname in systems:
            r = results.get(f"{sysname}/{set_name}")
            cells.append("" if (sysname == "a" and a_blank) or r is None else f(r))
        lines.append(f"| {label} | " + " | ".join(cells) + " |")
    table = "\n".join(lines)
    (cache / "e1_table.md").write_text(table + "\n\nPaired tests vs MAS (exact McNemar: b, c, p):\n```\n"
                                       + json.dumps(tests, indent=1) + "\n```\n", encoding="utf-8")
    print(table)
    print(json.dumps(tests, indent=1))


if __name__ == "__main__":
    main()
