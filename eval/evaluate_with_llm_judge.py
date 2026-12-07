"""
LLM-as-Judge Evaluation Script
Compares human baseline conversations with pipeline-generated conversations
using GPT-4 as an evaluator.
"""

import json
import os
import sys
from datetime import datetime
from typing import Dict, List, Any
import logging
from openai import OpenAI
import argparse

# Add parent directory to path to import config
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config.settings import OPENAI_API_KEY

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class LLMJudgeEvaluator:
    """Evaluates conversations using GPT-4 as a judge"""
    
    def __init__(self, api_key: str = None):
        """Initialize the evaluator with OpenAI API key"""
        self.client = OpenAI(api_key=api_key or OPENAI_API_KEY)
        self.evaluation_prompt_template = """أنت خبير في تقييم محادثات البيع والتسويق بالعربية. سيتم عرض محادثتين كاملتين: واحدة من بائع بشري وأخرى من نظام آلي.

قم بتقييم المحادثتين الكاملتين بناءً على المعايير التالية (من 1 إلى 5):

**1. الملاءمة (Relevance)**: هل تعالج المحادثة استفسارات العميل بشكل مباشر ومناسب؟
   - 1: غير ملائمة تماماً
   - 5: ملائمة تماماً وتعالج جميع نقاط الاستفسار

**2. دقة المنتج (Product Accuracy)**: هل المنتجات المذكورة حقيقية ومواصفاتها دقيقة؟
   - 1: معلومات خاطئة أو منتجات وهمية
   - 5: معلومات دقيقة تماماً ومنتجات حقيقية

**3. الطبيعية (Naturalness)**: هل اللغة طبيعية وتدفق المحادثة سلس؟
   - 1: لغة غير طبيعية أو محادثة متقطعة
   - 5: لغة طبيعية جداً وتدفق محادثة ممتاز

**4. القوة الإقناعية (Persuasiveness)**: هل تشجع على الشراء بطريقة احترافية؟
   - 1: غير مقنعة أو مزعجة/متطفلة
   - 5: مقنعة جداً ومهنية

**5. كفاءة المحادثة (Conversation Efficiency)**: هل وصلت لإتمام الصفقة بعدد مناسب من الأدوار؟
   - 1: محادثة طويلة جداً أو قصيرة جداً بدون إتمام
   - 5: عدد مثالي من الأدوار مع إتمام ناجح

**6. الجودة الإجمالية (Overall Quality)**: تقييم شامل للمحادثة الكاملة
   - 1: سيئة جداً
   - 5: ممتازة

---

**المحادثة A (من بائع بشري):**
{human_conversation}

---

**المحادثة B (من نظام آلي):**
{generated_conversation}

---

**التعليمات:**
1. قم بتقييم كل محادثة كاملة على حدة لكل معيار
2. قدم تبريراً موجزاً لكل درجة (جملة واحدة بالعربية)
3. حدد المحادثة الأفضل إجمالياً (A أو B)

**يجب أن يكون الرد بصيغة JSON التالية فقط:**
```json
{{
  "response_a_scores": {{
    "relevance": <درجة من 1-5>,
    "product_accuracy": <درجة من 1-5>,
    "naturalness": <درجة من 1-5>,
    "persuasiveness": <درجة من 1-5>,
    "conversation_efficiency": <درجة من 1-5>,
    "overall_quality": <درجة من 1-5>
  }},
  "response_b_scores": {{
    "relevance": <درجة من 1-5>,
    "product_accuracy": <درجة من 1-5>,
    "naturalness": <درجة من 1-5>,
    "persuasiveness": <درجة من 1-5>,
    "conversation_efficiency": <درجة من 1-5>,
    "overall_quality": <درجة من 1-5>
  }},
  "justifications": {{
    "response_a": {{
      "relevance": "<تبريير>",
      "product_accuracy": "<تبريير>",
      "naturalness": "<تبريير>",
      "persuasiveness": "<تبريير>",
      "conversation_efficiency": "<تبريير>",
      "overall_quality": "<تبريير>"
    }},
    "response_b": {{
      "relevance": "<تبريير>",
      "product_accuracy": "<تبريير>",
      "naturalness": "<تبريير>",
      "persuasiveness": "<تبريير>",
      "conversation_efficiency": "<تبريير>",
      "overall_quality": "<تبريير>"
    }}
  }},
  "conversation_a_turns": <عدد الأدوار>,
  "conversation_b_turns": <عدد الأدوار>,
  "conversation_a_deal_closed": <true أو false>,
  "conversation_b_deal_closed": <true أو false>,
  "winner": "<A أو B>",
  "winner_justification": "<تبريير موجز لماذا هذه المحادثة أفضل>"
}}
```
"""

    def _format_full_conversation(self, turns: List[Dict], is_human: bool = True) -> str:
        """Format conversation turns into readable text"""
        formatted = []
        
        if is_human:
            # Format human conversation (speaker: buyer/seller, utterance)
            for i, turn in enumerate(turns, 1):
                speaker = turn.get('speaker', '')
                message = turn.get('utterance', '')
                
                if speaker == 'buyer':
                    formatted.append(f"👤 العميل (دور {i}):\n{message}\n")
                elif speaker == 'seller':
                    formatted.append(f"💼 البائع (دور {i}):\n{message}\n")
        else:
            # Format generated conversation (turn, customer, bot_response)
            for turn in turns:
                turn_num = turn.get('turn', 0)
                customer_msg = turn.get('customer', '')
                bot_msg = turn.get('bot_response', '')
                
                formatted.append(f"👤 العميل (دور {turn_num}):\n{customer_msg}\n")
                formatted.append(f"🤖 البائع (دور {turn_num}):\n{bot_msg}\n")
        
        return "\n".join(formatted)
    
    def evaluate_conversation_pair(self, human_conversation: str, generated_conversation: str) -> Dict[str, Any]:
        """
        Evaluate a pair of FULL conversations using GPT-4 as judge
        
        Args:
            human_conversation: The complete human conversation (all turns)
            generated_conversation: The complete pipeline-generated conversation (all turns)
            
        Returns:
            Dict with scores, justifications, and winner
        """
        prompt = self.evaluation_prompt_template.format(
            human_conversation=human_conversation,
            generated_conversation=generated_conversation
        )
        
        try:
            response = self.client.chat.completions.create(
                model="gpt-4o",
                messages=[
                    {"role": "system", "content": "أنت خبير في تقييم محادثات البيع. قدم ردودك بصيغة JSON فقط."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.3,
                response_format={"type": "json_object"}
            )
            
            result = json.loads(response.choices[0].message.content)
            logger.info("✓ Evaluation completed successfully")
            return result
            
        except Exception as e:
            logger.error(f"Error during evaluation: {e}")
            return {
                "error": str(e),
                "response_a_scores": {},
                "response_b_scores": {},
                "justifications": {},
                "winner": "ERROR"
            }
    
    def evaluate_dataset(self, dataset_path: str) -> Dict[str, Any]:
        """
        Evaluate all conversation pairs in a dataset
        
        Args:
            dataset_path: Path to the evaluation dataset JSON file
            
        Returns:
            Dict with evaluation results for all conversations
        """
        logger.info(f"Loading dataset from: {dataset_path}")
        
        with open(dataset_path, 'r', encoding='utf-8') as f:
            dataset = json.load(f)
        
        conversation_pairs = dataset['conversation_pairs']
        total_pairs = len(conversation_pairs)
        
        logger.info(f"Found {total_pairs} conversation pairs to evaluate")
        
        results = {
            'metadata': {
                'dataset_path': dataset_path,
                'evaluation_date': datetime.now().isoformat(),
                'total_conversations': total_pairs,
                'evaluator_model': 'gpt-4o'
            },
            'individual_evaluations': [],
            'aggregate_statistics': {}
        }
        
        for idx, pair in enumerate(conversation_pairs):
            logger.info(f"\n{'='*80}")
            logger.info(f"Evaluating conversation {idx + 1}/{total_pairs}")
            logger.info(f"{'='*80}")
            
            # Extract data
            synthesized_msg = pair['synthesized_message']
            human_conv = pair['human_conversation']['turns']
            generated_conv = pair['generated_conversation']
            
            # Format FULL conversations for comparison
            human_full_text = self._format_full_conversation(human_conv, is_human=True)
            
            # Get generated conversation turns
            if isinstance(generated_conv, dict) and 'turns' in generated_conv:
                generated_full_text = self._format_full_conversation(generated_conv['turns'], is_human=False)
                gen_turns_count = len(generated_conv['turns'])
                gen_final_action = generated_conv.get('final_action', '')
            else:
                generated_full_text = "لا توجد محادثة"
                gen_turns_count = 0
                gen_final_action = ''
            
            # Count human conversation turns
            human_turns_count = len(human_conv)
            
            # Check if deals were closed
            human_deal_closed = any('شكرا' in turn.get('utterance', '') or 'تم' in turn.get('utterance', '') 
                                   for turn in human_conv if turn.get('speaker') == 'seller')
            gen_deal_closed = 'إتمام' in gen_final_action or 'CLOSE_DEAL' in gen_final_action
            
            logger.info(f"Human conversation: {human_turns_count} turns, Deal: {human_deal_closed}")
            logger.info(f"Generated conversation: {gen_turns_count} turns, Deal: {gen_deal_closed}")
            
            # Evaluate full conversations
            evaluation = self.evaluate_conversation_pair(
                human_conversation=human_full_text,
                generated_conversation=generated_full_text
            )
            
            # Store result
            results['individual_evaluations'].append({
                'conversation_id': pair['conversation_id'],
                'synthesized_message': synthesized_msg,
                'human_conversation_text': human_full_text[:500] + '...',
                'generated_conversation_text': generated_full_text[:500] + '...',
                'human_turns': human_turns_count,
                'generated_turns': gen_turns_count,
                'human_deal_closed': human_deal_closed,
                'generated_deal_closed': gen_deal_closed,
                'evaluation': evaluation
            })
            
            # Log summary
            if 'error' not in evaluation:
                winner = evaluation.get('winner', 'UNKNOWN')
                logger.info(f"Winner: {winner}")
                logger.info(f"Human scores: {evaluation.get('response_a_scores', {})}")
                logger.info(f"Generated scores: {evaluation.get('response_b_scores', {})}")
        
        # Calculate aggregate statistics
        results['aggregate_statistics'] = self._calculate_statistics(results['individual_evaluations'])
        
        return results
    
    def _calculate_statistics(self, evaluations: List[Dict]) -> Dict[str, Any]:
        """Calculate aggregate statistics from individual evaluations"""
        stats = {
            'total_conversations': len(evaluations),
            'human_wins': 0,
            'generated_wins': 0,
            'errors': 0,
            'average_scores': {
                'human': {
                    'relevance': 0,
                    'product_accuracy': 0,
                    'naturalness': 0,
                    'persuasiveness': 0,
                    'conversation_efficiency': 0,
                    'overall_quality': 0
                },
                'generated': {
                    'relevance': 0,
                    'product_accuracy': 0,
                    'naturalness': 0,
                    'persuasiveness': 0,
                    'conversation_efficiency': 0,
                    'overall_quality': 0
                }
            }
        }
        
        valid_evals = []
        
        for eval_result in evaluations:
            evaluation = eval_result['evaluation']
            
            if 'error' in evaluation:
                stats['errors'] += 1
                continue
            
            valid_evals.append(evaluation)
            
            # Count wins
            winner = evaluation.get('winner', '')
            if winner == 'A':
                stats['human_wins'] += 1
            elif winner == 'B':
                stats['generated_wins'] += 1
        
        # Calculate average scores
        if valid_evals:
            criteria = ['relevance', 'product_accuracy', 'naturalness', 'persuasiveness', 'conversation_efficiency', 'overall_quality']
            
            for criterion in criteria:
                human_scores = [e['response_a_scores'].get(criterion, 0) for e in valid_evals]
                generated_scores = [e['response_b_scores'].get(criterion, 0) for e in valid_evals]
                
                stats['average_scores']['human'][criterion] = round(sum(human_scores) / len(human_scores), 2)
                stats['average_scores']['generated'][criterion] = round(sum(generated_scores) / len(generated_scores), 2)
        
        # Win percentages
        total_valid = len(valid_evals)
        if total_valid > 0:
            stats['human_win_percentage'] = round((stats['human_wins'] / total_valid) * 100, 1)
            stats['generated_win_percentage'] = round((stats['generated_wins'] / total_valid) * 100, 1)
        
        return stats
    
    def save_results(self, results: Dict[str, Any], output_dir: str = 'eval'):
        """Save evaluation results to JSON and HTML files"""
        os.makedirs(output_dir, exist_ok=True)
        
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        json_path = os.path.join(output_dir, f'llm_judge_evaluation_{timestamp}.json')
        html_path = os.path.join(output_dir, f'llm_judge_report_{timestamp}.html')
        
        # Save JSON
        with open(json_path, 'w', encoding='utf-8') as f:
            json.dump(results, f, ensure_ascii=False, indent=2)
        
        # Generate HTML report
        html_content = self._generate_html_report(results)
        with open(html_path, 'w', encoding='utf-8') as f:
            f.write(html_content)
        
        logger.info(f"\n{'='*80}")
        logger.info("✅ EVALUATION COMPLETE!")
        logger.info(f"{'='*80}")
        logger.info(f"\n📁 Output files:")
        logger.info(f"   - JSON: {json_path}")
        logger.info(f"   - HTML: {html_path}")
        
        return json_path, html_path
    
    def _generate_html_report(self, results: Dict[str, Any]) -> str:
        """Generate HTML report from evaluation results"""
        stats = results['aggregate_statistics']
        
        html = f"""<!DOCTYPE html>
<html dir="rtl" lang="ar">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>LLM Judge Evaluation Report</title>
    <style>
        body {{ font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; margin: 20px; background: #f5f5f5; }}
        .header {{ background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; padding: 30px; border-radius: 10px; margin-bottom: 30px; }}
        .stats-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(250px, 1fr)); gap: 20px; margin-bottom: 30px; }}
        .stat-card {{ background: white; padding: 25px; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); text-align: center; }}
        .stat-value {{ font-size: 48px; font-weight: bold; color: #667eea; margin-bottom: 10px; }}
        .stat-label {{ color: #666; font-size: 14px; }}
        .scores-comparison {{ background: white; padding: 25px; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); margin-bottom: 30px; }}
        .score-row {{ display: grid; grid-template-columns: 200px 1fr 1fr; gap: 20px; padding: 15px 0; border-bottom: 1px solid #eee; }}
        .score-label {{ font-weight: bold; color: #333; }}
        .score-bar {{ height: 30px; border-radius: 5px; display: flex; align-items: center; padding: 0 10px; color: white; font-weight: bold; }}
        .human-bar {{ background: linear-gradient(90deg, #43e97b 0%, #38f9d7 100%); }}
        .generated-bar {{ background: linear-gradient(90deg, #fa709a 0%, #fee140 100%); }}
        .conversation {{ background: white; padding: 25px; margin-bottom: 20px; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); }}
        .winner-badge {{ display: inline-block; padding: 5px 15px; border-radius: 20px; font-weight: bold; color: white; }}
        .winner-human {{ background: #43e97b; }}
        .winner-generated {{ background: #fa709a; }}
        .message-box {{ background: #f8f9fa; padding: 15px; border-radius: 5px; margin: 10px 0; border-left: 4px solid #667eea; }}
        .response-box {{ background: #e8f5e9; padding: 15px; border-radius: 5px; margin: 10px 0; border-left: 4px solid #43e97b; }}
        .generated-box {{ background: #fff3e0; padding: 15px; border-radius: 5px; margin: 10px 0; border-left: 4px solid #ff9800; }}
        .scores-table {{ width: 100%; margin-top: 15px; }}
        .scores-table td {{ padding: 8px; }}
        .justification {{ font-style: italic; color: #666; font-size: 14px; }}
    </style>
</head>
<body>
    <div class="header">
        <h1>🎯 LLM Judge Evaluation Report</h1>
        <p>تقييم مقارن بين محادثات البائعين البشريين والنظام الآلي</p>
        <p>تاريخ التقييم: {results['metadata']['evaluation_date']}</p>
        <p>نموذج التقييم: {results['metadata']['evaluator_model']}</p>
    </div>
    
    <div class="stats-grid">
        <div class="stat-card">
            <div class="stat-value">{stats['total_conversations']}</div>
            <div class="stat-label">إجمالي المحادثات</div>
        </div>
        <div class="stat-card">
            <div class="stat-value">{stats['human_wins']}</div>
            <div class="stat-label">فوز البشري ({stats.get('human_win_percentage', 0)}%)</div>
        </div>
        <div class="stat-card">
            <div class="stat-value">{stats['generated_wins']}</div>
            <div class="stat-label">فوز النظام الآلي ({stats.get('generated_win_percentage', 0)}%)</div>
        </div>
        <div class="stat-card">
            <div class="stat-value">{stats['errors']}</div>
            <div class="stat-label">أخطاء التقييم</div>
        </div>
    </div>
    
    <div class="scores-comparison">
        <h2>📊 مقارنة متوسط الدرجات</h2>
"""
        
        criteria_labels = {
            'relevance': 'الملاءمة',
            'product_accuracy': 'دقة المنتج',
            'naturalness': 'الطبيعية',
            'persuasiveness': 'القوة الإقناعية',
            'conversation_efficiency': 'كفاءة المحادثة',
            'overall_quality': 'الجودة الإجمالية'
        }
        
        for criterion, label in criteria_labels.items():
            human_score = stats['average_scores']['human'].get(criterion, 0)
            generated_score = stats['average_scores']['generated'].get(criterion, 0)
            human_width = (human_score / 5) * 100
            generated_width = (generated_score / 5) * 100
            
            html += f"""
        <div class="score-row">
            <div class="score-label">{label}</div>
            <div class="score-bar human-bar" style="width: {human_width}%;">{human_score}/5</div>
            <div class="score-bar generated-bar" style="width: {generated_width}%;">{generated_score}/5</div>
        </div>
"""
        
        html += """
    </div>
    
    <h2>📝 تفاصيل كل محادثة</h2>
"""
        
        for eval_result in results['individual_evaluations']:
            conv_id = eval_result['conversation_id']
            evaluation = eval_result['evaluation']
            
            if 'error' in evaluation:
                html += f"""
    <div class="conversation">
        <h3>المحادثة {conv_id} - ❌ خطأ في التقييم</h3>
        <p>Error: {evaluation['error']}</p>
    </div>
"""
                continue
            
            winner = evaluation.get('winner', 'UNKNOWN')
            winner_class = 'winner-human' if winner == 'A' else 'winner-generated'
            winner_text = 'البشري' if winner == 'A' else 'النظام الآلي'
            
            html += f"""
    <div class="conversation">
        <h3>المحادثة {conv_id} <span class="{winner_class} winner-badge">الفائز: {winner_text}</span></h3>
        
        <div style="background: #e3f2fd; padding: 15px; border-radius: 5px; margin: 15px 0;">
            <h4>📊 إحصائيات المحادثة:</h4>
            <p>👤 البشري: {eval_result.get('human_turns', 0)} دورة - {('✅ تم الإتمام' if eval_result.get('human_deal_closed') else '❌ لم يتم الإتمام')}</p>
            <p>🤖 النظام: {eval_result.get('generated_turns', 0)} دورة - {('✅ تم الإتمام' if eval_result.get('generated_deal_closed') else '❌ لم يتم الإتمام')}</p>
        </div>
        
        <h4>رسالة العميل الأولية:</h4>
        <div class="message-box">{eval_result['synthesized_message']}</div>
        
        <h4>المحادثة البشرية (A) - عينة:</h4>
        <div class="response-box">{eval_result.get('human_conversation_text', 'لا توجد بيانات')}</div>
        
        <h4>المحادثة الآلية (B) - عينة:</h4>
        <div class="generated-box">{eval_result.get('generated_conversation_text', 'لا توجد بيانات')}</div>
        
        <h4>الدرجات والتبريرات:</h4>
        <table class="scores-table">
            <tr>
                <th>المعيار</th>
                <th>البشري (A)</th>
                <th>النظام الآلي (B)</th>
            </tr>
"""
            
            for criterion, label in criteria_labels.items():
                human_score = evaluation['response_a_scores'].get(criterion, 0)
                generated_score = evaluation['response_b_scores'].get(criterion, 0)
                human_just = evaluation['justifications']['response_a'].get(criterion, '')
                generated_just = evaluation['justifications']['response_b'].get(criterion, '')
                
                html += f"""
            <tr>
                <td><strong>{label}</strong></td>
                <td>{human_score}/5<br><span class="justification">{human_just}</span></td>
                <td>{generated_score}/5<br><span class="justification">{generated_just}</span></td>
            </tr>
"""
            
            html += f"""
        </table>
        
        <h4>تبرير الفائز:</h4>
        <p>{evaluation.get('winner_justification', '')}</p>
    </div>
"""
        
        html += """
</body>
</html>
"""
        
        return html


def main():
    parser = argparse.ArgumentParser(description='Evaluate conversations using LLM as judge')
    parser.add_argument('--dataset', type=str, required=True, help='Path to evaluation dataset JSON')
    parser.add_argument('--output-dir', type=str, default='eval', help='Output directory for results')
    
    args = parser.parse_args()
    
    print("\n" + "="*80)
    print("🎯 LLM JUDGE EVALUATION")
    print("="*80 + "\n")
    
    evaluator = LLMJudgeEvaluator()
    results = evaluator.evaluate_dataset(args.dataset)
    evaluator.save_results(results, args.output_dir)
    
    # Print summary
    stats = results['aggregate_statistics']
    print(f"\n📊 Summary:")
    print(f"   - Human wins: {stats['human_wins']} ({stats.get('human_win_percentage', 0)}%)")
    print(f"   - Generated wins: {stats['generated_wins']} ({stats.get('generated_win_percentage', 0)}%)")
    print(f"   - Errors: {stats['errors']}")


if __name__ == '__main__':
    main()
