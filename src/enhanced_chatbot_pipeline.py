"""
Enhanced Chatbot Pipeline with Complete Agent Architecture
Implements the full 9-agent pipeline design with persona tracking and utterance generation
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
from src.action_space import ActionType, validate_action, select_best_action
from config.settings import MODEL_CONFIG

logger = logging.getLogger(__name__)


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
                    if isinstance(v, str) and v.strip() and "صورة" not in v and "الصوره" not in v
                    and (k not in ("Price", "RAM") or re.search(r"[0-9٠-٩]", v))}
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


class UtteranceGenerator:
    """Generates natural Arabic utterances from structured intent/persona"""
    
    def __init__(self, nlp_manager: ArabicNLPManager):
        self.nlp_manager = nlp_manager
    
    def generate_buyer_utterance(self, intent: Dict, persona: Dict) -> str:
        """Generate natural Arabic buyer utterance from intent and persona"""
        
        context = {
            "intent": intent,
            "persona": persona,
            "communication_style": persona.get("communication_style", "neutral"),
            "urgency": persona.get("urgency_level", "medium")
        }
        
        prompt = f"""
أنت عميل يريد شراء هاتف محمول. اكتب رسالة طبيعية باللغة العربية تعبر عن:

المتطلبات: {intent}
أسلوب التواصل: {context['communication_style']}
مستوى الاستعجال: {context['urgency']}

اكتب رسالة واحدة قصيرة ومباشرة:
"""
        
        try:
            if not self.nlp_manager.openai_client:
                logger.warning("OpenAI client not available, using fallback")
                return "أريد مساعدة في اختيار هاتف مناسب"
                
            response = self.nlp_manager.openai_client.chat.completions.create(
                model=MODEL_CONFIG["openai_model"],
                messages=[{"role": "user", "content": prompt}],
                max_tokens=100,
                temperature=0.7
            )
            return response.choices[0].message.content.strip()
        except Exception as e:
            logger.error(f"Error generating utterance: {e}")
            return "أريد مساعدة في اختيار هاتف مناسب"


class EnhancedArabicEcommerceChatbot:
    """Enhanced chatbot with complete 9-agent pipeline architecture"""
    
    def __init__(self, use_florence: bool = False):
        """
        Initialize the enhanced chatbot pipeline.
        
        Args:
            use_florence: Whether to load Florence-2 model for image understanding
                         Set to False for faster initialization (uses mock extraction)
        """
        self.data_manager = ProductDataManager()
        self.nlp_manager = ArabicNLPManager()
        self.demo_logger = DemoLogger()
        self.persona_tracker = PersonaTracker()
        self.utterance_generator = UtteranceGenerator(self.nlp_manager)
        self.image_agent = get_image_understanding_agent(use_florence=use_florence)
        self.conversation_state = {}
        logger.info(f"Enhanced Arabic E-commerce Chatbot initialized with 9-agent pipeline (Florence-2: {use_florence})")
    
    def process_message(self, user_message: str, user_id: str = "default",
                        image_attributes: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
        """
        Process user message through the complete 9-agent pipeline
        
        Pipeline Steps:
        1. User Intent Generator (Intent Extraction)
        2. Persona Tracker (Customer) 
        3. Utterance Generator (Buyer) [for testing/simulation]
        4. Text Understanding Agent
        5. Product Matching Agent
        6. Persona Tracking Agent (Seller)
        7. Dialogue Planning Agent (with Persuasion)
        8. Response Generator Agent
        """
        try:
            logger.info(f"Processing message from user {user_id}: {user_message}")
            
            # Initialize conversation state if needed
            if user_id not in self.conversation_state:
                self.conversation_state[user_id] = {"history": [], "device_type": None}
            
            # Start conversation turn logging
            turn_number = len(self.conversation_state[user_id]["history"]) + 1
            self.demo_logger.start_conversation(user_message, user_id)
            
            # Step 1: User Intent Generator
            self.demo_logger.log_agent_step(
                agent_name="User Intent Generator",
                function_description="Extract slot-values/goals from buyer text using AraGPT",
                input_data={"user_message": user_message},
                output_data=None,
                processing_notes="Maintaining JSON state (brand, color, price, persona)"
            )
            
            intent = self.nlp_manager.extract_intent(user_message)
            self.demo_logger.update_last_step_output(intent)
            
            # Device type handling: use stored device_type if available, otherwise detect from intent
            stored_device_type = self.conversation_state[user_id].get("device_type")
            detected_device_type = intent.get("device_type", "phone")
            
            # On first turn, set device type from detection
            # On subsequent turns, only change if customer explicitly mentions a different device type
            if stored_device_type is None:
                # First turn - use detected device type
                device_type = detected_device_type
                self.conversation_state[user_id]["device_type"] = device_type
                logger.info(f"First turn - Device type set to: {device_type} for user {user_id}")
            else:
                # Subsequent turns - keep stored device_type unless customer explicitly changes it
                # Only change if detected type is NOT "phone" (which is the default fallback)
                if detected_device_type not in ["phone", ""] and detected_device_type != stored_device_type:
                    device_type = detected_device_type
                    self.conversation_state[user_id]["device_type"] = device_type
                    logger.info(f"Device type changed to: {device_type} for user {user_id}")
                else:
                    device_type = stored_device_type
                    logger.info(f"Using stored device type: {device_type} for user {user_id}")
            
            # Check for unsupported devices
            if device_type == "unsupported":
                # Terminate conversation politely
                termination_message = "عذراً، أنا متخصص في بيع الهواتف الذكية، أجهزة الكمبيوتر المحمول، والكاميرات فقط. لا يمكنني مساعدتك في هذا المنتج."
                return {
                    "response": termination_message,
                    "intent": intent,
                    "action": "TERMINATE",
                    "products": [],
                    "slots": {},
                    "metadata": {"intent": intent, "user_id": user_id, "pipeline_agents": 9}
                }
            
            # Switch to appropriate device database if needed (only switch once per conversation)
            if device_type != self.data_manager.device_type:
                success = self.data_manager.switch_device_type(device_type)
                if not success:
                    logger.warning(f"Database for {device_type} not found, using default phone database")
            
            # Step 2: Image Understanding Agent (SELLER-SIDE ONLY - for product images from seller)
            # Note: Buyer messages typically don't contain product images
            # This agent is kept for future seller-side image handling
            image_understanding = {"has_image": False, "image_url": None, "confidence": 0.0}
            
            # Step 3: Persona Tracker (Customer)
            self.demo_logger.log_agent_step(
                agent_name="Persona Tracker (Customer)",
                function_description="Maintain buyer history, preferences, and communication style",
                input_data={"intent": intent, "user_message": user_message},
                output_data=None,
                processing_notes="Simple in-memory JSON structure tracking buyer persona evolution"
            )
            
            buyer_persona = self.persona_tracker.update_buyer_persona(user_id, intent, user_message)
            # Store last message for contextual responses
            buyer_persona["last_message"] = user_message
            # Track image understanding results in persona if image was provided
            if image_understanding.get("has_image"):
                buyer_persona["last_image_url"] = image_understanding.get("image_url")
                buyer_persona["image_confidence"] = image_understanding.get("confidence", 0.0)
            self.demo_logger.update_last_step_output(buyer_persona)
            
            # Step 4: Skip Utterance Generator (causes multiple message issue)
            # Using actual user message instead of simulated utterances
            
            # Step 5: Text Understanding Agent
            self.demo_logger.log_agent_step(
                agent_name="Text Understanding Agent",
                function_description="Extract slot-values from buyer utterances and update seller's view",
                input_data={"user_message": user_message, "image_understanding": image_understanding},
                output_data=None,
                processing_notes="Enhanced slot extraction merging text and image attributes"
            )
            
            slots = self.nlp_manager.extract_slots(user_message)
            # Merge with established requirements from persona and image understanding
            if image_attributes:  # output of the image agent: {"Brand": ..., "Colour": ...}
                self.persona_tracker.add_image_attributes(user_id, image_attributes)
            current_slots = self.persona_tracker.merge_turn(
                user_id, intent, slots, resolver=self.nlp_manager.resolve_image_conflict, user_message=user_message)
            # The conversation's device type (set above) is the one in force; the LLM's per-turn
            # guess (often the default "phone") must not overwrite it
            current_slots["device_type"] = device_type
            self.persona_tracker.buyer_personas[user_id]["established_requirements"]["device_type"] = device_type
            self.demo_logger.update_last_step_output(current_slots)
            
            # Step 6: Product Matching Agent
            # Run product matching when we have requirements and no products yet shown
            # OR when the action will be SHOW_PRODUCTS
            seller_state_temp = self.persona_tracker.update_seller_state(user_id, current_slots, [], None)
            existing_products = seller_state_temp.get("products_presented", [])
            # Requirements changed since the products were matched (e.g. a new budget or a photo):
            # match again and present the new set, instead of staying on the first turn's products
            requirement_keys = ("Brand", "Colour", "Price", "RAM", "Camera", "device_type")
            requirements = {k: current_slots.get(k) for k in requirement_keys}
            previously_presented = list(existing_products)
            if existing_products and seller_state_temp.get("matched_requirements") != requirements:
                seller_state_temp["products_presented"] = []
                seller_state_temp["current_offered_product"] = None
                existing_products = []
            products_already_shown = len(existing_products) > 0
            
            if not products_already_shown:
                seller_state_temp["matched_requirements"] = requirements
                # First time - do product matching
                translated_filters = self.nlp_manager._translate_filters(current_slots)
                
                self.demo_logger.log_agent_step(
                    agent_name="Product Matching Agent",
                    function_description="Filter products using flexible matching (FIRST TURN ONLY)",
                    input_data={"filter_criteria": translated_filters, "turn": turn_number},
                    output_data=None,
                    processing_notes="JSON DB filtering with staged relaxation and ranked matching - runs once to establish product set"
                )
                
                exact_matches = self.data_manager.filter_products(translated_filters)
                ranked_matches = self.data_manager.get_ranked_matches(translated_filters, top_n=5, min_match_ratio=0.5)
                matching_products = exact_matches if exact_matches else ranked_matches
                # Same top products as already presented: they stay "shown", so the seller
                # does not present the same list again (counted as a redundant message)
                key = lambda ps: [(p.get("brand"), p.get("model"), p.get("colour")) for p in ps[:3]]
                if previously_presented and key(matching_products) == key(previously_presented):
                    seller_state_temp["products_presented"] = previously_presented
                    matching_products = previously_presented

                self.demo_logger.update_last_step_output({
                    "exact_found": len(exact_matches),
                    "ranked_found": len(ranked_matches),
                    "products_used": len(matching_products),
                    "sample_products": matching_products[:3]
                })
            else:
                # Products already shown - reuse them for making offers, answering questions
                matching_products = existing_products
                self.demo_logger.log_agent_step(
                    agent_name="Product Matching Agent",
                    function_description="Reusing existing product set (products already shown)",
                    input_data={"existing_products_count": len(matching_products)},
                    output_data={"reused_products": len(matching_products)},
                    processing_notes="Products already shown - now answering questions and making offers on these products"
                )
            
            # Step 7: Persona Tracking Agent (Seller)
            self.demo_logger.log_agent_step(
                agent_name="Persona Tracking Agent (Seller)",
                function_description="Persist buyer negotiation context and guide persuasion strategies",
                input_data={"slots_filled": current_slots, "products_found": len(matching_products)},
                output_data=None,
                processing_notes="Tracks slots filled, history, negotiation stage for persuasion guidance"
            )
            
            # Nothing is recorded as shown yet: that depends on the action chosen below
            seller_state = self.persona_tracker.update_seller_state(user_id, current_slots, [], None)
            self.demo_logger.update_last_step_output(seller_state)
            
            # Step 8: Dialogue Planning Agent (with Formal Action Space)
            self.demo_logger.log_agent_step(
                agent_name="Dialogue Planning Agent",
                function_description="Select optimal action from formal action space with preconditions",
                input_data={
                    "slots": current_slots,
                    "products_count": len(matching_products),
                    "buyer_persona": buyer_persona,
                    "seller_state": seller_state
                },
                output_data=None,
                processing_notes="Formal action space: ASK_CLARIFY, MAKE_OFFER, COUNTER_OFFER, PERSUADE, ACCEPT_BUYER, REJECT, TERMINATE"
            )
            
            action_plan = self._enhanced_dialogue_planning(
                slots=current_slots,
                products_count=len(matching_products),
                buyer_persona=buyer_persona,
                seller_state=seller_state,
                user_message=user_message,
                products_shown=len(seller_state.get("products_presented", [])) > 0,
                turn_number=turn_number
            )
            self.demo_logger.update_last_step_output(action_plan)
            
            # Step 9: Response Generator Agent
            self.demo_logger.log_agent_step(
                agent_name="Response Generator Agent",
                function_description="Generate fluent Arabic response using formal action + context",
                input_data={
                    "action": action_plan.get("action"),
                    "action_type": action_plan.get("action_type"),
                    "context": {
                        "slots": current_slots,
                        "products": matching_products[:3],
                        "buyer_persona": buyer_persona,
                        "seller_state": seller_state
                    }
                },
                output_data=None,
                processing_notes="Natural language generation adapting to communication style and negotiation stage"
            )
            
            # Get conversation history for context
            conversation_history = self.conversation_state[user_id]["history"]
            
            response_data = self._enhanced_response_generation(
                action_plan, matching_products, current_slots, buyer_persona, seller_state, conversation_history,
                image_attributes=image_attributes
            )
            self.demo_logger.update_last_step_output(response_data)
            
            # Build final response
            final_response = {
                "response": response_data["message"],
                "action": action_plan.get("action", "unknown"),
                "action_type": action_plan.get("action_type", "unknown"),  # Already a string
                "action_type_name": action_plan.get("action_type_name", "unknown"),
                "products": matching_products[:3],
                "slots": current_slots,
                "buyer_persona": buyer_persona,
                "seller_state": seller_state,
                "metadata": {
                    "intent": intent,
                    "num_products": len(matching_products),
                    "user_id": user_id,
                    "pipeline_agents": 9,
                    "has_image": image_understanding.get("has_image", False),
                    "image_url": image_understanding.get("image_url"),
                    "image_attributes": image_attributes,
                    "image_confidence": image_understanding.get("confidence", 0.0)
                }
            }
            
            # Update seller state with final action; products count as shown only when the
            # response presented them (not after a clarification question or a goodbye)
            presented = matching_products[:3] if action_plan.get("action") in (
                "عرض المنتجات", "تقديم عرض", "عرض مضاد", "إتمام الصفقة") else []
            self.persona_tracker.update_seller_state(
                user_id, current_slots, presented, action_plan.get("action", "unknown")
            )
            
            # Update conversation history
            self.conversation_state[user_id]["history"].append({
                "user_message": user_message,
                "response": final_response,
                "timestamp": datetime.now().isoformat()
            })
            
            self.demo_logger.log_final_response(final_response)
            return final_response
            
        except Exception as e:
            logger.error(f"Error processing message: {e}")
            error_response = {
                "response": "عذراً، حدث خطأ في معالجة طلبك. يرجى المحاولة مرة أخرى.",
                "action": "error",
                "products": [],
                "slots": {},
                "metadata": {"error": str(e)}
            }
            self.demo_logger.log_final_response(error_response)
            return error_response
    
    def _enhanced_dialogue_planning(self, slots: Dict, products_count: int, buyer_persona: Dict, 
                                  seller_state: Dict, user_message: str, products_shown: bool = False,
                                  turn_number: int = 1) -> Dict[str, Any]:
        """
        Enhanced dialogue planning with formal action space and preconditions.
        Maps Arabic actions to ActionType enum for consistency with thesis.
        """
        
        # Import and use real buyer intent detection
        from src.action_space import detect_buyer_intent
        buyer_accepted, buyer_rejected = detect_buyer_intent(user_message)
        
        # Override: Don't accept on first turn (initial inquiry is NOT acceptance)
        # (turn_number used to be read from a seller_state key that never existed, so it was always 1)
        if turn_number == 1:
            buyer_accepted = False  # "أود شراء هاتف" in first message is inquiry, not acceptance
        
        # Update seller_state with buyer intent
        seller_state["buyer_accepted"] = buyer_accepted
        seller_state["buyer_rejected"] = buyer_rejected
        
        # Log buyer intent detection
        logger.info(f"📨 Turn {turn_number}: User message: '{user_message[:80]}...'")
        logger.info(f"🎯 Buyer intent: accepted={buyer_accepted}, rejected={buyer_rejected}")
        
        # Build complete context for action space validation
        action_context = {
            # device_type is always set, so it does not count as a stated requirement
            'filled_slots_count': sum(1 for k, v in slots.items() if k != "device_type" and v and str(v).strip()),
            'products_count': products_count,
            'products_shown': products_shown,
            'clarification_count': seller_state.get('clarification_count', 0),
            'counter_offer_made': seller_state.get('counter_offer_made', False),
            'buyer_accepted': buyer_accepted,
            'buyer_rejected': buyer_rejected
        }
        
        # Log action context
        logger.info(f"Action context: {action_context}")
        
        prompt = f"""
أنت وكيل مبيعات ذكي متخصص في الهواتف المحمولة. اختر الإجراء الأنسب من 5 إجراءات:

الوضع:
- متطلبات العميل: {slots}
- عدد المنتجات المطابقة: {products_count}
- هل تم عرض منتجات؟ {products_shown}
- الرسالة الأخيرة: "{user_message}"

الإجراءات المتاحة:

1. "عرض المنتجات" - الدورة الأولى فقط
   - متى: products_shown = False + منتجات متاحة
   - مثال: "أريد سامسونج أزرق 500$" → عرض المنتجات

2. "تقديم عرض" - بعد عرض المنتجات
   - متى: products_shown = True + العميل يسأل سؤال واحد
   - مثال: "ما مواصفات البطارية؟" → تقديم عرض (أجب + قدم العرض)

3. "عرض مضاد" - بعد اعتراض العميل على العرض الأول (مرة واحدة فقط)
   - متى: بعد تقديم عرض، يعترض العميل على السعر أو يطلب سعراً أقل أو خصماً دون أن يوافق
   - مثال: "السعر غالي جداً" → عرض مضاد (عرض أفضل)

4. "طلب التوضيح" - عند عدم وجود منتجات (مرة واحدة فقط)
   - متى: products_count = 0 أو متطلبات غامضة
   - مثال: "أريد هاتف حلو" → طلب التوضيح

5. "إتمام الصفقة" - موافقة صريحة فقط
   - متى: العميل يقول "موافق" أو "تمام" أو "هاخده" أو "أشتري"
   - مثال: "موافق، أنا هاشتريه" → إتمام الصفقة

6. "إنهاء المحادثة" - نهاية الحوار
   - متى: العميل يرفض العرض المضاد أو لا توجد منتجات بعد التوضيح

القواعد:
- عرض المنتجات → تقديم عرض → (إما قبول → إتمام الصفقة) أو (رفض → عرض مضاد → قبول/رفض)
- لا تستخدم "إتمام الصفقة" إلا بعد موافقة واضحة
- استخدم "تقديم عرض" لكل أسئلة العميل بعد عرض المنتجات

أعد JSON فقط:
{{"action": "الإجراء", "سبب": "السبب", "strategy": "استراتيجية"}}
"""
        
        try:
            if not self.nlp_manager.openai_client:
                logger.warning("OpenAI client not available, using enhanced fallback")
                result = self.nlp_manager._enhanced_rule_based_action_planning(
                    slots, products_count, user_message, buyer_persona, seller_state
                )
                return self._validate_dialogue_decision(result, slots, products_count, user_message, action_context)
                
            response = self.nlp_manager.openai_client.chat.completions.create(
                model=MODEL_CONFIG["openai_model"],
                messages=[{"role": "user", "content": prompt}],
                max_tokens=150,
                temperature=0.3
            )
            
            raw_response = response.choices[0].message.content.strip()
            
            # Extract JSON from code blocks if present
            import re
            json_match = re.search(r'```json\s*(.*?)\s*```', raw_response, re.DOTALL)
            if json_match:
                json_str = json_match.group(1).strip()
            else:
                # Try to find JSON without code blocks
                json_match = re.search(r'\{.*\}', raw_response, re.DOTALL)
                if json_match:
                    json_str = json_match.group(0).strip()
                else:
                    json_str = raw_response
            
            result = json.loads(json_str)
            
            # Apply validation rules to ensure business logic compliance
            validated_result = self._validate_dialogue_decision(result, slots, products_count, user_message, action_context)
            return validated_result
        except Exception as e:
            logger.error(f"Error in dialogue planning: {e}")
            result = self.nlp_manager._enhanced_rule_based_action_planning(
                slots, products_count, user_message, buyer_persona, seller_state
            )
            validated_result = self._validate_dialogue_decision(result, slots, products_count, user_message, action_context)
            return validated_result
    
    def _validate_dialogue_decision(self, result: Dict[str, Any], slots: Dict,
                                  products_count: int, user_message: str, action_context: Dict[str, Any]) -> Dict[str, Any]:
        """Apply the validation rules, then make sure every decision carries its ActionType
        (the early corrections used to return without one, so responses showed "unknown")."""
        decided = self._apply_validation_rules(result, slots, products_count, user_message, action_context)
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
        acceptance_keywords = ["موافق", "أوافق", "تمام", "هاخد", "هاخذ", "أشتري", "سأشتري", "سأقوم بإتمام"]
        
        keywords_found = [kw for kw in acceptance_keywords if kw in user_message_original]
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
    
    def _enhanced_response_generation(self, action_plan: Dict, products: List[Dict], 
                                    slots: Dict, buyer_persona: Dict, seller_state: Dict,
                                    conversation_history: List[Dict] = None,
                                    image_attributes: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
        """
        Enhanced response generation with ACTION-SPECIFIC prompts.
        The action type is THE PRIMARY driver of message content and structure.
        Includes conversation history to avoid repetitive responses.
        """
        
        action = action_plan.get("action", "عرض المنتجات")
        strategy = action_plan.get("strategy", "عرض مباشر")
        communication_style = buyer_persona.get("communication_style", "neutral")
        price_sensitivity = buyer_persona.get("price_sensitivity", "medium")
        
        # Track which product is being offered, chosen here (not by the LLM), so the product
        # named at deal closure is the one actually offered. Before, products[0] was recorded
        # while the response LLM was free to talk about any of the top 3.
        current = seller_state.get("current_offered_product")
        if products and action in ["تقديم عرض", "عرض المنتجات", "عرض مضاد"]:
            if action == "عرض مضاد" and current:
                # Counter-offer: the cheapest shown product below the current price, if any
                cheaper = [p for p in products if (p.get("price") or 0) < (current.get("price") or 0)]
                primary_product = min(cheaper, key=lambda p: p.get("price") or 0) if cheaper else current
            elif action == "تقديم عرض" and self._chosen_index(buyer_persona.get("last_message", ""), len(products[:3])) is not None:
                # The buyer picked one of the listed products ("الأول", "الثاني", ...)
                primary_product = products[self._chosen_index(buyer_persona.get("last_message", ""), len(products[:3]))]
            elif action == "تقديم عرض" and current and current in products:
                primary_product = current
            else:
                primary_product = products[0]
            seller_state["current_offered_product"] = primary_product
            seller_state["offered_product_history"].append({
                "action": action,
                "product": f"{primary_product.get('brand', '')} {primary_product.get('model', '')}".strip(),
                "price": primary_product.get('price', 0)
            })
        elif action == "إتمام الصفقة" and not current:
            logger.error("Deal closure without a tracked offered product")
        offered = seller_state.get("current_offered_product")
        offered_line = self._format_products_for_prompt([offered]) if offered else ""
        
        context = {
            "action": action,
            "strategy": strategy,
            "slots": slots,
            "products": products[:3],
            "communication_style": communication_style,
            "price_sensitivity": price_sensitivity,
            "products_count": len(products)
        }
        
        # Helper method to format product for deal closure - ensures clear, unambiguous format
        def _format_deal_closure_product(tracked_product):
            """Format tracked product for deal closure in a way LLM cannot misinterpret"""
            if not tracked_product:
                return "خطأ: لم يتم تتبع أي منتج! يجب عدم إتمام الصفقة بدون منتج محدد."
            
            # Combine brand and model for full product name
            brand = tracked_product.get('brand', '')
            model = tracked_product.get('model', '')
            full_name = f"{brand} {model}".strip()
            
            if not full_name:
                full_name = "منتج غير معروف"
            
            price = tracked_product.get('price', 0)
            
            return f"""اسم المنتج: {full_name}
السعر: {price}$

⚠️ يجب عليك نسخ هذا الاسم والسعر بالضبط في ردك - لا تغير حرفاً واحداً."""
        
        # Make it available in template scope
        self._format_deal_closure_product = _format_deal_closure_product
        
        # ACTION-SPECIFIC PROMPTS - Each action has COMPLETELY DIFFERENT instructions
        product_names = self._extract_product_names(products)
        
        action_prompts = {
            "عرض المنتجات": f"""
أنت وكيل مبيعات تعرض منتجات للعميل لأول مرة.

⚠️ قاعدة صارمة: اذكر فقط هذه المنتجات: {product_names}
لا تذكر أي منتج آخر غير هذه القائمة.

متطلبات العميل: {slots}
المنتجات المتاحة ({len(products)} منتج)، أفضلها:
{self._format_products_for_prompt(products[:3])}

اكتب رداً قصيراً (30-50 كلمة فقط - جملتين أو ثلاث جمل):
1. ترحيب سريع
2. عرض هذه المنتجات بالترتيب نفسه وبأرقام (1، 2، 3) مع السعر
   (إذا كان منتج لا يطابق بعض المتطلبات فقل ذلك بوضوح، مثلاً: لا يوجد ضمن الميزانية، وهذه أقرب الخيارات)
3. سؤال قصير للعميل
""",
            
            "تقديم عرض": f"""
أنت وكيل مبيعات تجيب على سؤال محدد من العميل عن المنتجات المعروضة.

⚠️ قاعدة صارمة: اذكر فقط هذه المنتجات: {product_names}
لا تذكر أي منتج آخر غير هذه القائمة.

سؤال العميل الأخير: "{buyer_persona.get('last_message', '')}"

المنتج الذي تعرضه الآن (اجعل العرض عليه): {offered_line}

المنتجات المعروضة سابقاً (مع مواصفاتها من قاعدة البيانات):
{self._format_products_for_prompt(products[:3])}

⚠️ أجب عن المواصفات من هذه البيانات فقط. إذا لم تكن المعلومة موجودة فقل إنها غير متوفرة لديك.

⚠️ مهم جداً - تجنب التكرار:
1. لا تكرر نفس المعلومات من الردود السابقة
2. إذا سأل عن "المواصفات" بشكل عام، اختر جانباً جديداً
3. قدم التفاصيل بشكل تدريجي

اكتب رداً قصيراً ومركزاً (30-50 كلمة فقط):
- إجابة مباشرة على السؤال المحدد
- معلومة واحدة أو اثنتين فقط
- سؤال قصير لإغلاق الصفقة
""",
            
            "عرض مضاد": f"""
أنت وكيل مبيعات تقدم عرضاً مضاداً أفضل بعد اعتراض العميل.

⚠️ قاعدة صارمة: اذكر فقط هذه المنتجات: {product_names}
لا تذكر أي منتج آخر غير هذه القائمة.

المنتجات:
{self._format_products_for_prompt(products[:3])}

اعتراض العميل: "{buyer_persona.get('last_message', '')}"
العرض المضاد على هذا المنتج (اذكره باسمه وسعره): {offered_line}

اكتب عرضاً مضاداً قصيراً (40-60 كلمة):
1. فهم اعتراض العميل
2. تقديم خصم أو منتج أفضل من القائمة أعلاه
3. سؤال نهائي: هل توافق؟
""",
            
            "طلب التوضيح": f"""
اطلب من العميل توضيح متطلباته بشكل محدد.

المتطلبات الحالية: {slots}
المشكلة: متطلبات غامضة أو لا توجد منتجات مطابقة

اسأل بوضوح (30-40 كلمة فقط) عن متطلب واحد أو اثنين غير مذكورين في المتطلبات الحالية
(مثل نطاق السعر أو اللون أو الذاكرة). لا تسأل عن شيء ذكره العميل بالفعل.
عدد المنتجات المطابقة حالياً: {len(products)}
""",
            
            "إتمام الصفقة": f"""
أنت وكيل مبيعات يتم صفقة بيع ناجحة.

⚠️⚠️⚠️ قاعدة حرجة - يجب الالتزام بها بدقة تامة:
يجب عليك ذكر المنتج التالي بالضبط كما هو مكتوب (الاسم والسعر):

{self._format_deal_closure_product(seller_state.get('current_offered_product'))}

تعليمات الرد:
- اكتب رداً قصيراً (30-50 كلمة) باللغة العربية
- تهنئة العميل على إتمام الصفقة
- اذكر بالضبط اسم المنتج والسعر المذكورين أعلاه (انسخهما كما هما)
- اشكر العميل

⚠️ ممنوع منعاً باتاً:
- لا تذكر أي منتج آخر غير المذكور أعلاه
- لا تغير الاسم أو السعر
- لا تستخدم منتجات من ذاكرتك أو من المحادثة السابقة
""",
            
            "إنهاء المحادثة": f"""
أنت وكيل مبيعات ينهي المحادثة بلطف.

السبب: العميل رفض العرض أو لا توجد منتجات مطابقة.

اكتب رداً قصيراً (20-30 كلمة):
1. شكر العميل على وقته
2. دعوة للعودة مستقبلاً
""",
        }
        
        # Select prompt based on action (default to show products)
        prompt = action_prompts.get(action, action_prompts["عرض المنتجات"])
        if image_attributes:  # the buyer sent a photo; the image agent's reading was already used
            prompt += f"\nأرسل العميل صورة، واستُخرجت منها هذه الصفات واستُخدمت في البحث: {image_attributes}\n"
        
        try:
            if not self.nlp_manager.openai_client:
                logger.warning("OpenAI client not available, using fallback")
                return {"message": "مرحباً! كيف يمكنني مساعدتك اليوم؟", "context": context}
            
            # Build messages with conversation history for context
            messages = [{
                "role": "system", 
                "content": "أنت وكيل مبيعات محترف للهواتف المحمولة. مهمتك مساعدة العملاء في اختيار المنتج المناسب وإتمام عملية الشراء. تجنب تكرار المعلومات التي ذكرتها سابقاً في المحادثة."
            }]
            
            # Add recent conversation history (last 3 turns) for context
            if conversation_history:
                for turn in conversation_history[-3:]:
                    messages.append({"role": "user", "content": f"العميل: {turn['user_message']}"})
                    messages.append({"role": "assistant", "content": f"{turn['response']['response']}"})
            
            # Add current prompt
            messages.append({"role": "user", "content": prompt})
                
            response = self.nlp_manager.openai_client.chat.completions.create(
                model=MODEL_CONFIG["openai_model"],
                messages=messages,
                max_tokens=150,  # Reduced from 400 to enforce brevity
                temperature=0.7
            )
            
            message = response.choices[0].message.content.strip()
            return {"message": message, "context": context}
        except Exception as e:
            logger.error(f"Error generating response: {e}")
            return {"message": "مرحباً! كيف يمكنني مساعدتك اليوم؟", "context": context}
    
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
        ordinals = [("الأول", "الاول", "رقم 1"), ("الثاني", "رقم 2"), ("الثالث", "رقم 3")]
        for i, words in enumerate(ordinals[:n]):
            if any(w in (message or "") for w in words):
                return i
        return None

    _SPEC_FIELDS = [("ram", "الذاكرة RAM (GB)"), ("p_camera", "الكاميرا الخلفية (MP)"), ("s_camera", "الكاميرا الأمامية (MP)"),
                    ("battery", "البطارية (mAh)"), ("display size", "الشاشة (بوصة)"), ("released", "سنة الإصدار"),
                    ("processor", "المعالج"), ("disk storage", "التخزين"),
                    ("graphics card", "كرت الشاشة")]

    def _format_products_for_prompt(self, products: List[Dict]) -> str:
        """Format products for the response generation prompt"""
        if not products:
            return ""
        
        names = {"Brand": "الماركة", "Colour": "اللون", "Price": "السعر", "RAM": "الذاكرة", "Camera": "الكاميرا"}
        formatted = []
        for product in products:
            line = f"- {product.get('brand', 'Unknown')} {product.get('model', 'Unknown')} - {product.get('price', 'N/A')}$ - {product.get('colour', 'N/A')}"
            # Catalogue specs, so questions about them can be answered from data (before, only
            # brand/model/price/colour were given and spec answers were invented)
            specs = [f"{label}: {product[f]}" for f, label in self._SPEC_FIELDS
                     if product.get(f) not in (None, "") and str(product.get(f)).lower() != "nan"
                     # phone "display size" values such as 210 or 401 are not inches: leave them out
                     and not (f == "display size" and isinstance(product.get(f), (int, float)) and product[f] > 30)]
            if specs:
                line += " - " + "، ".join(specs)
            relaxed = [names.get(k, k) for k in product.get('_relaxed_fields') or []]
            if relaxed:  # closest match, not an exact one: the response must say so
                line += f" (لا يطابق طلب العميل في: {'، '.join(relaxed)})"
            formatted.append(line)
        
        return "\n".join(formatted)
    
    def _extract_product_names(self, products: List[Dict]) -> str:
        """Extract ONLY product names (brand + model) for anti-hallucination constraint"""
        if not products:
            return "لا توجد منتجات"
        
        names = []
        for product in products:
            brand = product.get('brand', 'Unknown')
            model = product.get('model', 'Unknown')
            names.append(f"{brand} {model}")
        
        return ", ".join(names)
