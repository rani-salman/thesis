"""Persona Tracker merging test set: 200 cases (SPEC.md §2.2).

The change plan and final ground truth are built in code (checkable);
the LLM only writes the Arabic buyer turns for each planned step.
python -m eval.rebuild.gen_merging plans        # no LLM
python -m eval.rebuild.gen_merging turns        # needs OPENAI_API_KEY
"""
import json
import random
import sys

from eval.rebuild.common import (SEED, OUT_DIR, BRAND_AR, COLOUR_AR, load_phones, balanced,
                                  base_colour, write, _num)

TYPES = ["slot_change", "slot_addition", "text_image_conflict", "mixed"]
GEN_MODEL = "gpt-4o"


def slots_of(p):
    return {"Brand": p["brand"], "Colour": base_colour(p["colour"]), "Price": int(p["price"]), "RAM": _num(p["ram"])}


def plan(rng, phones, kind):
    while True:  # b must differ from a on every slot, so each change is real
        a, b = rng.sample(phones, 2)
        sa, sb = slots_of(a), slots_of(b)
        if all(sa[k] != sb[k] for k in sa):
            break
    keys = list(sa)
    n_turns = rng.randint(3, 6)
    steps = []
    if kind == "slot_addition":
        order = rng.sample(keys, len(keys))
        chunks = [order[i::n_turns] for i in range(n_turns)]
        steps = [{"type": "state", "slots": {k: sa[k] for k in c}} for c in chunks if c]
        final = dict(sa)
    elif kind == "slot_change":
        steps = [{"type": "state", "slots": sa}]
        final = dict(sa)
        for k in rng.sample(keys, n_turns - 1 if n_turns - 1 <= len(keys) else len(keys)):
            steps.append({"type": "change", "slots": {k: sb[k]}})
            final[k] = sb[k]
    elif kind == "text_image_conflict":
        # image shows phone b (brand, colour); buyer text then decides which wins
        steps = [{"type": "state", "slots": sa},
                 {"type": "image", "image_attributes": {"Brand": sb["Brand"], "Colour": sb["Colour"]}}]
        winner = rng.choice(["text", "image"])
        steps.append({"type": "resolve", "keep": winner})
        final = dict(sa) if winner == "text" else {**sa, "Brand": sb["Brand"], "Colour": sb["Colour"]}
    else:  # mixed
        k1, k2 = rng.sample([k for k in keys if k != "Colour"], 2)
        steps = [{"type": "state", "slots": {k: v for k, v in sa.items() if k != k1}},
                 {"type": "image", "image_attributes": {"Colour": sb["Colour"]}},
                 {"type": "resolve", "keep": "image"},
                 {"type": "state", "slots": {k1: sa[k1]}},
                 {"type": "change", "slots": {k2: sb[k2]}}]
        final = {**sa, "Colour": sb["Colour"], k2: sb[k2]}
    return steps, final


def plans():
    rng = random.Random(SEED + 2)
    phones = load_phones()
    cases = []
    for i, kind in enumerate(balanced(TYPES, 200, rng), 1):
        steps, final = plan(rng, phones, kind)
        cases.append({"id": f"mg_{i:03d}", "type": kind, "steps": steps, "ground_truth": final})
    print(write("merging_plans_200.json", {"seed": SEED + 2, "cases": cases}))


PROMPT = """You write buyer messages in Arabic (MSA) for a phone shop chat. Write ONE buyer message for this step:
{step}
Slot values in Arabic: brands {brands}, colours {colours}. Prices are in USD, RAM in GB.
"change" means the buyer replaces an earlier value. "resolve" means the buyer says whether to follow the photo they sent or what they wrote before.
For an "image" step write a short message that accompanies a photo, without naming its brand or colour. Return the message only."""


def turns():
    from openai import OpenAI
    client = OpenAI()
    data = json.load(open(OUT_DIR / "merging_plans_200.json", encoding="utf-8"))
    for c in data["cases"]:
        for s in c["steps"]:
            r = client.chat.completions.create(model=GEN_MODEL, temperature=0, messages=[{"role": "user", "content": PROMPT.format(
                step=json.dumps(s, ensure_ascii=False), brands=json.dumps(BRAND_AR, ensure_ascii=False),
                colours=json.dumps(COLOUR_AR, ensure_ascii=False))}])
            s["text"] = r.choices[0].message.content.strip()
    data["generator_model"], data["prompt"] = GEN_MODEL, PROMPT
    write("merging_200.json", data)


if __name__ == "__main__":
    {"plans": plans, "turns": turns}.get((sys.argv[1:] or [""])[0], lambda: sys.exit(__doc__))()
