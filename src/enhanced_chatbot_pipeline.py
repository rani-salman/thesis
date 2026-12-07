"""
Seller pipeline: the six agents of the multi-agent negotiation system and their execution order
(see EnhancedArabicEcommerceChatbot).
"""

import logging
from typing import Dict, Any, List, Optional
import json
import re
from datetime import datetime

from src.data_manager import ProductDataManager
from src.arabic_nlp import ArabicNLPManager
from src.demo_logger import DemoLogger
from src.image_understanding_agent import get_image_understanding_agent
from src.action_space import ActionType, validate_action, select_best_action, detect_buyer_intent
from src import prompts
from config.settings import MODEL_CONFIG

logger = logging.getLogger(__name__)

# Qualitative camera requirements the Product Matching Agent understands (data_manager thresholds)
CAMERA_WORDS = ("ممتازة", "عالية الجودة", "احترافية", "جيدة", "متوسطة", "عادية",
                "excellent", "high quality", "professional", "good", "average", "ordinary")


class PersonaTracker:
    """Tracks buyer and seller personas across conversation turns"""
    
    def __init__(self):
        self.buyer_personas = {}  # user_id -> persona data
        self.seller_state = {}   # user_id -> seller knowledge
    
    def update_buyer_persona(self, user_id: str, intent_slots: Dict, user_message: str):
        """Update buyer persona based on current message and extracted slots"""
        if user_id not in self.buyer_personas:
            self.buyer_personas[user_id] = {
                "preferences": {},
                "communication_style": "neutral",
                "urgency_level": "medium",
                "price_sensitivity": "medium",
                "history": [],
                "established_requirements": {}
            }
        
        persona = self.buyer_personas[user_id]
        
        # Update history - ensure we only add customer messages, not seller responses
        # Check if this message is already in history to prevent duplicates
        current_timestamp = datetime.now().isoformat()
        new_entry = {
            "timestamp": current_timestamp,
            "message": user_message,
            "intent": intent_slots
        }
        
        # Only add if it's not a duplicate of the last entry
        if not persona["history"] or persona["history"][-1]["message"] != user_message:
            persona["history"].append(new_entry)
            # Debug logging to track message additions
            logger.debug(f"PersonaTracker: Added message for {user_id}: {user_message[:50]}...")
        else:
            logger.debug(f"PersonaTracker: Skipped duplicate message for {user_id}: {user_message[:50]}...")
        
        # Requirements are written only by merge_turn (before, the raw intent was copied here
        # first, so values such as "اللون الذي في الصورة" bypassed merge_turn's checks)
        
        # Analyze communication style from message patterns
        if "أريد" in user_message or "أبحث عن" in user_message:
            persona["urgency_level"] = "high"
        elif "ممكن" in user_message or "هل يمكن" in user_message:
            persona["communication_style"] = "polite"
        elif "بسرعة" in user_message or "عاجل" in user_message:
            persona["urgency_level"] = "urgent"
        
        # Analyze price sensitivity
        if "رخيص" in user_message or "أرخص" in user_message:
            persona["price_sensitivity"] = "high"
        elif "جودة" in user_message or "أفضل" in user_message:
            persona["price_sensitivity"] = "low"
        
        return persona
    
    @staticmethod
    def _canon(key: str, value: str) -> str:
        """Compare text and image values in one vocabulary (English catalogue names)."""
        from config.settings import FILTER_CONFIG
        v = str(value or "").strip()
        table = FILTER_CONFIG["brand_mapping"] if key == "Brand" else FILTER_CONFIG["color_mapping"] if key == "Colour" else {}
        return table.get(v, v).lower()

    def add_image_attributes(self, user_id: str, image_attributes: Dict) -> Dict:
        """Take the image agent's output, e.g. {"Brand": "samsung", "Colour": "black"}.

        Attributes the buyer has not stated are filled in at once. Attributes that
        contradict what the buyer wrote are kept as pending conflicts, to be settled by
        the buyer's next message(s) in merge_turn.
        """
        persona = self.buyer_personas.setdefault(user_id, {"established_requirements": {}})
        established = persona.setdefault("established_requirements", {})
        pending = persona.setdefault("pending_image_conflicts", {})
        for k, v in (image_attributes or {}).items():
            if not v:
                continue
            if not established.get(k):
                established[k] = v
            elif self._canon(k, established[k]) != self._canon(k, v):
                pending[k] = v
        persona["image_attributes"] = dict(image_attributes or {})
        return dict(established)

    def merge_turn(self, user_id: str, intent: Dict, slots: Dict, resolver=None, user_message: str = "") -> Dict:
        """Merge this turn's LLM intent and rule-based slots into the buyer's requirements.

        Empty values never overwrite earlier ones (before, {**established, **intent, **slots}
        let an empty "Colour": "" erase a colour stated in an earlier turn). The LLM intent
        wins over the rule-based slots; rule-based values only fill slots the LLM left empty.
        """
        def nonempty(d):
            # A value that only points at the photo ("خذ اللون من الصورة") is not a value, and a
            # Price or RAM without a number ("كم سعره؟", "السعر غالي") is a question, not a requirement
            return {k: v for k, v in (d or {}).items()
                    if isinstance(v, str) and v.strip() and not any(w in v.lower() for w in prompts.text("photo_words"))
                    and (k not in ("Price", "RAM") or re.search(r"[0-9٠-٩]", v))
                    # a camera question ("ما مواصفات الكاميرا؟") is not a camera requirement either
                    and (k != "Camera" or re.search(r"[0-9٠-٩]", v) or any(w in v for w in CAMERA_WORDS))}
        persona = self.buyer_personas.setdefault(user_id, {"established_requirements": {}})
        established = persona.setdefault("established_requirements", {})
        pending = persona.get("pending_image_conflicts") or {}
        if pending and resolver is not None:
            decision = resolver(user_message, {k: established.get(k) for k in pending}, pending)
            if decision == "image":
                established.update(pending)
            if decision in ("image", "text"):
                persona["pending_image_conflicts"] = {}
        llm = nonempty(intent)
        established.update({k: v for k, v in nonempty(slots).items() if k not in llm})
        established.update(llm)
        return dict(established)

    def get_buyer_persona(self, user_id: str) -> Dict:
        """Get current buyer persona"""
        return self.buyer_personas.get(user_id, {})
    
    def update_seller_state(self, user_id: str, slots_filled: Dict, products_shown: List, last_action: Optional[str]):
        """Update seller's knowledge about the negotiation state"""
        if user_id not in self.seller_state:
            self.seller_state[user_id] = {
                "slots_progress": {},
                "products_presented": [],
                "current_offered_product": None,  # Track the specific product being offered
                "offered_product_history": [],     # Track product offers by turn
                "negotiation_history": [],
                "current_strategy": "information_gathering",
                "clarification_count": 0,
                "counter_offer_made": False,
                "buyer_accepted": False,
                "buyer_rejected": False
            }
        
        state = self.seller_state[user_id]
        state["slots_progress"] = slots_filled
        for p in products_shown:  # record each product once
            if p not in state["products_presented"]:
                state["products_presented"].append(p)
        if last_action is None:  # read-only refresh before planning
            return state
        state["negotiation_history"].append({
            "timestamp": datetime.now().isoformat(),
            "action": last_action,
            "products_count": len(products_shown)
        })
        
        # Track clarification and counter-offer counts
        if last_action == "طلب التوضيح" or last_action == "ASK_CLARIFY":
            state["clarification_count"] += 1
        if last_action == "عرض مضاد" or last_action == "COUNTER_OFFER":
            state["counter_offer_made"] = True
        
        # Update strategy based on progress
        filled_slots = sum(1 for v in slots_filled.values() if v and str(v).strip())
        total_slots = len(slots_filled)
        
        if filled_slots >= total_slots * 0.8:
            state["current_strategy"] = "product_presentation"
        elif filled_slots >= total_slots * 0.5:
            state["current_strategy"] = "requirement_refinement"
        else:
            state["current_strategy"] = "information_gathering"
            
        return state


class EnhancedArabicEcommerceChatbot:
    """The seller: six agents run in a fixed order for every buyer message.

    1. Image Understanding Agent   photo -> {"Brand", "Colour"}            (only when a photo is attached)
    2. User Intent Generator       buyer text -> intent slots               (LLM; rule-based backup)
    3. Persona Tracker Agent       merges intent, rule slots and photo attributes into the requirements,
                                   tracks the buyer persona and the negotiation state
    4. Product Matching Agent      requirements -> ranked candidates labelled exact / partial / relaxed
    5. Dialogue Planning Agent     state -> one of six actions              (LLM + formal preconditions)
    6. Response Generation Agent   action + candidates + state -> reply     (LLM, one prompt per action)

    Every turn returns a structured `trace` with the state each agent produced (experiment E4).
    """

    TOP_K = 3  # candidates given to the Response Generation Agent

    def __init__(self, use_florence: bool = False):
        """use_florence=False skips loading the vision model (text-only runs)."""
        self.data_manager = ProductDataManager()
        self.nlp_manager = ArabicNLPManager()
        self.demo_logger = DemoLogger()
        self.persona_tracker = PersonaTracker()
        self.image_agent = get_image_understanding_agent(use_florence=use_florence)
        self.conversation_state = {}
        logger.info(f"Seller pipeline initialised (language: {prompts.language()}, vision model: {use_florence})")

    def process_message(self, user_message: str, user_id: str = "default",
                        image_attributes: Optional[Dict[str, str]] = None,
                        image: Any = None) -> Dict[str, Any]:
        """Run one buyer message through the six agents and return the seller's reply.

        image_attributes: the Image Understanding Agent's output given directly ({"Brand", "Colour"}),
            as in the persona-merging test; image: a photo (path, URL or PIL image) to run the
            Image Understanding Agent on. If both are given, image_attributes is used.
        """
        try:
            logger.info(f"Processing message from user {user_id}: {user_message}")
            if user_id not in self.conversation_state:
                self.conversation_state[user_id] = {"history": [], "device_type": None}
            turn_number = len(self.conversation_state[user_id]["history"]) + 1
            self.demo_logger.start_conversation(user_message, user_id)

            # 1. Image Understanding Agent (only when a photo is attached)
            if image is not None and not image_attributes:
                self.demo_logger.log_agent_step(
                    agent_name="Image Understanding Agent",
                    function_description="Extract brand and colour from the buyer's photo",
                    input_data={"image": str(image)[:200]})
                image_attributes = self.image_agent.extract_from_image(image)
                self.demo_logger.update_last_step_output(image_attributes)
            image_attributes = {k: v for k, v in (image_attributes or {}).items() if v} or None

            # 2. User Intent Generator
            self.demo_logger.log_agent_step(
                agent_name="User Intent Generator",
                function_description="Extract product attributes (slots) from the buyer's text",
                input_data={"user_message": user_message})
            intent = self.nlp_manager.extract_intent(user_message)
            self.demo_logger.update_last_step_output(intent)

            # The conversation's device type is set on the first turn and changes only when the
            # buyer names another supported device type ("phone" is the intent agent's default)
            slots = self.nlp_manager.extract_slots(user_message)
            stored_device_type = self.conversation_state[user_id].get("device_type")
            detected_device_type = intent.get("device_type") or "phone"
            if stored_device_type is None:
                # The intent prompt names only some unsupported categories (tablet, watch, headphones);
                # the keyword table also knows TVs, printers, consoles ..., so an opening request for
                # one of those is not served as a phone request. First turn only: later mentions
                # ("does it come with headphones?") are not requests.
                if slots.get("device_type") == "unsupported" and detected_device_type not in ("laptop", "camera"):
                    detected_device_type = "unsupported"
                device_type = detected_device_type
            elif detected_device_type not in ("phone", "") and detected_device_type != stored_device_type:
                device_type = detected_device_type
            else:
                device_type = stored_device_type
            self.conversation_state[user_id]["device_type"] = device_type

            if device_type == "unsupported":
                reply = prompts.text("unsupported_device")
                return {
                    "response": reply, "intent": intent, "action": "TERMINATE", "action_type": "TERMINATE",
                    "products": [], "slots": {},
                    "metadata": {"intent": intent, "user_id": user_id},
                    "trace": {"turn": turn_number, "buyer_utterance": user_message, "intent": intent,
                              "device_type": device_type, "action": "TERMINATE", "reply": reply},
                }

            if device_type != self.data_manager.device_type:
                if not self.data_manager.switch_device_type(device_type):
                    logger.warning(f"Database for {device_type} not found, keeping {self.data_manager.device_type}")

            # 3. Persona Tracker Agent: buyer persona, then requirements merged across turns
            self.demo_logger.log_agent_step(
                agent_name="Persona Tracker Agent",
                function_description="Merge text and photo attributes across turns; track persona and stage",
                input_data={"intent": intent, "user_message": user_message, "image_attributes": image_attributes})
            buyer_persona = self.persona_tracker.update_buyer_persona(user_id, intent, user_message)
            buyer_persona["last_message"] = user_message
            if image_attributes:
                self.persona_tracker.add_image_attributes(user_id, image_attributes)
            current_slots = self.persona_tracker.merge_turn(
                user_id, intent, slots, resolver=self.nlp_manager.resolve_image_conflict, user_message=user_message)
            current_slots["device_type"] = device_type
            self.persona_tracker.buyer_personas[user_id]["established_requirements"]["device_type"] = device_type
            self.demo_logger.update_last_step_output(current_slots)

            # 4. Product Matching Agent: match again whenever the requirements change; otherwise keep
            # working on the products already presented
            seller_state = self.persona_tracker.update_seller_state(user_id, current_slots, [], None)
            previously_presented = list(seller_state.get("products_presented", []))
            translated_filters = self.nlp_manager._translate_filters(current_slots)
            # Requirements compared by meaning, not wording ("أسوس" = "Asus", "3 جيجابايت" = "RAM 3GB")
            requirements = self._requirements_key(translated_filters, device_type)
            rematched = not previously_presented or seller_state.get("matched_requirements") != requirements
            if rematched:
                if previously_presented:
                    seller_state["products_presented"] = []
                seller_state["matched_requirements"] = requirements
                self.demo_logger.log_agent_step(
                    agent_name="Product Matching Agent",
                    function_description="Rank catalogue products against the requirements",
                    input_data={"filters": translated_filters, "turn": turn_number})
                match = self.data_manager.match_products(translated_filters)
                matching_products, products_count = match["candidates"], match["n_candidates"]
                # The same top products as already presented stay "shown", so they are not presented again
                if previously_presented and [_key(p) for p in matching_products[:self.TOP_K]] == \
                        [_key(p) for p in previously_presented[:self.TOP_K]]:
                    seller_state["products_presented"] = previously_presented
                    matching_products = previously_presented
                # The product on offer stays on offer while it is still among the candidates
                offered = seller_state.get("current_offered_product")
                if offered and _key(offered) not in [_key(p) for p in matching_products[:self.TOP_K]]:
                    seller_state["current_offered_product"] = None
                self.demo_logger.update_last_step_output({"n_candidates": products_count,
                                                          "top": matching_products[:self.TOP_K]})
            else:
                matching_products = previously_presented
                products_count = len(matching_products)

            # 5. Dialogue Planning Agent
            self.demo_logger.log_agent_step(
                agent_name="Dialogue Planning Agent",
                function_description="Choose the next action under the formal action space",
                input_data={"slots": current_slots, "products_count": products_count})
            action_plan = self._enhanced_dialogue_planning(
                slots=current_slots,
                products_count=products_count,
                buyer_persona=buyer_persona,
                seller_state=seller_state,
                user_message=user_message,
                products_shown=len(seller_state.get("products_presented", [])) > 0,
                turn_number=turn_number,
            )
            self.demo_logger.update_last_step_output(action_plan)

            # 6. Response Generation Agent
            self.demo_logger.log_agent_step(
                agent_name="Response Generation Agent",
                function_description="Write the reply that carries out the chosen action",
                input_data={"action": action_plan.get("action"), "products": matching_products[:self.TOP_K]})
            conversation_history = self.conversation_state[user_id]["history"]
            response_data = self._enhanced_response_generation(
                action_plan, matching_products, current_slots, buyer_persona, seller_state, conversation_history,
                image_attributes=image_attributes, device_type=device_type)
            self.demo_logger.update_last_step_output(response_data)

            action_type = action_plan.get("action_type_name", "unknown")
            # Products count as shown only when the reply presented them
            presented = matching_products[:self.TOP_K] if action_type in (
                "SHOW_PRODUCTS", "MAKE_OFFER", "COUNTER_OFFER", "CLOSE_DEAL") else []
            self.persona_tracker.update_seller_state(user_id, current_slots, presented, action_plan.get("action", "unknown"))

            trace = {
                "turn": turn_number,
                "buyer_utterance": user_message,
                "intent": intent,
                "rule_slots": slots,
                "image_attributes": image_attributes,
                "merged_requirements": {k: v for k, v in current_slots.items()},
                "pending_image_conflicts": dict(buyer_persona.get("pending_image_conflicts") or {}),
                "persona": {k: buyer_persona.get(k) for k in ("communication_style", "urgency_level", "price_sensitivity")},
                "device_type": device_type,
                "matcher_filters": translated_filters,
                "rematched": rematched,
                "n_candidates": products_count,
                "candidates": [_candidate_record(p) for p in matching_products[:self.TOP_K]],
                "planner_llm_action": action_plan.get("llm_action"),
                "action": action_type,
                "action_note": action_plan.get("سبب", ""),
                "offered_product": _candidate_record(seller_state.get("current_offered_product")),
                "offer_price": (seller_state.get("current_offered_product") or {}).get("_offer_price"),
                "negotiation_stage": seller_state.get("current_strategy"),
                "reply": response_data["message"],
            }

            final_response = {
                "response": response_data["message"],
                "action": action_plan.get("action", "unknown"),
                "action_type": action_plan.get("action_type", "unknown"),
                "action_type_name": action_type,
                "products": matching_products[:self.TOP_K],
                "slots": current_slots,
                "buyer_persona": buyer_persona,
                "seller_state": seller_state,
                "metadata": {
                    "intent": intent,
                    "num_products": products_count,
                    "user_id": user_id,
                    "image_attributes": image_attributes,
                    "language": prompts.language(),
                },
                "trace": trace,
            }
            self.conversation_state[user_id]["history"].append({
                "user_message": user_message,
                "response": final_response,
                "timestamp": datetime.now().isoformat(),
            })
            self.demo_logger.log_final_response(final_response)
            return final_response

        except Exception as e:  # noqa: BLE001 - one bad turn must not end the conversation
            logger.exception(f"Error processing message: {e}")
            error_response = {
                "response": prompts.text("error_reply"),
                "action": "error",
                "products": [],
                "slots": {},
                "metadata": {"error": str(e)},
                "trace": {"buyer_utterance": user_message, "error": str(e)},
            }
            self.demo_logger.log_final_response(error_response)
            return error_response

    def _requirements_key(self, filters: Dict, device_type: str) -> Dict:
        parse = ProductDataManager._parse_number
        camera = filters.get("Camera")
        return {
            "device_type": device_type,
            "Brand": self.data_manager.canonical_brand(filters.get("Brand")),
            "Colour": str(filters.get("Colour") or "").strip().lower(),
            "Price": filters.get("Price"),
            "RAM": parse(filters.get("RAM")),
            "Camera": parse(camera) if parse(camera) is not None else str(camera or "").strip(),
        }

    def _enhanced_dialogue_planning(self, slots: Dict, products_count: int, buyer_persona: Dict,
                                    seller_state: Dict, user_message: str, products_shown: bool = False,
                                    turn_number: int = 1) -> Dict[str, Any]:
        """Dialogue Planning Agent: the LLM proposes an action, then the business rules and the formal
        preconditions of the action space (src/action_space.py) accept or correct it."""
        buyer_accepted, buyer_rejected = detect_buyer_intent(user_message)
        if turn_number == 1:  # an opening request ("أود شراء هاتف") is an inquiry, not an acceptance
            buyer_accepted = False
        seller_state["buyer_accepted"] = buyer_accepted
        seller_state["buyer_rejected"] = buyer_rejected
        logger.info(f"Turn {turn_number}: buyer accepted={buyer_accepted}, rejected={buyer_rejected}")

        action_context = {
            # device_type is always set, so it does not count as a stated requirement
            'filled_slots_count': sum(1 for k, v in slots.items() if k != "device_type" and v and str(v).strip()),
            'products_count': products_count,
            'products_shown': products_shown,
            'clarification_count': seller_state.get('clarification_count', 0),
            'counter_offer_made': seller_state.get('counter_offer_made', False),
            'buyer_accepted': buyer_accepted,
            'buyer_rejected': buyer_rejected,
        }
        logger.info(f"Action context: {action_context}")

        if not self.nlp_manager.openai_client:
            logger.warning("No OpenAI client: the action is chosen by the action-space rules alone")
            fallback = select_best_action(action_context)
            return self._validate_dialogue_decision({"action": fallback.to_arabic(), "سبب": "rules only"},
                                                    slots, products_count, user_message, action_context)

        prompt = prompts.render(
            "planner",
            device_label=prompts.text("device_label").get(slots.get("device_type") or "phone", ""),
            slots=slots, products_count=products_count, products_shown=products_shown, user_message=user_message)
        try:
            response = self.nlp_manager.openai_client.chat.completions.create(
                model=MODEL_CONFIG["openai_model"],
                messages=[{"role": "user", "content": prompt}],
                max_tokens=150,
                temperature=MODEL_CONFIG["planner_temperature"],
            )
            raw_response = response.choices[0].message.content.strip()
            fenced = re.search(r'```json\s*(.*?)\s*```', raw_response, re.DOTALL)
            bare = re.search(r'\{.*\}', raw_response, re.DOTALL)
            json_str = fenced.group(1) if fenced else bare.group(0) if bare else raw_response
            result = json.loads(json_str)
            llm_action = result.get("action")
        except Exception as e:  # noqa: BLE001
            logger.error(f"Error in dialogue planning, using the action-space rules: {e}")
            result = {"action": select_best_action(action_context).to_arabic(), "سبب": f"rules only ({e})"}
            llm_action = None
        decided = self._validate_dialogue_decision(result, slots, products_count, user_message, action_context)
        decided["llm_action"] = llm_action
        return decided

    def _validate_dialogue_decision(self, result: Dict[str, Any], slots: Dict,
                                  products_count: int, user_message: str, action_context: Dict[str, Any]) -> Dict[str, Any]:
        """Apply the validation rules, then make sure every decision carries its ActionType
        (the early corrections used to return without one, so responses showed "unknown")."""
        decided = self._apply_validation_rules(result, slots, products_count, user_message, action_context)
        # A price objection or a request for a discount after an offer gets the one counter-offer the
        # flow allows (عرض → رفض → عرض مضاد), even when the LLM proposed answering with another offer
        if (decided.get("action") == "تقديم عرض"
                and validate_action(ActionType.COUNTER_OFFER, action_context)):
            decided = {"action": "عرض مضاد",
                       "سبب": "تصحيح: اعتراض على السعر بعد العرض - عرض مضاد - " + str(decided.get("سبب", "")),
                       "strategy": decided.get("strategy", "")}
        if "action_type_name" not in decided:
            action_type = ActionType.from_arabic(decided.get("action", ""))
            decided["action_type_enum"] = action_type
            decided["action_type"] = str(action_type)
            decided["action_type_name"] = action_type.name
        return decided

    def _apply_validation_rules(self, result: Dict[str, Any], slots: Dict,
                                products_count: int, user_message: str, action_context: Dict[str, Any]) -> Dict[str, Any]:
        """
        Apply business logic validation rules and map to formal action space.
        Converts Arabic actions to ActionType enum for consistency.
        """
        
        action = result.get("action", "عرض المنتجات")
        reason = result.get("سبب", "")
        strategy = result.get("strategy", "مباشر")
        
        # Keep original user_message for Arabic keyword checking (lowercasing doesn't work well with Arabic)
        user_message_original = user_message if user_message else ""
        
        logger.debug(f"Validation: LLM action={action!r}, context={action_context}, products={products_count}")
        
        # ========== VALIDATION RULES FOR SIMPLIFIED 3-ACTION MODEL ==========
        
        # Rule 1: Never show products when count = 0, use ASK_CLARIFY instead
        if action in ["عرض المنتجات", "عرض المنتج"] and products_count == 0:
            return {
                "action": "طلب التوضيح",
                "سبب": "تصحيح: لا توجد منتجات متاحة - نحتاج توضيح - " + reason,
                "strategy": "جمع معلومات"
            }
        
        # Rule 2: Don't show products if requirements are empty
        if action in ["عرض المنتجات", "عرض المنتج"] and (not slots or len(slots) < 1):
            return {
                "action": "طلب التوضيح",
                "سبب": "تصحيح: نحتاج متطلبات أولاً - " + reason,
                "strategy": "جمع معلومات"
            }
        
        # Rule 2b: After first show, always use MAKE_OFFER
        if action in ["عرض المنتجات", "عرض المنتج"] and action_context.get('products_shown'):
            return {
                "action": "تقديم عرض",
                "سبب": "تصحيح: المنتجات معروضة، استخدم تقديم عرض - " + reason,
                "strategy": "عرض تفصيلي"
            }
        
        # Rule 3: Only close deal when buyer explicitly accepts
        
        # Rule 3a: Don't close deal without acceptance. Keyword lists miss many ways of
        # agreeing, so once a product has been shown and the buyer has not objected,
        # the LLM's judgement that the buyer accepted is kept.
        if (action == "إتمام الصفقة" and action_context.get('products_shown')
                and not action_context.get('buyer_rejected')):
            action_context['buyer_accepted'] = True
        if action == "إتمام الصفقة" and not action_context.get('buyer_accepted'):
            # If buyer rejected and we haven't made counter-offer yet, do that
            if action_context.get('buyer_rejected') and not action_context.get('counter_offer_made'):
                return {
                    "action": "عرض مضاد",
                    "سبب": "تصحيح: العميل رفض، قدم عرض مضاد - " + reason,
                    "strategy": "عرض بديل"
                }
            return {
                "action": "تقديم عرض" if action_context.get('products_shown') else "عرض المنتجات",
                "سبب": "تصحيح: لا يمكن إتمام صفقة بدون موافقة واضحة - " + reason,
                "strategy": "انتظار القرار"
            }
        
        # Rule 3b: Force CLOSE_DEAL when buyer explicitly accepts
        # Check BOTH the buyer_accepted flag AND the message directly for acceptance keywords
        # Use original message (not lowercased) for Arabic keyword matching
        acceptance_keywords = ["موافق", "أوافق", "تمام", "هاخد", "هاخذ", "أشتري", "سأشتري", "سأقوم بإتمام",
                               # English (E5b): the same phrases
                               "i agree", "agreed", "i'll take", "i will take", "i'll buy", "i will buy"]
        
        keywords_found = [kw for kw in acceptance_keywords if kw in user_message_original.lower()]
        acceptance_keywords_in_message = len(keywords_found) > 0
        buyer_accepted_flag = action_context.get('buyer_accepted', False)
        # Acceptance only means something once a product has been shown: before that,
        # "ماذا يمكنني أن أشتري" contains "أشتري" but is a question, not a purchase.
        has_acceptance = action_context.get('products_shown', False) and (
            buyer_accepted_flag or acceptance_keywords_in_message)
        
        if has_acceptance and action != "إتمام الصفقة":
            logger.info(f"Acceptance detected ({keywords_found or 'LLM flag'}): {action} -> إتمام الصفقة")
            return {
                "action": "إتمام الصفقة",
                "سبب": "تصحيح: العميل وافق، يجب إتمام الصفقة - " + reason,
                "strategy": "إتمام البيع"
            }
        
        # Rule 4: Any questions/concerns after showing → use MAKE_OFFER
        if action_context.get('products_shown') and action not in ["تقديم عرض", "إتمام الصفقة", "عرض مضاد", "إنهاء المحادثة"]:
            return {
                "action": "تقديم عرض",
                "سبب": "بعد عرض المنتجات، استخدم تقديم عرض - " + reason,
                "strategy": "عرض شامل"
            }
        
        # An LLM-chosen counter-offer means it read the message as a price objection,
        # which the keyword detector often misses ("هل تستطيع أن تعطيني سعراً أفضل؟").
        if result.get("action") == "عرض مضاد" and action_context.get('products_shown'):
            action_context['buyer_rejected'] = True

        # Map Arabic action to formal ActionType enum
        action_type = ActionType.from_arabic(result.get("action", "طرح سؤال توضيحي"))
        
        # Validate action against formal preconditions
        if not validate_action(action_type, action_context):
            logger.warning(f"Action {action_type} failed precondition check, selecting fallback")
            # Use select_best_action to find valid alternative
            action_type = select_best_action(action_context)
            result["action"] = action_type.to_arabic()
            result["سبب"] = f"تصحيح: الإجراء الأصلي لم يستوفِ الشروط المسبقة - {reason}"
            logger.info(f"Selected fallback action: {action_type}")
        
        # Add formal action type to result for downstream use (as string for JSON serialization)
        result["action_type_enum"] = action_type  # Keep enum internally
        result["action_type"] = str(action_type)  # String for JSON serialization
        result["action_type_name"] = action_type.name  # Enum name
        
        # If no validation triggered, return result with action type
        return result

    def _choose_offer(self, action_type: str, products: List[Dict], seller_state: Dict,
                      last_message: str) -> Optional[Dict]:
        """Which product (and at what price) the reply offers. Chosen here, not by the LLM, so the
        product named at deal closure is the one actually offered, and no price is invented."""
        current = seller_state.get("current_offered_product")
        shown = products[:self.TOP_K]
        if action_type == "COUNTER_OFFER" and current:
            price = current.get("_offer_price", current.get("price"))
            discount = current.get("discount")
            # 1) the item's own discounted price from the catalogue (laptops have one; phones do not)
            if isinstance(discount, (int, float)) and isinstance(price, (int, float)) and discount < price:
                return dict(current, _offer_price=discount, _offer_kind="discount", _previous_price=price)
            # 2) the cheapest presented product below the current price
            cheaper = [p for p in shown if isinstance(p.get("price"), (int, float))
                       and isinstance(price, (int, float)) and p["price"] < price]
            if cheaper:
                p = min(cheaper, key=lambda p: p["price"])
                return dict(p, _offer_price=p["price"], _offer_kind="cheaper",
                            _previous_product=_name(current), _previous_price=price)
            # 3) nothing lower to offer
            return dict(current, _offer_kind="none")
        if action_type == "MAKE_OFFER":
            idx = self._chosen_index(last_message, len(shown))
            if idx is not None:  # the buyer picked one of the listed products ("الأول", "the second", ...)
                return dict(shown[idx], _offer_price=shown[idx].get("price"))
            if current and any(_key(current) == _key(p) for p in shown):
                return current
        if shown:  # first offer of this product set (also a counter-offer with nothing offered yet)
            return dict(shown[0], _offer_price=shown[0].get("price"))
        return current

    def _enhanced_response_generation(self, action_plan: Dict, products: List[Dict],
                                      slots: Dict, buyer_persona: Dict, seller_state: Dict,
                                      conversation_history: List[Dict] = None,
                                      image_attributes: Optional[Dict[str, str]] = None,
                                      device_type: str = "phone") -> Dict[str, Any]:
        """Response Generation Agent: one prompt per action (prompts/<lang>/response_*.txt), with the
        last three turns of the conversation as context."""
        action_type = action_plan.get("action_type_name") or ActionType.from_arabic(action_plan.get("action", "")).name
        last_message = buyer_persona.get("last_message", "")
        context = {"action": action_type, "slots": slots, "products": products[:self.TOP_K],
                   "products_count": len(products)}

        if products and action_type in ("SHOW_PRODUCTS", "MAKE_OFFER", "COUNTER_OFFER"):
            offer = self._choose_offer(action_type, products, seller_state, last_message)
            if offer is not None:
                seller_state["current_offered_product"] = offer
                seller_state.setdefault("offered_product_history", []).append({
                    "action": action_type, "product": _name(offer),
                    "price": offer.get("_offer_price", offer.get("price"))})
        elif action_type == "CLOSE_DEAL" and not seller_state.get("current_offered_product"):
            logger.error("Deal closure without a tracked offered product")
        offered = seller_state.get("current_offered_product")

        values = {
            "product_names": self._extract_product_names(products[:self.TOP_K]),
            "slots": slots,
            "products": self._format_products_for_prompt(products[:self.TOP_K]),
            "products_count": len(products),
            "last_message": last_message,
            "offered_line": self._format_products_for_prompt([_with_offer_price(offered)]) if offered else "",
            "counter_terms": self._counter_terms(offered),
            "deal_product": self._deal_product(offered),
            "price_rule": prompts.text("price_rule"),
            "askable": self._askable(slots, device_type),
        }
        template = {"SHOW_PRODUCTS": "response_show", "MAKE_OFFER": "response_offer",
                    "COUNTER_OFFER": "response_counter", "ASK_CLARIFY": "response_clarify",
                    "CLOSE_DEAL": "response_close", "TERMINATE": "response_terminate"}.get(action_type, "response_show")
        prompt = prompts.render(template, **values)
        if image_attributes:  # the buyer sent a photo; the image agent's reading was already used
            prompt += prompts.text("image_note").format(image_attributes=image_attributes)

        if not self.nlp_manager.openai_client:
            logger.warning("OpenAI client not available, using fallback")
            return {"message": prompts.text("fallback_reply"), "context": context, "prompt_template": template}

        messages = [{"role": "system", "content": prompts.render(
            "response_system", device_label=prompts.text("device_label").get(device_type, ""))}]
        for turn in (conversation_history or [])[-3:]:
            messages.append({"role": "user", "content": prompts.text("history_buyer_prefix") + turn["user_message"]})
            messages.append({"role": "assistant", "content": turn["response"]["response"]})
        messages.append({"role": "user", "content": prompt})
        try:
            response = self.nlp_manager.openai_client.chat.completions.create(
                model=MODEL_CONFIG["openai_model"],
                messages=messages,
                max_tokens=150,
                temperature=MODEL_CONFIG["response_temperature"],
            )
            return {"message": response.choices[0].message.content.strip(), "context": context,
                    "prompt_template": template}
        except Exception as e:  # noqa: BLE001
            logger.error(f"Error generating response: {e}")
            return {"message": prompts.text("fallback_reply"), "context": context, "prompt_template": template}

    # Requirements the Product Matching Agent can use, per catalogue (the laptop catalogue has no
    # colour, RAM or camera fields), so a clarifying question never asks for something it cannot use
    MATCHABLE = {"phone": ["Price", "Brand", "Colour", "RAM", "Camera"], "laptop": ["Price", "Brand"],
                 "camera": ["Price", "Brand"]}

    @classmethod
    def _askable(cls, slots: Dict, device_type: str) -> str:
        names = prompts.text("field_names")
        fields = cls.MATCHABLE.get(device_type, cls.MATCHABLE["phone"])
        missing = [f for f in fields if not str(slots.get(f) or "").strip()] or fields
        return prompts.text("list_sep").join(names[f] for f in missing)

    @staticmethod
    def _counter_terms(offer: Optional[Dict]) -> str:
        if not offer:
            return ""
        kind = offer.get("_offer_kind")
        if kind == "discount":
            return prompts.text("counter_discount").format(
                name=_name(offer), new_price=_num(offer["_offer_price"]), old_price=_num(offer["_previous_price"]))
        if kind == "cheaper":
            return prompts.text("counter_cheaper").format(
                name=_name(offer), new_price=_num(offer["_offer_price"]),
                old_name=offer["_previous_product"], old_price=_num(offer["_previous_price"]))
        return prompts.text("counter_none").format(
            name=_name(offer), old_price=_num(offer.get("_offer_price", offer.get("price"))))

    @staticmethod
    def _deal_product(offer: Optional[Dict]) -> str:
        if not offer:
            return prompts.text("deal_product_missing")
        return prompts.text("deal_product").format(
            name=_name(offer) or prompts.text("unknown_product"),
            price=_num(offer.get("_offer_price", offer.get("price", 0))))

    def reset_conversation(self, user_id: str) -> None:
        """Forget everything about one buyer's conversation (used by main.py's /reset endpoint)."""
        self.conversation_state.pop(user_id, None)
        self.persona_tracker.buyer_personas.pop(user_id, None)
        self.persona_tracker.seller_state.pop(user_id, None)

    def get_product_stats(self) -> Dict[str, Any]:
        """Summary of the loaded product database (used by main.py's /stats endpoint)."""
        df = self.data_manager.products_df
        if df is None or df.empty:
            return {"device_type": self.data_manager.device_type, "products": 0}
        return {
            "device_type": self.data_manager.device_type,
            "products": int(len(df)),
            "brands": int(df["brand"].nunique()) if "brand" in df else 0,
            "price_min": float(df["price"].min()) if "price" in df else None,
            "price_max": float(df["price"].max()) if "price" in df else None,
        }

    @staticmethod
    def _chosen_index(message: str, n: int) -> Optional[int]:
        """Index of the listed product the buyer refers to ("الأول", "الثاني", "الثالث"), if any."""
        text = (message or "").lower()
        for i, words in enumerate(prompts.text("ordinals")[:n]):
            if any(w in text for w in words):
                return i
        return None

    _SPEC_FIELDS = ["ram", "p_camera", "s_camera", "battery", "display size", "released",
                    "processor", "disk storage", "graphics card"]

    @classmethod
    def _format_products_for_prompt(cls, products: List[Dict]) -> str:
        """One line per product with its catalogue specs, so spec questions are answered from data,
        and the requirements a relaxed match does not meet."""
        if not products:
            return ""
        labels = prompts.text("spec_labels")
        names = prompts.text("field_names")
        sep = prompts.text("list_sep")
        formatted = []
        for product in products:
            line = f"- {product.get('brand', 'Unknown')} {product.get('model', 'Unknown')} - {product.get('price', 'N/A')}$ - {product.get('colour', 'N/A')}"
            specs = [f"{labels[f]}: {product[f]}" for f in cls._SPEC_FIELDS
                     if product.get(f) not in (None, "") and str(product.get(f)).lower() != "nan"
                     # phone "display size" values such as 210 or 401 are not inches: leave them out
                     and not (f == "display size" and isinstance(product.get(f), (int, float)) and product[f] > 30)]
            if specs:
                line += " - " + sep.join(specs)
            relaxed = [names.get(k, k) for k in product.get('_relaxed_fields') or []]
            if relaxed:  # closest match, not an exact one: the response must say so
                line += prompts.text("relaxed_note").format(fields=sep.join(relaxed))
            formatted.append(line)
        return "\n".join(formatted)

    @staticmethod
    def _extract_product_names(products: List[Dict]) -> str:
        """Brand + model of the candidates: the only products the reply may name."""
        if not products:
            return prompts.text("no_products")
        return ", ".join(f"{p.get('brand', 'Unknown')} {p.get('model', 'Unknown')}" for p in products)


def _key(p: Optional[Dict]):
    return (p.get("brand"), p.get("model"), p.get("colour")) if p else None


def _name(p: Optional[Dict]) -> str:
    return f"{p.get('brand', '')} {p.get('model', '')}".strip() if p else ""


def _num(x) -> str:
    return f"{x:g}" if isinstance(x, (int, float)) else str(x)


def _with_offer_price(p: Dict) -> Dict:
    """The product as offered: its offer price in place of the list price."""
    if p and p.get("_offer_price") is not None:
        return dict(p, price=p["_offer_price"])
    return p


def _candidate_record(p: Optional[Dict]) -> Optional[Dict]:
    """The fields of a candidate that the per-turn trace keeps."""
    if not p:
        return None
    keep = ("brand", "model", "colour", "price", "ram", "p_camera", "discount", "_match_type", "_match_score",
            "_matched_fields", "_relaxed_fields", "_unknown_fields", "_violated_fields", "_offer_price", "_offer_kind")
    return {k: (None if isinstance(p.get(k), float) and p.get(k) != p.get(k) else p.get(k)) for k in keep if k in p}
