"""
Arabic NLP Manager
Handles Arabic text processing and LLM interactions
"""

import json
import re
import logging
from typing import Dict, Any, List, Optional
from openai import OpenAI

from config.settings import MODEL_CONFIG, OPENAI_API_KEY, FILTER_CONFIG
from src import prompts

logger = logging.getLogger(__name__)


class ArabicNLPManager:
    """Manages Arabic natural language processing operations"""
    
    def __init__(self):
        self.openai_client = None
        self.setup_models()
    
    def setup_models(self):
        """Initialize language models"""
        try:
            # Setup OpenAI client if API key is available
            if OPENAI_API_KEY:
                self.openai_client = OpenAI(api_key=OPENAI_API_KEY)
                logger.info(f"OpenAI client initialised ({MODEL_CONFIG['openai_model']})")
            else:
                logger.warning("OpenAI API key not found")
            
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
        prompt = (prompt_template or prompts.prompt("intent_extraction")).format(buyer_message=buyer_message)
        
        try:
            if self.openai_client:
                response = self.openai_client.chat.completions.create(
                    model=MODEL_CONFIG["openai_model"],
                    messages=[
                        {"role": "system", "content": system_message or prompts.prompt("intent_system")},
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
        """Rule-based slot extraction (regular expressions and keyword tables). Runs every turn next to
        the LLM intent; the Persona Tracker uses its values only for slots the LLM left empty."""
        return self._rule_based_slot_extraction(buyer_message)

    def resolve_image_conflict(self, buyer_message: str, text_values: Dict[str, str],
                               image_values: Dict[str, str]) -> str:
        """Decide from the buyer's message whether the photo or the earlier text wins.

        Returns "image", "text" or "unclear" (the message does not settle it).
        """
        device = (text_values or {}).get("device_type") or "phone"
        prompt = prompts.render(
            "image_conflict", device_label_one=prompts.text("device_label_one").get(device, ""),
            text_values=json.dumps(text_values, ensure_ascii=False),
            image_values=json.dumps(image_values, ensure_ascii=False), buyer_message=buyer_message)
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
        # Alef and ya/alef-maqsura spellings vary ("آسوس" / "أسوس", "آيسر" / "أيسر")
        normalised = {_norm_ar(k): e for k, e in table.items()}
        if _norm_ar(v) in normalised:
            return normalised[_norm_ar(v)]
        if v.lower() in {e.lower() for e in table.values()}:
            return v.lower()
        words = re.sub(r"[^\w\s]", " ", v).split()
        for w in words:
            for cand in (w, w[2:] if w.startswith("ال") else w, w[1:] if w.startswith("ب") else w):
                cand = cls._COLOUR_FORMS.get(cand, cand)
                for form in (cand, re.sub(r"(اً|ا|ة|ه)$", "", cand)):
                    if form in table:
                        return table[form]
        for w in words:
            for cand in (w, w[2:] if w.startswith("ال") else w, w[1:] if w.startswith("ب") else w):
                if _norm_ar(cand) in normalised:
                    return normalised[_norm_ar(cand)]
        for k, e in table.items():  # multi-word names ("زد تي إي") or names inside a phrase
            if k in v or _norm_ar(k) in _norm_ar(v):
                return e
        return v

    # Arabic clitics that attach to a word ("بالأسود", "والأبيض", "لسامسونج")
    _PREFIXES = ("وبال", "بال", "وال", "لل", "ال", "ب", "و", "ل")

    @classmethod
    def _word_forms(cls, message: str) -> set:
        """Every word of the message, with and without a leading clitic, plus multi-word spans,
        so table entries match whole words only ("فضي" must not match inside "تفضيل")."""
        words = re.sub(r"[^\w\s]", " ", message.lower()).split()
        forms = set()
        for w in words:
            forms.add(w)
            for p in cls._PREFIXES:
                if w.startswith(p) and len(w) > len(p) + 1:
                    forms.add(w[len(p):])
        for n in (2, 3):  # multi-word names ("ون بلس", "زد تي إي", "كمبيوتر محمول")
            forms.update(" ".join(words[k:k + n]) for k in range(len(words) - n + 1))
        return forms

    def _rule_based_intent_extraction(self, message: str) -> Dict[str, Any]:
        """Backup extractor (keyword tables and regular expressions), whole-word matching only."""
        intent = {"Brand": "", "Colour": "", "Price": "", "RAM": "", "Camera": "", "device_type": ""}
        forms = self._word_forms(message)

        # Device type: unsupported first, then laptop, phone, camera ("هاتف بكاميرا 13" is a phone)
        device_keywords = [
            ("unsupported", ["tablet", "تابلت", "ايباد", "آيباد", "smartwatch", "ساعة ذكية", "headphones", "سماعات",
                             "سماعة", "earbuds", "تلفزيون", "تلفاز", "شاشة تلفزيون", "tv", "television", "طابعة",
                             "printer", "بلايستيشن", "اكس بوكس", "جهاز ألعاب", "console", "عدسة", "lens"]),
            ("laptop", ["كمبيوتر محمول", "laptop", "لابتوب", "لاب توب", "كمبيوتر", "computer", "notebook"]),
            ("phone", ["هاتف", "smartphone", "phone", "mobile", "موبايل", "جوال", "فون"]),
            ("camera", ["كاميرا", "camera"]),
        ]
        for device, keywords in device_keywords:
            if any(k in forms for k in keywords):
                intent["device_type"] = device
                break
        if intent["device_type"] == "unsupported":
            return intent
        if not intent["device_type"]:
            intent["device_type"] = "phone"  # the default device type

        # Brand: Arabic names from the shared table, then English catalogue brands
        arabic_brands = {"أيفون": "apple", "ايفون": "apple"}
        arabic_brands.update(FILTER_CONFIG.get("brand_mapping", {}))
        norm_forms = {_norm_ar(f) for f in forms}
        for ar_brand, en_brand in arabic_brands.items():
            if ar_brand in forms or _norm_ar(ar_brand) in norm_forms:
                intent["Brand"] = en_brand
                break
        if not intent["Brand"]:
            for brand in ["samsung", "apple", "iphone", "xiaomi", "huawei", "oneplus", "acer", "oppo", "vivo", "lg",
                          "htc", "sony", "motorola", "nokia", "lenovo", "asus", "blackberry", "honor", "realme",
                          "redmi", "hp", "dell", "nikon", "canon", "google", "panasonic"]:
                if brand in forms:
                    intent["Brand"] = "apple" if brand == "iphone" else brand
                    break

        # Price
        price_patterns = [
            r'(\d+)\s*(?:دولار|ريال|جنيه|درهم)',
            r'(\d+)\s*(?:dollar|usd|\$)',
            r'\$\s*(\d+)',
            r'بسعر\s*(\d+)',
            r'أقل من\s*(\d+)',
            r'تحت\s*(\d+)',
        ]
        text = message.translate(str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789"))
        for pattern in price_patterns:
            price_match = re.search(pattern, text, re.IGNORECASE)
            if price_match:
                intent["Price"] = price_match.group(1)
                break

        # Colour (Arabic masculine and feminine forms, then English)
        colors = {
            "أسود": "black", "سوداء": "black", "أبيض": "white", "بيضاء": "white", "أزرق": "blue", "زرقاء": "blue",
            "أحمر": "red", "حمراء": "red", "ذهبي": "gold", "ذهبية": "gold", "أخضر": "green", "خضراء": "green",
            "فضي": "silver", "فضية": "silver", "وردي": "pink", "وردية": "pink", "بنفسجي": "purple",
            "برتقالي": "orange", "أصفر": "yellow", "صفراء": "yellow", "رمادي": "grey", "رمادية": "grey",
        }
        for word, en_color in list(colors.items()) + [(c, c) for c in ("black", "white", "blue", "red", "gold",
                                                                         "green", "silver", "pink", "grey", "gray")]:
            if word in forms:
                intent["Colour"] = en_color
                break

        # RAM
        ram_match = re.search(r'(\d+)\s*(?:جيجا|gb|جيجابايت)', text, re.IGNORECASE)
        if ram_match:
            intent["RAM"] = ram_match.group(1)

        return intent

    def _rule_based_slot_extraction(self, message: str) -> Dict[str, str]:
        """Fallback rule-based slot extraction"""
        return self._rule_based_intent_extraction(message)


def _norm_ar(text: str) -> str:
    """Spelling-neutral form for table lookups: alef variants -> ا, ى -> ي."""
    return re.sub("[أإآٱ]", "ا", str(text)).replace("ى", "ي").lower()
