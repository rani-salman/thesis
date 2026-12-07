"""E5a: intent extraction, English vs Arabic, on the same 500 intent objects.

python -m eval.e5.run_e5a

Arabic: the frozen utterances (eval/rebuild/sets/intent_500.json) with the system's Arabic prompt.
English: one utterance per same object (claude_gen/intent_utt_en_*.tsv, written by the same generator as
the Arabic ones: Claude, in-session, from the objects only) with a literal English translation of the
prompt (prompts/en/intent_extraction.txt, the pipeline's English prompt set). Both run now, from the same commit, model and temperature.
Scored with the same scorer (eval/rebuild/scoring.py); exact McNemar per slot.
"""
import glob
import json
import subprocess
from datetime import datetime, timezone

from scipy.stats import binomtest

from eval.e5.surfaces_en import objects
from eval.rebuild.common import ROOT, require_openai
from eval.rebuild.scoring import slot_correct, price_class, _num, GT_PRICE_CLASS
from src.arabic_nlp import ArabicNLPManager
from config.settings import MODEL_CONFIG

SLOTS = ["Brand", "Colour", "Price", "RAM", "Camera"]
E5 = ROOT / "eval" / "e5"


def english_utterances():
    utt = {}
    for f in sorted(glob.glob(str(E5 / "claude_gen" / "intent_utt_en_*.tsv"))):
        for line in open(f, encoding="utf-8"):
            i, t = line.rstrip("\n").split("\t")
            utt[f"it_{i}"] = t
    return utt


def mcnemar(ar, en):
    b = sum(1 for x, y in zip(ar, en) if x and not y)   # Arabic right, English wrong
    c = sum(1 for x, y in zip(ar, en) if y and not x)   # English right, Arabic wrong
    return {"ar_only": b, "en_only": c, "p": binomtest(b, b + c, 0.5).pvalue if b + c else 1.0}


def price_error_category(gt, pred, utterance):
    """The plan's categories for an Arabic price error."""
    p = str(pred or "")
    if any(ch in utterance for ch in "٠١٢٣٤٥٦٧٨٩"):
        return "Arabic-Indic numeral form"
    if _num(p) is None or _num(p) != gt["amount"]:
        if any(w in p for w in ["ريال", "جنيه", "درهم", "يورو", "$"]) or "دولار" not in p:
            return "currency handling" if _num(p) is not None else "number-word agreement"
        return "number-word agreement"
    want = GT_PRICE_CLASS[gt["op"]]
    if want == "ceiling" or price_class(p) == "ceiling":
        return "ceiling phrasing"
    if want == "approx" or price_class(p) == "approx":
        return "approximate phrasing"
    return "range phrasing"


def main():
    nlp = ArabicNLPManager()
    require_openai(nlp.openai_client)
    fallbacks = {"ar": 0, "en": 0}
    lang = {"cur": "ar"}
    _rb = nlp._rule_based_intent_extraction

    def counted(m):
        fallbacks[lang["cur"]] += 1
        return _rb(m)
    nlp._rule_based_intent_extraction = counted
    from src import prompts
    en_prompt = prompts.prompt("intent_extraction", lang="en")
    en_system = prompts.prompt("intent_system", lang="en").strip()
    en_utt = english_utterances()
    rows = []
    for o in objects():
        lang["cur"] = "ar"
        pa = nlp.extract_intent(o["utterance"])
        lang["cur"] = "en"
        pe = nlp.extract_intent(en_utt[o["id"]], prompt_template=en_prompt, system_message=en_system)
        gt = o["ground_truth"]
        rows.append({"id": o["id"], "price_format": gt["Price"]["op"], "camera_kind": gt["Camera"]["kind"],
                     "ar_utterance": o["utterance"], "en_utterance": en_utt[o["id"]], "ar_pred": pa, "en_pred": pe,
                     "ar_correct": {s: bool(slot_correct(s, gt[s], pa.get(s))) for s in SLOTS},
                     "en_correct": {s: bool(slot_correct(s, gt[s], pe.get(s))) for s in SLOTS}})
    n = len(rows)
    table = {}
    for s in SLOTS:
        ar = [r["ar_correct"][s] for r in rows]
        en = [r["en_correct"][s] for r in rows]
        table[s] = {"arabic": f"{sum(ar)}/{n}", "english": f"{sum(en)}/{n}", "mcnemar": mcnemar(ar, en)}
    exact_ar = [all(r["ar_correct"].values()) for r in rows]
    exact_en = [all(r["en_correct"].values()) for r in rows]
    table["exact_match"] = {"arabic": f"{sum(exact_ar)}/{n}", "english": f"{sum(exact_en)}/{n}",
                            "mcnemar": mcnemar(exact_ar, exact_en)}
    by_fmt = {f: {"arabic": f"{sum(r['ar_correct']['Price'] for r in rows if r['price_format']==f)}/{sum(r['price_format']==f for r in rows)}",
                  "english": f"{sum(r['en_correct']['Price'] for r in rows if r['price_format']==f)}/{sum(r['price_format']==f for r in rows)}"}
              for f in ["lt", "gt", "approx", "exact", "max"]}
    gt_by_id = {o["id"]: o["ground_truth"] for o in objects()}
    price_errors = [{"id": r["id"], "utterance": r["ar_utterance"], "pred": r["ar_pred"].get("Price"),
                     "gt": gt_by_id[r["id"]]["Price"],
                     "category": price_error_category(gt_by_id[r["id"]]["Price"], r["ar_pred"].get("Price"), r["ar_utterance"])}
                    for r in rows if not r["ar_correct"]["Price"]]
    en_price_errors = [{"id": r["id"], "utterance": r["en_utterance"], "pred": r["en_pred"].get("Price"),
                        "gt": gt_by_id[r["id"]]["Price"]} for r in rows if not r["en_correct"]["Price"]]
    cats = {}
    for e in price_errors:
        cats[e["category"]] = cats.get(e["category"], 0) + 1
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    out = {"run_at": datetime.now(timezone.utc).isoformat(), "code_commit": commit,
           "model": MODEL_CONFIG["openai_model"], "temperature": MODEL_CONFIG["temperature"],
           "rule_based_fallbacks": fallbacks, "table": table, "price_by_format": by_fmt,
           "arabic_price_error_categories": cats, "arabic_price_errors": price_errors,
           "english_price_errors": en_price_errors, "rows": rows}
    (E5 / "results").mkdir(exist_ok=True)
    json.dump(out, open(E5 / "results" / "e5a.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    md = ["| Slot | Arabic | English | Arabic-only correct | English-only correct | McNemar p |", "|---|---|---|---|---|---|"]
    for s, v in table.items():
        m = v["mcnemar"]
        md.append(f"| {s} | {v['arabic']} | {v['english']} | {m['ar_only']} | {m['en_only']} | {m['p']:.3g} |")
    md += ["", "Price by format (Arabic / English): " + ", ".join(f"{f} {v['arabic']} / {v['english']}" for f, v in by_fmt.items()),
           "", f"Arabic price error categories: {cats or 'none'}", f"Rule-based fallbacks: {fallbacks}"]
    (E5 / "results" / "e5a_table.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
