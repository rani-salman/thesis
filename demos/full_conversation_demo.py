"""
Full Conversation Demo with Configurable Starter Message
Tests complete multi-turn conversation and generates HTML report
"""

import sys
import os
from datetime import datetime
import json

# Fix Windows console encoding
if sys.platform == 'win32':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

# Add parent directory to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from src.enhanced_chatbot_pipeline import EnhancedArabicEcommerceChatbot
from src.demo_logger import DemoLogger


def run_full_conversation(starter_message: str, use_florence: bool = True):
    """
    Run a full conversation starting with the given message
    
    Args:
        starter_message: Initial customer message to start the conversation
        use_florence: Whether to use Florence-2 for image understanding
    """
    print("\n" + "="*80)
    print("FULL CONVERSATION DEMO - E-commerce Chatbot")
    print("="*80)
    print(f"\nConfiguration:")
    print(f"  - Florence-2 Image Understanding: {'ENABLED' if use_florence else 'DISABLED'}")
    print(f"  - Starter Message: {starter_message[:100]}...")
    print("\n" + "="*80)
    
    # Initialize chatbot and logger
    chatbot = EnhancedArabicEcommerceChatbot(use_florence=use_florence)
    logger = DemoLogger("full_conversation")
    
    user_id = "demo_user_001"
    conversation_active = True
    turn_count = 0
    max_turns = 15  # Safety limit
    
    # Start with the configured message
    current_message = starter_message
    
    print(f"\n{'='*80}")
    print(f"Turn 1: CUSTOMER (Starter Message)")
    print(f"{'='*80}")
    print(f"Message: {current_message}\n")
    
    while conversation_active and turn_count < max_turns:
        turn_count += 1
        
        # Process message
        print(f"Processing turn {turn_count}...")
        
        # Log turn start
        logger.start_conversation_turn(
            turn_number=turn_count,
            user_message=current_message,
            user_id=user_id
        )
        
        response = chatbot.process_message(current_message, user_id=user_id)
        
        # Log final response
        logger.log_final_response(response)
        
        # Display response
        print(f"\n{'='*80}")
        print(f"Turn {turn_count}: AGENT RESPONSE")
        print(f"{'='*80}")
        print(f"\nAction: {response.get('action', 'N/A')}")
        print(f"Action Type (English): {response.get('metadata', {}).get('action_type', 'N/A')}")
        
        # Show extracted slots
        slots = response.get('slots', {})
        if slots:
            print(f"\nExtracted Slots:")
            for key, value in slots.items():
                if value:
                    print(f"  - {key}: {value}")
        
        # Show image info if present
        metadata = response.get('metadata', {})
        if metadata.get('has_image'):
            print(f"\nImage Information:")
            print(f"  - URL: {metadata.get('image_url', 'N/A')}")
            print(f"  - Confidence: {metadata.get('image_confidence', 0.0)}")
        
        # Show products if any
        products = response.get('products', [])
        if products:
            print(f"\nProducts Shown: {len(products)}")
            for i, product in enumerate(products[:3], 1):
                print(f"  {i}. {product.get('Name', 'N/A')} - ${product.get('Price', 'N/A')}")
        
        # Show response text
        print(f"\nAgent Response:")
        print(f"{response.get('response', 'N/A')[:500]}...")
        
        # Check if conversation should end
        action = response.get('action', '')
        action_type = metadata.get('action_type', '')
        
        if action_type == 'TERMINATE' or 'إنهاء' in action or turn_count >= max_turns:
            print(f"\n{'='*80}")
            print("CONVERSATION ENDED")
            print(f"{'='*80}")
            conversation_active = False
            break
        
        # Simulate next customer message based on agent's action
        print(f"\n{'='*80}")
        print(f"Turn {turn_count + 1}: CUSTOMER")
        print(f"{'='*80}")
        
        current_message = generate_customer_response(response, turn_count)
        print(f"Message: {current_message}\n")
    
    # Generate report
    print(f"\n{'='*80}")
    print("GENERATING CONVERSATION REPORT")
    print(f"{'='*80}")
    
    logger.log_pipeline_summary()
    report_path = logger.generate_html_report()
    print(f"\n✓ Report saved to: {report_path}")
    print(f"\n✓ Total turns: {turn_count}")
    print(f"✓ Conversation {'completed naturally' if turn_count < max_turns else 'reached max turns'}")
    
    return report_path


def generate_customer_response(agent_response: dict, turn_number: int) -> str:
    """
    Generate realistic customer response based on agent's action
    
    Args:
        agent_response: The agent's response dictionary
        turn_number: Current turn number
        
    Returns:
        Simulated customer message
    """
    action_type = agent_response.get('metadata', {}).get('action_type', '')
    products = agent_response.get('products', [])
    slots = agent_response.get('slots', {})
    
    # Simulate different customer behaviors based on conversation stage
    if action_type == 'ASK_CLARIFY':
        # Customer provides clarification
        if turn_number == 1:
            return "أريد Samsung Galaxy بسعر حوالي 500 دولار"
        elif turn_number == 2:
            return "ممكن يكون أزرق أو أسود، وذاكرة 128GB على الأقل"
        else:
            return "نعم، هذا مناسب"
    
    elif action_type == 'MAKE_OFFER':
        # Customer reacts to product offer
        if products:
            first_product = products[0]
            price = first_product.get('Price', 0)
            
            if price > 600:
                return "الجهاز غالي شوية، ممكن شيء أرخص؟"
            elif price < 300:
                return "طيب، في حاجة أحسن شوية؟ ممكن كاميرا أفضل؟"
            else:
                return "ممكن تخفيض السعر شوية؟"
        return "طيب، عندك خيارات تانية؟"
    
    elif action_type == 'COUNTER_OFFER':
        # Customer negotiates
        if turn_number % 2 == 0:
            return "ممكن 450 دولار؟"
        else:
            return "طيب موافق، أنا مهتم"
    
    elif action_type == 'PERSUADE':
        # Customer either agrees or asks for alternatives
        if turn_number > 5:
            return "تمام، أنا موافق على العرض ده"
        else:
            return "حلو، بس عايز أشوف خيارات تانية الأول"
    
    elif action_type == 'ACCEPT_BUYER':
        # Customer confirms or asks final questions
        return "تمام، شكراً! كيف أشتريه؟"
    
    else:
        # Default responses
        responses = [
            "طيب، ممتاز",
            "فهمت، شكراً",
            "أيوة، كده كويس",
            "تمام، موافق"
        ]
        return responses[turn_number % len(responses)]


def main():
    """Main function with configurable starter message"""
    print("\n" + "="*80)
    print("CHATBOT CONVERSATION DEMO - SETUP")
    print("="*80)
    
    # Get starter message from user
    print("\nEnter the starter message for the conversation:")
    print("(Press Enter to use default: 'أريد هاتف جديد')")
    print("\nStarter message: ", end='')
    
    try:
        starter_message = input().strip()
        if not starter_message:
            starter_message = "أريد هاتف جديد"
            print(f"Using default: {starter_message}")
    except (EOFError, KeyboardInterrupt):
        # If running non-interactively, use default
        starter_message = "أريد هاتف جديد"
        print(f"\nUsing default starter message: {starter_message}")
    
    # Ask about Florence-2
    print("\nEnable Florence-2 image understanding? (y/n, default=y): ", end='')
    try:
        use_florence_input = input().strip().lower()
        use_florence = use_florence_input != 'n'
    except (EOFError, KeyboardInterrupt):
        use_florence = True
        print("y")
    
    # Run conversation
    report_path = run_full_conversation(starter_message, use_florence)
    
    print(f"\n{'='*80}")
    print("DEMO COMPLETE")
    print(f"{'='*80}")
    print(f"\nTo view the report, open: {report_path}")
    print("\nThe report includes:")
    print("  ✓ Complete conversation flow")
    print("  ✓ All agent actions and decisions")
    print("  ✓ Extracted slots at each turn")
    print("  ✓ Products shown to customer")
    print("  ✓ Image understanding results (if images were in messages)")
    print("  ✓ Action space validation")


if __name__ == "__main__":
    main()
