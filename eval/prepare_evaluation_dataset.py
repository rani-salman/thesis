"""
Prepare Evaluation Dataset Script
==================================
Creates synthesized initial messages from human conversations (first 2-3 turns)
and generates parallel conversations for fair comparison.

Usage:
    python eval/prepare_evaluation_dataset.py --count 50
"""

import pandas as pd
import json
import os
import sys
from datetime import datetime
from pathlib import Path
import logging
from typing import Dict, List, Any
import argparse

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.enhanced_chatbot_pipeline import EnhancedArabicEcommerceChatbot
from src.arabic_nlp import ArabicNLPManager
from eval.customer_simulator import (
    determine_customer_intent_from_seller_action,
    generate_customer_response_from_seller_message,
    should_customer_accept_offer
)

# Setup detailed logging to file
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('evaluation_debug.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


class EvaluationDatasetPreparer:
    """Prepares evaluation dataset with synthesized messages and parallel conversations"""
    
    def __init__(self, dataset_path: str = "ppd_ready.csv"):
        self.dataset_path = dataset_path
        self.nlp_manager = ArabicNLPManager()
        self.chatbot = None  # Initialize when needed
        
    def parse_conversations(self) -> List[Dict[str, Any]]:
        """Parse conversations from CSV dataset by chunking into segments"""
        logger.info(f"📂 Loading dataset from: {self.dataset_path}")
        
        df = pd.read_csv(self.dataset_path)
        conversations = []
        
        # Conversations are separated by rows where USER == AGENT (e.g., 1,1 or 2,2)
        # These separator rows mark conversation boundaries
        
        conversations = []
        current_conv = []
        
        for idx, row in df.iterrows():
            user_col = row.get('USER', '')
            agent_col = row.get('AGENT', '')
            user_msg = str(row.get('UserArabic', '')).strip()
            agent_msg = str(row.get('AgentArabic', '')).strip()
            
            # Check if this is a conversation separator row (USER == AGENT)
            if not pd.isna(user_col) and not pd.isna(agent_col) and user_col == agent_col:
                # Save previous conversation if it has content
                if current_conv and len(current_conv) >= 6:  # At least 3 turn pairs
                    conversations.append({
                        'conversation_id': len(conversations),
                        'turns': current_conv.copy()
                    })
                    current_conv = []
                continue
            
            # Skip rows with missing Arabic text
            if user_msg in ['nan', '', '1'] or agent_msg in ['nan', '', '1']:
                continue
            
            # Add turns to current conversation
            if user_msg:
                current_conv.append({'speaker': 'buyer', 'utterance': user_msg})
            if agent_msg:
                current_conv.append({'speaker': 'seller', 'utterance': agent_msg})
        
        # Add last conversation if exists
        if current_conv and len(current_conv) >= 6:  # At least 3 turn pairs
            conversations.append({
                'conversation_id': len(conversations),
                'turns': current_conv
            })
        
        logger.info(f"✓ Parsed {len(conversations)} conversations from dataset")
        return conversations
    
    def synthesize_initial_message(self, conversation: Dict[str, Any], turns_to_use: int = 3) -> str:
        """
        Synthesize a natural initial message from first 2-3 customer turns
        
        Args:
            conversation: Conversation dict with turns
            turns_to_use: Number of customer turns to synthesize (2-3)
            
        Returns:
            Synthesized initial message combining requirements
        """
        # Extract first N customer messages
        customer_messages = []
        for turn in conversation['turns']:
            if turn['speaker'] == 'buyer':
                customer_messages.append(turn['utterance'])
                if len(customer_messages) >= turns_to_use:
                    break
        
        if not customer_messages:
            return ""
        
        # If only one message and it's substantive, use it
        if len(customer_messages) == 1 and len(customer_messages[0]) > 20:
            return customer_messages[0]
        
        # Synthesize multiple messages into one
        combined_text = "\n".join([f"- {msg}" for msg in customer_messages])
        
        prompt = f"""دمج رسائل العميل التالية في رسالة واحدة طبيعية ومختصرة (30-50 كلمة) تحتوي على جميع المتطلبات:

{combined_text}

اكتب رسالة واحدة كما لو كان العميل يقولها في البداية. لا تضف معلومات جديدة، فقط ادمج المتطلبات بشكل طبيعي.
مثال: "مرحبا، أريد شراء كمبيوتر محمول HP رخيص مع معالج I7"

الرسالة المدمجة:"""
        
        try:
            if self.nlp_manager.openai_client:
                response = self.nlp_manager.openai_client.chat.completions.create(
                    model="gpt-4o",
                    messages=[
                        {"role": "system", "content": "أنت خبير في دمج النصوص العربية بشكل طبيعي"},
                        {"role": "user", "content": prompt}
                    ],
                    max_tokens=150,
                    temperature=0.3
                )
                synthesized = response.choices[0].message.content.strip()
                # Remove quotes if present
                synthesized = synthesized.strip('"').strip("'").strip()
                return synthesized
            else:
                # Fallback: just combine with "و"
                return " و".join(customer_messages)
                
        except Exception as e:
            logger.error(f"Error synthesizing message: {e}")
            # Fallback: just use first message
            return customer_messages[0]
    
    def generate_parallel_conversation(self, initial_message: str, conv_id: int) -> Dict[str, Any]:
        """Generate a full multi-turn conversation using the pipeline with customer simulator"""
        if not self.chatbot:
            logger.info("🤖 Initializing chatbot for parallel generation...")
            self.chatbot = EnhancedArabicEcommerceChatbot()
        
        user_id = f"eval_user_{conv_id}"
        conversation_turns = []
        current_message = initial_message
        max_turns = 20  # Safety limit
        
        logger.info(f"  🔄 Generating full multi-turn conversation {conv_id}...")
        
        for turn_num in range(1, max_turns + 1):
            try:
                # Process message through pipeline
                result = self.chatbot.process_message(current_message, user_id)
                
                bot_response = result.get('response', '')
                action = result.get('action', '')
                
                # Store turn
                conversation_turns.append({
                    'turn': turn_num,
                    'customer': current_message,
                    'bot_response': bot_response,
                    'action': action,
                    'intent': result.get('intent'),
                    'products_shown': len(result.get('products', []))
                })
                
                logger.info(f"    Turn {turn_num}: {action}")
                
                # Check if conversation should end
                if action in ['إتمام الصفقة', 'CLOSE_DEAL', 'إنهاء المحادثة', 'TERMINATE']:
                    logger.info(f"    ✓ Conversation {conv_id} ended at turn {turn_num} with action: {action}")
                    break
                
                # Generate next customer response using simulator
                customer_intent = determine_customer_intent_from_seller_action(action, turn_num)
                
                # Use the chatbot's OpenAI client
                current_message = generate_customer_response_from_seller_message(
                    bot_response,
                    customer_intent,
                    self.chatbot.nlp_manager.openai_client
                )
                
                logger.info(f"    Customer intent: {customer_intent}")
                
            except Exception as e:
                logger.error(f"Error in turn {turn_num}: {e}")
                break
        
        return {
            'conversation_id': conv_id,
            'initial_message': initial_message,
            'turns': conversation_turns,
            'total_turns': len(conversation_turns),
            'final_action': conversation_turns[-1]['action'] if conversation_turns else None
        }
    
    def prepare_evaluation_dataset(self, target_count: int = 50) -> Dict[str, Any]:
        """
        Main method: Prepare complete evaluation dataset
        
        Returns:
            Dictionary containing:
            - human_conversations: Original human conversations
            - synthesized_messages: Initial messages created from first 2-3 turns
            - generated_conversations: Pipeline-generated conversations
            - mapping: Links human → synthesized → generated
        """
        logger.info(f"🚀 Preparing evaluation dataset for {target_count} conversations")
        logger.info("=" * 80)
        
        # Step 1: Parse human conversations
        all_human_conversations = self.parse_conversations()
        
        # Limit to target count
        human_conversations = all_human_conversations[:target_count]
        logger.info(f"📊 Using {len(human_conversations)} human conversations (requested: {target_count})")
        
        # Step 2: Synthesize initial messages
        logger.info("\n📝 Step 2: Synthesizing initial messages from first 2-3 turns...")
        synthesized_data = []
        
        for i, conv in enumerate(human_conversations, 1):
            synthesized_msg = self.synthesize_initial_message(conv, turns_to_use=3)
            synthesized_data.append({
                'conversation_id': conv['conversation_id'],
                'synthesized_message': synthesized_msg,
                'original_first_3_turns': conv['turns'][:6]  # First 3 customer turns (6 total with seller)
            })
            
            if i % 10 == 0:
                logger.info(f"  ✓ Synthesized {i}/{len(human_conversations)} messages")
        
        logger.info(f"✓ Completed synthesis for {len(synthesized_data)} conversations")
        
        # Step 3: Generate parallel conversations
        logger.info("\n🤖 Step 3: Generating parallel conversations with pipeline...")
        generated_conversations = []
        
        for i, synth_data in enumerate(synthesized_data, 1):
            generated_conv = self.generate_parallel_conversation(
                synth_data['synthesized_message'],
                synth_data['conversation_id']
            )
            generated_conversations.append(generated_conv)
            
            if i % 10 == 0:
                logger.info(f"  ✓ Generated {i}/{len(synthesized_data)} conversations")
        
        logger.info(f"✓ Completed generation for {len(generated_conversations)} conversations")
        
        # Step 4: Create evaluation dataset
        evaluation_dataset = {
            'metadata': {
                'created_at': datetime.now().isoformat(),
                'total_conversations': len(human_conversations),
                'dataset_source': self.dataset_path,
                'synthesis_method': 'first_2-3_customer_turns',
                'description': 'Evaluation dataset with human baseline and pipeline-generated conversations'
            },
            'human_conversations': human_conversations,
            'synthesized_messages': synthesized_data,
            'generated_conversations': generated_conversations,
            'conversation_pairs': [
                {
                    'conversation_id': conv['conversation_id'],
                    'synthesized_message': synthesized_data[i]['synthesized_message'],
                    'human_conversation': conv,
                    'generated_conversation': generated_conversations[i]
                }
                for i, conv in enumerate(human_conversations)
            ]
        }
        
        return evaluation_dataset
    
    def save_dataset(self, dataset: Dict[str, Any], output_dir: str = "eval"):
        """Save evaluation dataset to JSON file"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_path = Path(output_dir) / f"evaluation_dataset_{timestamp}.json"
        
        logger.info(f"\n💾 Saving evaluation dataset to: {output_path}")
        
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(dataset, f, ensure_ascii=False, indent=2)
        
        logger.info(f"✓ Dataset saved successfully")
        
        # Also create a preview HTML
        self._create_preview_html(dataset, output_dir, timestamp)
        
        return output_path
    
    def _create_preview_html(self, dataset: Dict[str, Any], output_dir: str, timestamp: str):
        """Create HTML preview of evaluation dataset"""
        html_path = Path(output_dir) / f"evaluation_dataset_preview_{timestamp}.html"
        
        html_content = f"""<!DOCTYPE html>
<html dir="rtl" lang="ar">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Evaluation Dataset Preview</title>
    <style>
        body {{ font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; margin: 20px; background: #f5f5f5; }}
        .header {{ background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; padding: 30px; border-radius: 10px; margin-bottom: 30px; }}
        .stats {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 15px; margin-bottom: 30px; }}
        .stat-card {{ background: white; padding: 20px; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); }}
        .stat-value {{ font-size: 32px; font-weight: bold; color: #667eea; }}
        .stat-label {{ color: #666; margin-top: 5px; }}
        .conversation-pair {{ background: white; padding: 20px; margin-bottom: 20px; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); }}
        .section-title {{ font-size: 18px; font-weight: bold; color: #333; margin-bottom: 15px; padding-bottom: 10px; border-bottom: 2px solid #667eea; }}
        .message {{ padding: 12px; margin: 8px 0; border-radius: 6px; }}
        .synthesized {{ background: #e3f2fd; border-left: 4px solid #2196f3; }}
        .human-turn {{ background: #f1f8e9; border-left: 4px solid #8bc34a; }}
        .generated-turn {{ background: #fff3e0; border-left: 4px solid #ff9800; }}
        .speaker {{ font-weight: bold; color: #555; margin-bottom: 5px; }}
        .turn-num {{ color: #999; font-size: 12px; }}
    </style>
</head>
<body>
    <div class="header">
        <h1>📊 Evaluation Dataset Preview</h1>
        <p>Created: {dataset['metadata']['created_at']}</p>
        <p>Total Conversations: {dataset['metadata']['total_conversations']}</p>
    </div>
    
    <div class="stats">
        <div class="stat-card">
            <div class="stat-value">{len(dataset['human_conversations'])}</div>
            <div class="stat-label">Human Conversations</div>
        </div>
        <div class="stat-card">
            <div class="stat-value">{len(dataset['generated_conversations'])}</div>
            <div class="stat-label">Generated Conversations</div>
        </div>
        <div class="stat-card">
            <div class="stat-value">{len(dataset['synthesized_messages'])}</div>
            <div class="stat-label">Synthesized Messages</div>
        </div>
    </div>
"""
        
        # Show first 5 conversation pairs as preview
        for pair in dataset['conversation_pairs'][:5]:
            conv_id = pair['conversation_id']
            synth_msg = pair['synthesized_message']
            human_conv = pair['human_conversation']
            gen_conv = pair['generated_conversation']
            
            html_content += f"""
    <div class="conversation-pair">
        <h3>Conversation {conv_id}</h3>
        
        <div class="section-title">📝 Synthesized Initial Message</div>
        <div class="message synthesized">
            {synth_msg}
        </div>
        
        <div class="section-title">👤 Human Conversation (First 3 turns)</div>
"""
            for i, turn in enumerate(human_conv['turns'][:6], 1):
                speaker_label = "🗣️ Customer" if turn['speaker'] == 'buyer' else "💼 Seller"
                html_content += f"""
        <div class="message human-turn">
            <div class="speaker">{speaker_label} <span class="turn-num">(Turn {i})</span></div>
            {turn['utterance']}
        </div>
"""
            
            html_content += f"""
        <div class="section-title">🤖 Generated Response</div>
"""
            for turn in gen_conv['turns']:
                html_content += f"""
        <div class="message generated-turn">
            <div class="speaker">🤖 Bot Response <span class="turn-num">(Action: {turn.get('action', 'N/A')})</span></div>
            {turn['bot_response']}
        </div>
"""
            
            html_content += """
    </div>
"""
        
        html_content += """
    <p style="text-align: center; color: #999; margin-top: 40px;">
        Showing first 5 conversation pairs. Full dataset in JSON file.
    </p>
</body>
</html>
"""
        
        with open(html_path, 'w', encoding='utf-8') as f:
            f.write(html_content)
        
        logger.info(f"📄 HTML preview saved to: {html_path}")


def main():
    parser = argparse.ArgumentParser(description='Prepare evaluation dataset with synthesized messages')
    parser.add_argument('--count', type=int, default=50, help='Number of conversations to prepare (default: 50)')
    parser.add_argument('--dataset', type=str, default='ppd_ready.csv', help='Path to human conversation dataset')
    
    args = parser.parse_args()
    
    print("\n" + "="*80)
    print("📊 EVALUATION DATASET PREPARATION")
    print("="*80 + "\n")
    
    preparer = EvaluationDatasetPreparer(dataset_path=args.dataset)
    dataset = preparer.prepare_evaluation_dataset(target_count=args.count)
    output_path = preparer.save_dataset(dataset)
    
    print("\n" + "="*80)
    print("✅ DATASET PREPARATION COMPLETE!")
    print("="*80)
    print(f"\n📁 Output files:")
    print(f"   - JSON: {output_path}")
    print(f"   - HTML: {output_path.parent / output_path.name.replace('.json', '_preview.html')}")
    print(f"\n📊 Dataset summary:")
    print(f"   - Total conversation pairs: {len(dataset['conversation_pairs'])}")
    print(f"   - Ready for LLM-as-judge evaluation!")
    print("\n")


if __name__ == "__main__":
    main()
