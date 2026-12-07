"""
Interacfrom src.enhanced_chatbot_pipeline import EnhancedArabicEcommerceChatbot
from src.demo_logger import DemoLoggerve Arabic E-commerce Chatbot Demo
Allows for multi-turn conversations until agreement is reached
"""

import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.enhanced_chatbot_pipeline import EnhancedArabicEcommerceChatbot
from src.demo_logger import demo_logger

def run_interactive_conversation():
    """Run an interactive conversation with multiple turns"""
    print("🎬 Starting Interactive Arabic E-commerce Chatbot")
    print("=" * 60)
    print("💬 Type 'exit' to end the conversation")
    print("=" * 60)
    
    # Initialize chatbot
    chatbot = EnhancedArabicEcommerceChatbot()
    user_id = "interactive_user"
    
    print("\n🤖 مرحباً! أنا هنا لمساعدتك في العثور على الهاتف المناسب. كيف يمكنني مساعدتك؟")
    
    conversation_count = 0
    
    while True:
        conversation_count += 1
        
        # Get user input
        print(f"\n👤 [Turn {conversation_count}] Your message:")
        user_message = input("> ").strip()
        
        if user_message.lower() in ['exit', 'quit', 'bye', 'خروج']:
            print("\n🤖 شكراً لتواصلك معنا! أتمنى أن أكون قد ساعدتك.")
            break
        
        if not user_message:
            print("Please enter a message.")
            continue
        
        print(f"\n🔄 Processing your message...")
        print("-" * 40)
        
        try:
            # Process the message
            response = chatbot.process_message(user_message, user_id)
            
            # Display the response
            print(f"\n🤖 Assistant Response:")
            print(f"📝 {response['response']}")
            
            # Show what was found
            if response['products']:
                print(f"\n📱 Found {len(response['products'])} matching products:")
                for i, product in enumerate(response['products'][:3], 1):
                    brand = product.get('brand', 'Unknown').title()
                    model = product.get('model', 'Unknown').title()
                    price = product.get('price', 'N/A')
                    color = product.get('colour', 'N/A').title()
                    ram = product.get('ram', 'N/A')
                    
                    print(f"   {i}. {brand} {model}")
                    print(f"      💰 Price: ${price} | 🎨 Color: {color} | 💾 RAM: {ram}GB")
            
            # Show current understanding
            if 'slots' in response and response['slots']:
                print(f"\n🎯 Current Requirements:")
                for key, value in response['slots'].items():
                    if value:
                        print(f"   • {key}: {value}")
            
            print("\n" + "=" * 60)
            
            # Check if we should end (product found and customer satisfied)
            if (response['action'] == 'عرض المنتج' and 
                len(response['products']) <= 3 and 
                conversation_count > 2):
                
                print("🎯 Would you like to:")
                print("1. Continue asking questions")
                print("2. Choose one of these products") 
                print("3. Exit")
                
        except Exception as e:
            print(f"❌ Error: {e}")
            print("Please try again.")

def simulate_conversation():
    """Simulate a complete conversation with predefined responses"""
    print("🎭 Simulating a Complete Conversation")
    print("=" * 60)
    
    # Initialize chatbot
    chatbot = EnhancedArabicEcommerceChatbot()
    user_id = "simulation_user"
    
    # Conversation flow
    conversation = [
        {
            "user": "أريد هاتف سامسونج أزرق بسعر أقل من 500 دولار",
            "description": "Initial request - specific brand, color, price"
        },
        {
            "user": "أفضل أن يكون السعر حوالي 400 دولار، وأحتاجه للتصوير",
            "description": "Response to clarification - budget and usage"
        },
        {
            "user": "أريد كاميرا جيدة وبطارية تدوم طويلاً",
            "description": "Feature preferences"
        },
        {
            "user": "أعتقد أن الخيار الأول مناسب، كيف يمكنني الحصول عليه؟",
            "description": "Decision and purchase inquiry"
        }
    ]
    
    for turn, exchange in enumerate(conversation, 1):
        print(f"\n🔄 TURN {turn}: {exchange['description']}")
        print(f"👤 Customer: {exchange['user']}")
        print("-" * 40)
        
        try:
            response = chatbot.process_message(exchange['user'], user_id)
            
            print(f"🤖 Assistant: {response['response'][:200]}...")
            print(f"⚡ Action: {response['action']}")
            print(f"📱 Products: {len(response['products'])} found")
            
            if response['products']:
                top_product = response['products'][0]
                brand = top_product.get('brand', '').title()
                model = top_product.get('model', '').title()
                price = top_product.get('price', 'N/A')
                print(f"🏆 Top match: {brand} {model} - ${price}")
            
            print("=" * 60)
            
            # Add delay for readability
            import time
            time.sleep(1)
            
        except Exception as e:
            print(f"❌ Error in turn {turn}: {e}")
    
    print("\n🎯 Conversation Complete!")
    print("📈 Result: Customer guided through decision process to final product choice")

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--simulate":
        simulate_conversation()
    else:
        run_interactive_conversation()
