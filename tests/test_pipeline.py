"""Offline tests of the seller pipeline (no API key, no vision model). Run: python -m pytest tests"""
import json
import os

import pytest

from src import prompts
from src.action_space import ActionType, validate_action, select_best_action, detect_buyer_intent
from src.data_manager import ProductDataManager
from src.enhanced_chatbot_pipeline import EnhancedArabicEcommerceChatbot, PersonaTracker
from src.image_understanding_agent import ImageUnderstandingAgent


@pytest.fixture(autouse=True)
def no_api_key(monkeypatch):
    monkeypatch.setenv("PIPELINE_LANG", "ar")


@pytest.fixture
def bot():
    b = EnhancedArabicEcommerceChatbot(use_florence=False)
    b.nlp_manager.openai_client = None  # rules only, deterministic
    return b


# --- action space -----------------------------------------------------------------------------
def test_action_space():
    base = {'filled_slots_count': 2, 'products_count': 5, 'products_shown': False,
            'clarification_count': 0, 'counter_offer_made': False,
            'buyer_accepted': False, 'buyer_rejected': False}
    assert select_best_action({**base, 'filled_slots_count': 0, 'products_count': 0}) == ActionType.ASK_CLARIFY
    assert select_best_action(base) == ActionType.SHOW_PRODUCTS
    assert select_best_action({**base, 'products_count': 100}) == ActionType.ASK_CLARIFY
    assert select_best_action({**base, 'products_count': 100, 'clarification_count': 1}) == ActionType.SHOW_PRODUCTS
    assert select_best_action({**base, 'products_count': 0, 'clarification_count': 1}) == ActionType.TERMINATE
    shown = {**base, 'products_shown': True}
    assert select_best_action(shown) == ActionType.MAKE_OFFER
    assert select_best_action({**shown, 'buyer_rejected': True}) == ActionType.COUNTER_OFFER
    assert select_best_action({**shown, 'buyer_rejected': True, 'counter_offer_made': True}) == ActionType.MAKE_OFFER
    assert select_best_action({**shown, 'buyer_accepted': True}) == ActionType.CLOSE_DEAL
    assert not validate_action(ActionType.CLOSE_DEAL, {**base, 'buyer_accepted': True})
    for a in ActionType:
        assert ActionType.from_arabic(a.to_arabic()) == a


@pytest.mark.parametrize("msg,expected", [
    ("موافق", (True, False)), ("السعر غالي", (False, True)), ("لا شكرا", (False, True)),
    ("ألا يوجد لون آخر؟", (False, False)), ("I agree, I will take it", (True, False)),
    ("No, too expensive", (False, True)), ("I know", (False, False)), ("what about eyes?", (False, False)),
])
def test_buyer_intent(msg, expected):
    assert detect_buyer_intent(msg) == expected


# --- product matching -------------------------------------------------------------------------
def test_price_operators():
    D = ProductDataManager
    assert D._price_constraint("أقل من 500 دولار") == {"op": "max", "amount": 500.0}
    assert D._price_constraint("أكثر من 500 دولار") == {"op": "min", "amount": 500.0}
    assert D._price_constraint("حوالي 300 دولار") == {"op": "approx", "amount": 300.0}
    assert D._price_constraint("٣٠٠ دولار") == {"op": "max", "amount": 300.0}
    assert D._price_constraint("under 300 dollars") == {"op": "max", "amount": 300.0}


def test_match_labels():
    dm = ProductDataManager(device_type="phone")
    m = dm.match_products({"Brand": "samsung", "Price": {"op": "max", "amount": 300}, "Colour": "black"})
    assert m["n_exact"] > 0 and all(p["_match_type"] == "exact" for p in m["candidates"])
    assert all(p["price"] <= 300 and "samsung" in p["brand"] for p in m["candidates"])
    # ranked by closeness to the budget
    prices = [p["price"] for p in m["candidates"]]
    assert prices == sorted(prices, key=lambda x: 300 - x)
    # nothing meets the budget: relaxed candidates of the required brand, labelled with what they miss
    m = dm.match_products({"Brand": "apple", "Price": {"op": "max", "amount": 20}})
    assert m["n_exact"] == 0 and m["candidates"]
    assert all(p["_match_type"] == "relaxed" and p["_violated_fields"] == ["Price"] and "apple" in p["brand"]
               for p in m["candidates"])


def test_partial_label_for_null_catalogue_field():
    dm = ProductDataManager(device_type="laptop")  # laptops have no colour field
    m = dm.match_products({"Brand": "dell", "Colour": "black"})
    assert m["n_exact"] == 0
    assert {p["_match_type"] for p in m["candidates"]} == {"partial"}
    assert all(p["_unknown_fields"] == ["Colour"] for p in m["candidates"])


# --- persona tracker --------------------------------------------------------------------------
def test_merge_keeps_earlier_values_and_ignores_photo_pointers():
    t = PersonaTracker()
    t.merge_turn("u", {"Brand": "سامسونج", "Colour": "أسود"}, {})
    out = t.merge_turn("u", {"Brand": "", "Colour": "اللون الذي في الصورة", "Price": "كم سعره؟"}, {})
    assert out["Brand"] == "سامسونج" and out["Colour"] == "أسود" and "Price" not in out


def test_image_attributes_fill_and_conflict():
    t = PersonaTracker()
    t.merge_turn("u", {"Brand": "سامسونج"}, {})
    t.add_image_attributes("u", {"Brand": "apple", "Colour": "black"})
    p = t.get_buyer_persona("u")
    assert p["established_requirements"]["Colour"] == "black"
    assert p["pending_image_conflicts"] == {"Brand": "apple"}
    t.merge_turn("u", {}, {}, resolver=lambda *a: "image", user_message="خذ الماركة من الصورة")
    assert p["established_requirements"]["Brand"] == "apple" and not p["pending_image_conflicts"]


# --- whole pipeline, rules only ---------------------------------------------------------------
def test_conversation_trace_and_offer(bot):
    r1 = bot.process_message("أريد هاتف سامسونج أسود بسعر أقل من 300 دولار", user_id="u1")
    t = r1["trace"]
    for k in ("buyer_utterance", "intent", "image_attributes", "merged_requirements", "candidates",
              "action", "reply", "n_candidates"):
        assert k in t
    assert t["action"] in ("SHOW_PRODUCTS", "ASK_CLARIFY")
    assert all(c["_match_type"] in ("exact", "partial", "relaxed") for c in t["candidates"])
    json.dumps(r1["trace"], ensure_ascii=False)  # serialisable


def test_counter_offer_uses_catalogue_discount(bot):
    laptop = {"brand": "dell", "model": "x", "colour": None, "price": 1000.0, "discount": 850.0}
    phone = {"brand": "samsung", "model": "a", "colour": "black", "price": 300}
    cheaper = {"brand": "samsung", "model": "b", "colour": "black", "price": 250}
    st = {"current_offered_product": dict(laptop, _offer_price=1000.0)}
    o = bot._choose_offer("COUNTER_OFFER", [laptop], st, "")
    assert o["_offer_price"] == 850.0 and o["_offer_kind"] == "discount"
    st = {"current_offered_product": dict(phone, _offer_price=300)}
    o = bot._choose_offer("COUNTER_OFFER", [phone, cheaper], st, "")
    assert o["model"] == "b" and o["_offer_kind"] == "cheaper"
    o = bot._choose_offer("COUNTER_OFFER", [phone], st, "")
    assert o["_offer_kind"] == "none" and "300" in bot._counter_terms(o)
    # the buyer picks the second listed product
    o = bot._choose_offer("MAKE_OFFER", [phone, cheaper], {}, "أريد الثاني")
    assert o["model"] == "b"
    assert "250" in bot._deal_product(o)


def test_unsupported_device(bot):
    r = bot.process_message("أريد تابلت", user_id="u2")
    assert r["action"] == "TERMINATE"


# --- prompts ----------------------------------------------------------------------------------
@pytest.mark.parametrize("lang", ["ar", "en"])
def test_prompts_render_in_both_languages(lang):
    v = dict(product_names="x", slots={}, products="- x", products_count=1, last_message="m", offered_line="- x",
             counter_terms="c", deal_product="d", price_rule="r", askable="a", device_label="d", device_label_one="d",
             text_values="{}", image_values="{}", buyer_message="m", user_message="m", products_shown=False)
    for name in ("planner", "response_system", "response_show", "response_offer", "response_counter",
                 "response_clarify", "response_close", "response_terminate", "image_conflict"):
        assert "{" not in prompts.render(name, lang=lang, **v).replace("{}", "").replace('{"', "")
    assert prompts.prompt("intent_extraction", lang=lang).format(buyer_message="x")


# --- image agent ------------------------------------------------------------------------------
def test_image_agent_output_parsing():
    assert ImageUnderstandingAgent.parse_output("brand: samsung, color: black") == {"Brand": "samsung", "Colour": "black"}
    a = ImageUnderstandingAgent(use_florence=False)
    assert a.extract_from_image("missing.jpg") == {}
    assert a.extract_urls("مثل هذا https://example.com/p.jpg") == ["https://example.com/p.jpg"]
