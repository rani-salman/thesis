"""
Action Space Formalization for Dialogue Planning
Defines formal action types, preconditions, and effects as described in thesis methodology
"""

from enum import Enum
from dataclasses import dataclass
from typing import Dict, List, Optional, Any


class ActionType(Enum):
    """
    Formal dialogue action space for negotiation system.
    Maps to thesis Section 3.10.3 - Action Space Formalization
    
    SELLER ACTIONS:
    - SHOW_PRODUCTS: Present products matching buyer requirements (initial)
    - MAKE_OFFER: Make detailed offer with full product specs and answer questions
    - CLOSE_DEAL: Finalize the sale when buyer accepts
    
    BUYER ACTIONS:
    - Accept offer if requirements met
    - Reject offer if requirements not met
    """
    # Main seller actions (4-action model with clear flow)
    SHOW_PRODUCTS = "SHOW_PRODUCTS"       # Show products matching requirements (ONCE)
    MAKE_OFFER = "MAKE_OFFER"             # Answer question + make detailed offer
    COUNTER_OFFER = "COUNTER_OFFER"       # Make better offer after rejection (ONCE)
    ASK_CLARIFY = "ASK_CLARIFY"           # Ask for clarification (ONCE)
    CLOSE_DEAL = "CLOSE_DEAL"             # Close conversation after acceptance
    TERMINATE = "TERMINATE"               # End conversation (rejection or no match)
    
    # Legacy actions (for backward compatibility)
    PERSUADE = "PERSUADE"                 # Persuasive techniques
    ACCEPT_BUYER = "ACCEPT_BUYER"         # Accept buyer terms
    REJECT = "REJECT"                     # Decline request
    
    def __str__(self):
        return self.value
    
    @classmethod
    def from_arabic(cls, arabic_action: str) -> 'ActionType':
        """
        Map Arabic action names to formal ActionType enum.
        Provides backward compatibility with existing Arabic action system.
        
        Args:
            arabic_action: Arabic action string
            
        Returns:
            Corresponding ActionType enum value
        """
        mapping = {
            # Main 4 actions
            "عرض المنتجات": cls.SHOW_PRODUCTS,
            "تقديم عرض": cls.MAKE_OFFER,
            "عرض مضاد": cls.COUNTER_OFFER,
            "طلب التوضيح": cls.ASK_CLARIFY,
            "إتمام الصفقة": cls.CLOSE_DEAL,
            "إنهاء المحادثة": cls.TERMINATE,
            # Legacy mappings
            "عرض المنتج": cls.SHOW_PRODUCTS,
            "تقديم عرض مفصل": cls.MAKE_OFFER,
            "طرح سؤال توضيحي": cls.ASK_CLARIFY,
            "الإقناع": cls.MAKE_OFFER,
            "الإجابة والتوضيح": cls.MAKE_OFFER,
            "التفاوض على السعر": cls.COUNTER_OFFER,
            "تقديم بدائل": cls.COUNTER_OFFER,
            "قبول العرض": cls.CLOSE_DEAL,
            "رفض": cls.TERMINATE
        }
        return mapping.get(arabic_action, cls.ASK_CLARIFY)
    
    def to_arabic(self) -> str:
        """
        Convert ActionType to Arabic string for display/logging.
        
        Returns:
            Arabic translation of action
        """
        arabic_mapping = {
            # Main 4 actions + TERMINATE
            ActionType.SHOW_PRODUCTS: "عرض المنتجات",
            ActionType.MAKE_OFFER: "تقديم عرض",
            ActionType.COUNTER_OFFER: "عرض مضاد",
            ActionType.ASK_CLARIFY: "طلب التوضيح",
            ActionType.CLOSE_DEAL: "إتمام الصفقة",
            ActionType.TERMINATE: "إنهاء المحادثة",
            # Legacy actions
            ActionType.PERSUADE: "الإقناع",
            ActionType.ACCEPT_BUYER: "قبول العرض",
            ActionType.REJECT: "رفض"
        }
        return arabic_mapping.get(self, "إجراء غير معروف")


@dataclass
class ActionPreconditions:
    """
    Preconditions that must be satisfied before an action can be executed.
    Based on thesis Algorithm 8 - Dialogue Action Selection
    """
    min_slots_filled: int = 0               # Minimum number of slots that must be filled
    max_slots_filled: Optional[int] = None  # Maximum slots (for clarification phase)
    products_available: Optional[bool] = None  # Whether products must be available
    min_products: int = 0                   # Minimum number of products needed
    max_products: Optional[int] = None      # Maximum products (for offering)
    products_already_shown: Optional[bool] = None  # Whether products shown previously
    buyer_intent_detected: bool = False     # Whether clear buyer intent is present
    max_clarifications: int = 999           # Maximum clarification attempts (default unlimited)
    counter_offer_not_made: bool = False    # Requires counter offer not made yet
    
    def check(self, context: Dict[str, Any]) -> bool:
        """
        Check if preconditions are satisfied given current context.
        
        Args:
            context: Dictionary with conversation state
                - filled_slots_count: Number of filled slots
                - products_count: Number of matching products
                - products_shown: Whether products already shown
                - buyer_intent: Detected buyer intent
                
        Returns:
            True if all preconditions satisfied, False otherwise
        """
        filled_slots = context.get('filled_slots_count', 0)
        products_count = context.get('products_count', 0)
        products_shown = context.get('products_shown', False)
        clarification_count = context.get('clarification_count', 0)
        counter_offer_made = context.get('counter_offer_made', False)
        
        # Check slot constraints
        if filled_slots < self.min_slots_filled:
            return False
        if self.max_slots_filled is not None and filled_slots > self.max_slots_filled:
            return False
        
        # Check product availability constraints
        if self.products_available is not None:
            if self.products_available and products_count == 0:
                return False
            if not self.products_available and products_count > 0:
                return False
        
        # Check product count constraints
        if products_count < self.min_products:
            return False
        if self.max_products is not None and products_count > self.max_products:
            return False
        
        # Check products shown constraint
        if self.products_already_shown is not None:
            if self.products_already_shown != products_shown:
                return False
        
        # Check buyer intent
        if self.buyer_intent_detected and not context.get('buyer_intent'):
            return False
        
        # Check clarification limit (ONE clarification maximum)
        if clarification_count >= self.max_clarifications:
            return False
        
        # Check counter offer constraint (ONE counter-offer maximum)
        if self.counter_offer_not_made and counter_offer_made:
            return False
        
        return True


@dataclass
class ActionEffects:
    """
    Effects that occur after an action is executed.
    Used for updating seller state and conversation history.
    """
    slots_clarified: List[str] = None           # Slots that were clarified
    products_presented: List[Dict] = None        # Products that were shown
    negotiation_stage: Optional[str] = None      # New negotiation stage
    conversation_ended: bool = False             # Whether conversation should end
    
    def __post_init__(self):
        if self.slots_clarified is None:
            self.slots_clarified = []
        if self.products_presented is None:
            self.products_presented = []


# Define standard preconditions and effects for each action type
ACTION_DEFINITIONS = {
    # ============= MAIN 5 ACTIONS (Clear Flow Model) =============
    
    ActionType.SHOW_PRODUCTS: {
        "preconditions": ActionPreconditions(
            min_slots_filled=1,
            products_available=True,
            min_products=1,
            max_products=20,
            products_already_shown=False  # Only first time
        ),
        "effects": ActionEffects(
            negotiation_stage="product_presentation"
        ),
        "description": "Show products matching requirements (FIRST turn after getting requirements)"
    },
    
    ActionType.MAKE_OFFER: {
        "preconditions": ActionPreconditions(
            min_slots_filled=1,
            products_available=True,
            products_already_shown=True,  # Only after showing products
            min_products=1
        ),
        "effects": ActionEffects(
            negotiation_stage="offer"
        ),
        "description": "Answer ONE customer question + make detailed offer with full specs and price"
    },
    
    ActionType.COUNTER_OFFER: {
        "preconditions": ActionPreconditions(
            min_slots_filled=1,
            products_available=True,
            products_already_shown=True,
            counter_offer_not_made=True  # Only once
        ),
        "effects": ActionEffects(
            negotiation_stage="counter_negotiation"
        ),
        "description": "Make ONE counter-offer with better terms after buyer rejects initial offer"
    },
    
    ActionType.ASK_CLARIFY: {
        "preconditions": ActionPreconditions(
            max_clarifications=1,  # Only ONE clarification
            products_available=False  # Only when no match
        ),
        "effects": ActionEffects(
            negotiation_stage="clarification"
        ),
        "description": "Ask for clarification ONE time when requirements vague or no products match"
    },
    
    ActionType.CLOSE_DEAL: {
        "preconditions": ActionPreconditions(
            products_already_shown=True,
            buyer_intent_detected=True
        ),
        "effects": ActionEffects(
            negotiation_stage="closing",
            conversation_ended=True
        ),
        "description": "Close deal when buyer explicitly accepts offer or counter-offer"
    },
    
    ActionType.TERMINATE: {
        "preconditions": ActionPreconditions(),
        "effects": ActionEffects(
            conversation_ended=True
        ),
        "description": "End conversation: buyer rejects counter-offer OR no match after clarification"
    },
    
    # ============= LEGACY ACTIONS (Backward Compatibility) =============
    
    ActionType.PERSUADE: {
        "preconditions": ActionPreconditions(
            products_available=True,
            products_already_shown=True,
            buyer_intent_detected=True
        ),
        "effects": ActionEffects(
            negotiation_stage="negotiation"
        ),
        "description": "Apply persuasive techniques to influence buyer decision"
    },
    
    ActionType.ACCEPT_BUYER: {
        "preconditions": ActionPreconditions(
            buyer_intent_detected=True,
            products_already_shown=True
        ),
        "effects": ActionEffects(
            negotiation_stage="closing",
            conversation_ended=True
        ),
        "description": "Confirm and finalize deal when buyer shows clear purchase intent"
    },
    
    ActionType.REJECT: {
        "preconditions": ActionPreconditions(
            products_available=False  # No products match constraints
        ),
        "effects": ActionEffects(
            negotiation_stage="closing"
        ),
        "description": "Politely decline when constraints cannot be satisfied"
    },
    
    ActionType.TERMINATE: {
        "preconditions": ActionPreconditions(),  # Can terminate anytime
        "effects": ActionEffects(
            conversation_ended=True
        ),
        "description": "End negotiation when further conversation unlikely to succeed"
    }
}


def get_action_preconditions(action: ActionType) -> ActionPreconditions:
    """
    Get preconditions for a given action type.
    
    Args:
        action: ActionType enum value
        
    Returns:
        ActionPreconditions object
    """
    return ACTION_DEFINITIONS[action]["preconditions"]


def get_action_effects(action: ActionType) -> ActionEffects:
    """
    Get effects for a given action type.
    
    Args:
        action: ActionType enum value
        
    Returns:
        ActionEffects object
    """
    return ACTION_DEFINITIONS[action]["effects"]


def validate_action(action: ActionType, context: Dict[str, Any]) -> bool:
    """
    Validate if an action can be executed given current context.
    
    Args:
        action: ActionType to validate
        context: Current conversation state
        
    Returns:
        True if action is valid, False otherwise
    """
    preconditions = get_action_preconditions(action)
    return preconditions.check(context)


def select_best_action(context: Dict[str, Any], candidate_actions: Optional[List[ActionType]] = None) -> ActionType:
    """
    Select the best action given current context by checking preconditions.
    
    Args:
        context: Current conversation state
        candidate_actions: Optional list of actions to consider (defaults to all)
        
    Returns:
        Best ActionType to execute
    """
    if candidate_actions is None:
        candidate_actions = list(ActionType)
    
    # Try each action in priority order
    priority_order = [
        ActionType.ACCEPT_BUYER,     # Highest priority - close deal if possible
        ActionType.MAKE_OFFER,       # Show products if ready
        ActionType.COUNTER_OFFER,    # Offer alternatives if products shown
        ActionType.PERSUADE,         # Persuade if in negotiation
        ActionType.ASK_CLARIFY,      # Clarify if info missing
        ActionType.REJECT,           # Reject if no products
        ActionType.TERMINATE         # Last resort
    ]
    
    for action in priority_order:
        if action in candidate_actions and validate_action(action, context):
            return action
    
    # Default fallback
    return ActionType.ASK_CLARIFY
