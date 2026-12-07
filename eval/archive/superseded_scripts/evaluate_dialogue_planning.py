"""Dialogue Planning Agent Evaluation

Evaluates the dialogue planning agent's decision-making across different conversation scenarios.
Tests whether the agent selects appropriate actions based on context, buyer persona, and conversation state.

Possible Agent Outcomes:
1. عرض المنتج (Show Products) - When clear requirements with good matches
2. طرح سؤال توضيحي (Ask Clarification) - When requirements incomplete/ambiguous  
3. الإقناع (Persuasion) - When no exact matches but alternatives exist
4. التفاوض على السعر (Price Negotiation) - When price concerns detected
5. تقديم بدائل (Suggest Alternatives) - When requested product unavailable
6. إنهاء المحادثة (Close Conversation) - When customer satisfied/purchase intent

Usage: python eval/evaluate_dialogue_planning.py [--fast] [--lang en|ar]
"""

import json
import os
import sys
from pathlib import Path
from dataclasses import dataclass, asdict
from datetime import datetime
from typing import List, Dict, Any, Optional
import argparse

# Add project root to path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.enhanced_chatbot_pipeline import EnhancedArabicEcommerceChatbot, PersonaTracker


# ----------------------------- Test Scenarios ----------------------------- #

@dataclass
class DialoguePlanningScenario:
    scenario_id: str
    description: str
    conversation_context: List[Dict[str, Any]]  # Previous turns
    current_user_message: str
    buyer_persona: Dict[str, Any]
    seller_state: Dict[str, Any]
    products_count: int
    expected_action: str
    expected_strategy: Optional[str] = None
    reasoning: str = ""


def build_test_scenarios() -> List[DialoguePlanningScenario]:
    """Build comprehensive test scenarios for dialogue planning evaluation"""
    
    scenarios = []
    
    # ===== عرض المنتج (Show Products) Scenarios =====
    scenarios.extend([
        DialoguePlanningScenario(
            scenario_id="show_products_1",
            description="Clear requirements with good product matches",
            conversation_context=[],
            current_user_message="أريد هاتف سامسونج أزرق بذاكرة 128 جيجا",
            buyer_persona={
                "communication_style": "direct",
                "urgency_level": "medium", 
                "price_sensitivity": "medium",
                "established_requirements": {"Brand": "Samsung", "Colour": "Blue", "Storage": "128GB"}
            },
            seller_state={
                "current_strategy": "information_gathering",
                "products_presented": [],
                "negotiation_history": []
            },
            products_count=15,
            expected_action="عرض المنتج",
            reasoning="Customer has specific requirements and many products match"
        ),
        
        DialoguePlanningScenario(
            scenario_id="show_products_2", 
            description="Returning customer asking for previously discussed product",
            conversation_context=[
                {"user": "أريد مقارنة هواتف آبل", "action": "طرح سؤال توضيحي"},
                {"user": "آيفون 13 مع آيفون 14", "action": "عرض المنتج"}
            ],
            current_user_message="أريد تفاصيل أكثر عن آيفون 14",
            buyer_persona={
                "communication_style": "analytical",
                "urgency_level": "low",
                "price_sensitivity": "low", 
                "established_requirements": {"Brand": "Apple", "Model": "iPhone 14"}
            },
            seller_state={
                "current_strategy": "product_presentation",
                "products_presented": [{"brand": "Apple", "model": "iPhone 13"}, {"brand": "Apple", "model": "iPhone 14"}],
                "negotiation_history": [{"action": "عرض المنتج", "timestamp": "2025-09-23T10:00:00"}]
            },
            products_count=8,
            expected_action="عرض المنتج",
            reasoning="Customer requesting details on specific previously shown product"
        ),
        
        DialoguePlanningScenario(
            scenario_id="show_products_3",
            description="Budget-conscious customer with exact price range",
            conversation_context=[],
            current_user_message="أريد أفضل هاتف ب 400 دولار بالضبط",
            buyer_persona={
                "communication_style": "practical",
                "urgency_level": "medium",
                "price_sensitivity": "high",
                "established_requirements": {"Price": "400"}
            },
            seller_state={
                "current_strategy": "information_gathering",
                "products_presented": [],
                "negotiation_history": []
            },
            products_count=12,
            expected_action="عرض المنتج", 
            reasoning="Specific budget with good matches available"
        ),
        
        DialoguePlanningScenario(
            scenario_id="show_products_4",
            description="Urgent customer with clear gaming requirements",
            conversation_context=[],
            current_user_message="محتاج هاتف للألعاب بسرعة، عندي مناسبة الليلة",
            buyer_persona={
                "communication_style": "urgent",
                "urgency_level": "high",
                "price_sensitivity": "medium",
                "established_requirements": {"Purpose": "Gaming", "Performance": "High"}
            },
            seller_state={
                "current_strategy": "information_gathering", 
                "products_presented": [],
                "negotiation_history": []
            },
            products_count=7,
            expected_action="عرض المنتج",
            reasoning="High urgency with clear performance requirements"
        ),
        
        DialoguePlanningScenario(
            scenario_id="show_products_5",
            description="Customer satisfied with previous suggestions wants to see more",
            conversation_context=[
                {"user": "أريد هاتف كاميرا جيدة", "action": "طرح سؤال توضيحي"},
                {"user": "للتصوير المناسبات والطبيعة", "action": "عرض المنتج"}
            ],
            current_user_message="ممتاز! هل عندك خيارات أخرى مشابهة؟",
            buyer_persona={
                "communication_style": "friendly",
                "urgency_level": "low",
                "price_sensitivity": "medium",
                "established_requirements": {"Camera": "High", "Purpose": "Photography"}
            },
            seller_state={
                "current_strategy": "product_presentation",
                "products_presented": [{"brand": "Google", "model": "Pixel 7"}],
                "negotiation_history": [{"action": "عرض المنتج", "timestamp": "2025-09-23T10:00:00"}]
            },
            products_count=9,
            expected_action="عرض المنتج",
            reasoning="Customer likes shown products and wants more options"
        )
    ])
    
    # ===== طرح سؤال توضيحي (Ask Clarification) Scenarios =====
    scenarios.extend([
        DialoguePlanningScenario(
            scenario_id="clarification_1",
            description="Vague initial inquiry without specific requirements",
            conversation_context=[],
            current_user_message="أريد هاتف جيد",
            buyer_persona={
                "communication_style": "casual",
                "urgency_level": "low",
                "price_sensitivity": "medium",
                "established_requirements": {}
            },
            seller_state={
                "current_strategy": "information_gathering",
                "products_presented": [],
                "negotiation_history": []
            },
            products_count=2517,  # Too many matches - need narrowing
            expected_action="طرح سؤال توضيحي",
            reasoning="Vague request results in too many matches, need specifics"
        ),
        
        DialoguePlanningScenario(
            scenario_id="clarification_2",
            description="Conflicting requirements need clarification",
            conversation_context=[],
            current_user_message="أريد هاتف رخيص لكن بمواصفات عالية جداً",
            buyer_persona={
                "communication_style": "contradictory",
                "urgency_level": "medium",
                "price_sensitivity": "high",
                "established_requirements": {"Price": "Low", "Performance": "Very High"}
            },
            seller_state={
                "current_strategy": "information_gathering",
                "products_presented": [],
                "negotiation_history": []
            },
            products_count=0,  # No matches due to contradiction
            expected_action="طرح سؤال توضيحي",
            reasoning="Conflicting requirements (cheap + high-end) need clarification"
        ),
        
        DialoguePlanningScenario(
            scenario_id="clarification_3", 
            description="Customer mentions specific use case but missing key details",
            conversation_context=[],
            current_user_message="أريد هاتف للعمل",
            buyer_persona={
                "communication_style": "professional",
                "urgency_level": "medium",
                "price_sensitivity": "low",
                "established_requirements": {"Purpose": "Work"}
            },
            seller_state={
                "current_strategy": "information_gathering",
                "products_presented": [],
                "negotiation_history": []
            },
            products_count=500,  # Too broad
            expected_action="طرح سؤال توضيحي",
            reasoning="Work use case is too broad, need specific work requirements"
        ),
        
        DialoguePlanningScenario(
            scenario_id="clarification_4",
            description="Technical customer using unclear specifications",
            conversation_context=[],
            current_user_message="أريد هاتف بمعالج قوي وكاميرا احترافية",
            buyer_persona={
                "communication_style": "technical",
                "urgency_level": "low", 
                "price_sensitivity": "medium",
                "established_requirements": {"Processor": "Powerful", "Camera": "Professional"}
            },
            seller_state={
                "current_strategy": "information_gathering",
                "products_presented": [],
                "negotiation_history": []
            },
            products_count=150,  # Still too many
            expected_action="طرح سؤال توضيحي", 
            reasoning="Subjective specs (powerful, professional) need quantification"
        ),
        
        DialoguePlanningScenario(
            scenario_id="clarification_5",
            description="Customer asking about features without brand/price context",
            conversation_context=[],
            current_user_message="هل عندكم هواتف مقاومة للماء؟",
            buyer_persona={
                "communication_style": "curious",
                "urgency_level": "low",
                "price_sensitivity": "medium", 
                "established_requirements": {"Water_Resistance": "Required"}
            },
            seller_state={
                "current_strategy": "information_gathering",
                "products_presented": [],
                "negotiation_history": []
            },
            products_count=300,
            expected_action="طرح سؤال توضيحي",
            reasoning="Feature inquiry without budget or brand preference context"
        )
    ])
    
    # ===== الإقناع (Persuasion) Scenarios =====
    scenarios.extend([
        DialoguePlanningScenario(
            scenario_id="persuasion_1",
            description="Customer wants unavailable product, alternatives exist",
            conversation_context=[],
            current_user_message="أريد آيفون 15 برو بأقل من 300 دولار",
            buyer_persona={
                "communication_style": "hopeful",
                "urgency_level": "medium",
                "price_sensitivity": "high",
                "established_requirements": {"Brand": "Apple", "Model": "iPhone 15 Pro", "Price": "<300"}
            },
            seller_state={
                "current_strategy": "information_gathering",
                "products_presented": [],
                "negotiation_history": []
            },
            products_count=0,  # No matches at that price point
            expected_action="الإقناع",
            reasoning="Unrealistic expectations, need to persuade toward alternatives"
        ),
        
        DialoguePlanningScenario(
            scenario_id="persuasion_2",
            description="Customer hesitant about shown products",
            conversation_context=[
                {"user": "أريد هاتف بكاميرا جيدة", "action": "عرض المنتج"}
            ],
            current_user_message="لا أعرف... هذه الهواتف تبدو غالية",
            buyer_persona={
                "communication_style": "hesitant",
                "urgency_level": "low",
                "price_sensitivity": "high",
                "established_requirements": {"Camera": "Good"}
            },
            seller_state={
                "current_strategy": "product_presentation",
                "products_presented": [{"brand": "Samsung", "model": "Galaxy S23", "price": 800}],
                "negotiation_history": [{"action": "عرض المنتج"}]
            },
            products_count=5,
            expected_action="الإقناع",
            reasoning="Customer expressing price concerns, need value persuasion"
        ),
        
        DialoguePlanningScenario(
            scenario_id="persuasion_3",
            description="Customer comparing with competitor not in our inventory",
            conversation_context=[],
            current_user_message="صديقي اشترى هاتف OnePlus وقال ممتاز، عندكم؟",
            buyer_persona={
                "communication_style": "influenced",
                "urgency_level": "medium",
                "price_sensitivity": "medium",
                "established_requirements": {"Brand": "OnePlus"}
            },
            seller_state={
                "current_strategy": "information_gathering",
                "products_presented": [],
                "negotiation_history": []
            },
            products_count=0,  # OnePlus not in inventory
            expected_action="الإقناع",
            reasoning="Requested brand unavailable, need to persuade toward similar alternatives"
        ),
        
        DialoguePlanningScenario(
            scenario_id="persuasion_4",
            description="Customer focused on single feature, missing bigger picture",
            conversation_context=[],
            current_user_message="أريد فقط أكبر شاشة ممكنة، ما عدا كذا مش مهم",
            buyer_persona={
                "communication_style": "fixated",
                "urgency_level": "low",
                "price_sensitivity": "low",
                "established_requirements": {"Screen_Size": "Maximum"}
            },
            seller_state={
                "current_strategy": "information_gathering",
                "products_presented": [],
                "negotiation_history": []
            },
            products_count=3,  # Limited large screen options
            expected_action="الإقناع",
            reasoning="Customer tunnel vision on one feature, need holistic persuasion"
        ),
        
        DialoguePlanningScenario(
            scenario_id="persuasion_5",
            description="Customer returning item, expressing dissatisfaction",
            conversation_context=[
                {"user": "اشتريت هاتف من عندكم الأسبوع الماضي", "action": "طرح سؤال توضيحي"},
                {"user": "لكن البطارية تخلص بسرعة ومش راضي عنه", "action": "خدمة العملاء"}
            ],
            current_user_message="أريد أبدله بهاتف أفضل أو أرجع فلوسي",
            buyer_persona={
                "communication_style": "dissatisfied",
                "urgency_level": "high",
                "price_sensitivity": "medium", 
                "established_requirements": {"Battery_Life": "Long", "Satisfaction": "Previous_Negative"}
            },
            seller_state={
                "current_strategy": "retention",
                "products_presented": [{"brand": "Xiaomi", "model": "Redmi Note 12"}],
                "negotiation_history": [{"action": "return_request"}]
            },
            products_count=20,
            expected_action="الإقناع",
            reasoning="Dissatisfied customer considering return, retention persuasion needed"
        )
    ])
    
    # ===== التفاوض على السعر (Price Negotiation) Scenarios =====
    scenarios.extend([
        DialoguePlanningScenario(
            scenario_id="price_negotiation_1",
            description="Customer likes product but directly asks for discount",
            conversation_context=[
                {"user": "أريد آيفون 13", "action": "عرض المنتج"}
            ],
            current_user_message="هذا السعر غالي، ممكن تعطيني خصم؟",
            buyer_persona={
                "communication_style": "bargaining",
                "urgency_level": "medium",
                "price_sensitivity": "high",
                "established_requirements": {"Brand": "Apple", "Model": "iPhone 13"}
            },
            seller_state={
                "current_strategy": "product_presentation",
                "products_presented": [{"brand": "Apple", "model": "iPhone 13", "price": 699}],
                "negotiation_history": [{"action": "عرض المنتج"}]
            },
            products_count=1,
            expected_action="التفاوض على السعر",
            reasoning="Direct price objection with specific product interest"
        ),
        
        DialoguePlanningScenario(
            scenario_id="price_negotiation_2",
            description="Customer mentions budget constraint with preferred product",
            conversation_context=[
                {"user": "أريد سامسونج جالاكسي S23", "action": "عرض المنتج"}
            ],
            current_user_message="أحبه لكن ميزانيتي 600 دولار فقط",
            buyer_persona={
                "communication_style": "honest",
                "urgency_level": "medium",
                "price_sensitivity": "high",
                "established_requirements": {"Brand": "Samsung", "Model": "Galaxy S23", "Budget": "600"}
            },
            seller_state={
                "current_strategy": "product_presentation",
                "products_presented": [{"brand": "Samsung", "model": "Galaxy S23", "price": 750}],
                "negotiation_history": [{"action": "عرض المنتج"}]
            },
            products_count=1,
            expected_action="التفاوض على السعر",
            reasoning="Gap between desired product price and stated budget"
        ),
        
        DialoguePlanningScenario(
            scenario_id="price_negotiation_3",
            description="Customer comparing prices with competitor",
            conversation_context=[],
            current_user_message="شفت نفس الهاتف في محل ثاني بسعر أرخص",
            buyer_persona={
                "communication_style": "competitive",
                "urgency_level": "low",
                "price_sensitivity": "high",
                "established_requirements": {"Price_Match": "Required"}
            },
            seller_state={
                "current_strategy": "information_gathering",
                "products_presented": [],
                "negotiation_history": []
            },
            products_count=1,  # Assuming they're referring to a specific product
            expected_action="التفاوض على السعر",
            reasoning="Price matching request indicates negotiation opportunity"
        ),
        
        DialoguePlanningScenario(
            scenario_id="price_negotiation_4",
            description="Bulk purchase inquiry with discount expectation",
            conversation_context=[],
            current_user_message="أريد أشتري 5 هواتف للشركة، كم السعر؟",
            buyer_persona={
                "communication_style": "business",
                "urgency_level": "medium",
                "price_sensitivity": "medium",
                "established_requirements": {"Quantity": "5", "Purpose": "Business"}
            },
            seller_state={
                "current_strategy": "information_gathering",
                "products_presented": [],
                "negotiation_history": []
            },
            products_count=25,
            expected_action="التفاوض على السعر",
            reasoning="Bulk purchase typically involves volume pricing negotiation"
        ),
        
        DialoguePlanningScenario(
            scenario_id="price_negotiation_5",
            description="Customer mentioning financial constraints but showing interest",
            conversation_context=[
                {"user": "أحتاج هاتف جديد ضروري", "action": "طرح سؤال توضيحي"},
                {"user": "للعمل والتصوير", "action": "عرض المنتج"}
            ],
            current_user_message="الهواتف حلوة بس راتبي محدود هالشهر",
            buyer_persona={
                "communication_style": "cautious",
                "urgency_level": "high",
                "price_sensitivity": "very_high",
                "established_requirements": {"Purpose": "Work", "Camera": "Good", "Budget": "Limited"}
            },
            seller_state={
                "current_strategy": "product_presentation",
                "products_presented": [{"brand": "Samsung", "model": "Galaxy A54"}],
                "negotiation_history": [{"action": "عرض المنتج"}]
            },
            products_count=3,
            expected_action="التفاوض على السعر",
            reasoning="Financial constraint mention with necessity creates negotiation opportunity"
        )
    ])
    
    return scenarios


# ----------------------------- Evaluation Engine ----------------------------- #

@dataclass 
class EvaluationResult:
    scenario_id: str
    expected_action: str
    actual_action: str
    expected_strategy: Optional[str]
    actual_strategy: Optional[str]
    match_action: bool
    match_strategy: bool
    confidence_score: float
    reasoning_quality: str
    raw_response: Dict[str, Any]


def evaluate_dialogue_planning(scenarios: List[DialoguePlanningScenario], 
                             fast_mode: bool = False) -> List[EvaluationResult]:
    """Evaluate dialogue planning agent on test scenarios"""
    
    chatbot = EnhancedArabicEcommerceChatbot()
    
    # Fast mode: disable OpenAI calls for speed
    if fast_mode:
        chatbot.nlp_manager.openai_client = None
        
    results = []
    
    for scenario in scenarios:
        print(f"Testing scenario: {scenario.scenario_id}")
        
        # Set up personas and state
        persona_tracker = PersonaTracker()
        user_id = f"test_user_{scenario.scenario_id}"
        
        # Populate persona tracker with scenario data
        persona_tracker.buyer_personas[user_id] = scenario.buyer_persona
        persona_tracker.seller_state[user_id] = scenario.seller_state
        
        # Execute dialogue planning
        try:
            action_plan = chatbot._enhanced_dialogue_planning(
                slots=scenario.buyer_persona.get("established_requirements", {}),
                products_count=scenario.products_count,
                buyer_persona=scenario.buyer_persona,
                seller_state=scenario.seller_state,
                user_message=scenario.current_user_message
            )
            
            actual_action = action_plan.get("action", "unknown")
            actual_strategy = action_plan.get("strategy")
            
            # Evaluate match
            match_action = (actual_action == scenario.expected_action)
            match_strategy = (
                scenario.expected_strategy is None or 
                actual_strategy == scenario.expected_strategy
            )
            
            # Simple confidence scoring
            confidence_score = 1.0 if match_action and match_strategy else 0.5 if match_action else 0.0
            
            # Reasoning quality assessment (basic heuristic)
            reasoning = action_plan.get("سبب", "")
            reasoning_quality = "good" if len(reasoning) > 20 else "minimal"
            
            result = EvaluationResult(
                scenario_id=scenario.scenario_id,
                expected_action=scenario.expected_action,
                actual_action=actual_action,
                expected_strategy=scenario.expected_strategy,
                actual_strategy=actual_strategy,
                match_action=match_action,
                match_strategy=match_strategy,
                confidence_score=confidence_score,
                reasoning_quality=reasoning_quality,
                raw_response=action_plan
            )
            
            results.append(result)
            
        except Exception as e:
            print(f"Error evaluating {scenario.scenario_id}: {e}")
            # Add failed result
            results.append(EvaluationResult(
                scenario_id=scenario.scenario_id,
                expected_action=scenario.expected_action,
                actual_action="error",
                expected_strategy=scenario.expected_strategy,
                actual_strategy=None,
                match_action=False,
                match_strategy=False,
                confidence_score=0.0,
                reasoning_quality="error",
                raw_response={"error": str(e)}
            ))
    
    return results


# ----------------------------- Metrics & Analysis ----------------------------- #

def compute_dialogue_metrics(results: List[EvaluationResult]) -> Dict[str, Any]:
    """Compute evaluation metrics for dialogue planning"""
    
    total_scenarios = len(results)
    if total_scenarios == 0:
        return {}
    
    action_matches = sum(1 for r in results if r.match_action)
    strategy_matches = sum(1 for r in results if r.match_strategy)
    perfect_matches = sum(1 for r in results if r.match_action and r.match_strategy)
    
    # Per-action breakdown
    action_breakdown = {}
    for result in results:
        expected = result.expected_action
        if expected not in action_breakdown:
            action_breakdown[expected] = {"total": 0, "correct": 0}
        action_breakdown[expected]["total"] += 1
        if result.match_action:
            action_breakdown[expected]["correct"] += 1
    
    # Add accuracy per action type
    for action, data in action_breakdown.items():
        data["accuracy"] = data["correct"] / data["total"] if data["total"] > 0 else 0
    
    # Error analysis
    errors = [r for r in results if not r.match_action]
    common_errors = {}
    for error in errors:
        key = f"{error.expected_action} → {error.actual_action}"
        common_errors[key] = common_errors.get(key, 0) + 1
    
    metrics = {
        "total_scenarios": total_scenarios,
        "action_accuracy": action_matches / total_scenarios,
        "strategy_accuracy": strategy_matches / total_scenarios,
        "perfect_accuracy": perfect_matches / total_scenarios,
        "action_breakdown": action_breakdown,
        "common_errors": common_errors,
        "avg_confidence": sum(r.confidence_score for r in results) / total_scenarios,
        "reasoning_quality_distribution": {
            "good": sum(1 for r in results if r.reasoning_quality == "good"),
            "minimal": sum(1 for r in results if r.reasoning_quality == "minimal"),
            "error": sum(1 for r in results if r.reasoning_quality == "error")
        }
    }
    
    return metrics


# ----------------------------- HTML Report Generation ----------------------------- #

def generate_dialogue_html_report(results: List[EvaluationResult], 
                                metrics: Dict[str, Any],
                                scenarios: List[DialoguePlanningScenario],
                                output_html: str,
                                output_json: str,
                                lang: str = "en") -> None:
    """Generate HTML report for dialogue planning evaluation"""
    
    # Language labels
    L = {
        "title": {"en": "Dialogue Planning Agent Evaluation", "ar": "تقييم وكيل تخطيط الحوار"},
        "summary": {"en": "Summary", "ar": "الملخص"},
        "scenario_results": {"en": "Scenario Results", "ar": "نتائج السيناريوهات"},
        "action_breakdown": {"en": "Action Type Breakdown", "ar": "تفصيل أنواع الإجراءات"},
        "error_analysis": {"en": "Error Analysis", "ar": "تحليل الأخطاء"},
        "total_scenarios": {"en": "Total Scenarios", "ar": "إجمالي السيناريوهات"},
        "action_accuracy": {"en": "Action Accuracy", "ar": "دقة الإجراءات"},
        "perfect_accuracy": {"en": "Perfect Accuracy", "ar": "الدقة المثالية"},
        "scenario_id": {"en": "Scenario ID", "ar": "معرف السيناريو"},
        "description": {"en": "Description", "ar": "الوصف"},
        "expected": {"en": "Expected", "ar": "متوقع"},
        "actual": {"en": "Actual", "ar": "فعلي"},
        "match": {"en": "Match", "ar": "مطابقة"},
        "confidence": {"en": "Confidence", "ar": "الثقة"},
        "action_type": {"en": "Action Type", "ar": "نوع الإجراء"},
        "accuracy": {"en": "Accuracy", "ar": "الدقة"},
        "count": {"en": "Count", "ar": "العدد"},
        "error_pattern": {"en": "Error Pattern", "ar": "نمط الخطأ"},
        "frequency": {"en": "Frequency", "ar": "التكرار"}
    }
    
    def t(key: str) -> str:
        return L.get(key, {}).get(lang, key)
    
    direction = "rtl" if lang == "ar" else "ltr"
    
    style = """
    <style>
    body { direction: %(direction)s; font-family: 'Segoe UI', Arial, sans-serif; background:#fafafa; color:#222; margin:20px; }
    h1, h2 { color:#1565c0; }
    .summary { background:#fff; padding:20px; border-radius:8px; box-shadow:0 2px 4px rgba(0,0,0,0.1); margin:20px 0; }
    .metrics { display:flex; flex-wrap:wrap; gap:15px; margin:15px 0; }
    .badge { background:#e3f2fd; border:1px solid #1976d2; border-radius:6px; padding:10px 15px; font-weight:bold; }
    table { width:100%%; border-collapse:collapse; margin:20px 0; background:#fff; }
    th, td { border:1px solid #ddd; padding:8px 12px; text-align:center; }
    th { background:#1976d2; color:white; }
    .pass { background:#c8e6c9; color:#2e7d32; font-weight:bold; }
    .fail { background:#ffcdd2; color:#d32f2f; font-weight:bold; }
    .section { margin:30px 0; }
    .scenario-desc { text-align:left; max-width:300px; }
    .json-link { margin:10px 0; font-size:14px; }
    </style>
    """ % {"direction": direction}
    
    # Build scenario results table
    scenario_rows = []
    for i, result in enumerate(results):
        scenario = scenarios[i] if i < len(scenarios) else None
        desc = scenario.description if scenario else "N/A"
        
        match_class = "pass" if result.match_action else "fail"
        match_text = "✓" if result.match_action else "✗"
        
        scenario_rows.append(f"""
        <tr>
            <td>{result.scenario_id}</td>
            <td class="scenario-desc">{desc}</td>
            <td>{result.expected_action}</td>
            <td>{result.actual_action}</td>
            <td class="{match_class}">{match_text}</td>
            <td>{result.confidence_score:.2f}</td>
        </tr>
        """)
    
    # Action breakdown table
    action_rows = []
    for action, data in metrics.get("action_breakdown", {}).items():
        action_rows.append(f"""
        <tr>
            <td>{action}</td>
            <td>{data['accuracy']:.2f}</td>
            <td>{data['correct']}/{data['total']}</td>
        </tr>
        """)
    
    # Error analysis table  
    error_rows = []
    for pattern, freq in metrics.get("common_errors", {}).items():
        error_rows.append(f"""
        <tr>
            <td>{pattern}</td>
            <td>{freq}</td>
        </tr>
        """)
    
    html = f"""
    <!DOCTYPE html>
    <html lang="{lang}">
    <head>
        <meta charset="utf-8">
        <title>{t('title')}</title>
        {style}
    </head>
    <body>
        <h1>{t('title')}</h1>
        
        <div class="summary">
            <h2>{t('summary')}</h2>
            <div class="metrics">
                <div class="badge">{t('total_scenarios')}: {metrics.get('total_scenarios', 0)}</div>
                <div class="badge">{t('action_accuracy')}: {metrics.get('action_accuracy', 0):.2f}</div>
                <div class="badge">{t('perfect_accuracy')}: {metrics.get('perfect_accuracy', 0):.2f}</div>
                <div class="badge">Avg Confidence: {metrics.get('avg_confidence', 0):.2f}</div>
            </div>
        </div>
        
        <div class="section">
            <h2>{t('scenario_results')}</h2>
            <table>
                <thead>
                    <tr>
                        <th>{t('scenario_id')}</th>
                        <th>{t('description')}</th>
                        <th>{t('expected')}</th>
                        <th>{t('actual')}</th>
                        <th>{t('match')}</th>
                        <th>{t('confidence')}</th>
                    </tr>
                </thead>
                <tbody>
                    {''.join(scenario_rows)}
                </tbody>
            </table>
        </div>
        
        <div class="section">
            <h2>{t('action_breakdown')}</h2>
            <table>
                <thead>
                    <tr>
                        <th>{t('action_type')}</th>
                        <th>{t('accuracy')}</th>
                        <th>{t('count')}</th>
                    </tr>
                </thead>
                <tbody>
                    {''.join(action_rows)}
                </tbody>
            </table>
        </div>
        
        <div class="section">
            <h2>{t('error_analysis')}</h2>
            <table>
                <thead>
                    <tr>
                        <th>{t('error_pattern')}</th>
                        <th>{t('frequency')}</th>
                    </tr>
                </thead>
                <tbody>
                    {''.join(error_rows) if error_rows else '<tr><td colspan="2">No errors detected</td></tr>'}
                </tbody>
            </table>
        </div>
        
        <div class="json-link">
            <p><strong>JSON Report:</strong> {os.path.basename(output_json)}</p>
        </div>
        
        <hr>
        <p style="text-align:center;font-size:12px;color:#777;">
            Generated at {datetime.now().isoformat()}
        </p>
    </body>
    </html>
    """
    
    with open(output_html, "w", encoding="utf-8") as f:
        f.write(html)


# ----------------------------- Main Entry Point ----------------------------- #

def main():
    parser = argparse.ArgumentParser(description="Evaluate dialogue planning agent decision-making")
    parser.add_argument("--fast", action="store_true", help="Fast mode (no OpenAI calls)")
    parser.add_argument("--lang", choices=["en", "ar"], default="en", help="Report language")
    args = parser.parse_args()
    
    print("🎭 Dialogue Planning Agent Evaluation")
    print("=" * 50)
    
    # Build test scenarios
    scenarios = build_test_scenarios()
    print(f"📋 Built {len(scenarios)} test scenarios")
    
    # Run evaluation
    print("🧪 Running evaluation...")
    results = evaluate_dialogue_planning(scenarios, fast_mode=args.fast)
    
    # Compute metrics
    metrics = compute_dialogue_metrics(results)
    
    # Generate reports
    os.makedirs("logs", exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    json_path = os.path.join("logs", f"dialogue_planning_report_{timestamp}.json")
    html_path = os.path.join("logs", f"dialogue_planning_report_{timestamp}.html")
    
    # Write JSON
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump({
            "metrics": metrics,
            "scenarios": [asdict(s) for s in scenarios],
            "results": [asdict(r) for r in results],
            "evaluation_config": {
                "fast_mode": args.fast,
                "language": args.lang,
                "total_scenarios": len(scenarios)
            }
        }, f, ensure_ascii=False, indent=2)
    
    # Generate HTML
    generate_dialogue_html_report(results, metrics, scenarios, html_path, json_path, lang=args.lang)
    
    # Print summary
    print("\n📊 Evaluation Results:")
    print(f"   • Total Scenarios: {metrics['total_scenarios']}")
    print(f"   • Action Accuracy: {metrics['action_accuracy']:.2%}")
    print(f"   • Perfect Accuracy: {metrics['perfect_accuracy']:.2%}")
    print(f"   • Average Confidence: {metrics['avg_confidence']:.2f}")
    
    print(f"\n📁 Reports Generated:")
    print(f"   • JSON: {json_path}")
    print(f"   • HTML: {html_path}")


if __name__ == "__main__":
    main()