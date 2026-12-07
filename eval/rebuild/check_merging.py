"""Validity check for merging turns written by Claude (claude_gen/merging_turns_*.tsv).
Each planned step must have one turn; state/change turns must state their values;
image turns must not name a brand or colour; resolve turns must say text or image.
python -m eval.rebuild.check_merging
"""
import glob
import json

from eval.rebuild.common import OUT_DIR, ROOT, BRAND_AR, COLOUR_AR
from eval.rebuild.check_utterances import COLOUR_FORMS

# A text-wins turn must reject the photo; an image-wins turn must not.
TEXT_CUES = ["تجاهل", "لا تأخذ", "لا تغير", "لا تعتمد", "التزم", "أبقِ", "ابقَ", "لا، "]


def surface(k, v):
    if k == "Brand":
        return [BRAND_AR[v]]
    if k == "Colour":
        ar = COLOUR_AR[v]
        return COLOUR_FORMS.get(ar, [ar]) + ([ar[:-1] + "اً"] if ar.endswith("ي") else [])
    if k == "Price":
        return [f"{int(v)} دولار"]
    n = int(v) if float(v).is_integer() else v
    return [f"{n}GB"]


def problems(steps, turns):
    if len(steps) != len(turns):
        return [f"{len(turns)} turns for {len(steps)} steps"]
    bad = []
    for i, (s, t) in enumerate(zip(steps, turns)):
        if s["type"] in ("state", "change"):
            for k, v in s["slots"].items():
                if not any(f in t for f in surface(k, v)):
                    bad.append(f"step{i}:{k}")
        elif s["type"] == "image":
            if any(b in t for b in BRAND_AR.values()) or any(c in t for c in COLOUR_AR.values()):
                bad.append(f"step{i}:image names a value")
        else:
            cue = any(c in t for c in TEXT_CUES)
            if (s["keep"] == "text") != cue or "الصورة" not in t:
                bad.append(f"step{i}:resolve cue")
    return bad


def load():
    plans = {c["id"][3:]: c for c in json.load(open(OUT_DIR / "merging_plans_200.json", encoding="utf-8"))["cases"]}
    turns = {}
    for f in sorted(glob.glob(str(ROOT / "eval/rebuild/claude_gen/merging_turns_*.tsv"))):
        for line in open(f, encoding="utf-8"):
            if line.strip():
                i, t = line.rstrip("\n").split("\t")
                turns[i] = [x.strip() for x in t.split("||")]
    return plans, turns


if __name__ == "__main__":
    plans, turns = load()
    bad = {i: problems(plans[i]["steps"], t) for i, t in turns.items()}
    bad = {i: b for i, b in bad.items() if b}
    print(f"{len(turns)} cases, {len(bad)} invalid")
    for i, b in bad.items():
        print(i, b)
