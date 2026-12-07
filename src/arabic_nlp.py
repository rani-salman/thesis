"""
Arabic NLP Manager
Handles Arabic text processing and LLM interactions
"""

import json
import re
import logging
from typing import Dict, Any, List, Optional
from openai import OpenAI

from config.settings import MODEL_CONFIG, ARABIC_PROMPTS, OPENAI_API_KEY, FILTER_CONFIG

logger = logging.getLogger(__name__)


class ArabicNLPManager:
    """Manages Arabic natural language processing operations"""
    
    def __init__(self):
        self.openai_client = None
        self.arabic_model = None
        self.setup_models()
    
    def setup_models(self):
        """Initialize language models"""
        try:
            # Setup OpenAI client if API key is available
            if OPENAI_API_KEY:
                self.openai_client = OpenAI(api_key=OPENAI_API_KEY)
                logger.info("OpenAI client initialized with GPT-4o mini")
            else:
                logger.warning("OpenAI API key not found")
            
            # Setup Arabic model (for future use)
            # self.arabic_model = pipeline("text-generation", model=MODEL_CONFIG["arabic_model"])
            logger.info("Arabic NLP Manager initialized")
            
        except Exception as e:
            logger.error(f"Error initializing models: {e}")
    
    def extract_intent(self, buyer_message: str, prompt_template: Optional[str] = None,
                       system_message: Optional[str] = None) -> Dict[str, Any]:
        """
        Extract buyer intent from message using Arabic NLP
        
        Args:
            buyer_message: Arabic text from buyer
            
        Returns:
            Dictionary with extracted intent slots
        """
        # prompt_template / system_message: the E5 English-vs-Arabic experiments swap in a literal
        # translation of the prompt; the defaults are the system's Arabic prompt
        prompt = (prompt_template or ARABIC_PROMPTS["intent_extraction"]).format(buyer_message=buyer_message)
        
        try:
            if self.openai_client:
                response = self.openai_client.chat.completions.create(
                    model=MODEL_CONFIG["openai_model"],
                    messages=[
                        {"role": "system", "content": system_message or "أنت خبير في استخراج المعلومات من النصوص العربية"},
                        {"role": "user", "content": prompt}
                    ],
                    max_tokens=MODEL_CONFIG["max_tokens"],
                    temperature=MODEL_CONFIG["temperature"]
                )
                
                content = response.choices[0].message.content.strip()
                result = self._parse_json_response(content)
                # If parsing failed (empty result), fall back to rule-based
                if not result or all(not v for v in result.values()):
                    logger.info("OpenAI intent extraction returned empty, using rule-based fallback")
                    return self._rule_based_intent_extraction(buyer_message)
                
                return result
            
            else:
                # Fallback to rule-based extraction
                return self._rule_based_intent_extraction(buyer_message)
                
        except Exception as e:
            logger.error(f"Error in intent extraction: {e}")
            return self._rule_based_intent_extraction(buyer_message)
    
    def extract_slots(self, buyer_message: str) -> Dict[str, str]:
        """
        Extract missing slots from buyer message
        
        Args:
            buyer_message: Arabic text from buyer
            
        Returns:
            Dictionary with slot values
        """
        # TEMPORARY FIX: Same as extract_intent - using rule-based directly
        print(f"⚙️ Using rule-based slot extraction")
        return self._rule_based_slot_extraction(buyer_message)
        
        # TODO: Fix OpenAI prompt to work reliably with Arabic
        # Original code below (currently disabled):
        '''
        prompt = ARABIC_PROMPTS["slot_extraction"].format(buyer_message=buyer_message)
        
        try:
            if self.openai_client:
                response = self.openai_client.chat.completions.create(
                    model=MODEL_CONFIG["openai_model"],
                    messages=[
                        {"role": "system", "content": "أنت خبير في استخراج المعلومات من النصوص العربية"},
                        {"role": "user", "content": prompt}
                    ],
                    max_tokens=MODEL_CONFIG["max_tokens"],
                    temperature=MODEL_CONFIG["temperature"]
                )
                
                content = response.choices[0].message.content.strip()
                result = self._parse_json_response(content)
                
                # If parsing failed (empty result), fall back to rule-based
                if not result or all(not v for v in result.values()):
                    logger.info("OpenAI slot extraction parsing failed, using rule-based extraction")
                    return self._rule_based_slot_extraction(buyer_message)
                
                return result
            
            else:
                return self._rule_based_slot_extraction(buyer_message)
                
        except Exception as e:
            logger.error(f"Error in slot extraction: {e}")
            return self._rule_based_slot_extraction(buyer_message)'''
    
    def generate_clarification_questions(self, products: List[Dict], current_slots: Dict = None) -> List[Dict]:
        """
        Generate clarifying questions based on retrieved products
        
        Args:
            products: List of matching products
            current_slots: Current customer requirements
            
        Returns:
            List of questions with options
        """
        if current_slots is None:
            current_slots = {}
            
        products_summary = "\n".join([
            f"- {str(p.get('brand', '')).title()} {str(p.get('model', '')).title()} - {p.get('price', '')}$"
            for p in products[:3]
        ])
        
        prompt = ARABIC_PROMPTS["clarification_questions"].format(
            num_products=len(products),
            current_slots=json.dumps(current_slots, ensure_ascii=False),
            retrieved_products=products_summary
        )
        
        try:
            if self.openai_client:
                response = self.openai_client.chat.completions.create(
                    model=MODEL_CONFIG["openai_model"],
                    messages=[
                        {"role": "system", "content": "أنت خبير في إنشاء أسئلة توضيحية للعملاء"},
                        {"role": "user", "content": prompt}
                    ],
                    max_tokens=MODEL_CONFIG["max_tokens"],
                    temperature=MODEL_CONFIG["temperature"]
                )
                
                content = response.choices[0].message.content.strip()
                return self._parse_json_response(content)
            
            else:
                return self._generate_default_questions(products)
                
        except Exception as e:
            logger.error(f"Error generating questions: {e}")
            return self._generate_default_questions(products)
    
    def plan_dialogue_action(self, slots: Dict, num_products: int, user_message: str = "") -> Dict[str, str]:
        """
        Determine next dialogue action
        
        Args:
            slots: Current slot values
            num_products: Number of matching products
            user_message: Current user message for context
            
        Returns:
            Action plan with reasoning
        """
        prompt = ARABIC_PROMPTS["action_selection"].format(
            slots=json.dumps(slots, ensure_ascii=False),
            num_products=num_products
        )
        
        # Add user message context if provided
        if user_message:
            prompt += f"\n\nرسالة العميل الحالية: \"{user_message}\""
        
        try:
            if self.openai_client:
                response = self.openai_client.chat.completions.create(
                    model=MODEL_CONFIG["openai_model"],
                    messages=[
                        {"role": "system", "content": "أنت خبير في إدارة المحادثات التجارية"},
                        {"role": "user", "content": prompt}
                    ],
                    max_tokens=MODEL_CONFIG["max_tokens"],
                    temperature=MODEL_CONFIG["temperature"]
                )
                
                content = response.choices[0].message.content.strip()
                return self._parse_json_response(content)
            
            else:
                # Use enhanced planning with default persona/state for basic mode
                default_persona = {"communication_style": "neutral", "urgency_level": "medium", "price_sensitivity": "medium"}
                default_state = {"current_strategy": "information_gathering"}
                return self._enhanced_rule_based_action_planning(slots, num_products, user_message, default_persona, default_state)
                
        except Exception as e:
            logger.error(f"Error in action planning: {e}")
            default_persona = {"communication_style": "neutral", "urgency_level": "medium", "price_sensitivity": "medium"}
            default_state = {"current_strategy": "information_gathering"}
            return self._enhanced_rule_based_action_planning(slots, num_products, user_message, default_persona, default_state)
    
    def generate_response(self, action: str, context: Dict) -> str:
        """
        Generate Arabic response based on action and context
        
        Args:
            action: Selected action
            context: Context data for response
            
        Returns:
            Arabic response text
        """
        prompt = ARABIC_PROMPTS["response_generation"].format(
            selected_action=action,
            context=json.dumps(context, ensure_ascii=False)
        )
        
        try:
            if self.openai_client:
                response = self.openai_client.chat.completions.create(
                    model=MODEL_CONFIG["openai_model"],
                    messages=[
                        {"role": "system", "content": "أنت وكيل مبيعات محترف يتحدث باللغة العربية"},
                        {"role": "user", "content": prompt}
                    ],
                    max_tokens=MODEL_CONFIG["max_tokens"],
                    temperature=MODEL_CONFIG["temperature"]
                )
                
                return response.choices[0].message.content.strip()
            
            else:
                return self._generate_template_response(action, context)
                
        except Exception as e:
            logger.error(f"Error generating response: {e}")
            return self._generate_template_response(action, context)
    
    def resolve_image_conflict(self, buyer_message: str, text_values: Dict[str, str],
                               image_values: Dict[str, str]) -> str:
        """Decide from the buyer's message whether the photo or the earlier text wins.

        Returns "image", "text" or "unclear" (the message does not settle it).
        """
        prompt = f"""أرسل العميل صورة هاتف تختلف مواصفاتها عما كتبه سابقاً.
ما كتبه العميل: {json.dumps(text_values, ensure_ascii=False)}
ما تظهره الصورة: {json.dumps(image_values, ensure_ascii=False)}
رسالة العميل الأخيرة: "{buyer_message}"
هل تطلب هذه الرسالة اعتماد ما في الصورة، أم اعتماد ما كتبه سابقاً، أم أنها لا تحسم ذلك؟
أجب بكلمة واحدة فقط: image أو text أو unclear"""
        if not self.openai_client:
            return "unclear"
        try:
            r = self.openai_client.chat.completions.create(
                model=MODEL_CONFIG["openai_model"], temperature=0, max_tokens=5,
                messages=[{"role": "user", "content": prompt}])
            answer = r.choices[0].message.content.strip().lower()
            return answer if answer in ("image", "text") else "unclear"
        except Exception as e:  # noqa: BLE001
            logger.error(f"Error resolving image conflict: {e}")
            return "unclear"

    def _parse_json_response(self, content: str) -> Dict[str, Any]:
        """Parse JSON from LLM response"""
        try:
            # Extract JSON from response
            json_match = re.search(r'\{.*\}', content, re.DOTALL)
            if json_match:
                json_str = json_match.group()
                return json.loads(json_str)
            else:
                logger.warning(f"No JSON found in response: {content}")
                return {}
        except json.JSONDecodeError as e:
            logger.error(f"Error parsing JSON: {e}")
            return {}
    
    def _parse_arabic_price(self, price_text: str) -> Optional[float]:
        """
        Parse Arabic price expressions into numerical values
        
        Args:
            price_text: Arabic price expression like "أقل من 500 دولار"
            
        Returns:
            Numerical price value or None
        """
        if not price_text:
            return None
            
        # Remove common Arabic words and keep numbers
        price_text = price_text.replace("دولار", "").replace("$", "")
        price_text = price_text.replace("أقل من", "").replace("أكثر من", "")
        price_text = price_text.replace("حوالي", "").replace("تقريباً", "")
        price_text = price_text.strip()
        
        # Extract numbers using regex
        numbers = re.findall(r'\d+(?:\.\d+)?', price_text)
        
        if numbers:
            try:
                return float(numbers[0])
            except ValueError:
                return None
        
        return None

    def _translate_filters(self, filters: Dict[str, str]) -> Dict[str, Any]:
        """
        Translate Arabic filter values to English equivalents
        
        Args:
            filters: Dictionary with Arabic filter values
            
        Returns:
            Dictionary with translated filter values
        """
        from config.settings import FILTER_CONFIG
        
        translated = {}
        
        for key, value in filters.items():
            if not value or value.strip() == "":
                continue
                
            if key == "Brand":
                # Translate Arabic brand names to English
                translated[key] = self._lookup(value, FILTER_CONFIG["brand_mapping"])

            elif key == "Colour":
                # Translate Arabic color names to English
                translated[key] = self._lookup(value, FILTER_CONFIG["color_mapping"])
                
            elif key == "Price":
                # Parse Arabic price expressions
                # Keep the operator: "أكثر من 500" is a floor, not a budget
                from src.data_manager import ProductDataManager
                parsed_price = ProductDataManager._price_constraint(value)
                if parsed_price:
                    translated[key] = parsed_price
                    
            else:
                # Keep other values as is
                translated[key] = value
        
        return translated

    # Feminine and accusative forms of colour adjectives, as the intent agent keeps them
    # ("سوداء", "رمادياً", "ذهبية"), mapped to the forms in the colour table
    _COLOUR_FORMS = {"سوداء": "أسود", "بيضاء": "أبيض", "زرقاء": "أزرق", "حمراء": "أحمر",
                     "خضراء": "أخضر", "صفراء": "أصفر"}

    @classmethod
    def _lookup(cls, value: str, table: Dict[str, str]) -> str:
        """Map an Arabic brand or colour to the catalogue's English name.

        Before, only an exact key matched, so values kept as written ("الأسود", "باللون الأسود",
        "سوداء", "رمادياً") reached the matcher in Arabic and never matched the catalogue.
        """
        v = str(value).strip()
        if v in table:
            return table[v]
        if v.lower() in {e.lower() for e in table.values()}:
            return v.lower()
        words = re.sub(r"[^\w\s]", " ", v).split()
        for w in words:
            for cand in (w, w[2:] if w.startswith("ال") else w, w[1:] if w.startswith("ب") else w):
                cand = cls._COLOUR_FORMS.get(cand, cand)
                for form in (cand, re.sub(r"(اً|ا|ة|ه)$", "", cand)):
                    if form in table:
                        return table[form]
        for k, e in table.items():  # multi-word names ("زد تي إي") or names inside a phrase
            if k in v:
                return e
        return v

    def _rule_based_intent_extraction(self, message: str) -> Dict[str, Any]:
        intent = {
            "Brand": "",
            "Colour": "",
            "Price": "",
            "RAM": "",
            "Camera": "",
            "device_type": ""  # Added device type field
        }
        
        # DEVICE TYPE DETECTION (phones, laptops, cameras only)
        phone_keywords = ["هاتف", "smartphone", "mobile", "موبايل", "جوال", "فون"]
        laptop_keywords = ["كمبيوتر محمول", "laptop", "لابتوب", "كمبيوتر", "computer", "لاب توب"]
        camera_keywords = ["كاميرا", "camera"]
        unsupported_keywords = ["tablet", "تابلت", "watch", "ساعة", "headphones", "سماعات", "earbuds"]
        
        message_lower = message.lower()
        
        # Check for unsupported device types first
        for keyword in unsupported_keywords:
            if keyword in message_lower:
                intent["device_type"] = "unsupported"
                logger.info(f"Detected unsupported device type: {keyword}")
                return intent
        
        # Check for supported device types
        for keyword in laptop_keywords:
            if keyword in message_lower:
                intent["device_type"] = "laptop"
                logger.info(f"Detected device type: laptop (keyword: {keyword})")
                break
        
        if not intent["device_type"]:
            for keyword in camera_keywords:
                if keyword in message_lower:
                    intent["device_type"] = "camera"
                    logger.info(f"Detected device type: camera (keyword: {keyword})")
                    break
        
        if not intent["device_type"]:
            for keyword in phone_keywords:
                if keyword in message_lower:
                    intent["device_type"] = "phone"
                    logger.info(f"Detected device type: phone (keyword: {keyword})")
                    break
        
        # Default to phone if no device type detected (backward compatibility)
        if not intent["device_type"]:
            intent["device_type"] = "phone"
            logger.info("No device type detected, defaulting to: phone")
        
        # Enhanced brand detection with more brands from the data
        brands = [
            "samsung", "apple", "iphone", "xiaomi", "huawei", "oneplus", "acer",
            "oppo", "vivo", "lg", "htc", "sony", "motorola", "nokia", "lenovo",
            "asus", "blackberry", "honor", "realme", "redmi", "hp", "dell", 
            "nikon", "canon", "google", "panasonic"
        ]
        
        # Arabic brand names mapping
        arabic_brands = {
            "سامسونغ": "samsung",
            "سامسونج": "samsung", 
            "آيفون": "apple",
            "أيفون": "apple",
            "آبل": "apple",
            "شاومي": "xiaomi",
            "هواوي": "huawei",
            "أوبو": "oppo",
            "فيفو": "vivo",
            "نوكيا": "nokia"
        }
        # Also use every Arabic brand name in the shared brand mapping (before, brands such as
        # ميزو or لينوفو were known to the filters but not to this extractor)
        for ar_brand, en_brand in FILTER_CONFIG.get("brand_mapping", {}).items():
            arabic_brands.setdefault(ar_brand, en_brand)
        
        # Check Arabic brand names first
        for ar_brand, en_brand in arabic_brands.items():
            if ar_brand in message:
                intent["Brand"] = en_brand
                logger.info(f"Matched Arabic brand: {ar_brand} -> {en_brand}")
                break
        
        # Check English brand names if no Arabic match
        if not intent["Brand"]:
            for brand in brands:
                if brand.lower() in message.lower():
                    intent["Brand"] = brand.title()
                    break
        
        # Enhanced price detection with Arabic currency terms
        price_patterns = [
            r'(\d+)\s*(?:دولار|ريال|جنيه|درهم)',
            r'(\d+)\s*(?:dollar|usd|\$)',
            r'\$\s*(\d+)',
            r'بسعر\s*(\d+)',
            r'أقل من\s*(\d+)',
            r'تحت\s*(\d+)'
        ]
        
        for pattern in price_patterns:
            price_match = re.search(pattern, message, re.IGNORECASE)
            if price_match:
                intent["Price"] = price_match.group(1)
                logger.info(f"Matched price pattern: {pattern} -> {price_match.group(1)}")
                break
        
        # Enhanced color detection (Arabic)
        colors = {
            "أسود": "black", "أبيض": "white", "أزرق": "blue",
            "أحمر": "red", "ذهبي": "gold", "أخضر": "green",
            "فضي": "silver", "وردي": "pink", "بنفسجي": "purple",
            "برتقالي": "orange", "أصفر": "yellow", "رمادي": "grey"
        }
        for ar_color, en_color in colors.items():
            if ar_color in message:
                intent["Colour"] = en_color
                break
        
        # Check English colors too
        english_colors = ["black", "white", "blue", "red", "gold", "green", "silver"]
        for color in english_colors:
            if color.lower() in message.lower():
                intent["Colour"] = color
                break
        
        # RAM detection
        ram_match = re.search(r'(\d+)\s*(?:جيجا|gb|جيجابايت)', message, re.IGNORECASE)
        if ram_match:
            intent["RAM"] = ram_match.group(1)
        
        return intent
    
    def _rule_based_slot_extraction(self, message: str) -> Dict[str, str]:
        """Fallback rule-based slot extraction"""
        return self._rule_based_intent_extraction(message)
    
    def _generate_default_questions(self, products: List[Dict]) -> List[Dict]:
        """Generate default clarifying questions"""
        return [
            {
                "question": "ما هو السعر المناسب لك؟",
                "options": ["أقل من 200$", "200-500$", "500-800$", "أكثر من 800$"]
            },
            {
                "question": "ما هي العلامة التجارية المفضلة؟",
                "options": ["Samsung", "Apple", "Xiaomi", "Huawei", "أي علامة"]
            },
            {
                "question": "ما هو اللون المطلوب؟",
                "options": ["أسود", "أبيض", "أزرق", "ذهبي", "أي لون"]
            }
        ]
    
    def _rule_based_action_planning(self, slots: Dict, num_products: int, user_message: str = "") -> Dict[str, str]:
        """Fallback rule-based action planning"""
        
        # Check for purchase intent keywords in user message
        purchase_keywords = ["الخيار الأول", "مناسب", "أريد هذا", "كيف يمكنني الحصول", "شراء", "اختار", "موافق"]
        
        if user_message and any(keyword in user_message for keyword in purchase_keywords):
            return {"action": "عرض المنتج", "سبب": "العميل أظهر اهتماماً بشراء منتج معين"}
        
        if num_products == 0:
            return {"action": "طرح سؤال توضيحي", "سبب": "لا توجد منتجات مطابقة"}
        elif num_products == 1:
            return {"action": "عرض المنتج", "سبب": "منتج واحد مطابق"}
        elif num_products <= 3:
            return {"action": "عرض المنتج", "سبب": "عدد قليل من المنتجات، يمكن عرضها للاختيار"}
        elif num_products <= 10:
            return {"action": "طرح سؤال توضيحي", "سبب": "عدة خيارات متاحة، يحتاج توضيح المتطلبات"}
        else:
            return {"action": "طرح سؤال توضيحي", "سبب": "عدد كبير من المنتجات المطابقة"}
    
    def _generate_template_response(self, action: str, context: Dict) -> str:
        """Generate template-based response"""
        templates = {
            "عرض المنتج": "بناءً على طلبك، إليك المنتجات المناسبة: {products}",
            "طرح سؤال توضيحي": "لمساعدتك بشكل أفضل، هل يمكنك توضيح متطلباتك أكثر؟",
            "الإقناع": "أعتقد أن هذا المنتج مناسب لك.",
            "الترحيب": "أهلاً بك! أنا هنا لمساعدتك في العثور على الهاتف المناسب."
        }
        
        template = templates.get(action, "كيف يمكنني مساعدتك؟")
        
        # Safe formatting - only use available context keys
        try:
            # Get all placeholders in template
            import re
            placeholders = re.findall(r'\{(\w+)\}', template)
            
            # Create safe context with only available keys
            safe_context = {}
            for placeholder in placeholders:
                if placeholder in context:
                    safe_context[placeholder] = context[placeholder]
                else:
                    safe_context[placeholder] = ""
            
            return template.format(**safe_context)
        except Exception:
            # If formatting fails, return basic template
            return templates.get(action, "كيف يمكنني مساعدتك؟").split('{')[0]
    
    def _enhanced_rule_based_action_planning(self, slots: Dict, num_products: int, 
                                           user_message: str, buyer_persona: Dict, 
                                           seller_state: Dict) -> Dict[str, Any]:
        """Enhanced rule-based action planning with full context awareness"""
        
        # Clean user message for analysis
        user_message = user_message.lower() if user_message else ""
        
        # === Priority Rule 1: Purchase Intent Detection ===
        # Strong purchase intent (specific phrases)
        strong_purchase_keywords = ["أشتري", "هاخد", "هاشتري", "إزاي أدفع", "طريقة الدفع", 
                                  "تمام هاخد", "موافق عليه", "أقرر أشتري"]
        # Weaker purchase intent (need context)  
        weak_purchase_keywords = ["أقرر", "موافق", "هذا مناسب", "أريد هذا", "كيف يمكنني الحصول", 
                                "شراء", "اختار", "الخيار الأول", "أوافق", "نعم هذا جيد", "تمام"]
        
        # Check strong indicators first
        if any(keyword in user_message for keyword in strong_purchase_keywords):
            return {
                "action": "إنهاء المحادثة", 
                "سبب": "العميل أظهر نية شراء واضحة", 
                "strategy": "إتمام البيع"
            }
        
        # Check weaker indicators only if there are already products/context
        if (any(keyword in user_message for keyword in weak_purchase_keywords) and 
            slots and len(slots) >= 1 and num_products > 0):
            return {
                "action": "إنهاء المحادثة", 
                "سبب": "العميل أظهر نية شراء واضحة", 
                "strategy": "إتمام البيع"
            }
        
        # === Priority Rule 2: Price Negotiation Detection ===
        price_keywords = ["غالي", "غالية", "مكلف", "مكلفة", "أرخص", "خصم", "تخفيض", "تنزيل", 
                         "أسعار عالية", "فوق الميزانية", "أقل سعر", "عرض أفضل", "تنزلوه", "ممكن تقللوه"]
        if any(keyword in user_message for keyword in price_keywords):
            return {
                "action": "التفاوض على السعر", 
                "سبب": "العميل عبر عن مخاوف السعر", 
                "strategy": "تفاوض مرن"
            }
        
        # === Priority Rule 3: Brand/Product Unavailability ===
        if num_products == 0:
            # Check if specific brand or old model mentioned
            specific_requests = ["نوكيا", "Nokia", "3310", "آيفون 4", "iPhone 4", "سامسونج نوت 7"]
            brand_mentioned = any(brand in slots.values() if isinstance(slots, dict) and slots.values() else False 
                                for brand in ["Apple", "Samsung", "Huawei", "OnePlus", "Xiaomi", "Nokia"])
            old_model_mentioned = any(model in user_message for model in specific_requests)
            
            if brand_mentioned or old_model_mentioned or (slots and len(slots) >= 2):
                return {
                    "action": "تقديم بدائل", 
                    "سبب": "المنتج المطلوب غير متوفر، يمكن اقتراح بدائل مشابهة", 
                    "strategy": "اقتراح بدائل"
                }
            else:
                return {
                    "action": "طرح سؤال توضيحي", 
                    "سبب": "لا توجد منتجات مطابقة، نحتاج توضيح المتطلبات", 
                    "strategy": "جمع معلومات"
                }
        
        # === Priority Rule 4: Persuasion Scenarios (Check before clarification) ===
        # Enhanced hesitation detection
        hesitation_keywords = ["لا أعرف", "مش متأكد", "محتار", "مش مقنع", "مش عارف", 
                              "متشابهة", "كلها زي بعض", "مفيش فرق"]
        if any(keyword in user_message for keyword in hesitation_keywords):
            # Check if it's price-related hesitation (should go to negotiation instead)
            if any(price_word in user_message for price_word in ["غالية", "غالي", "مكلفة"]):
                return {
                    "action": "الإقناع", 
                    "سبب": "العميل متردد بسبب السعر، يحتاج إقناع بالقيمة", 
                    "strategy": "إقناع بالقيمة"
                }
            else:
                return {
                    "action": "الإقناع", 
                    "سبب": "العميل يظهر تردد وحيرة، يحتاج إقناع وتوضيح المميزات", 
                    "strategy": "إقناع لطيف"
                }

        # Customer dissatisfaction/return scenarios
        dissatisfaction_keywords = ["مش راضي", "غير راضي", "مشكلة", "عايز أرجع", "إرجاع"]
        if any(keyword in user_message for keyword in dissatisfaction_keywords):
            return {
                "action": "الإقناع", 
                "سبب": "العميل غير راضي، يحتاج إقناع للاستبقاء", 
                "strategy": "إقناع واستبقاء"
            }
        
        # Single feature focus (tunnel vision) - persuasion needed
        single_feature_indicators = ["فقط", "بس", "ما عدا كذا مش مهم", "الأهم"]
        if any(indicator in user_message for indicator in single_feature_indicators) and len(slots) == 1:
            return {
                "action": "الإقناع", 
                "سبب": "العميل يركز على ميزة واحدة، يحتاج إقناع بالنظرة الشاملة", 
                "strategy": "إقناع شامل"
            }
        
        # Unrealistic expectations (detected through persona and context)
        if (buyer_persona.get("price_sensitivity") == "high" and 
            num_products < 3 and 
            "price" in str(slots).lower()):
            return {
                "action": "الإقناع", 
                "سبب": "توقعات سعرية غير واقعية، نحتاج إقناع بالبدائل المتاحة", 
                "strategy": "إقناع بالقيمة"
            }

        # === Priority Rule 5: Clarification Scenarios ===
        # Empty or minimal requirements
        if not slots or len(slots) < 2:
            return {
                "action": "طرح سؤال توضيحي", 
                "سبب": "متطلبات العميل غير واضحة أو ناقصة", 
                "strategy": "جمع معلومات"
            }
        
        # Too many products - need refinement
        if num_products > 20:
            return {
                "action": "طرح سؤال توضيحي", 
                "سبب": "عدد كبير من المنتجات المطابقة، نحتاج تضييق الخيارات", 
                "strategy": "تضييق الاختيارات"
            }
        
        # Conflicting requirements detection
        conflicting_signals = ["رخيص" in user_message and "متقدم" in user_message,
                              "بسيط" in user_message and "مميزات كثيرة" in user_message,
                              "صغير" in user_message and "شاشة كبيرة" in user_message]
        if any(conflicting_signals):
            return {
                "action": "طرح سؤال توضيحي", 
                "سبب": "متطلبات متناقضة تحتاج توضيح", 
                "strategy": "حل التناقضات"
            }
        
        # === Default Rule: Product Showing ===
        if 1 <= num_products <= 10:
            return {
                "action": "عرض المنتج", 
                "سبب": f"توجد {num_products} منتجات مطابقة للمتطلبات", 
                "strategy": "عرض مباشر"
            }
        elif num_products > 10:
            return {
                "action": "عرض المنتج", 
                "سبب": f"توجد {num_products} منتجات، سيتم عرض الأفضل", 
                "strategy": "عرض مختار"
            }
        
        # Fallback
        return {
            "action": "طرح سؤال توضيحي", 
            "سبب": "حالة غير محددة، نحتاج مزيد من المعلومات", 
            "strategy": "جمع معلومات"
        }
