"""Product Matching test set: 200 queries, 50 per setting (SPEC.md §2.3).

Each query is built from one phone sampled at random from the catalogue.
The relevant item for Recall@10 is that sampled phone.
Run: python -m eval.rebuild.gen_product_matching
"""
import random
from collections import defaultdict

from eval.rebuild.common import SEED, load_phones, balanced, write, CAMERA_WORDS, _num

# Camera word -> minimum MP, as defined in src/data_manager.py
CAM_MIN = {"احترافية": 16, "ممتازة": 12, "عالية الجودة": 12, "جيدة": 8, "متوسطة": 5, "عادية": 3}
SETTINGS = ["exact", "partial", "conflicting", "budget"]
SLOTS = ["Brand", "Colour", "Price", "RAM", "Camera"]


def camera_word(mp):
    """Strongest word whose threshold the item meets (None below 3 MP)."""
    for w, t in sorted(CAM_MIN.items(), key=lambda kv: -kv[1]):
        if mp >= t:
            return w
    return None


def full_filters(p):
    from eval.rebuild.common import base_colour
    f = {"Brand": p["brand"], "Colour": base_colour(p["colour"]), "Price": p["price"],
         "RAM": _num(p["ram"]), "Camera": camera_word(_num(p["p_camera"]))}
    return {k: v for k, v in f.items() if v is not None}


def pct(values, q):
    v = sorted(values)
    return v[min(len(v) - 1, int(q * len(v)))]


def main(seed=SEED, name="product_matching_200.json"):
    rng = random.Random(seed)
    phones = load_phones()
    by_brand = defaultdict(list)
    for p in phones:
        by_brand[p["brand"]].append(p)

    settings = balanced(SETTINGS, 200, rng)
    queries = []
    for i, setting in enumerate(settings, 1):
        while True:
            p = rng.choice(phones)
            filters = full_filters(p)
            note = ""
            if setting == "partial":
                for k in rng.sample(list(filters), 2):
                    del filters[k]
            elif setting == "budget":
                filters["Price"] = round(p["price"] * (1 + rng.uniform(0, 0.15)))
                for k in ["Brand", "Colour", "RAM", "Camera"]:
                    if k in filters and rng.random() < 0.5:
                        del filters[k]
            elif setting == "conflicting":
                brand_prices = [q["price"] for q in by_brand[p["brand"]]]
                brand_rams = [_num(q["ram"]) for q in by_brand[p["brand"]]]
                low_price = pct(brand_prices, 0.10)
                high_ram = pct(brand_rams, 0.90)
                # needs a phone that is itself high-RAM and above the low price
                if len(brand_prices) < 10 or _num(p["ram"]) < high_ram or p["price"] <= low_price:
                    continue
                filters["Price"] = low_price
                note = f"price ceiling = 10th pct of {p['brand']} prices; item RAM >= 90th pct of brand"
            break
        queries.append({
            "id": f"pm_{i:03d}", "setting": setting, "filters": filters,
            "target": {"brand": p["brand"], "model": p["model"], "price": p["price"]},
            "note": note,
        })
    path = write(name, {
        "seed": seed, "catalogue": "data/phone_db_processed.json (filtered, see SPEC.md)",
        "n": len(queries), "queries": queries})
    print(path, len(queries))


if __name__ == "__main__":
    import sys
    if sys.argv[1:] == ["heldout"]:
        # Held-out set B, frozen before any change to the matcher; used only for final reporting.
        main(SEED + 100, "product_matching_heldout_200.json")
    elif sys.argv[1:] == ["heldout2"]:
        # Held-out set C, frozen before the second round of matcher changes.
        main(SEED + 200, "product_matching_heldout2_200.json")
    else:
        main()
