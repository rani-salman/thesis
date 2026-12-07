"""English surface forms for the same 500 intent objects (E5a). Same values, same formats, in English."""
import json

from eval.rebuild.common import OUT_DIR

BRAND_EN = {"samsung": "Samsung", "huawei": "Huawei", "lg": "LG", "lenovo": "Lenovo", "htc": "HTC", "asus": "Asus",
            "sony": "Sony", "motorola": "Motorola", "zte": "ZTE", "alcatel": "Alcatel", "acer": "Acer",
            "oppo": "Oppo", "xiaomi": "Xiaomi", "nokia": "Nokia", "vivo": "Vivo", "apple": "Apple",
            "blackberry": "BlackBerry", "meizu": "Meizu", "panasonic": "Panasonic"}
# Translations of eval/rebuild/common.py PRICE_FORMATS and CAMERA_WORDS
PRICE_EN = {"lt": "less than {x} dollars", "gt": "more than {x} dollars", "approx": "around {x} dollars",
            "exact": "{x} dollars", "max": "a maximum of {x} dollars"}
CAMERA_EN = {"ممتازة": "excellent", "عالية الجودة": "high-quality", "احترافية": "professional", "جيدة": "good",
             "متوسطة": "average", "عادية": "ordinary", "مقبولة": "acceptable"}


def english(o):
    gt = o["ground_truth"]
    cam = gt["Camera"]
    x = gt["Price"]["amount"]
    x = int(x) if float(x).is_integer() else x
    return {"Brand": BRAND_EN[gt["Brand"]], "Colour": gt["Colour"],
            "Price": PRICE_EN[gt["Price"]["op"]].format(x=x), "RAM": o["surface"]["RAM"],
            "Camera": f"{cam['value']:g} megapixel" if cam["kind"] == "mp" else CAMERA_EN[cam["value"]]}


def objects():
    data = json.load(open(OUT_DIR / "intent_500.json", encoding="utf-8"))
    return [dict(o, surface_en=english(o)) for o in data["objects"]]


if __name__ == "__main__":
    for o in objects():
        s = o["surface_en"]
        print(o["id"][3:], o["intent"][:3], s["Brand"], s["Colour"], s["Price"], s["RAM"], s["Camera"], sep=" | ")
