"""
Formal action space of the Dialogue Planning Agent: six actions, each with a precondition on the
conversation state. The planner's LLM proposes an action; an action whose precondition fails is
replaced by the highest-priority action that is allowed (select_action).
"""

from enum import Enum
from dataclasses import dataclass
from typing import Dict, List, Optional, Any


class ActionType(Enum):
    """
    Six actions for e-commerce negotiation:
    
    Flow 1 (Match Found):
    1. SHOW_PRODUCTS → 2. MAKE_OFFER → 3a. CLOSE_DEAL (accept)
                                      → 3b. COUNTER_OFFER (reject) → 4a. CLOSE_DEAL / 4b. TERMINATE
    
    Flow 2 (No Match):
    1. ASK_CLARIFY → Check again → Match: goto Flow 1 / No Match: TERMINATE
    """
    SHOW_PRODUCTS = "SHOW_PRODUCTS"     # Show matching products (ONCE - first turn)
    MAKE_OFFER = "MAKE_OFFER"           # Answer question + make detailed offer
    COUNTER_OFFER = "COUNTER_OFFER"     # Better offer after rejection (ONCE)
    ASK_CLARIFY = "ASK_CLARIFY"         # Ask clarification (ONCE - no match)
    CLOSE_DEAL = "CLOSE_DEAL"           # Finalize sale (explicit acceptance)
    TERMINATE = "TERMINATE"             # End conversation (rejection/no match)
    
    def to_arabic(self) -> str:
        """Convert to Arabic for display"""
        return ARABIC_NAMES[self]
    
    @classmethod
    def from_arabic(cls, arabic: str) -> 'ActionType':
        """Convert from Arabic"""
        return ARABIC_TO_ACTION.get(arabic, cls.ASK_CLARIFY)


# Arabic translations
ARABIC_NAMES = {
    ActionType.SHOW_PRODUCTS: "عرض المنتجات",
    ActionType.MAKE_OFFER: "تقديم عرض",
    ActionType.COUNTER_OFFER: "عرض مضاد",
    ActionType.ASK_CLARIFY: "طلب التوضيح",
    ActionType.CLOSE_DEAL: "إتمام الصفقة",
    ActionType.TERMINATE: "إنهاء المحادثة"
}

ARABIC_TO_ACTION = {v: k for k, v in ARABIC_NAMES.items()}


@dataclass
class ConversationContext:
    """Context needed for action selection"""
    slots_count: int = 0                    # Number of filled requirement slots
    products_count: int = 0                 # Number of matching products
    products_shown: bool = False            # Whether products already shown
    clarification_count: int = 0            # Times asked for clarification
    counter_offer_made: bool = False        # Whether counter-offer already made
    buyer_accepted: bool = False            # Whether buyer explicitly accepted
    buyer_rejected: bool = False            # Whether buyer rejected offer


def can_execute(action: ActionType, context: ConversationContext) -> bool:
    """
    Check if action can be executed given current conversation state.
    Simple, clear preconditions - no complex logic.
    """
    
    if action == ActionType.SHOW_PRODUCTS:
        # Only first turn when products available and not shown yet. With more than 20 matches
        # the seller first asks to narrow down; once it has asked, it shows the top-ranked ones
        # (before, that case had no valid action left and the conversation was terminated)
        return (
            context.slots_count >= 1 and
            context.products_count > 0 and
            (context.products_count <= 20 or context.clarification_count > 0) and
            not context.products_shown
        )
    
    elif action == ActionType.MAKE_OFFER:
        # After showing products - answers questions and makes offer
        return (
            context.products_shown and
            context.products_count > 0 and
            not context.buyer_accepted
        )
    
    elif action == ActionType.COUNTER_OFFER:
        # Only ONCE after buyer rejects initial offer
        return (
            context.products_shown and
            context.products_count > 0 and
            context.buyer_rejected and
            not context.counter_offer_made
        )
    
    elif action == ActionType.ASK_CLARIFY:
        # Only ONCE when no products match, requirements are too vague, or too many
        # products match to show (ask to narrow down instead of ending the conversation)
        return (
            context.clarification_count == 0 and
            (context.products_count == 0 or context.slots_count == 0 or
             (context.products_count > 20 and not context.products_shown))
        )
    
    elif action == ActionType.CLOSE_DEAL:
        # Only when buyer explicitly accepts
        return (
            context.products_shown and
            context.buyer_accepted
        )
    
    elif action == ActionType.TERMINATE:
        # Can always terminate (fallback)
        return True
    
    return False


def select_action(context: ConversationContext) -> ActionType:
    """
    Select best action based on conversation state.
    Priority order ensures correct flow.
    """
    
    # Priority 1: Close deal if buyer accepted
    if can_execute(ActionType.CLOSE_DEAL, context):
        return ActionType.CLOSE_DEAL
    
    # Priority 2: Show products on first turn
    if can_execute(ActionType.SHOW_PRODUCTS, context):
        return ActionType.SHOW_PRODUCTS
    
    # Priority 3: Counter-offer if buyer rejected
    if can_execute(ActionType.COUNTER_OFFER, context):
        return ActionType.COUNTER_OFFER
    
    # Priority 4: Make offer after showing products
    if can_execute(ActionType.MAKE_OFFER, context):
        return ActionType.MAKE_OFFER
    
    # Priority 5: Ask clarification if no products
    if can_execute(ActionType.ASK_CLARIFY, context):
        return ActionType.ASK_CLARIFY
    
    # Priority 6: Terminate if nothing else works
    return ActionType.TERMINATE


def detect_buyer_intent(message: str) -> tuple[bool, bool]:
    """
    Detect if buyer accepted or rejected offer.
    Uses strict keywords extracted from ppd_ready.csv dataset.
    
    Returns:
        (accepted, rejected) tuple
    """
    message_lower = message.lower()
    
    # Question indicators - if present, NOT acceptance
    question_indicators = ["هل", "ماذا", "كيف", "لماذا", "?", "what", "how", "why", "do you have"]
    is_question = any(indicator in message_lower for indicator in question_indicators)
    
    # Strict acceptance keywords from dataset - require explicit purchase intent
    accept_keywords = [
        # Arabic explicit purchase/booking
        "أود شراء", "أود أن شراءه", "يرجى حجز", "احجز", "احجز لي", "احجز كلا",
        "الرجاء حجز", "سوف آخذ", "سأشتري", "هاخد", "هاخذ",
        # Arabic agreement after offer
        "بخير", "تمام", "عظيم", "نعم", "موافق", "أوافق", "أنا أثق بك",
        # English equivalents
        "i would like to buy", "please book", "book it", "book one", "book both",
        "fine!", "great.", "yeah!", "okay then", "i'll take",
        # English equivalents of the Arabic keywords above (E5b)
        "i will take", "i'll buy", "i will buy", "please reserve", "reserve it", "agreed", "i agree",
        "i trust you", "yes"
    ]
    
    words = set(message_lower.replace("،", " ").replace(",", " ").replace("؟", " ").replace("?", " ")
                .replace(".", " ").replace("!", " ").split())

    # Check for acceptance keywords ("yes" only as a word: not "eyes", "yesterday")
    accepted = False
    if not is_question:  # Don't accept if it's a question
        accepted = any((kw in words) if kw == "yes" else (kw in message_lower) for kw in accept_keywords)
    
    # Rejection keywords
    reject_keywords = ["غالي", "غالية", "مكلف", "لا يعجبني", "لا أريد", "رفض", "لا", "expensive", "too much",
                       # English equivalents (E5b)
                       "costly", "i don't like", "i don't want", "refuse", "no",
                       # a request for a discount or a lower price is an objection to the offered price
                       "خصم", "تخفيض", "سعر أقل", "سعر أفضل", "أرخص",
                       "discount", "lower price", "better price", "cheaper"]
    # "لا" and "no" must be words on their own: as substrings they match ألا، إلا، سلام, "know", "not" ...
    rejected = any((kw in words) if kw in ("لا", "no") else (kw in message_lower) for kw in reject_keywords) and not accepted
    
    return accepted, rejected


# Backward compatibility - map old functions to new ones
def validate_action(action: ActionType, context_dict: Dict[str, Any]) -> bool:
    """Legacy function - converts dict to ConversationContext"""
    ctx = ConversationContext(
        slots_count=context_dict.get('filled_slots_count', 0),
        products_count=context_dict.get('products_count', 0),
        products_shown=context_dict.get('products_shown', False),
        clarification_count=context_dict.get('clarification_count', 0),
        counter_offer_made=context_dict.get('counter_offer_made', False),
        buyer_accepted=context_dict.get('buyer_accepted', False),
        buyer_rejected=context_dict.get('buyer_rejected', False)
    )
    return can_execute(action, ctx)


def select_best_action(context_dict: Dict[str, Any], candidate_actions=None) -> ActionType:
    """Legacy function - converts dict to ConversationContext"""
    ctx = ConversationContext(
        slots_count=context_dict.get('filled_slots_count', 0),
        products_count=context_dict.get('products_count', 0),
        products_shown=context_dict.get('products_shown', False),
        clarification_count=context_dict.get('clarification_count', 0),
        counter_offer_made=context_dict.get('counter_offer_made', False),
        buyer_accepted=context_dict.get('buyer_accepted', False),
        buyer_rejected=context_dict.get('buyer_rejected', False)
    )
    return select_action(ctx)
