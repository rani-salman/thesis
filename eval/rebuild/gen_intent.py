"""User Intent Generator test set: 500 objects + Arabic utterances (SPEC.md §2.1).

Step 1 (no LLM):  python -m eval.rebuild.gen_intent objects
Step 2 (LLM):     python -m eval.rebuild.gen_intent utterances   # needs OPENAI_API_KEY
Step 2 only verbalises the objects; it never sees the agent under test.
"""
import json
import random
import sys

from eval.rebuild.common import (SEED, OUT_DIR, BRAND_AR, COLOUR_AR, CAMERA_WORDS,
                                  PRICE_FORMATS, load_phones, balanced, base_colour, write, _num)

N = 500
GEN_MODEL = "gpt-4o"
INTENTS = ["search", "compare", "negotiate"]


def objects():
    rng = random.Random(SEED)
    phones = load_phones()
    fmts = balanced(list(PRICE_FORMATS), N, rng)
    cams = balanced(["word", "mp"], N, rng)
    intents = balanced(INTENTS, N, rng)
    out = []
    for i in range(N):
        p = rng.choice(phones)
        ram = int(_num(p["ram"])) if _num(p["ram"]).is_integer() else _num(p["ram"])
        mp = _num(p["p_camera"])
        mp = int(mp) if mp.is_integer() else mp
        cam_ar = rng.choice(CAMERA_WORDS) if cams[i] == "word" else f"{mp} ميجابكسل"
        colour = base_colour(p["colour"])
        x = int(p["price"])
        out.append({
            "id": f"it_{i+1:03d}",
            "intent": intents[i],
            "ground_truth": {
                "Brand": p["brand"], "Colour": colour,
                "Price": {"op": fmts[i], "amount": x},
                "RAM": ram,
                "Camera": {"kind": cams[i], "value": cam_ar if cams[i] == "word" else mp},
            },
            "surface": {
                "Brand": BRAND_AR[p["brand"]], "Colour": COLOUR_AR[colour],
                "Price": PRICE_FORMATS[fmts[i]].format(x=x),
                "RAM": f"{ram}GB", "Camera": cam_ar,
            },
            "source_item": {"brand": p["brand"], "model": p["model"]},
        })
    return out


PROMPT = """اكتب رسالة واحدة قصيرة بالعربية الفصحى من مشترٍ يريد شراء هاتف من متجر إلكتروني.
نوع الطلب: {intent_ar}.
يجب أن تذكر الرسالة كل القيم التالية بالضبط كما هي مكتوبة، دون تغيير الأرقام أو الصيغ:
- العلامة التجارية: {Brand}
- اللون: {Colour}
- السعر: {Price}
- الذاكرة العشوائية: {RAM}
- الكاميرا: {Camera}
لا تضف أي مواصفات أخرى. أعد الرسالة فقط."""
INTENT_AR = {"search": "بحث عن منتج", "compare": "مقارنة بين خيارات", "negotiate": "تفاوض على السعر"}


def contains_all(text, surface):
    return all(v in text for v in surface.values())


def utterances():
    from openai import OpenAI
    client = OpenAI()
    data = json.load(open(OUT_DIR / "intent_objects_500.json", encoding="utf-8"))
    for o in data["objects"]:
        prompt = PROMPT.format(intent_ar=INTENT_AR[o["intent"]], **o["surface"])
        for attempt in range(1, 4):
            r = client.chat.completions.create(model=GEN_MODEL, temperature=0 if attempt == 1 else 0.7,
                                               messages=[{"role": "user", "content": prompt}])
            text = r.choices[0].message.content.strip()
            if contains_all(text, o["surface"]):
                break
        o["utterance"], o["gen_attempts"], o["valid"] = text, attempt, contains_all(text, o["surface"])
    data["generator_model"], data["generator_prompt"] = GEN_MODEL, PROMPT
    write("intent_500.json", data)
    print("invalid:", sum(not o["valid"] for o in data["objects"]))


if __name__ == "__main__":
    if sys.argv[1:] == ["objects"]:
        print(write("intent_objects_500.json", {"seed": SEED, "n": N, "objects": objects()}))
    elif sys.argv[1:] == ["utterances"]:
        utterances()
    else:
        sys.exit(__doc__)
