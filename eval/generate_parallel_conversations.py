"""
Generate Parallel Conversations for LLM-as-Judge Evaluation

Takes customer messages from human dataset and generates seller responses
using our multi-agent pipeline, creating parallel conversations for comparison.
"""

import sys
import pandas as pd
from pathlib import Path
from typing import List, Dict, Tuple
import json
from datetime import datetime

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.enhanced_chatbot_pipeline import EnhancedArabicEcommerceChatbot


def parse_conversations_from_dataset(csv_path: str, num_conversations: int = 5) -> List[List[Dict]]:
    """
    Parse conversations from PPD dataset.
    
    Returns:
        List of conversations, where each conversation is a list of turns
        with both 'user' (customer) and 'agent' (seller) messages.
    """
    df = pd.read_csv(csv_path)
    
    conversations = []
    current_conv = []
    
    for idx, row in df.iterrows():
        user_arabic = row.get('UserArabic', '')
        agent_arabic = row.get('AgentArabic', '')
        
        # Check for conversation boundary
        if pd.isna(user_arabic) or (isinstance(user_arabic, str) and user_arabic.strip().isdigit()):
            if current_conv and len(current_conv) >= 5:  # Keep conversations with at least 5 turns
                conversations.append(current_conv)
                if len(conversations) >= num_conversations:
                    break
            current_conv = []
            continue
        
        # Skip invalid rows
        if pd.isna(user_arabic) or pd.isna(agent_arabic):
            continue
        
        if not isinstance(user_arabic, str) or not isinstance(agent_arabic, str):
            continue
            
        # Clean the text
        user_arabic = str(user_arabic).strip()
        agent_arabic = str(agent_arabic).strip()
        
        if len(user_arabic) > 5 and len(agent_arabic) > 5:
            current_conv.append({
                'turn_number': len(current_conv) + 1,
                'customer_message': user_arabic,
                'human_seller_response': agent_arabic
            })
    
    # Add last conversation if needed
    if current_conv and len(current_conv) >= 5 and len(conversations) < num_conversations:
        conversations.append(current_conv)
    
    return conversations[:num_conversations]


def generate_parallel_conversation(chatbot, original_conversation: List[Dict], conv_id: int) -> Dict:
    """
    Generate a parallel conversation using our pipeline.
    
    Args:
        chatbot: The multi-agent chatbot instance
        original_conversation: Original conversation with customer messages and human seller responses
        conv_id: Conversation ID for tracking
    
    Returns:
        Dictionary containing both original and generated conversations
    """
    user_id = f"parallel_conv_{conv_id}"
    
    # Reset chatbot state
    if user_id in chatbot.conversation_state:
        del chatbot.conversation_state[user_id]
    if user_id in chatbot.persona_tracker.buyer_personas:
        del chatbot.persona_tracker.buyer_personas[user_id]
    if user_id in chatbot.persona_tracker.seller_state:
        del chatbot.persona_tracker.seller_state[user_id]
    
    generated_turns = []
    
    print(f"\n{'='*80}")
    print(f"🔄 Generating Parallel Conversation {conv_id}")
    print(f"{'='*80}")
    
    for turn_idx, turn in enumerate(original_conversation, 1):
        customer_message = turn['customer_message']
        human_response = turn['human_seller_response']
        
        print(f"\n📍 Turn {turn_idx}/{len(original_conversation)}")
        print(f"👤 Customer: {customer_message[:100]}...")
        
        try:
            # Generate response using our pipeline
            result = chatbot.process_message(customer_message, user_id)
            generated_response = result.get('response', '')
            action = result.get('action', 'UNKNOWN')
            
            print(f"🤖 Generated ({action}): {generated_response[:100]}...")
            print(f"📚 Human: {human_response[:100]}...")
            
            generated_turns.append({
                'turn_number': turn_idx,
                'customer_message': customer_message,
                'human_seller_response': human_response,
                'generated_seller_response': generated_response,
                'action': action,
                'success': True
            })
            
        except Exception as e:
            print(f"❌ Error: {e}")
            generated_turns.append({
                'turn_number': turn_idx,
                'customer_message': customer_message,
                'human_seller_response': human_response,
                'generated_seller_response': f"عذراً، حدث خطأ: {str(e)}",
                'action': 'ERROR',
                'success': False
            })
    
    return {
        'conversation_id': conv_id,
        'num_turns': len(generated_turns),
        'turns': generated_turns,
        'success_rate': sum(1 for t in generated_turns if t['success']) / len(generated_turns)
    }


def save_parallel_conversations(conversations: List[Dict], output_dir: str = "eval") -> Path:
    """Save parallel conversations to JSON file"""
    output_path = Path(output_dir)
    output_path.mkdir(exist_ok=True)
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_file = output_path / f"parallel_conversations_{timestamp}.json"
    
    data = {
        'metadata': {
            'timestamp': timestamp,
            'num_conversations': len(conversations),
            'total_turns': sum(c['num_turns'] for c in conversations),
            'average_turns': sum(c['num_turns'] for c in conversations) / len(conversations),
            'overall_success_rate': sum(c['success_rate'] for c in conversations) / len(conversations)
        },
        'conversations': conversations
    }
    
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    
    print(f"\n💾 Parallel conversations saved to: {output_file}")
    return output_file


def generate_html_preview(conversations: List[Dict], output_dir: str = "eval") -> Path:
    """Generate HTML preview of parallel conversations"""
    output_path = Path(output_dir)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    html_file = output_path / f"parallel_conversations_preview_{timestamp}.html"
    
    html_content = """<!DOCTYPE html>
<html dir="rtl" lang="ar">
<head>
    <meta charset="UTF-8">
    <title>Parallel Conversations Preview</title>
    <style>
        body { font-family: Arial, sans-serif; margin: 20px; background: #f5f5f5; }
        .container { max-width: 1400px; margin: 0 auto; background: white; padding: 30px; border-radius: 10px; }
        h1 { color: #2c3e50; border-bottom: 3px solid #3498db; padding-bottom: 10px; }
        .conversation { margin: 30px 0; padding: 20px; background: #f9f9f9; border-radius: 8px; }
        .conversation-header { font-size: 1.3em; font-weight: bold; color: #34495e; margin-bottom: 15px; }
        .turn { margin: 15px 0; padding: 15px; background: white; border-radius: 5px; border-left: 4px solid #3498db; }
        .customer { background: #e3f2fd; border-left-color: #2196f3; }
        .human-seller { background: #fff3e0; border-left-color: #ff9800; }
        .generated-seller { background: #e8f5e9; border-left-color: #4caf50; }
        .label { font-weight: bold; color: #555; display: inline-block; min-width: 100px; }
        .message { margin: 5px 0; line-height: 1.6; }
        .action { display: inline-block; padding: 3px 8px; background: #3498db; color: white; 
                  border-radius: 3px; font-size: 0.85em; margin-right: 10px; }
        .stats { background: #ecf0f1; padding: 15px; border-radius: 5px; margin: 20px 0; }
        .stat-item { display: inline-block; margin: 0 20px; }
    </style>
</head>
<body>
    <div class="container">
        <h1>📊 Parallel Conversations Preview</h1>
        <p>Generated: """ + datetime.now().strftime("%Y-%m-%d %H:%M:%S") + """</p>
        
        <div class="stats">
            <h2>Overall Statistics</h2>
            <div class="stat-item">
                <strong>Total Conversations:</strong> """ + str(len(conversations)) + """
            </div>
            <div class="stat-item">
                <strong>Total Turns:</strong> """ + str(sum(c['num_turns'] for c in conversations)) + """
            </div>
            <div class="stat-item">
                <strong>Avg Turns/Conv:</strong> """ + f"{sum(c['num_turns'] for c in conversations) / len(conversations):.1f}" + """
            </div>
            <div class="stat-item">
                <strong>Success Rate:</strong> """ + f"{sum(c['success_rate'] for c in conversations) / len(conversations) * 100:.1f}%" + """
            </div>
        </div>
"""
    
    for conv in conversations:
        html_content += f"""
        <div class="conversation">
            <div class="conversation-header">
                💬 Conversation #{conv['conversation_id']} | {conv['num_turns']} turns | Success: {conv['success_rate']*100:.1f}%
            </div>
"""
        
        for turn in conv['turns']:
            html_content += f"""
            <div class="turn customer">
                <div class="message"><span class="label">👤 Customer:</span> {turn['customer_message']}</div>
            </div>
            
            <div class="turn human-seller">
                <div class="message"><span class="label">📚 Human Seller:</span> {turn['human_seller_response']}</div>
            </div>
            
            <div class="turn generated-seller">
                <div class="message">
                    <span class="action">{turn['action']}</span>
                    <span class="label">🤖 Generated Seller:</span> {turn['generated_seller_response']}
                </div>
            </div>
"""
        
        html_content += """
        </div>
"""
    
    html_content += """
    </div>
</body>
</html>
"""
    
    with open(html_file, 'w', encoding='utf-8') as f:
        f.write(html_content)
    
    print(f"📄 HTML preview saved to: {html_file}")
    return html_file


def main():
    print("🚀 Starting Parallel Conversation Generation")
    print("="*80)
    
    # Step 1: Parse original conversations from dataset
    print("\n📂 Step 1: Parsing conversations from dataset...")
    csv_path = "ppd_ready.csv"
    num_conversations = 5  # Start with 5, then scale to 50
    
    original_conversations = parse_conversations_from_dataset(csv_path, num_conversations)
    print(f"✓ Parsed {len(original_conversations)} conversations")
    print(f"✓ Average turns per conversation: {sum(len(c) for c in original_conversations) / len(original_conversations):.1f}")
    
    # Step 2: Initialize chatbot
    print("\n🤖 Step 2: Initializing chatbot...")
    chatbot = EnhancedArabicEcommerceChatbot()
    print("✓ Chatbot initialized")
    
    # Step 3: Generate parallel conversations
    print("\n⚙️  Step 3: Generating parallel conversations...")
    parallel_conversations = []
    
    for conv_id, original_conv in enumerate(original_conversations, 1):
        parallel_conv = generate_parallel_conversation(chatbot, original_conv, conv_id)
        parallel_conversations.append(parallel_conv)
    
    # Step 4: Save results
    print("\n💾 Step 4: Saving results...")
    json_file = save_parallel_conversations(parallel_conversations)
    html_file = generate_html_preview(parallel_conversations)
    
    # Step 5: Summary
    print("\n" + "="*80)
    print("✅ GENERATION COMPLETE!")
    print("="*80)
    print(f"📊 Generated {len(parallel_conversations)} parallel conversations")
    print(f"📝 Total turns: {sum(c['num_turns'] for c in parallel_conversations)}")
    print(f"✓ Success rate: {sum(c['success_rate'] for c in parallel_conversations) / len(parallel_conversations) * 100:.1f}%")
    print(f"\n📁 Output files:")
    print(f"   - JSON: {json_file}")
    print(f"   - HTML: {html_file}")
    print("\n👀 Next steps:")
    print("   1. Review HTML preview to check conversation quality")
    print("   2. If satisfied, scale to 50 conversations")
    print("   3. Prepare LLM-as-judge prompts and evaluation")


if __name__ == "__main__":
    main()
