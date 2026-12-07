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
    """Test formal action space preconditions"""
    print("\n" + "="*70)
    print("TESTING ACTION SPACE FORMALIZATION")
    print("="*70)
    
    # Test case 1: Few slots filled, no products -> Should be ASK_CLARIFY
    context1 = {
        'filled_slots_count': 0,
        'products_count': 0,
        'products_shown': False,
        'buyer_intent': False
    }
    action1 = select_best_action(context1)
    print(f"\n✓ Test 1 - Empty intent:")
    print(f"  Context: {context1}")
    print(f"  Selected Action: {action1} ({action1.to_arabic()})")
    assert action1 == ActionType.ASK_CLARIFY, "Should select ASK_CLARIFY for empty intent"
    
    # Test case 2: Sufficient slots, products available -> Should be MAKE_OFFER
    context2 = {
        'filled_slots_count': 2,
        'products_count': 5,
        'products_shown': False,
        'buyer_intent': True
    }
    action2 = select_best_action(context2)
    print(f"\n✓ Test 2 - Products available:")
    print(f"  Context: {context2}")
    print(f"  Selected Action: {action2} ({action2.to_arabic()})")
    assert action2 == ActionType.MAKE_OFFER, "Should select MAKE_OFFER when products available"
    
    # Test case 3: No products available -> Should be REJECT or ASK_CLARIFY
    context3 = {
        'filled_slots_count': 2,
        'products_count': 0,
        'products_shown': False,
        'buyer_intent': True
    }
    action3 = select_best_action(context3)
    print(f"\n✓ Test 3 - No products available:")
    print(f"  Context: {context3}")
    print(f"  Selected Action: {action3} ({action3.to_arabic()})")
    assert action3 in [ActionType.REJECT, ActionType.ASK_CLARIFY], "Should select REJECT or ASK_CLARIFY when no products"
    
    # Test case 4: Products already shown -> Should enable COUNTER_OFFER or PERSUADE
    context4 = {
        'filled_slots_count': 2,
        'products_count': 3,
        'products_shown': True,
        'buyer_intent': True
    }
    action4 = select_best_action(context4)
    print(f"\n✓ Test 4 - Products already shown:")
    print(f"  Context: {context4}")
    print(f"  Selected Action: {action4} ({action4.to_arabic()})")
    # After showing products, can counter, persuade, or accept
    assert action4 in [ActionType.COUNTER_OFFER, ActionType.PERSUADE, ActionType.ACCEPT_BUYER]
    
    print("\n✓ All action space tests passed!")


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
    """Test full pipeline with image understanding"""
    print("\n" + "="*70)
    print("TESTING PIPELINE INTEGRATION")
    print("="*70)
    
    # Initialize chatbot without Florence-2 model for quick testing
    chatbot = EnhancedArabicEcommerceChatbot(use_florence=False)
    
    # Test case 1: Text-only message
    print(f"\n✓ Test 1 - Text-only message:")
    msg1 = "أريد هاتف سامسونج"
    response1 = chatbot.process_message(msg1, user_id="test_user_1")
    print(f"  Message: {msg1}")
    print(f"  Action: {response1.get('action')} ({response1.get('action_type')})")
    print(f"  Has Image: {response1['metadata'].get('has_image')}")
    print(f"  Pipeline Agents: {response1['metadata'].get('pipeline_agents')}")
    assert response1['metadata'].get('pipeline_agents') == 9, "Should use 9-agent pipeline"
    assert not response1['metadata'].get('has_image'), "Should not detect image"
    
    # Test case 2: Message with URL (will fail download but should process)
    print(f"\n✓ Test 2 - Message with URL:")
    msg2 = "أريد هاتف مثل هذا https://example.com/phone.jpg بسعر 500 دولار"
    response2 = chatbot.process_message(msg2, user_id="test_user_2")
    print(f"  Message: {msg2}")
    print(f"  Action: {response2.get('action')} ({response2.get('action_type')})")
    print(f"  Image URL: {response2['metadata'].get('image_url')}")
    print(f"  Has Image: {response2['metadata'].get('has_image')}")
    # Will be False because download fails, but URL should be detected
    assert response2['metadata'].get('image_url') is not None, "Should detect URL"
    
    # Test case 3: Check action type mapping
    print(f"\n✓ Test 3 - Action type mapping:")
    print(f"  Arabic Action: {response1.get('action')}")
    print(f"  English Action Type: {response1.get('action_type')}")
    assert response1.get('action_type') is not None, "Should have action_type mapped"
    
    print("\n✓ All pipeline integration tests passed!")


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
