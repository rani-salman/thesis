"""Validity check for intent utterances: every slot value must appear in the text.
Colours may appear in an inflected (feminine / plural-agreement) form, listed below.
python -m eval.rebuild.check_utterances
"""
import glob
import json

from eval.rebuild.common import OUT_DIR, ROOT

COLOUR_FORMS = {
    "أسود": ["أسود", "سوداء"], "أبيض": ["أبيض", "بيضاء"], "أزرق": ["أزرق", "زرقاء"],
    "أحمر": ["أحمر", "حمراء"], "أخضر": ["أخضر", "خضراء"], "رمادي": ["رمادي"],
    "فضي": ["فضي"], "ذهبي": ["ذهبي"], "وردي": ["وردي"],
}


def problems(text, surface):
    bad = []
    for k, v in surface.items():
        forms = COLOUR_FORMS.get(v, [v]) if k == "Colour" else [v]
        if not any(f in text for f in forms):
            bad.append(k)
    # Price: the stated operator must be the one in the object, and no other
    # operator may sit directly before the amount.
    amount = surface["Price"].split()[-2]
    ops = ["أقل من", "أكثر من", "حوالي", "بحد أقصى"]
    i = text.find(amount + " دولار")
    before = text[max(0, i - 12):i]
    found = [o for o in ops if o in before]
    expected = [o for o in ops if surface["Price"].startswith(o)]
    if i < 0 or found != expected:
        bad.append("Price_operator")
    return bad


def load():
    objs = {o["id"][3:]: o for o in json.load(open(OUT_DIR / "intent_objects_500.json", encoding="utf-8"))["objects"]}
    utt = {}
    for f in sorted(glob.glob(str(ROOT / "eval/rebuild/claude_gen/intent_utt_*.tsv"))):
        for line in open(f, encoding="utf-8"):
            if line.strip():
                i, t = line.rstrip("\n").split("\t")
                utt[i] = t
    return objs, utt


if __name__ == "__main__":
    objs, utt = load()
    bad = {i: problems(t, objs[i]["surface"]) for i, t in utt.items()}
    bad = {i: b for i, b in bad.items() if b}
    print(f"{len(utt)} utterances, {len(bad)} invalid", bad)
