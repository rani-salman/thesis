"""
Demo Script for Arabic E-commerce Chatbot
Shows step-by-step agent processing with clean logging
"""

import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.enhanced_chatbot_pipeline import EnhancedArabicEcommerceChatbot
from src.demo_logger import demo_logger

def run_demo_conversation():
    """Run a demonstration conversation with detailed logging"""
    print("🎬 Starting Arabic E-commerce Chatbot Demo")
    print("=" * 60)
    
    # Initialize chatbot
    chatbot = EnhancedArabicEcommerceChatbot()
    
    # Demo messages that show different scenarios
    demo_messages = [
        {
            "message": "أريد هاتف سامسونج أزرق بسعر أقل من 500 دولار",
            "description": "Specific brand, color, and price request"
        }
    ]
    
    for i, demo_case in enumerate(demo_messages, 1):
        print(f"\n🎯 DEMO {i}: {demo_case['description']}")
        print(f"📝 Message: {demo_case['message']}")
        print("=" * 60)
        
        try:
            # Process the message (this will create detailed logs)
            response = chatbot.process_message(demo_case['message'], f"demo_user_{i}")
            
            # Show summary
            print(f"🤖 Bot Response: {response['response'][:150]}...")
            print(f"⚡ Action: {response['action']}")
            print(f"📱 Products Found: {len(response['products'])}")
            
            if response['products']:
                print("🏆 Top Match:")
                product = response['products'][0]
                brand = product.get('brand', 'Unknown').title()
                model = product.get('model', 'Unknown').title()
                price = product.get('price', 'N/A')
                print(f"   {brand} {model} - ${price}")
            
            print("=" * 60)
            
            # Small delay to avoid hitting rate limits
            import time
            time.sleep(1)
            
        except Exception as e:
            print(f"❌ Error processing demo {i}: {e}")
            print("Continuing with next demo...")
            continue
    
    # Generate HTML report
    print(f"\n📊 Demo Session Complete!")
    print(f"🔄 Generating HTML report...")
    
    demo_logger.log_pipeline_summary()
    report_path = demo_logger.generate_html_report()
    
    print(f"✓ HTML Report saved to: {report_path}")
    print(f"✓ Total demo scenarios processed")
    
    return report_path

def show_demo_log_preview():
    """Show a preview of what the demo log looks like"""
    print("\n📖 Demo Log Preview:")
    print("-" * 40)
    
    log_file = project_root / "logs" / "demo_session.log"
    if log_file.exists():
        with open(log_file, 'r', encoding='utf-8') as f:
            lines = f.readlines()
            
        # Show first 30 lines
        for line in lines[:30]:
            print(line.rstrip())
        
        if len(lines) > 30:
            print(f"\n... ({len(lines) - 30} more lines in full log)")
    else:
        print("No demo log found. Run the demo first.")

if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Arabic Chatbot Demo")
    parser.add_argument("--preview", action="store_true", help="Show demo log preview")
    parser.add_argument("--run", action="store_true", help="Run full demo")
    
    args = parser.parse_args()
    
    if args.preview:
        show_demo_log_preview()
    elif args.run:
        log_file = run_demo_conversation()
        print(f"\n✨ Check the detailed step-by-step log at: {log_file}")
    else:
        # Default: run demo
        log_file = run_demo_conversation()
        print(f"\n✨ Check the detailed step-by-step log at: {log_file}")
        print("\n💡 Tip: Use --preview to see a sample of the log output")
