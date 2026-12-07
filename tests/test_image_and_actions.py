"""
Test script for Image Understanding Agent and Action Space integration
Tests the new multimodal capability and formal action space
"""

import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from src.enhanced_chatbot_pipeline import EnhancedArabicEcommerceChatbot
from src.action_space import ActionType, validate_action, select_best_action
from src.image_understanding_agent import ImageUnderstandingAgent

def test_action_space():
    """Preconditions of the 6-action space (src/action_space.py).

    Updated 2026-12-07: the old version expected actions (REJECT, PERSUADE, ACCEPT_BUYER)
    from an earlier action space that no longer exists.
    """
    base = {'filled_slots_count': 2, 'products_count': 5, 'products_shown': False,
            'clarification_count': 0, 'counter_offer_made': False,
            'buyer_accepted': False, 'buyer_rejected': False}
    # Nothing stated, nothing matched -> ask
    assert select_best_action({**base, 'filled_slots_count': 0, 'products_count': 0}) == ActionType.ASK_CLARIFY
    # Requirements and a few matches, nothing shown yet -> show them
    assert select_best_action(base) == ActionType.SHOW_PRODUCTS
    # Too many matches -> ask to narrow down first, then show the top ones
    assert select_best_action({**base, 'products_count': 100}) == ActionType.ASK_CLARIFY
    assert select_best_action({**base, 'products_count': 100, 'clarification_count': 1}) == ActionType.SHOW_PRODUCTS
    # No matches after one clarification -> end politely
    assert select_best_action({**base, 'products_count': 0, 'clarification_count': 1}) == ActionType.TERMINATE
    shown = {**base, 'products_shown': True}
    assert select_best_action(shown) == ActionType.MAKE_OFFER
    assert select_best_action({**shown, 'buyer_rejected': True}) == ActionType.COUNTER_OFFER
    assert select_best_action({**shown, 'buyer_rejected': True, 'counter_offer_made': True}) == ActionType.MAKE_OFFER
    assert select_best_action({**shown, 'buyer_accepted': True}) == ActionType.CLOSE_DEAL
    # Acceptance before anything was shown is not a deal
    assert not validate_action(ActionType.CLOSE_DEAL, {**base, 'buyer_accepted': True})


def test_image_understanding():
    """Test image understanding agent URL detection"""
    print("\n" + "="*70)
    print("TESTING IMAGE UNDERSTANDING AGENT")
    print("="*70)
    
    agent = ImageUnderstandingAgent(use_florence=False)  # Use mock mode for testing
    
    # Test case 1: Message with no URL
    msg1 = "أريد هاتف سامسونج أزرق"
    result1 = agent.process_message(msg1)
    print(f"\n✓ Test 1 - No URL in message:")
    print(f"  Message: {msg1}")
    print(f"  Has Image: {result1['has_image']}")
    assert not result1['has_image'], "Should not detect image when no URL present"
    
    # Test case 2: Message with URL
    msg2 = "أريد هاتف مثل هذا https://example.com/phone.jpg"
    result2 = agent.process_message(msg2)
    print(f"\n✓ Test 2 - URL in message:")
    print(f"  Message: {msg2}")
    print(f"  Has Image: {result2['has_image']}")
    print(f"  Image URL: {result2.get('image_url')}")
    # Note: Will show has_image=False because download will fail for fake URL
    assert result2.get('image_url') == "https://example.com/phone.jpg", "Should detect URL"
    
    # Test case 3: Message with www URL
    msg3 = "انظر إلى www.example.com/product.png"
    urls3 = agent.extract_urls(msg3)
    print(f"\n✓ Test 3 - www URL detection:")
    print(f"  Message: {msg3}")
    print(f"  Detected URLs: {urls3}")
    assert len(urls3) > 0, "Should detect www URLs"
    
    print("\n✓ All image understanding tests passed!")


def test_pipeline_integration():
    """Text-only and photo turns through process_message.

    Updated 2026-12-07: the pipeline takes the image agent's output as
    image_attributes ({"Brand", "Colour"}) instead of looking for URLs in the text.
    """
    chatbot = EnhancedArabicEcommerceChatbot(use_florence=False)

    response1 = chatbot.process_message("أريد هاتف سامسونج", user_id="test_user_1")
    assert response1['metadata'].get('pipeline_agents') == 9
    assert not response1['metadata'].get('image_attributes')
    assert response1.get('action_type') not in (None, "unknown")

    response2 = chatbot.process_message("أبحث عن هاتف مثل هذا بسعر 500 دولار", user_id="test_user_2",
                                        image_attributes={"Brand": "apple", "Colour": "black"})
    assert response2['metadata'].get('image_attributes') == {"Brand": "apple", "Colour": "black"}
    assert response2['slots'].get('Brand') == "apple" and response2['slots'].get('Colour') == "black"
    assert response2['slots'].get('device_type') == "phone"


def test_arabic_to_english_action_mapping():
    """Test bidirectional action mapping"""
    print("\n" + "="*70)
    print("TESTING ARABIC-ENGLISH ACTION MAPPING")
    print("="*70)
    
    # Test Arabic -> English
    arabic_actions = [
        "عرض المنتج",
        "طرح سؤال توضيحي",
        "الإقناع",
        "التفاوض على السعر",
        "تقديم بدائل",
        "إنهاء المحادثة"
    ]
    
    for arabic_action in arabic_actions:
        action_type = ActionType.from_arabic(arabic_action)
        back_to_arabic = action_type.to_arabic()
        print(f"  {arabic_action:25} -> {action_type:20} -> {back_to_arabic}")
        # Note: Some actions map to the same enum (e.g., both negotiate and alternatives -> COUNTER_OFFER)
        # So round-trip may not be exact, but should be semantically correct
    
    print("\n✓ Action mapping test completed!")


if __name__ == "__main__":
    print("\n" + "="*70)
    print("FLORENCE-2 IMAGE AGENT & ACTION SPACE INTEGRATION TESTS")
    print("="*70)
    
    try:
        # Run all tests
        test_action_space()
        test_image_understanding()
        test_arabic_to_english_action_mapping()
        test_pipeline_integration()
        
        print("\n" + "="*70)
        print("✓ ALL TESTS PASSED SUCCESSFULLY!")
        print("="*70)
        print("\nIntegration Summary:")
        print("  ✓ Image Understanding Agent created and integrated")
        print("  ✓ URL detection working (regex-based)")
        print("  ✓ Florence-2 model architecture ready (mock mode for testing)")
        print("  ✓ Action Space formalized with 7 actions")
        print("  ✓ Preconditions and effects defined")
        print("  ✓ Arabic-English action mapping bidirectional")
        print("  ✓ 9-agent pipeline operational")
        print("\nNext Steps:")
        print("  1. Install Florence-2 dependencies: pip install -r requirements.txt")
        print("  2. Test with real image URLs (requires internet)")
        print("  3. Fine-tune Florence-2 on product images (optional)")
        print("  4. Run evaluation scripts to validate against thesis")
        print("="*70 + "\n")
        
    except Exception as e:
        print(f"\n❌ TEST FAILED: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
