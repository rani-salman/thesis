"""Catalog access for E1 scenario building and metric checks.

Deliberately independent of the Product Matching Agent: the ground truth must not come from
the component under test.
"""
import json
import re
from functools import lru_cache

from eval.e1.config import ROOT
from eval.rebuild.common import _num, base_colour

DEVICE_FILES = {"phone": "phone_db_processed.json", "laptop": "laptop_db_processed.json"}


@lru_cache(maxsize=None)
def products(device):
    rows = json.load(open(ROOT / "data" / DEVICE_FILES[device], encoding="utf-8"))
    for i, p in enumerate(rows):
        p["_id"] = f"{device}:{i}"
    return rows


def norm_model(s):
    return re.sub(r"[^a-z0-9]+", "", str(s or "").lower())


def satisfies(p, req):
    """True only if every stated requirement is checkable on p and met (null field = not met)."""
    for k, v in req.items():
        if k == "Brand" and str(p.get("brand", "")).lower() != v:
            return False
        if k == "Colour" and base_colour(p.get("colour")) != v:
            return False
        if k == "Price":
            if not isinstance(p.get("price"), (int, float)) or p["price"] > v:
                return False
        if k == "RAM":
            r = _num(p.get("ram"))
            if r is None or r < v:
                return False
        if k == "Camera":
            c = _num(p.get("p_camera"))
            if c is None or c < v:
                return False
    return True


def correct_set(device, req):
    return [p["_id"] for p in products(device) if satisfies(p, req)]


@lru_cache(maxsize=None)
def model_index():
    idx = {}
    for dev in DEVICE_FILES:
        for p in products(dev):
            idx.setdefault(norm_model(p.get("model")), []).append(p)
    return idx


def find_by_model(name, brand=None):
    """Catalog rows whose model matches a model name written in a reply."""
    key = norm_model(name)
    if not key:
        return []
    idx = model_index()
    hits = idx.get(key, [])
    if not hits and brand:  # "Samsung Galaxy S5" written with the brand in front
        hits = idx.get(norm_model(str(name).lower().replace(str(brand).lower(), "", 1)), [])
    if brand:
        hits = [p for p in hits if str(p.get("brand", "")).lower() == str(brand).lower()] or hits
    return hits
