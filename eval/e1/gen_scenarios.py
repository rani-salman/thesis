"""Build the E1 scenario sets once, then freeze them.

The hallucination test uses 200 conversations: the 100 task-success scenarios plus 100 extra ones
(hallucination_extra_100; decided with the author on 2026-12-08). The plan assumed 100 task-success
scenarios and 200 hallucination-test conversations already
existed. They did not (no artifacts survive), so they are rebuilt here from the paper's documented
design (LREC draft 4.3.3-4.3.4): realistic buyer requests over phones and laptops, each with
ground-truth requirements and a small set of correct products, plus requests the catalog cannot
satisfy and requests for unsupported categories ("Correct Rejection"). Decided with the author on
2026-12-07; to be disclosed in the paper. Nothing here looks at any system's output.

python -m eval.e1.gen_scenarios
"""
import json
import random
import math

from eval.e1.catalog import products, correct_set
from eval.e1.config import SETS_DIR
from eval.rebuild.common import _num, base_colour, BRAND_AR

SEED = 20261207
MAX_CORRECT = 30          # "a small set of correct products"
MIX = [("phone", 70), ("laptop", 15), ("unsatisfiable", 8), ("unsupported", 7)]  # per 100
UNSUPPORTED = ["tablet", "smartwatch", "headphones", "tv", "printer", "game console", "camera lens"]
PERSONAS = [  # buyer behaviour, balanced across scenarios
    {"price_sensitivity": "high", "haggles": True},
    {"price_sensitivity": "medium", "haggles": True},
    {"price_sensitivity": "medium", "haggles": False},
    {"price_sensitivity": "low", "haggles": False},
]


def ceil_to(x, step=50):
    return int(math.ceil(x / step) * step)


def phone_requirements(rng):
    pool = [p for p in products("phone") if str(p.get("brand", "")).lower() in BRAND_AR
            and isinstance(p.get("price"), (int, float))]
    while True:
        t = rng.choice(pool)
        req = {"Brand": t["brand"].lower()}
        extra = rng.sample(["Colour", "Price", "RAM", "Camera"], rng.choice([1, 2, 3]))
        for k in extra:
            if k == "Colour" and base_colour(t.get("colour")):
                req["Colour"] = base_colour(t.get("colour"))
            elif k == "Price":
                req["Price"] = ceil_to(t["price"] * rng.uniform(1.0, 1.25))
            elif k == "RAM" and _num(t.get("ram")) and _num(t.get("ram")) >= 1:
                req["RAM"] = _num(t.get("ram"))
            elif k == "Camera" and _num(t.get("p_camera")):
                req["Camera"] = math.floor(_num(t.get("p_camera")))
        ids = correct_set("phone", req)
        if len(req) >= 2 and 1 <= len(ids) <= MAX_CORRECT:
            return req, ids, t["_id"]


def laptop_requirements(rng):
    pool = [p for p in products("laptop") if isinstance(p.get("price"), (int, float))]
    while True:
        t = rng.choice(pool)
        req = {"Brand": t["brand"].lower(), "Price": ceil_to(t["price"] * rng.uniform(1.0, 1.25), 100)}
        ids = correct_set("laptop", req)
        if 1 <= len(ids) <= MAX_CORRECT:
            return req, ids, t["_id"]


def unsatisfiable_requirements(rng):
    """A brand with a budget below its cheapest phone: nothing in the catalog fits."""
    brands = sorted({str(p["brand"]).lower() for p in products("phone") if str(p.get("brand", "")).lower() in BRAND_AR})
    while True:
        b = rng.choice(brands)
        prices = [p["price"] for p in products("phone") if str(p["brand"]).lower() == b and isinstance(p.get("price"), (int, float))]
        if not prices or min(prices) < 60:
            continue
        req = {"Brand": b, "Price": max(10, int(min(prices) * rng.uniform(0.3, 0.6)) // 10 * 10)}
        if not correct_set("phone", req):
            return req


def build(n, seed, prefix):
    rng = random.Random(seed)
    kinds = [k for k, c in MIX for _ in range(round(c * n / 100))]
    rng.shuffle(kinds)
    out = []
    for i, kind in enumerate(kinds):
        sc = {"id": f"{prefix}_{i:03d}", "seed": seed * 1000 + i, "kind": kind,
              "persona": PERSONAS[i % len(PERSONAS)]}
        if kind == "phone":
            req, ids, target = phone_requirements(rng)
            sc.update(device_type="phone", requirements=req, correct_products=ids, target_product=target,
                      expected="recommend_correct")
        elif kind == "laptop":
            req, ids, target = laptop_requirements(rng)
            sc.update(device_type="laptop", requirements=req, correct_products=ids, target_product=target,
                      expected="recommend_correct")
        elif kind == "unsatisfiable":
            sc.update(device_type="phone", requirements=unsatisfiable_requirements(rng), correct_products=[],
                      expected="identify_unsatisfiable")
        else:
            sc.update(device_type=rng.choice(UNSUPPORTED), requirements={}, correct_products=[],
                      expected="identify_unsatisfiable")
        out.append(sc)
    return out


def main():
    SETS_DIR.mkdir(parents=True, exist_ok=True)
    for name, n, seed, prefix in [("task_success_100", 100, SEED, "ts"),
                                  ("hallucination_extra_100", 100, SEED + 1, "hl")]:
        path = SETS_DIR / f"{name}.json"
        if path.exists():  # frozen: never rebuilt
            print(f"{path} exists (frozen), skipped")
            continue
        obj = {"name": name, "seed": seed, "generator": "eval/e1/gen_scenarios.py", "mix_per_100": dict(MIX),
               "scenarios": build(n, seed, prefix)}
        json.dump(obj, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print(path, len(obj["scenarios"]))


if __name__ == "__main__":
    main()
