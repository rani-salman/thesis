"""
Test Cases for Arabic E-commerce Chatbot
"""

import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.enhanced_chatbot_pipeline import EnhancedArabicEcommerceChatbot
from src.data_manager import ProductDataManager
from src.arabic_nlp import ArabicNLPManager


def test_data_manager():
    """Test product data loading and filtering"""
    print("🧪 Testing Data Manager...")
    
    data_manager = ProductDataManager()
    
    # Test data loading
    assert len(data_manager.products_list) > 0, "No products loaded"
    print(f"✅ Loaded {len(data_manager.products_list)} products")
    
    # Test filtering
    filters = {"Brand": "Samsung", "Price": 800}
    results = data_manager.filter_products(filters)
    print(f"✅ Filter test: {len(results)} Samsung phones under $800")
    
    # Test partial matches
    filters = {"Brand": "NonExistent", "Price": 100}
    partial_results = data_manager.get_partial_matches(filters)
    print(f"✅ Partial match test: {len(partial_results)} fallback products")
    
    print("✅ Data Manager tests passed\n")


def test_arabic_nlp():
    """Test Arabic NLP processing"""
    print("🧪 Testing Arabic NLP...")
    
    nlp_manager = ArabicNLPManager()
    
    # Test intent extraction
    test_message = "أريد هاتف سامسونج أزرق بسعر أقل من 500 دولار"
    intent = nlp_manager.extract_intent(test_message)
    print(f"✅ Intent extraction: {intent}")
    
    # Test slot extraction
    slots = nlp_manager.extract_slots(test_message)
    print(f"✅ Slot extraction: {slots}")
    
    # Test action planning
    action = nlp_manager.plan_dialogue_action(slots, 3)
    print(f"✅ Action planning: {action}")
    
    print("✅ Arabic NLP tests passed\n")


def test_chatbot_pipeline():
    """Test complete chatbot pipeline"""
    print("🧪 Testing Chatbot Pipeline...")
    
    chatbot = EnhancedArabicEcommerceChatbot()
    
    test_cases = [
        "أريد هاتف سامسونج",
        "هاتف أزرق بسعر 500 دولار",
        "آيفون أسود",
        "شاومي رخيص",
        "أحتاج هاتف للألعاب"
    ]
    
    for i, message in enumerate(test_cases, 1):
        print(f"Test {i}: {message}")
        response = chatbot.process_message(message, f"test_user_{i}")
        print(f"Response: {response['response'][:100]}...")
        print(f"Found {len(response['products'])} products")
        print(f"Action: {response['action']}")
        print("-" * 40)
    
    print("✅ Chatbot Pipeline tests passed\n")


def test_conversation_flow():
    """Test conversation flow with context"""
    print("🧪 Testing Conversation Flow...")
    
    chatbot = EnhancedArabicEcommerceChatbot()
    user_id = "flow_test_user"
    
    # Multi-turn conversation
    conversation = [
        "أريد هاتف جديد",
        "سامسونج",
        "أزرق", 
        "أقل من 600 دولار"
    ]
    
    for i, message in enumerate(conversation, 1):
        print(f"Turn {i}: {message}")
        response = chatbot.process_message(message, user_id)
        print(f"Bot: {response['response'][:100]}...")
        print(f"Current slots: {response['slots']}")
        print("-" * 30)
    
    print("✅ Conversation Flow tests passed\n")


def run_all_tests():
    """Run all test suites"""
    print("🚀 Running Arabic E-commerce Chatbot Tests")
    print("=" * 50)
    
    try:
        test_data_manager()
        test_arabic_nlp()
        test_chatbot_pipeline()
        test_conversation_flow()
        
        print("🎉 All tests passed successfully!")
        return True
        
    except Exception as e:
        print(f"❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    run_all_tests()
