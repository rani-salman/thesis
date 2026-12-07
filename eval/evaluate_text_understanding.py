"""Evaluation Script for Text Understanding Module (Seller Side)
Generates slot-value pairs, creates Arabic messages, tests extraction accuracy,
and now produces an HTML + JSON report with per-slot metrics.

Run: python eval/evaluate_text_understanding.py
"""

from src.arabic_nlp import ArabicNLPManager
import pprint
import json
from datetime import datetime
from pathlib import Path
import html
from typing import List, Dict

REPORTS_DIR = Path("logs")
REPORTS_DIR.mkdir(parents=True, exist_ok=True)

# 1. Define 10 slot-value pairs
slot_value_examples = [
    {"Brand": "سامسونج", "Colour": "أزرق", "Price": "أقل من 500 دولار", "RAM": "4GB", "Camera": "ممتازة"},
    {"Brand": "آبل", "Colour": "ذهبي", "Price": "أكثر من 1000 دولار", "RAM": "6GB", "Camera": "عالية الجودة"},
    {"Brand": "هواوي", "Colour": "أسود", "Price": "حوالي 700 دولار", "RAM": "8GB", "Camera": "احترافية"},
    {"Brand": "شاومي", "Colour": "أبيض", "Price": "أقل من 300 دولار", "RAM": "3GB", "Camera": "جيدة"},
    {"Brand": "أوبو", "Colour": "أخضر", "Price": "500 دولار", "RAM": "4GB", "Camera": "متوسطة"},
    {"Brand": "ريلمي", "Colour": "أحمر", "Price": "أقل من 200 دولار", "RAM": "2GB", "Camera": "عادية"},
    {"Brand": "نوكيا", "Colour": "رمادي", "Price": "400 دولار", "RAM": "4GB", "Camera": "مقبولة"},
    {"Brand": "سامسونج", "Colour": "بنفسجي", "Price": "600 دولار", "RAM": "6GB", "Camera": "ممتازة"},
    {"Brand": "آبل", "Colour": "فضي", "Price": "1200 دولار", "RAM": "8GB", "Camera": "احترافية"},
    {"Brand": "هواوي", "Colour": "أزرق", "Price": "350 دولار", "RAM": "3GB", "Camera": "جيدة"},
]

# 2. Write corresponding Arabic messages for each slot-value pair
messages = [
    "أريد هاتف سامسونج أزرق بسعر أقل من 500 دولار مع ذاكرة 4GB وكاميرا ممتازة.",
    "هل يوجد هاتف آبل ذهبي بسعر أكثر من 1000 دولار وذاكرة 6GB وكاميرا عالية الجودة؟",
    "أبحث عن هاتف هواوي أسود بحوالي 700 دولار وذاكرة 8GB وكاميرا احترافية.",
    "أريد هاتف شاومي أبيض بسعر أقل من 300 دولار وذاكرة 3GB وكاميرا جيدة.",
    "هل يوجد هاتف أوبو أخضر بسعر 500 دولار وذاكرة 4GB وكاميرا متوسطة؟",
    "أبحث عن هاتف ريلمي أحمر بسعر أقل من 200 دولار وذاكرة 2GB وكاميرا عادية.",
    "أريد هاتف نوكيا رمادي بسعر 400 دولار وذاكرة 4GB وكاميرا مقبولة.",
    "هل يوجد هاتف سامسونج بنفسجي بسعر 600 دولار وذاكرة 6GB وكاميرا ممتازة؟",
    "أبحث عن هاتف آبل فضي بسعر 1200 دولار وذاكرة 8GB وكاميرا احترافية.",
    "هل يوجد هاتف هواوي أزرق بسعر 350 دولار وذاكرة 3GB وكاميرا جيدة؟",
]

def evaluate() -> Dict:
    """Run evaluation returning structured results."""
    nlp_manager = ArabicNLPManager()
    results: List[Dict] = []
    for i, (slots, msg) in enumerate(zip(slot_value_examples, messages)):
        extracted = nlp_manager.extract_intent(msg)
        match = {k: extracted.get(k, "") == v for k, v in slots.items()}
        incorrect_fields = [k for k, ok in match.items() if not ok]
        results.append({
            "test_id": i + 1,
            "original": slots,
            "message": msg,
            "extracted": extracted,
            "match": match,
            "incorrect_fields": incorrect_fields,
            "accuracy": round(sum(match.values()) / len(match), 4)
        })
    return {"results": results}


def compute_metrics(payload: Dict) -> Dict:
    results = payload["results"]
    if not results:
        return {"overall_accuracy": 0, "slot_metrics": {}, "tests": 0}
    # Collect all slot names from first original
    slot_names = list(results[0]["original"].keys())
    slot_metrics = {}
    for slot in slot_names:
        total = len(results)
        correct = sum(1 for r in results if r["match"].get(slot))
        slot_metrics[slot] = {
            "correct": correct,
            "total": total,
            "accuracy": round(correct / total, 4)
        }
    overall_accuracy = sum(r["accuracy"] for r in results) / len(results)
    payload["slot_metrics"] = slot_metrics
    payload["overall_accuracy"] = round(overall_accuracy, 4)
    payload["tests"] = len(results)
    return payload


def write_reports(payload: Dict) -> None:
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    base = f"text_understanding_report_{timestamp}"
    json_path = REPORTS_DIR / f"{base}.json"
    html_path = REPORTS_DIR / f"{base}.html"

    # Write JSON
    with json_path.open("w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)

    # HTML report
    results = payload["results"]
    slot_metrics = payload["slot_metrics"]
    def slot_badge(acc: float) -> str:
        if acc >= 0.9:
            c = "#2ecc71"
        elif acc >= 0.7:
            c = "#f1c40f"
        else:
            c = "#e67e22"
        return f"<span style='background:{c};color:#fff;padding:2px 6px;border-radius:4px;font-size:0.75rem;'>{acc:.2f}</span>"

    html_lines: List[str] = []
    html_lines.append("<!DOCTYPE html><html lang='ar'><head><meta charset='UTF-8'>")
    html_lines.append("<title>Text Understanding Evaluation</title>")
    html_lines.append("<style>body{font-family:Segoe UI,Arial,sans-serif;background:#fafafa;margin:0;padding:20px;direction:rtl;} .container{max-width:1200px;margin:0 auto;background:#fff;padding:30px;border-radius:14px;box-shadow:0 4px 18px rgba(0,0,0,.08);} h1{margin-top:0;font-size:1.8rem;} table{border-collapse:collapse;width:100%;margin:18px 0;} th,td{border:1px solid #ddd;padding:8px;font-size:13px;vertical-align:top;} th{background:#34495e;color:#fff;} tr:nth-child(even){background:#f7f7f7;} code{background:#eee;padding:2px 5px;border-radius:4px;direction:ltr;display:inline-block;} .grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:14px;margin:20px 0;} .card{background:#fff;border:1px solid #e2e2e2;padding:14px;border-radius:10px;box-shadow:0 2px 6px rgba(0,0,0,.04);} .badge{margin-right:6px;} .fail{color:#c0392b;font-weight:bold;} .ok{color:#27ae60;font-weight:bold;} .mono{font-family:Consolas,monospace;font-size:12px;direction:ltr;} .section{margin-top:40px;} .small{color:#666;font-size:12px;} </style>")
    html_lines.append("</head><body><div class='container'>")
    html_lines.append(f"<h1>📑 تقييم وحدة فهم النص</h1><p class='small'>تاريخ التشغيل: {datetime.now().isoformat()}</p>")
    html_lines.append("<div class='grid'>")
    html_lines.append(f"<div class='card'><strong>عدد الاختبارات</strong><br>{payload['tests']}</div>")
    html_lines.append(f"<div class='card'><strong>الدقة الإجمالية</strong><br>{payload['overall_accuracy']:.2f}</div>")
    avg_slots = sum(m['accuracy'] for m in slot_metrics.values())/len(slot_metrics) if slot_metrics else 0
    html_lines.append(f"<div class='card'><strong>متوسط دقة الحقول</strong><br>{avg_slots:.2f}</div>")
    html_lines.append("</div>")

    # Slot metrics table
    html_lines.append("<h2>🔢 إحصائيات الحقول</h2><table><tr><th>الحقل</th><th>الصحيحة</th><th>الإجمالي</th><th>الدقة</th></tr>")
    for slot, m in slot_metrics.items():
        html_lines.append(f"<tr><td>{html.escape(slot)}</td><td>{m['correct']}</td><td>{m['total']}</td><td>{slot_badge(m['accuracy'])}</td></tr>")
    html_lines.append("</table>")

    # Detailed tests
    html_lines.append("<div class='section'><h2>🧪 النتائج التفصيلية</h2>")
    html_lines.append("<table><tr><th>#</th><th>الرسالة</th><th>القيم الأصلية</th><th>القيم المستخرجة</th><th>الدقة</th><th>الاختلافات</th></tr>")
    for r in results:
        diffs = r['incorrect_fields']
        diff_html = ("<span class='fail'>" + ", ".join(diffs) + "</span>") if diffs else "<span class='ok'>مطابقة كاملة</span>"
        html_lines.append(
            "<tr>" +
            f"<td>{r['test_id']}</td>" +
            f"<td>{html.escape(r['message'])}</td>" +
            f"<td class='mono'>{html.escape(json.dumps(r['original'], ensure_ascii=False))}</td>" +
            f"<td class='mono'>{html.escape(json.dumps(r['extracted'], ensure_ascii=False))}</td>" +
            f"<td>{r['accuracy']:.2f}</td>" +
            f"<td>{diff_html}</td>" +
            "</tr>"
        )
    html_lines.append("</table></div>")

    html_lines.append("</div></body></html>")
    with html_path.open("w", encoding="utf-8") as f:
        f.write("\n".join(html_lines))
    print(f"\nReport generated:\n JSON: {json_path}\n HTML: {html_path}")


def print_console(payload: Dict) -> None:
    pp = pprint.PrettyPrinter(indent=2, width=120)
    for r in payload["results"]:
        print(f"\nTest #{r['test_id']}")
        print("Message:", r["message"])
        print("Original Slots:")
        pp.pprint(r["original"])
        print("Extracted Slots:")
        pp.pprint(r["extracted"])
        print("Match:", r["match"])
        print(f"Accuracy: {r['accuracy']*100:.1f}%")
        if r['incorrect_fields']:
            print("Mismatches:", r['incorrect_fields'])
        print("-" * 60)
    print(f"Overall Accuracy: {payload['overall_accuracy']*100:.2f}%")


def main():
    data = evaluate()
    data = compute_metrics(data)
    print_console(data)
    write_reports(data)


if __name__ == "__main__":
    main()
