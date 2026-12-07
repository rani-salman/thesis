"""Dialogue Planning test set: 100 contexts, 25 per action (SPEC.md §2.4).

python -m eval.rebuild.gen_planner          # needs OPENAI_API_KEY
After generation, each context gets a human label check (label_ok) BEFORE
any planner run; contexts marked false are dropped and the count reported.
"""
import json
import random

from eval.rebuild.common import SEED, BRAND_AR, COLOUR_AR, load_phones, balanced, base_colour, write

GEN_MODEL = "gpt-4o"
ACTIONS = {
    "ASK_CLARIFY": "the buyer's requirements are still vague or incomplete, so the seller should ask a clarifying question",
    "SHOW_PRODUCT": "the buyer's requirements are clear enough that the seller should now present a matching product",
    "COUNTER_OFFER": "a product was presented and the buyer pushed back on the price without accepting, so the seller should make a counter-offer",
    "CLOSE_DEAL": "the buyer has clearly agreed to a product and price, so the seller should close the deal",
}
PROMPT = """Write an Arabic (MSA) conversation between a buyer and a phone seller in an online store.
Product in stock that may be discussed: {brand_ar} {model}, colour {colour_ar}, price {price} USD.
Write 2 to 6 turns. The conversation must END on a BUYER turn, at the point where {situation}.
Do not include the seller's next reply. Return JSON: {{"turns": [{{"speaker": "buyer"|"seller", "text": "..."}}]}}"""


def main():
    from openai import OpenAI
    client = OpenAI()
    rng = random.Random(SEED + 4)
    phones = load_phones()
    targets = balanced(list(ACTIONS), 100, rng)
    out = []
    for i, action in enumerate(targets, 1):
        p = rng.choice(phones)
        prompt = PROMPT.format(brand_ar=BRAND_AR[p["brand"]], model=p["model"],
                               colour_ar=COLOUR_AR[base_colour(p["colour"])], price=int(p["price"]),
                               situation=ACTIONS[action])
        r = client.chat.completions.create(model=GEN_MODEL, temperature=0.7,
                                           response_format={"type": "json_object"},
                                           messages=[{"role": "user", "content": prompt}])
        turns = json.loads(r.choices[0].message.content)["turns"]
        out.append({"id": f"dp_{i:03d}", "target_action": action, "product": {"brand": p["brand"], "model": p["model"], "price": p["price"]},
                    "turns": turns, "label_ok": None})
    print(write("planner_100.json", {"seed": SEED + 4, "generator_model": GEN_MODEL, "prompt": PROMPT, "contexts": out}))


if __name__ == "__main__":
    main()
