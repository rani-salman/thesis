"""
Enhanced Turn-Based Pipeline Demo Script
Demonstrates true conversational flow between customer and seller agents
"""

import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.enhanced_chatbot_pipeline import EnhancedArabicEcommerceChatbot

# Fix Windows console encoding
import sys
if sys.platform == 'win32':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

def run_turnbased_pipeline_demo():
    """Run a true turn-based conversation demonstration"""
    print("🔬 Starting Turn-Based Arabic E-commerce Chatbot Demo")
    print("🎭 Customer ↔️ Seller Conversation Simulation")
    print("=" * 80)
    
    # Initialize enhanced chatbot (seller agent)
    seller_chatbot = EnhancedArabicEcommerceChatbot()
    
    # Reset persona tracker for clean demo state
    # This ensures we don't have leftover data from previous demo runs
    seller_chatbot.persona_tracker.buyer_personas = {}
    seller_chatbot.persona_tracker.seller_state = {}
    
    # Initial customer message
    initial_message = "أريد هاتف سامسونج أزرق بسعر أقل من 500 دولار"
    
    print(f"📝 Natural Conversation Simulation:")
    print(f"   • Customer starts: {initial_message}")
    print(f"   • Dialogue Planning Agent decides when to terminate")
    print(f"   • Conversation continues until agent signals completion")
    print("=" * 80)
    
    try:
        conversation_history = []
        user_id = "demo_customer_1"
        customer_message = initial_message
        conversation_active = True
        turn_num = 0
        max_turns = 15  # Safety limit to prevent infinite loops
        
        print(f"\n👤 CUSTOMER (Initial Message)")
        print(f"📝 Message: {customer_message}")
        print("-" * 50)
        
        # Add first customer message to history
        conversation_history.append({
            "turn": 1,
            "speaker": "customer", 
            "message": customer_message
        })
        
        # Continue conversation until dialogue planning agent decides to terminate
        while conversation_active and turn_num < max_turns:
            turn_num += 1
            
            # === SELLER TURN ===
            print(f"\n🤖 SELLER PROCESSING (8-Agent Pipeline)")
            print("🔄 Running complete pipeline analysis...")
            
            # Process customer message through the complete 8-agent pipeline
            seller_response = seller_chatbot.process_message(customer_message, user_id)
            
            # Get action type from metadata (this comes from dialogue planning agent)
            action_type = seller_response.get('metadata', {}).get('action_type', '')
            action_arabic = seller_response.get('action', '')
            
            print(f"\n🤖 SELLER RESPONSE")
            print(f"📝 Message: {seller_response['response'][:200]}...")
            print(f"⚡ Action (Arabic): {action_arabic}")
            print(f"⚡ Action Type (Enum): {action_type}")
            print(f"📱 Products Found: {len(seller_response.get('products', []))}")
            print(f"🧠 Strategy: {seller_response.get('seller_state', {}).get('current_strategy', 'N/A')}")
            
            # Add seller response to history
            conversation_history.append({
                "turn": turn_num,
                "speaker": "seller",
                "message": seller_response['response'],
                "action": action_arabic,
                "action_type": action_type,
                "products_count": len(seller_response.get('products', [])),
                "full_response": seller_response
            })
            
            print(f"\n{'='*60}")
            
            # Check if dialogue planning agent decided to terminate
            if action_type == 'ActionType.TERMINATE' or 'TERMINATE' in str(action_type) or 'إنهاء' in action_arabic:
                print(f"\n🛑 Dialogue Planning Agent decided to TERMINATE conversation")
                print(f"   Reason: {action_arabic}")
                conversation_active = False
                break
            
            # Generate customer response based on seller's message and action
            customer_intent = determine_customer_intent_from_seller_action(action_arabic, turn_num)
            customer_message = generate_customer_response_from_seller_message(
                seller_response['response'],
                customer_intent,
                seller_chatbot
            )
            
            print(f"\n👤 CUSTOMER TURN {turn_num + 1}")
            print(f"📝 Message: {customer_message}")
            print(f"💭 Intent: {customer_intent}")
            print("-" * 50)
            
            # Add customer message to history
            conversation_history.append({
                "turn": turn_num + 1,
                "speaker": "customer", 
                "message": customer_message,
                "intent": customer_intent
            })
            
            # Add delay for realistic conversation flow
            import time
            time.sleep(0.5)
        
        # Generate final conversation summary
        print("\n🎯 CONVERSATION SUMMARY")
        print("=" * 60)
        
        for i, entry in enumerate(conversation_history):
            speaker_icon = "👤" if entry['speaker'] == 'customer' else "🤖"
            print(f"{speaker_icon} Turn {entry['turn']} ({entry['speaker'].title()}): {entry['message'][:100]}...")
        
        # Generate pipeline reports from the seller's logger
        summary = seller_chatbot.demo_logger.generate_pipeline_summary()
        html_file = seller_chatbot.demo_logger.generate_html_report()
        
        print(f"\n✅ Turn-Based Conversation Demo Complete!")
        print(f"📊 Summary:")
        print(f"   • Total Conversation Turns: {len(conversation_history)}")
        print(f"   • Customer Turns: {len([h for h in conversation_history if h['speaker'] == 'customer'])}")
        print(f"   • Seller Turns: {len([h for h in conversation_history if h['speaker'] == 'seller'])}")
        print(f"   • Pipeline Steps: {summary.get('total_steps', 'N/A')}")
        print(f"   • Final Action: {conversation_history[-1].get('action', 'N/A')}")
        
        print(f"📁 Reports Generated:")
        print(f"   • Log File: {summary.get('log_file', 'N/A')}")
        print(f"   • HTML Report: {html_file}")
        
        return {
            "conversation_history": conversation_history,
            "html_file": html_file,
            "summary": summary,
            "total_turns": len(conversation_history)
        }
        
    except Exception as e:
        print(f"❌ Error in turn-based demo: {e}")
        import traceback
        traceback.print_exc()
        return None

def determine_customer_intent_from_seller_action(seller_action: str, turn_num: int) -> str:
    """
    Determine appropriate customer intent based on seller's action
    """
    # After several turns of MAKE_OFFER, customer should accept
    if turn_num >= 5 and ("تقديم عرض" in seller_action or "MAKE_OFFER" in seller_action):
        return "Accept offer explicitly (use موافق or تمام)"
    
    if "عرض المنتجات" in seller_action or "SHOW_PRODUCTS" in seller_action:
        return "React to product presentation, ask about features"
    elif "تقديم عرض" in seller_action or "MAKE_OFFER" in seller_action:
        if turn_num >= 3:
            return "Show interest and ask final question before accepting"
        return "Ask about specific features or specifications"
    elif "طلب التوضيح" in seller_action or "ASK_CLARIFY" in seller_action:
        return "Provide clarification or additional requirements"
    elif "عرض مضاد" in seller_action or "COUNTER_OFFER" in seller_action:
        return "Accept the counter-offer (use موافق or أوافق)"
    elif "إتمام الصفقة" in seller_action or "CLOSE_DEAL" in seller_action:
        return "Confirm purchase details or thank seller"
    else:
        return "Continue conversation naturally"

def generate_customer_response_from_seller_message(seller_message, intent_context, seller_chatbot):
    """Generate customer response by processing seller's message as if it's customer input"""
    
    # Context prompts for different customer intents
    context_prompts = {
        "React to product presentation, ask about features": "العميل يرد على عرض المنتجات ويسأل عن المواصفات",
        "Ask about specific features or specifications": "العميل يسأل عن مواصفات محددة (البطارية، الكاميرا، المعالج)",
        "Show interest and ask final question before accepting": "العميل يبدي اهتمام قوي ويسأل سؤال أخير قبل القبول",
        "Accept offer explicitly (use موافق or تمام)": "العميل يوافق على العرض صراحة - استخدم (موافق أو تمام أو أوافق أو هاخده)",
        "Provide clarification or additional requirements": "العميل يوضح متطلباته أو يضيف تفاصيل جديدة",
        "Negotiate price or ask for discount": "العميل يفاوض على السعر أو يطلب خصم",
        "Accept the counter-offer (use موافق or أوافق)": "العميل يوافق على العرض المضاد - استخدم (موافق أو أوافق أو تمام)",
        "Consider offer or ask for alternatives": "العميل يفكر في العرض أو يطلب بدائل",
        "Confirm purchase details or thank seller": "العميل يؤكد تفاصيل الشراء أو يشكر البائع",
        "Continue conversation naturally": "العميل يواصل المحادثة بشكل طبيعي"
    }
    
    prompt = f"""
أنت عميل في محادثة مع وكيل مبيعات هواتف. 

رسالة البائع كانت:
"{seller_message[:500]}"

السياق المطلوب: {context_prompts.get(intent_context, intent_context)}

اكتب رد عميل طبيعي ومناسب باللغة العربية (جملة أو جملتين فقط):
"""
    
    try:
        response = seller_chatbot.nlp_manager.openai_client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}],
            max_tokens=80,
            temperature=0.8
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        # Fallback responses based on context
        fallback_responses = {
            "React to seller's product presentation": "ممتاز، هل يمكنك إخباري المزيد عن المواصفات؟",
            "Ask for specific feature or negotiate": "كم سعر أرخص خيار متاح؟", 
            "Purchase decision or final negotiation": "نعم، أريد شراء هذا الهاتف"
        }
        return fallback_responses.get(intent_context, "شكراً لك، دعني أفكر")

def preview_html_report(html_file: str):
    """Preview the generated HTML report"""
    from pathlib import Path
    
    html_path = Path(html_file)
    if html_path.exists():
        print(f"\n🌐 Turn-Based Conversation Report Generated!")
        print(f"📍 Location: {html_path}")
        print(f"💡 Open this file in your browser to view complete turn-based analysis")
        
        # Show file size
        size_kb = html_path.stat().st_size / 1024
        print(f"📊 File size: {size_kb:.1f} KB")
        
        return str(html_path)
    else:
        print(f"❌ HTML report not found at: {html_file}")
        return None

if __name__ == "__main__":
    # Run the turn-based pipeline demo
    results = run_turnbased_pipeline_demo()
    
    if results:
        # Preview the HTML report
        preview_html_report(results['html_file'])
        
        print(f"\n🎬 Turn-Based Demo Complete! You now have:")
        print(f"   1. Complete conversational flow with {results['total_turns']} turns")
        print(f"   2. True customer ↔️ seller interaction simulation") 
        print(f"   3. 8-agent pipeline processing for each seller response")
        print(f"   4. Natural conversation progression from inquiry → negotiation → purchase")
        print(f"   5. Beautiful HTML report showing the entire conversational journey")
