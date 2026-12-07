#!/usr/bin/env python3
"""Debug dialogue planning data structure"""

import sys
import os
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from src.enhanced_chatbot_pipeline import EnhancedArabicEcommerceChatbot
import json

def debug_dialogue_planning():
    """Debug what data is being passed to dialogue planning"""
    print("🔍 Debugging Dialogue Planning Data Structure")
    print("=" * 60)
    
    chatbot = EnhancedArabicEcommerceChatbot()
    
    # Test message
    user_message = "أريد هاتف سامسونج أزرق بسعر أقل من 500 دولار"
    user_id = "debug_user"
    
    print(f"📱 Test Message: {user_message}")
    print("\n" + "="*60)
    
    # Process through the pipeline to get to dialogue planning
    try:
        # Step 1: Intent extraction
        intent = chatbot.nlp_manager.extract_intent(user_message)
        print(f"🎯 Intent Extracted:")
        print(json.dumps(intent, ensure_ascii=False, indent=2))
        
        # Step 2: Update buyer persona
        buyer_persona = chatbot.persona_tracker.update_buyer_persona(user_id, intent, user_message)
        print(f"\n👤 Buyer Persona:")
        print(json.dumps(buyer_persona, ensure_ascii=False, indent=2))
        
        # Step 3: Get matching products
        translated_filters = chatbot.data_manager.map_intent_to_filters(intent)
        matching_products = chatbot.data_manager.filter_products(translated_filters)
        products_count = len(matching_products)
        print(f"\n📦 Products Count: {products_count}")
        
        # Step 4: Update seller state
        seller_state = chatbot.persona_tracker.update_seller_state(
            user_id, intent, matching_products[:3], "analysis"
        )
        print(f"\n🤖 Seller State:")
        print(json.dumps(seller_state, ensure_ascii=False, indent=2))
        
        # Step 5: Current dialogue planning call
        print(f"\n🎭 Current Dialogue Planning Call:")
        print(f"   slots: {buyer_persona.get('established_requirements', {})}")
        print(f"   products_count: {products_count}")
        print(f"   buyer_persona: [shown above]")
        print(f"   seller_state: [shown above]")
        print(f"   user_message: {user_message}")
        
        # Compare with evaluation approach
        print(f"\n📊 Evaluation Approach Would Use:")
        evaluation_buyer_persona = {
            "communication_style": "direct",
            "urgency_level": "medium", 
            "price_sensitivity": "medium",
            "established_requirements": {"Brand": "Samsung", "Colour": "Blue", "Price": "<500"}
        }
        evaluation_seller_state = {
            "current_strategy": "information_gathering",
            "products_presented": [],
            "negotiation_history": []
        }
        print(f"   evaluation buyer_persona:")
        print(json.dumps(evaluation_buyer_persona, ensure_ascii=False, indent=2))
        print(f"   evaluation seller_state:")
        print(json.dumps(evaluation_seller_state, ensure_ascii=False, indent=2))
        
    except Exception as e:
        print(f"❌ Error: {e}")

if __name__ == "__main__":
    debug_dialogue_planning()