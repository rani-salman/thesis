"""
Enhanced Multi-Turn Pipeline Demo Script
Demonstrates the complete Arabic E-commerce Chatbot pipeline with multi-turn conversations
and generates HTML report for presentation
"""

import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.enhanced_chatbot_pipeline import EnhancedArabicEcommerceChatbot
from src.demo_logger import DemoLogger

def run_multiturn_pipeline_demo():
    """Run a complete multi-turn pipeline demonstration with enhanced logging"""
    print("🔬 Starting Arabic E-commerce Chatbot Pipeline Demo (Multi-Turn)")
    print("=" * 70)
    
    # Initialize chatbot (it has its own demo logger)
    chatbot = EnhancedArabicEcommerceChatbot()
    
    # Multi-turn conversation scenario
    conversation_turns = [
        {
            "message": "أريد هاتف سامسونج أزرق بسعر أقل من 500 دولار",
            "user_id": "demo_user_1",
            "description": "Initial product inquiry with specific requirements"
        }
    ]
    
    print(f"📝 Multi-Turn Conversation Scenario:")
    for i, turn in enumerate(conversation_turns, 1):
        print(f"   Turn {i}: {turn['message']}")
        print(f"           ({turn['description']})")
    print("=" * 70)
    
    try:
        all_responses = []
        
        for turn_num, turn_data in enumerate(conversation_turns, 1):
            test_message = turn_data["message"]
            user_id = turn_data["user_id"]
            
            print(f"\n🔄 CONVERSATION TURN {turn_num}")
            print(f"📝 Message: {test_message}")
            print(f"💭 Context: {turn_data['description']}")
            print("-" * 50)
            
            # Process the message through the complete pipeline
            response = chatbot.process_message(test_message, user_id)
            all_responses.append(response)
            
            print(f"🤖 Response: {response['response'][:100]}...")
            print(f"⚡ Action: {response.get('action', 'N/A')}")
            print(f"📱 Products Found: {len(response.get('products', []))}")
            
            # Add a small delay between turns for realistic simulation
            import time
            time.sleep(0.5)
        
        # Generate summary from the chatbot's logger  
        summary = chatbot.demo_logger.generate_pipeline_summary()
        
        # Generate HTML report
        html_file = chatbot.demo_logger.generate_html_report()
        
        print("\n✅ Multi-Turn Pipeline Demo Complete!")
        print("📊 Summary:")
        print(f"   • Conversation Turns: {len(conversation_turns)}")
        print(f"   • Total Pipeline Steps: {summary.get('total_steps', 'N/A')}")
        print(f"   • Components Used: {summary.get('components_used', 'N/A')}")
        print(f"   • Final Products Found: {len(all_responses[-1].get('products', []))}")
        print(f"   • Final Action: {all_responses[-1].get('action', 'N/A')}")
        
        print("📁 Reports Generated:")
        print(f"   • Log File: {summary.get('log_file', 'N/A')}")
        print(f"   • HTML Report: {html_file}")
        
        # Show final response preview
        final_response = all_responses[-1]['response']
        print(f"\n🎯 Final Response Preview:")
        print(f"   {final_response[:150]}...")
        
        return {
            "log_file": summary.get('log_file'),
            "html_file": html_file,
            "summary": summary,
            "responses": all_responses,
            "conversation_turns": len(conversation_turns)
        }
        
    except Exception as e:
        print(f"❌ Error in multi-turn pipeline demo: {e}")
        import traceback
        traceback.print_exc()
        return None

def preview_html_report(html_file: str):
    """Preview the generated HTML report"""
    from pathlib import Path
    
    html_path = Path(html_file)
    if html_path.exists():
        print(f"\n🌐 HTML Report generated successfully!")
        print(f"📍 Location: {html_path}")
        print(f"💡 Open this file in your browser to view the complete pipeline evaluation")
        
        # Show file size
        size_kb = html_path.stat().st_size / 1024
        print(f"📊 File size: {size_kb:.1f} KB")
        
        return str(html_path)
    else:
        print(f"❌ HTML report not found at: {html_file}")
        return None

if __name__ == "__main__":
    # Run the multi-turn pipeline demo
    results = run_multiturn_pipeline_demo()
    
    if results:
        # Preview the HTML report
        preview_html_report(results['html_file'])
        
        print(f"\n🎬 Multi-Turn Demo Complete! You now have:")
        print(f"   1. Detailed pipeline logs showing {results['conversation_turns']} conversation turns")
        print(f"   2. Input/output tracking for each pipeline component")
        print(f"   3. Beautiful HTML report ready for presentation")
        print(f"   4. Complete evaluation of conversational flow → Product refinement → Purchase intent")
