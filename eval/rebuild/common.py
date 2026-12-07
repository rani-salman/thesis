"""Shared settings for the regenerated test sets (Dec 2026).

All choices here are documented in eval/rebuild/SPEC.md. Nothing in this
package looks at system outputs: test sets are generated and frozen first.
"""
import json
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = ROOT / "eval" / "rebuild" / "sets"
SEED = 20261207

# Brands with an established Arabic spelling (used for utterances).
BRAND_AR = {
    "samsung": "سامسونج", "huawei": "هواوي", "lg": "إل جي", "lenovo": "لينوفو",
    "htc": "إتش تي سي", "asus": "أسوس", "sony": "سوني", "motorola": "موتورولا",
    "zte": "زد تي إي", "alcatel": "ألكاتيل", "acer": "أيسر", "oppo": "أوبو",
    "xiaomi": "شاومي", "nokia": "نوكيا", "vivo": "فيفو", "apple": "آبل",
    "blackberry": "بلاك بيري", "meizu": "ميزو", "panasonic": "باناسونيك",
}
# Base colours; a catalogue colour maps to the base word it contains.
COLOUR_AR = {
    "black": "أسود", "white": "أبيض", "silver": "فضي", "gold": "ذهبي",
    "gray": "رمادي", "blue": "أزرق", "red": "أحمر", "green": "أخضر", "pink": "وردي",
}
# Qualitative camera words used in the original 10 test cases
# (eval/evaluate_text_understanding.py).
CAMERA_WORDS = ["ممتازة", "عالية الجودة", "احترافية", "جيدة", "متوسطة", "عادية", "مقبولة"]
# Price formats: the four in the original 10 cases plus "maximum" from the paper.
PRICE_FORMATS = {
    "lt": "أقل من {x} دولار",
    "gt": "أكثر من {x} دولار",
    "approx": "حوالي {x} دولار",
    "exact": "{x} دولار",
    "max": "بحد أقصى {x} دولار",
}


def _num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def base_colour(c):
    if not isinstance(c, str):
        return None
    for en in COLOUR_AR:
        if en in c.lower().split():
            return en
    return None


def load_phones():
    """Phones with every slot usable: RAM >= 1 GB, numeric camera MP,
    numeric price, a base colour and a brand with an Arabic spelling."""
    phones = json.load(open(ROOT / "data" / "phone_db_processed.json", encoding="utf-8"))
    out = []
    for p in phones:
        ram, cam = _num(p.get("ram")), _num(p.get("p_camera"))
        if (ram and ram >= 1 and cam and isinstance(p.get("price"), (int, float))
                and base_colour(p.get("colour")) and p.get("brand") in BRAND_AR):
            out.append(p)
    return out


def balanced(labels, n, rng):
    """n labels, as equal as possible across `labels`, shuffled."""
    seq = [labels[i % len(labels)] for i in range(n)]
    rng.shuffle(seq)
    return seq


def write(name, obj):
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    path = OUT_DIR / name
    with path.open("w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
    return path


def require_openai(client):
    """Fail loudly instead of letting the agents fall back to rules on a network error."""
    if client is None:
        raise SystemExit("OPENAI_API_KEY not set: refusing to run the rule-based fallback")
    try:
        client.models.list()
    except Exception as e:  # noqa: BLE001
        raise SystemExit(f"Cannot reach the OpenAI API ({e}); not running, results would come from the fallback")
