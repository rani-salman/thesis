"""Scoring rules for the rebuilt intent and merging sets (frozen before any run).

Agent outputs are free text (Arabic or English). Each slot is normalised to a
canonical value and compared with the ground truth:
- Brand: Arabic or English name -> catalogue brand.
- Colour: base colour; feminine/plural forms accepted.
- Price: (operator class, amount). Classes: ceiling (أقل من / بحد أقصى / under / max / <),
  floor (أكثر من / more / >), approx (حوالي / تقريبا / بحدود / around / ~), exact (no operator).
  Ground truth lt and max both count as ceiling.
- RAM: number of GB.
- Camera: a quality word must match the word; a megapixel value must match the number.
"""
import re

from eval.rebuild.common import BRAND_AR, COLOUR_AR
from eval.rebuild.check_utterances import COLOUR_FORMS

AR2BRAND = {v: k for k, v in BRAND_AR.items()}
AR2BRAND.update({"أبل": "apple", "ابل": "apple", "آيفون": "apple", "ال جي": "lg", "اتش تي سي": "htc",
                 "زد تي اي": "zte", "الكاتيل": "alcatel", "ايسر": "acer", "اسوس": "asus", "بلاكبيري": "blackberry"})
COLOUR_ANY = {}
for en, ar in COLOUR_AR.items():
    for f in COLOUR_FORMS.get(ar, [ar]) + [ar, en]:
        COLOUR_ANY[f] = en
COLOUR_ANY.update({"grey": "gray", "رمادية": "gray", "فضية": "silver", "ذهبية": "gold"})
DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")


def _num(text):
    m = re.search(r"\d+(?:\.\d+)?", str(text).translate(DIGITS))
    return float(m.group()) if m else None


def norm_brand(v):
    t = str(v or "").strip().lower()
    if not t:
        return None
    for ar, en in sorted(AR2BRAND.items(), key=lambda kv: -len(kv[0])):
        if ar in t:
            return en
    for en in BRAND_AR:
        if en in t:
            return en
    return t


def norm_colour(v):
    t = str(v or "").strip().lower()
    for k, en in sorted(COLOUR_ANY.items(), key=lambda kv: -len(kv[0])):
        if k in t:
            return en
    return t or None


def price_class(v):
    t = str(v or "").lower()
    if any(w in t for w in ["أقل من", "اقل من", "بحد أقصى", "حد أقصى", "أقصى", "لا يتجاوز", "under", "less", "max", "<", "≤"]):
        return "ceiling"
    if any(w in t for w in ["أكثر من", "اكثر من", "فوق", "more", "over", "above", "min", ">", "≥"]):
        return "floor"
    if any(w in t for w in ["حوالي", "حوالى", "تقريبا", "تقريباً", "بحدود", "في حدود", "around", "about", "approx", "~"]):
        return "approx"
    return "exact"


GT_PRICE_CLASS = {"lt": "ceiling", "max": "ceiling", "gt": "floor", "approx": "approx", "exact": "exact"}


def slot_correct(slot, gt, pred):
    if slot == "Brand":
        return norm_brand(pred) == gt
    if slot == "Colour":
        return norm_colour(pred) == gt
    if slot == "Price":
        if isinstance(gt, dict):
            return _num(pred) == gt["amount"] and price_class(pred) == GT_PRICE_CLASS[gt["op"]]
        return _num(pred) == float(gt)
    if slot == "RAM":
        return _num(pred) == float(gt)
    if slot == "Camera":
        if gt["kind"] == "word":
            # the Arabic quality word, or its English translation (E5a English set, added 2026-12-07)
            from eval.e5.surfaces_en import CAMERA_EN
            squash = lambda t: re.sub(r"[\s\-]+", "", str(t or "").lower())
            return gt["value"] in str(pred or "") or squash(CAMERA_EN[gt["value"]]) in squash(pred)
        return _num(pred) == float(gt["value"])
    raise ValueError(slot)
