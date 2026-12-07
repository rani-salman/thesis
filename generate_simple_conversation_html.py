"""
Generate Simple Conversation HTML Report
Shows only: Customer messages, Seller responses, Dialogue actions, and Product matches
"""

import sys
import json
from pathlib import Path
from datetime import datetime

# Add project root to path
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from src.enhanced_chatbot_pipeline import EnhancedArabicEcommerceChatbot

def generate_simple_html(conversation_turns, output_file="simple_conversation.html"):
    """Generate a clean, simple HTML report"""
    
    html_content = f"""<!DOCTYPE html>
<html dir="rtl" lang="ar">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>محادثة البيع - Customer & Seller Conversation</title>
    <style>
        * {{
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }}
        
        body {{
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            padding: 20px;
            direction: rtl;
        }}
        
        .container {{
            max-width: 1000px;
            margin: 0 auto;
            background: white;
            border-radius: 15px;
            box-shadow: 0 20px 60px rgba(0,0,0,0.3);
            overflow: hidden;
        }}
        
        .header {{
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 30px;
            text-align: center;
        }}
        
        .header h1 {{
            font-size: 2.5em;
            margin-bottom: 10px;
        }}
        
        .header p {{
            font-size: 1.1em;
            opacity: 0.9;
        }}
        
        .conversation {{
            padding: 30px;
        }}
        
        .turn {{
            margin-bottom: 40px;
            animation: fadeIn 0.5s ease-in;
        }}
        
        @keyframes fadeIn {{
            from {{ opacity: 0; transform: translateY(10px); }}
            to {{ opacity: 1; transform: translateY(0); }}
        }}
        
        .turn-header {{
            font-weight: bold;
            color: #667eea;
            margin-bottom: 15px;
            font-size: 1.2em;
            display: flex;
            align-items: center;
            gap: 10px;
        }}
        
        .message-box {{
            background: #f8f9fa;
            border-radius: 10px;
            padding: 20px;
            margin-bottom: 15px;
            border-right: 5px solid #667eea;
        }}
        
        .customer-message {{
            background: #e3f2fd;
            border-right-color: #2196F3;
        }}
        
        .seller-message {{
            background: #f3e5f5;
            border-right-color: #9c27b0;
        }}
        
        .message-label {{
            font-weight: bold;
            color: #333;
            margin-bottom: 8px;
            font-size: 0.95em;
        }}
        
        .message-text {{
            color: #444;
            line-height: 1.8;
            font-size: 1.05em;
        }}
        
        .action-box {{
            background: #fff3e0;
            border-radius: 10px;
            padding: 15px;
            margin-bottom: 15px;
            border-right: 5px solid #ff9800;
        }}
        
        .action-label {{
            font-weight: bold;
            color: #e65100;
            margin-bottom: 5px;
        }}
        
        .action-text {{
            color: #666;
            font-size: 1.1em;
        }}
        
        .products-box {{
            background: #e8f5e9;
            border-radius: 10px;
            padding: 15px;
            margin-bottom: 15px;
            border-right: 5px solid #4caf50;
        }}
        
        .products-label {{
            font-weight: bold;
            color: #2e7d32;
            margin-bottom: 8px;
        }}
        
        .product-item {{
            background: white;
            padding: 10px;
            margin: 8px 0;
            border-radius: 5px;
            font-size: 0.95em;
            color: #555;
        }}
        
        .summary {{
            background: #f5f5f5;
            padding: 20px;
            margin: 20px 0;
            border-radius: 10px;
            text-align: center;
        }}
        
        .summary-stat {{
            display: inline-block;
            margin: 0 20px;
            font-size: 1.1em;
        }}
        
        .summary-number {{
            font-size: 2em;
            font-weight: bold;
            color: #667eea;
        }}
        
        .footer {{
            background: #f5f5f5;
            padding: 20px;
            text-align: center;
            color: #666;
            font-size: 0.9em;
        }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>🛒 محادثة البيع</h1>
            <p>Customer ↔️ Seller Conversation</p>
            <p style="font-size: 0.9em; margin-top: 10px;">Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
        </div>
        
        <div class="conversation">
"""
    
    # Add each turn
    for i, turn in enumerate(conversation_turns, 1):
        html_content += f"""
            <div class="turn">
                <div class="turn-header">
                    <span>🔄 الدورة {i} | Turn {i}</span>
                </div>
                
                <div class="message-box customer-message">
                    <div class="message-label">👤 العميل | Customer:</div>
                    <div class="message-text">{turn.get('customer_message', '')}</div>
                </div>
"""
        
        # Add product matching if products found
        if turn.get('products') and len(turn['products']) > 0:
            html_content += f"""
                <div class="products-box">
                    <div class="products-label">📱 منتجات مطابقة | Matching Products: {len(turn['products'])}</div>
"""
            for product in turn['products'][:3]:  # Show top 3
                html_content += f"""
                    <div class="product-item">
                        ✓ {product.get('brand', '')} {product.get('model', '')} - 
                        {product.get('price', '')}$ - 
                        {product.get('colour', '')}
                    </div>
"""
            html_content += """
                </div>
"""
        
        # Add dialogue action
        if turn.get('action'):
            html_content += f"""
                <div class="action-box">
                    <div class="action-label">⚡ إجراء الحوار | Dialogue Action:</div>
                    <div class="action-text">{turn.get('action', '')}</div>
                </div>
"""
        
        # Add seller response
        html_content += f"""
                <div class="message-box seller-message">
                    <div class="message-label">🤖 البائع | Seller:</div>
                    <div class="message-text">{turn.get('seller_message', '')}</div>
                </div>
            </div>
"""
    
    # Add summary
    html_content += f"""
            <div class="summary">
                <div class="summary-stat">
                    <div class="summary-number">{len(conversation_turns)}</div>
                    <div>دورات | Turns</div>
                </div>
                <div class="summary-stat">
                    <div class="summary-number">{conversation_turns[-1].get('action', 'N/A')}</div>
                    <div>الإجراء الأخير | Final Action</div>
                </div>
            </div>
        </div>
        
        <div class="footer">
            <p>🤖 Arabic E-commerce Chatbot Pipeline Demo</p>
            <p>Simplified Conversation Report</p>
        </div>
    </div>
</body>
</html>
"""
    
    # Write to file
    output_path = Path(output_file)
    output_path.write_text(html_content, encoding='utf-8')
    
    return output_path


def run_conversation_and_generate_report():
    """Run a conversation and generate the simple HTML report"""
    
    print("🔬 Starting Conversation Demo...")
    print("=" * 60)
    
    # Initialize chatbot
    chatbot = EnhancedArabicEcommerceChatbot()
    chatbot.persona_tracker.buyer_personas = {}
    chatbot.persona_tracker.seller_state = {}
    
    # Conversation data
    conversation_turns = []
    user_id = "demo_customer_1"
    customer_message = "أريد هاتف سامسونج أزرق بسعر أقل من 500 دولار"
    
    max_turns = 8
    
    for turn_num in range(max_turns):
        print(f"\n👤 Turn {turn_num + 1} - Customer: {customer_message[:50]}...")
        
        # Process through pipeline - FIXED: correct parameter order (message, user_id)
        result = chatbot.process_message(customer_message, user_id)
        
        # Extract key info
        turn_data = {
            'customer_message': customer_message,
            'seller_message': result.get('response', ''),
            'action': result.get('action', 'N/A'),
            'products': result.get('products', [])
        }
        
        conversation_turns.append(turn_data)
        
        print(f"🤖 Seller Action: {result.get('action', 'N/A')}")
        print(f"📱 Products: {len(result.get('products', []))}")
        
        # Check if conversation should end
        if result.get('action') in ['إنهاء المحادثة', 'TERMINATE']:
            print("\n✅ Conversation ended by agent")
            break
        
        # Generate next customer message
        if turn_num < 5:
            customer_message = f"شكراً على المعلومات! هل يمكنك إخباري المزيد عن المواصفات؟"
        else:
            customer_message = "تمام، أنا موافق على هذا العرض. هاخده!"
    
    print("\n" + "=" * 60)
    print("📊 Generating Simple HTML Report...")
    
    # Generate HTML
    output_file = f"logs/simple_conversation_{datetime.now().strftime('%Y%m%d_%H%M%S')}.html"
    html_path = generate_simple_html(conversation_turns, output_file)
    
    print(f"\n✅ Simple HTML Report Generated!")
    print(f"📄 Location: {html_path.absolute()}")
    print(f"📊 Size: {html_path.stat().st_size / 1024:.1f} KB")
    print(f"🌐 Open this file in your browser to view the conversation")
    
    return str(html_path.absolute())


if __name__ == "__main__":
    # Fix Windows console encoding
    if sys.platform == 'win32':
        import io
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    
    run_conversation_and_generate_report()
