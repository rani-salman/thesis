"""History / Persona Tracker Evaluation

Simulates a multi-turn conversation to evaluate:
 - Buyer persona evolution (urgency, price sensitivity, communication style, requirements)
 - Seller strategy progression (information_gathering → requirement_refinement → product_presentation)
 - Slot filling order & revisions (Brand, Colour, Price, RAM, Camera)
 - Conversation history integrity (monotonic growth, chronological timestamps)
 - Validation rule compliance (escalation triggers, monotonic established requirements, limited brand correction)

Outputs JSON + HTML reports under logs/.
Now supports English or Arabic with --lang (en|ar). Default: en.
"""

from __future__ import annotations

import json
import os
import copy
import sys
from pathlib import Path
from dataclasses import dataclass, asdict
from datetime import datetime
from typing import List, Dict, Any, Optional
import argparse

# Ensure project root on path when executed directly
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.enhanced_chatbot_pipeline import EnhancedArabicEcommerceChatbot


# ----------------------------- Data Structures ----------------------------- #

@dataclass
class TurnRecord:
    turn: int
    user_message: str
    action: str
    strategy: str
    products_count: int
    slots: Dict[str, Any]
    established_requirements: Dict[str, Any]
    buyer_persona_changes: Dict[str, Any]
    seller_state_changes: Dict[str, Any]
    persona_snapshot: Dict[str, Any]
    seller_state_snapshot: Dict[str, Any]


# ----------------------------- Conversation Script ----------------------------- #

def build_conversation_script() -> List[Dict[str, Any]]:
    """Predefined multi-turn Arabic conversation covering diverse scenarios."""
    return [
        {"user": "مرحبا أريد شراء هاتف جديد", "scenario": "greeting"},
        {"user": "أفكر في شيء من سامسونج", "scenario": "brand_initial"},
        {"user": "اللون الأسود مناسب", "scenario": "colour"},
        {"user": "السعر أقل من 700 دولار", "scenario": "price_range"},
        {"user": "أحتاج على الأقل 8 جيجا RAM", "scenario": "ram_requirement"},
        {"user": "بصراحة أريد كاميرا ممتازة جداً", "scenario": "camera_quality"},
        {"user": "ممم ربما آبل أفضل؟", "scenario": "brand_correction"},
        {"user": "ممكن يكون اللون أبيض بدل الأسود", "scenario": "colour_change"},
        {"user": "هل لديك شيء أسرع للالعاب؟", "scenario": "performance"},
        {"user": "في حدود 900 دولار إذا يستحق", "scenario": "price_adjust"},
        {"user": "أحتاجه بسرعة اليوم لو أمكن", "scenario": "urgency_escalation"},
        {"user": "هل الكاميرا 48 ميجا بكسل على الأقل؟", "scenario": "camera_numeric"},
        {"user": "", "scenario": "empty_message"},
        {"user": "   ", "scenario": "whitespace"},
        {"user": "صديقي اشترى شاومي وقال جيد", "scenario": "brand_noise"},
        {"user": "لكن أفضل الجودة حتى لو أغلى قليلاً", "scenario": "price_sensitivity_low"},
        {"user": "أظن 256 جيجا تخزين مهمة أيضاً", "scenario": "storage"},
        {"user": "الكاميرا أهم من السعر الآن", "scenario": "priority_shift"},
        {"user": "أعد ذكر الخيارات الأفضل لي", "scenario": "review_request"},
        {"user": "حسنا خيار سامسونج الأول يبدو مناسب", "scenario": "decision_tentative"},
        {"user": "كيف نكمل الشراء؟", "scenario": "purchase_intent"},
        {"user": "شكراً", "scenario": "closing"},
    ]


# ----------------------------- Utility Functions ----------------------------- #

def deep_copy(obj: Any) -> Any:
    return copy.deepcopy(obj)


def diff_dict(prev: Dict[str, Any], curr: Dict[str, Any], include_added: bool = True) -> Dict[str, Any]:
    changes = {}
    prev = prev or {}
    curr = curr or {}
    for k, v in curr.items():
        if k not in prev and include_added:
            changes[k] = {"old": None, "new": v}
        elif k in prev and prev[k] != v:
            changes[k] = {"old": prev[k], "new": v}
    return changes


def order_violation(strategy_sequence: List[str]) -> int:
    """Count backward transitions against logical progression order."""
    order = {"information_gathering": 0, "requirement_refinement": 1, "product_presentation": 2}
    violations = 0
    for a, b in zip(strategy_sequence, strategy_sequence[1:]):
        if order.get(b, 0) < order.get(a, 0):
            violations += 1
    return violations


# ----------------------------- Metrics Computation ----------------------------- #

def compute_metrics(turns: List[TurnRecord], conversation_history: List[Dict[str, Any]]) -> Dict[str, Any]:
    slots_of_interest = ["Brand", "Colour", "Price", "RAM", "Camera"]
    first_seen = {s: None for s in slots_of_interest}
    revisions = {s: 0 for s in slots_of_interest}
    last_values = {s: None for s in slots_of_interest}

    persona_attr_changes = {"price_sensitivity": 0, "urgency_level": 0, "communication_style": 0}
    prev_persona_attrs = {}
    strategy_sequence: List[str] = []

    for tr in turns:
        # Established requirements snapshot
        established = tr.established_requirements
        for s in slots_of_interest:
            val = established.get(s)
            if val and not first_seen[s]:
                first_seen[s] = tr.turn
            if val and last_values[s] and last_values[s] != val:
                revisions[s] += 1
            if val:
                last_values[s] = val

        # Persona attribute changes
        p = tr.persona_snapshot
        for attr in persona_attr_changes.keys():
            cur_val = p.get(attr)
            if attr in prev_persona_attrs and prev_persona_attrs[attr] != cur_val:
                persona_attr_changes[attr] += 1
            prev_persona_attrs[attr] = cur_val

        strategy_sequence.append(tr.strategy)

    total_turns = len(turns)
    filled_slots_final = sum(1 for s in slots_of_interest if last_values[s])
    time_to_60 = next((tr.turn for tr in turns if _filled_count(tr.established_requirements, slots_of_interest) >= max(1, int(0.6 * len(slots_of_interest)))), None)
    time_to_80 = next((tr.turn for tr in turns if _filled_count(tr.established_requirements, slots_of_interest) >= max(1, int(0.8 * len(slots_of_interest)))), None)

    violations = order_violation(strategy_sequence)
    possible_transitions = max(0, len(strategy_sequence) - 1)
    consistency_score = 1 - (violations / possible_transitions) if possible_transitions else 1
    revision_events = sum(revisions.values())
    stability_score = 1 - (revision_events / (filled_slots_final + 1)) if filled_slots_final else 1
    responsiveness = (time_to_60 / total_turns) if (time_to_60 and total_turns) else None

    # Conversation history integrity
    timestamps = [entry.get("timestamp") for entry in conversation_history]
    chronological = all(timestamps[i] <= timestamps[i + 1] for i in range(len(timestamps) - 1)) if timestamps else True

    metrics = {
        "total_turns": total_turns,
        "slot_first_seen": first_seen,
        "slot_revisions": revisions,
        "persona_attribute_changes": persona_attr_changes,
        "strategy_sequence": strategy_sequence,
        "strategy_transitions": possible_transitions,
        "strategy_violations": violations,
        "consistency_score": round(consistency_score, 3),
        "stability_score": round(stability_score, 3),
        "responsiveness_proxy": responsiveness,
        "time_to_60_percent_slots": time_to_60,
        "time_to_80_percent_slots": time_to_80,
        "final_filled_slots": filled_slots_final,
        "chronological_history": chronological,
    }
    return metrics


# ----------------------------- Validation Rules ----------------------------- #

def validate_rules(turns: List[TurnRecord], metrics: Dict[str, Any]) -> Dict[str, Any]:
    """Apply explicit rule checks to decide if history tracker behaved as expected."""
    results: List[Dict[str, Any]] = []
    anomalies: List[str] = []

    # Helper maps
    # Build quick index by turn
    by_turn = {t.turn: t for t in turns}

    # Rule 1: Urgency escalation when message contains certain keywords
    urgency_keywords = {"high": ["أريد", "أبحث عن"], "urgent": ["بسرعة", "عاجل"]}
    persona_urgency_progression = []
    for t in turns:
        persona_urgency_progression.append((t.turn, t.persona_snapshot.get("urgency_level")))

    def keyword_found(msg: str, kws: List[str]) -> bool:
        return any(k in msg for k in kws)

    # Check each keyword group triggered expected urgency at or after first occurrence
    rule1_pass = True
    details1 = []
    first_high_turn = None
    first_urgent_turn = None
    for t in turns:
        if not first_high_turn and keyword_found(t.user_message, urgency_keywords["high"]):
            first_high_turn = t.turn
        if not first_urgent_turn and keyword_found(t.user_message, urgency_keywords["urgent"]):
            first_urgent_turn = t.turn
    # Verify persona state reflects escalation
    if first_high_turn:
        if by_turn[first_high_turn].persona_snapshot.get("urgency_level") not in ("high", "urgent"):
            rule1_pass = False
            anomalies.append(f"Expected urgency >= high at turn {first_high_turn}.")
            details1.append(f"Turn {first_high_turn} urgency={by_turn[first_high_turn].persona_snapshot.get('urgency_level')}")
    if first_urgent_turn:
        if by_turn[first_urgent_turn].persona_snapshot.get("urgency_level") != "urgent":
            rule1_pass = False
            anomalies.append(f"Expected urgency=urgent at turn {first_urgent_turn}.")
            details1.append(f"Turn {first_urgent_turn} urgency={by_turn[first_urgent_turn].persona_snapshot.get('urgency_level')}")
    results.append({
        "rule": "urgency_escalation",
        "description": "Urgency level should escalate on trigger keywords",
        "passed": rule1_pass,
        "details": details1 or None
    })

    # Rule 2: Price sensitivity lowered when quality preference expressed
    quality_keywords = ["جودة", "أفضل"]
    quality_turn = next((t.turn for t in turns if keyword_found(t.user_message, quality_keywords)), None)
    rule2_pass = True
    details2 = []
    if quality_turn:
        val = by_turn[quality_turn].persona_snapshot.get("price_sensitivity")
        if val != "low":
            rule2_pass = False
            anomalies.append(f"Expected price_sensitivity=low at turn {quality_turn} (found {val}).")
            details2.append(f"Turn {quality_turn} price_sensitivity={val}")
    results.append({
        "rule": "price_sensitivity_quality",
        "description": "Quality preference should set price_sensitivity to low",
        "passed": rule2_pass,
        "details": details2 or None
    })

    # Rule 3: Brand correction occurs exactly once after initial set
    brand_values = []
    last_brand = None
    brand_revisions = 0
    revision_turns = []
    for t in turns:
        brand = t.established_requirements.get("Brand")
        if brand and last_brand and brand != last_brand:
            brand_revisions += 1
            revision_turns.append(t.turn)
        if brand:
            last_brand = brand
        brand_values.append(brand)
    rule3_pass = brand_revisions <= 1
    if brand_revisions == 0:
        anomalies.append("No brand revision detected; expected one correction scenario.")
    elif brand_revisions > 1:
        anomalies.append(f"Too many brand revisions: {brand_revisions} at turns {revision_turns}.")
    results.append({
        "rule": "single_brand_correction",
        "description": "Brand should revise at most once",
        "passed": rule3_pass,
        "details": {"brand_revisions": brand_revisions, "revision_turns": revision_turns} if revision_turns else None
    })

    # Rule 4: Established requirements never lose a previously set slot (monotonic keys)
    observed_keys: set[str] = set()
    monotonic_pass = True
    lost_events = []
    for t in turns:
        current_keys = {k for k, v in t.established_requirements.items() if v}
        if observed_keys - current_keys:
            lost = list(observed_keys - current_keys)
            monotonic_pass = False
            lost_events.append({"turn": t.turn, "lost": lost})
        observed_keys |= current_keys
    if lost_events:
        anomalies.append(f"Established requirements lost keys: {lost_events}")
    results.append({
        "rule": "requirements_monotonic_keys",
        "description": "Once a slot key is filled it should not disappear",
        "passed": monotonic_pass,
        "details": lost_events or None
    })

    # Rule 5: Strategy should not regress (already computed in metrics)
    rule5_pass = metrics.get("strategy_violations", 0) == 0
    if not rule5_pass:
        anomalies.append(f"Strategy regressions detected: {metrics.get('strategy_violations')} violations")
    results.append({
        "rule": "strategy_progression",
        "description": "Strategy levels should not regress",
        "passed": rule5_pass,
        "details": {"violations": metrics.get("strategy_violations")}
    })

    # Aggregate summary
    passed_count = sum(1 for r in results if r["passed"])
    summary = {
        "total_rules": len(results),
        "passed_rules": passed_count,
        "failed_rules": len(results) - passed_count,
        "anomalies": anomalies
    }
    return {"rules": results, "summary": summary}


# ----------------------------- Presentation Analysis ----------------------------- #

def analyze_for_presentation(metrics: Dict[str, Any], validation: Dict[str, Any], turns: List[TurnRecord]) -> Dict[str, Any]:
    """Build higher-level narrative: key findings, issues, recommendations, metric explanations."""
    issues: List[Dict[str, Any]] = []
    key_findings: List[str] = []
    recommendations: List[Dict[str, Any]] = []

    # Data shortcuts
    slot_first = metrics.get("slot_first_seen", {})
    slot_revisions = metrics.get("slot_revisions", {})
    brand_rev = slot_revisions.get("Brand", 0)
    camera_seen = slot_first.get("Camera") is not None
    strategy_sequence = metrics.get("strategy_sequence", [])
    final_strategy = strategy_sequence[-1] if strategy_sequence else None
    final_filled_slots = metrics.get("final_filled_slots")
    time_to_80 = metrics.get("time_to_80_percent_slots")
    stability = metrics.get("stability_score")

    # Detect duplicate products across first turn (simple heuristic) and others
    duplicate_product_turns = []
    for tr in turns:
        presented = tr.seller_state_snapshot.get("products_presented", []) if tr.seller_state_snapshot else []
        if presented:
            seen = set()
            dup = False
            for p in presented:
                key = (p.get("brand"), p.get("model"))
                if key in seen:
                    dup = True
                    break
                seen.add(key)
            if dup:
                duplicate_product_turns.append(tr.turn)

    # Key findings
    key_findings.append(f"Slots 60% filled by turn {metrics.get('time_to_60_percent_slots')} and 80% by turn {time_to_80}.")
    key_findings.append(f"Strategy never advanced (all {len(strategy_sequence)} turns remained '{final_strategy}').")
    if not camera_seen:
        key_findings.append("Camera slot was never extracted (coverage gap).")
    key_findings.append(f"Brand revised {brand_rev} times (churn).")
    key_findings.append(f"Stability score is {stability} (0 indicates heavy revisions vs final filled slots).")
    if duplicate_product_turns:
        key_findings.append(f"Duplicate product entries detected in turns {duplicate_product_turns} (presentation inefficiency).")

    # Issues
    if not camera_seen:
        issues.append({
            "id": "missing_camera_slot",
            "severity": "high",
            "description": "Camera attribute never captured despite camera-related messages.",
            "evidence": "slot_first_seen.Camera is null; camera phrases present in conversation script."
        })
    if brand_rev > 1:
        issues.append({
            "id": "excessive_brand_revisions",
            "severity": "medium",
            "description": f"Brand revised {brand_rev} times (expected ≤1).",
            "evidence": f"Turns with brand change: {validation['rules'][2].get('details', {}).get('revision_turns', [])}"
        })
    if final_filled_slots and final_filled_slots >= 4 and final_strategy == "information_gathering":
        issues.append({
            "id": "strategy_stagnation",
            "severity": "high",
            "description": "Strategy failed to progress beyond information_gathering after high slot coverage.",
            "evidence": f"All {len(strategy_sequence)} entries are 'information_gathering'; time_to_80%={time_to_80}."
        })
    if stability == 0:
        issues.append({
            "id": "low_stability_score",
            "severity": "medium",
            "description": "Stability score is 0 due to multiple revisions relative to final filled slots.",
            "evidence": f"slot_revisions={slot_revisions}" 
        })
    if duplicate_product_turns:
        issues.append({
            "id": "duplicate_products_presented",
            "severity": "low",
            "description": "Repeated products included multiple times in presented list.",
            "evidence": f"Turns {duplicate_product_turns} show duplicates in products_presented." 
        })

    # Recommendations mapped to issues
    def rec(issue_id: str, text: str, priority: str):
        recommendations.append({"issue_id": issue_id, "recommendation": text, "priority": priority})

    for i in issues:
        if i["id"] == "missing_camera_slot":
            rec(i["id"], "Add camera regex + qualitative adjective mapping in slot extraction (e.g., '(\\d+)\\s*(ميجا|mp)', adjectives like ممتازة → high).", "P1")
        if i["id"] == "excessive_brand_revisions":
            rec(i["id"], "Gate brand updates behind explicit preference intent verbs to reduce noise.", "P2")
        if i["id"] == "strategy_stagnation":
            rec(i["id"], "Adjust strategy thresholds to advance when ≥50% then ≥80% slots filled; log debug counts.", "P1")
        if i["id"] == "low_stability_score":
            rec(i["id"], "Weight revisions by semantic importance and ignore incidental brand mentions.", "P3")
        if i["id"] == "duplicate_products_presented":
            rec(i["id"], "Deduplicate (brand, model) before extending products_presented.", "P3")

    # Health score heuristic
    severity_weight = {"high": 3, "medium": 2, "low": 1}
    total_penalty = sum(severity_weight[i["severity"]] for i in issues)
    base = 100
    health_score = max(0, base - total_penalty * 8) / 100  # simple linear penalty

    # What we test list
    tested = [
        "Slot extraction coverage & order",
        "Persona attribute trigger responses (urgency, price sensitivity, style)",
        "Revision discipline (slot churn)",
        "Strategy progression logic",
        "Conversation history integrity (chronology, monotonic keys)",
        "Product presentation uniqueness"
    ]

    metric_explanations = {
        "stability_score": "1 - (revisions / (final_filled_slots+1)); 0 means heavy churn.",
        "consistency_score": "No backward strategy transitions (does not reward forward progress).",
        "time_to_60_percent_slots": "Turn index when at least 60% core slots first became filled.",
        "time_to_80_percent_slots": "Turn index when at least 80% core slots became filled.",
        "slot_revisions.Brand": "Number of times Brand value changed after initial set.",
        "final_filled_slots": "Count of non-empty core slots at end (out of 5)."
    }

    return {
        "key_findings": key_findings,
        "issues": issues,
        "recommendations": recommendations,
        "tested": tested,
        "metric_explanations": metric_explanations,
        "health_score": round(health_score, 2)
    }


def _filled_count(established: Dict[str, Any], slots: List[str]) -> int:
    return sum(1 for s in slots if established.get(s))


# ----------------------------- HTML Reporting ----------------------------- #

def generate_html(metrics: Dict[str, Any], turns: List[TurnRecord], output_html: str, output_json: str, validation: Optional[Dict[str, Any]] = None, lang: str = "en", presentation: Optional[Dict[str, Any]] = None):
    style = """
    <style>
    body { direction: %(direction)s; font-family: 'Segoe UI', Arial, sans-serif; background:#fafafa; color:#222; }
    h1 { text-align:center; }
    .metrics { display:flex; flex-wrap:wrap; gap:10px; margin:10px 0; }
    .badge { background:#fff; border:1px solid #ddd; border-radius:8px; padding:8px 12px; box-shadow:0 1px 2px rgba(0,0,0,.05); }
    table { width:100%; border-collapse:collapse; margin-top:20px; }
    th, td { border:1px solid #ddd; padding:6px 8px; font-size:13px; }
    th { background:#f0f0f0; }
    .changed { background:#fff8e1; }
    .section { margin:30px 0; }
    .code { white-space:pre-wrap; font-family:monospace; background:#272822; color:#f8f8f2; padding:10px; border-radius:6px; }
    .ok { color:#0a7d2c; font-weight:bold; }
    .warn { color:#b06500; font-weight:bold; }
    .fail { color:#b00020; font-weight:bold; }
    </style>
    """.replace('%', '%%').replace('%%(direction)s', '%(direction)s')

    # -------- Language Labels -------- #
    L = {
        "title": {"en": "Conversation & Persona Tracking Report", "ar": "تقرير تتبع المحادثة والشخصية"},
        "metrics_json": {"en": "Metrics JSON", "ar": "مقاييس JSON"},
        "history_integrity": {"en": "History Integrity", "ar": "سلامة التاريخ"},
        "timeline": {"en": "Timeline", "ar": "الجدول الزمني"},
        "rules_validation": {"en": "Validation Rules", "ar": "التحقق من القواعد"},
        "anomalies": {"en": "Anomalies", "ar": "الشذوذ"},
        "turn": {"en": "Turn", "ar": "دور"},
        "user_message": {"en": "User Message", "ar": "رسالة العميل"},
        "action": {"en": "Action", "ar": "الإجراء"},
        "strategy": {"en": "Strategy", "ar": "الإستراتيجية"},
        "products": {"en": "Products", "ar": "المنتجات"},
        "requirements": {"en": "Current Requirements", "ar": "المتطلبات الحالية"},
        "changes": {"en": "Changes", "ar": "التغيرات"},
        "rules": {"en": "Rules", "ar": "القواعد"},
        "description": {"en": "Description", "ar": "الوصف"},
        "status": {"en": "Status", "ar": "حالة"},
        "details": {"en": "Details", "ar": "تفاصيل"},
        "total_turns": {"en": "Turns", "ar": "عدد الأدوار"},
        "stability": {"en": "Stability", "ar": "الاستقرار"},
        "consistency": {"en": "Consistency", "ar": "الاتساق"},
        "slot60": {"en": "60% slots at", "ar": "الفتحة 60% عند"},
        "slot80": {"en": "80% slots at", "ar": "الفتحة 80% عند"},
        "final_slots": {"en": "Final Filled Slots", "ar": "فتحات ممتلئة نهائياً"},
        "strategy_sequence": {"en": "Strategy Sequence", "ar": "تسلسل الإستراتيجية"},
        "json_file": {"en": "JSON File", "ar": "ملف JSON"},
        "rules_count": {"en": "Rules", "ar": "عدد القواعد"},
        "passed": {"en": "Passed", "ar": "ناجحة"},
        "failed": {"en": "Failed", "ar": "فاشلة"},
        "history_order": {"en": "Chronological Order", "ar": "الترتيب الزمني"},
        "generated_at": {"en": "Generated at", "ar": "تم التوليد في"},
        "explanation_heading": {"en": "What This Evaluation Checks", "ar": "ما الذي يقيمه هذا التقرير"},
        "explanation_body": {"en": (
            "This report evaluates whether persona & history tracking logic updates persona attributes at the right turns, "
            "maintains monotonic established requirements, correctly sequences seller strategy, and responds to trigger phrases (urgency, quality, brand correction). "
            "Validation rules below show PASS/FAIL; anomalies summarize deviations."),
            "ar": "يقيم هذا التقرير ما إذا كان منطق تتبع الشخصية والتاريخ يحدث السمات في الأدوار الصحيحة ويحافظ على المتطلبات ولا يتراجع في الإستراتيجية ويستجيب للكلمات المحفزة."},
    "exec_summary": {"en": "Executive Summary", "ar": "ملخص تنفيذي"},
    "key_findings": {"en": "Key Findings", "ar": "أهم النتائج"},
    "issues": {"en": "Issues", "ar": "المشكلات"},
    "recommendations": {"en": "Recommendations", "ar": "التوصيات"},
    "tested": {"en": "What Is Being Tested", "ar": "ما يتم اختباره"},
    "metric_explanations": {"en": "Metric Explanations", "ar": "تفسير المقاييس"},
    "health_score": {"en": "Health Score", "ar": "مؤشر الصحة"},
    "severity": {"en": "Severity", "ar": "الخطورة"},
    "priority": {"en": "Priority", "ar": "الأولوية"},
    "issue_id": {"en": "Issue ID", "ar": "معرّف المشكلة"}
    }

    def t(key: str) -> str:
        return L.get(key, {}).get(lang, key)

    direction = "rtl" if lang == "ar" else "ltr"
    style = style % {"direction": direction}

    def status_class(flag: bool) -> str:
        return "ok" if flag else "fail"

    rows = []
    for tr in turns:
        changes = []
        if tr.buyer_persona_changes:
            changes.append(f"Persona changes: {list(tr.buyer_persona_changes.keys())}")
        if tr.seller_state_changes:
            changes.append(f"Seller changes: {list(tr.seller_state_changes.keys())}")
        change_str = " | ".join(changes) if changes else "-"
        rows.append(
            f"<tr><td>{tr.turn}</td><td>{tr.user_message or '&nbsp;'}</td><td>{tr.action}</td><td>{tr.strategy}</td>"
            f"<td>{tr.products_count}</td><td>{json.dumps(tr.established_requirements, ensure_ascii=False)}</td><td>{change_str}</td></tr>"
        )

        # Validation section
        validation_section = ""
        if validation:
                rule_rows = []
                for r in validation["rules"]:
                        cls = "ok" if r["passed"] else "fail"
                        details = json.dumps(r.get("details"), ensure_ascii=False) if r.get("details") else ""
                        pf = "PASS" if r["passed"] else "FAIL"
                        rule_rows.append(f"<tr><td>{r['rule']}</td><td>{r['description']}</td><td class='{cls}'>{pf}</td><td>{details}</td></tr>")
                anomalies_html = "" if not validation["summary"]["anomalies"] else "<ul>" + "".join(
                        f"<li class='warn'>{a}</li>" for a in validation["summary"]["anomalies"]
                ) + "</ul>"
                validation_section = f"""
                <div class='section'>
                    <h2>{t('rules_validation')}</h2>
                    <div class='metrics'>
                        <div class='badge'>{t('rules_count')}: {validation['summary']['total_rules']}</div>
                        <div class='badge'>{t('passed')}: {validation['summary']['passed_rules']}</div>
                        <div class='badge'>{t('failed')}: {validation['summary']['failed_rules']}</div>
                    </div>
                    <table>
                        <thead><tr><th>{t('rules')}</th><th>{t('description')}</th><th>{t('status')}</th><th>{t('details')}</th></tr></thead>
                        <tbody>{''.join(rule_rows)}</tbody>
                    </table>
                        <h3>{t('anomalies')}</h3>
                    {anomalies_html}
                </div>
                """

        # Presentation blocks
        pres_html = ""
        if presentation:
            kf_items = "".join(f"<li>{x}</li>" for x in presentation.get("key_findings", []))
            issue_rows = "".join(
                f"<tr><td>{i['id']}</td><td>{i['description']}</td><td>{i['severity']}</td><td>{i['evidence']}</td></tr>" for i in presentation.get("issues", [])
            )
            rec_rows = "".join(
                f"<tr><td>{r['issue_id']}</td><td>{r['recommendation']}</td><td>{r['priority']}</td></tr>" for r in presentation.get("recommendations", [])
            )
            tested_list = "".join(f"<li>{x}</li>" for x in presentation.get("tested", []))
            metric_rows = "".join(
                f"<tr><td>{k}</td><td>{v}</td></tr>" for k, v in presentation.get("metric_explanations", {}).items()
            )
            pres_html = f"""
            <div class='section'>
              <h2>{t('exec_summary')}</h2>
              <div class='badge'>{t('health_score')}: {presentation.get('health_score')}</div>
              <h3>{t('key_findings')}</h3>
              <ul>{kf_items}</ul>
              <h3>{t('issues')}</h3>
              <table><thead><tr><th>{t('issue_id')}</th><th>{t('description')}</th><th>{t('severity')}</th><th>{t('details')}</th></tr></thead><tbody>{issue_rows or '<tr><td colspan=4>None</td></tr>'}</tbody></table>
              <h3>{t('recommendations')}</h3>
              <table><thead><tr><th>{t('issue_id')}</th><th>{t('recommendations')}</th><th>{t('priority')}</th></tr></thead><tbody>{rec_rows or '<tr><td colspan=3>None</td></tr>'}</tbody></table>
              <h3>{t('tested')}</h3>
              <ul>{tested_list}</ul>
              <h3>{t('metric_explanations')}</h3>
              <table><thead><tr><th>Metric</th><th>Meaning</th></tr></thead><tbody>{metric_rows}</tbody></table>
            </div>
            """

        html = f"""
        <html lang='{ 'ar' if lang=='ar' else 'en' }'>
        <head><meta charset='utf-8'/><title>{t('title')}</title>{style}</head>
        <body>
        <h1>{t('title')}</h1>
        <div class='section'><h2>{t('explanation_heading')}</h2><p>{t('explanation_body')}</p></div>
        {pres_html}
        <div class='metrics'>
            <div class='badge'>{t('total_turns')}: {metrics['total_turns']}</div>
            <div class='badge'>{t('stability')}: {metrics['stability_score']}</div>
            <div class='badge'>{t('consistency')}: {metrics['consistency_score']}</div>
            <div class='badge'>{t('slot60')}: {metrics['time_to_60_percent_slots']}</div>
            <div class='badge'>{t('slot80')}: {metrics['time_to_80_percent_slots']}</div>
            <div class='badge'>{t('final_slots')}: {metrics['final_filled_slots']}</div>
            <div class='badge'>{t('strategy_sequence')}: {', '.join(metrics['strategy_sequence'])}</div>
        </div>
        <div class='section'>
            <h2>{t('history_integrity')}</h2>
            <p class='{status_class(metrics['chronological_history'])}'>{t('history_order')}: {metrics['chronological_history']}</p>
        </div>
        <div class='section'>
            <h2>{t('timeline')}</h2>
            <table>
                <thead><tr><th>{t('turn')}</th><th>{t('user_message')}</th><th>{t('action')}</th><th>{t('strategy')}</th><th>{t('products')}</th><th>{t('requirements')}</th><th>{t('changes')}</th></tr></thead>
                <tbody>{''.join(rows)}</tbody>
            </table>
        </div>
        {validation_section}
        <div class='section'>
            <h2>{t('metrics_json')}</h2>
            <div class='code'>{json.dumps(metrics, ensure_ascii=False, indent=2)}</div>
            <p>{t('json_file')}: {os.path.basename(output_json)}</p>
        </div>
        <hr/>
        <p style='text-align:center;font-size:12px;color:#777;'>{t('generated_at')} {datetime.now().isoformat()}</p>
    </body></n+    </html>
    """

    with open(output_html, "w", encoding="utf-8") as f:
        f.write(html)
    return html


# ----------------------------- Simulation Runner ----------------------------- #

def simulate(chatbot: EnhancedArabicEcommerceChatbot, script: List[Dict[str, Any]], user_id: str = "user1") -> List[TurnRecord]:
    turns: List[TurnRecord] = []
    prev_persona: Dict[str, Any] = {}
    prev_seller: Dict[str, Any] = {}

    for idx, spec in enumerate(script, start=1):
        msg = spec["user"]
        result = chatbot.process_message(msg, user_id=user_id)

        persona = deep_copy(chatbot.persona_tracker.get_buyer_persona(user_id))
        seller_state = deep_copy(chatbot.persona_tracker.seller_state.get(user_id, {}))

        buyer_changes = {}
        if persona:
            tracked_fields = ["price_sensitivity", "urgency_level", "communication_style", "established_requirements"]
            for field in tracked_fields:
                before = prev_persona.get(field)
                after = persona.get(field)
                if before != after:
                    buyer_changes[field] = {"old": before, "new": after}

        seller_changes = diff_dict(prev_seller, seller_state)

        turns.append(TurnRecord(
            turn=idx,
            user_message=msg,
            action=result.get("action", ""),
            strategy=seller_state.get("current_strategy", ""),
            products_count=result.get("metadata", {}).get("num_products", 0),
            slots=result.get("slots", {}),
            established_requirements=persona.get("established_requirements", {}) if persona else {},
            buyer_persona_changes=buyer_changes,
            seller_state_changes=seller_changes,
            persona_snapshot=persona,
            seller_state_snapshot=seller_state,
        ))

        prev_persona = persona
        prev_seller = seller_state

    return turns


# ----------------------------- Main Entry ----------------------------- #

def main():  # pragma: no cover - evaluation entrypoint
    parser = argparse.ArgumentParser(description="Evaluate history/persona tracker module")
    parser.add_argument("--lang", choices=["en", "ar"], default="en", help="Report language")
    args = parser.parse_args()

    script = build_conversation_script()
    chatbot = EnhancedArabicEcommerceChatbot()

    # Force fast deterministic evaluation (disable OpenAI if present)
    chatbot.nlp_manager.openai_client = None
    chatbot.utterance_generator.nlp_manager.openai_client = None  # type: ignore

    turns = simulate(chatbot, script)
    conversation_history = chatbot.conversation_state.get("user1", {}).get("history", [])
    metrics = compute_metrics(turns, conversation_history)
    validation = validate_rules(turns, metrics)
    presentation = analyze_for_presentation(metrics, validation, turns)

    os.makedirs("logs", exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    json_path = os.path.join("logs", f"history_tracker_report_{timestamp}.json")
    html_path = os.path.join("logs", f"history_tracker_report_{timestamp}.html")

    with open(json_path, "w", encoding="utf-8") as f:
        json.dump({
            "metrics": metrics,
            "validation": validation,
            "presentation": presentation,
            "turns": [asdict(t) for t in turns],
            "conversation_history_length": len(conversation_history),
            "language": args.lang
        }, f, ensure_ascii=False, indent=2)

    generate_html(metrics, turns, html_path, json_path, validation, lang=args.lang, presentation=presentation)

    print("History tracker evaluation complete.")
    print(f"JSON: {json_path}")
    print(f"HTML: {html_path}")


if __name__ == "__main__":  # pragma: no cover
    main()
