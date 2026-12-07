"""
LLM-as-Judge Evaluation System

Evaluates generated conversations against human baseline using LLM judges.
Focuses on: Negotiation Quality, Answer Quality, and Strategy Reasoning.
"""

import sys
import json
from pathlib import Path
from typing import List, Dict, Tuple
from datetime import datetime
import openai
from openai import OpenAI
import os

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))


# Evaluation Prompt Templates
NEGOTIATION_QUALITY_PROMPT = """أنت خبير في تقييم جودة المفاوضات التجارية. سيتم تقديم محادثتين لك:
1. المحادثة الأصلية (من بائع بشري)
2. المحادثة المولدة (من نظام آلي)

قم بتقييم المحادثة المولدة مقارنة بالمحادثة الأصلية من حيث **جودة التفاوض** على المعايير التالية:

**معايير التقييم:**
1. **اتباع نمط العرض والعرض المضاد** (0-10): هل يتبع النظام نمط offer → counteroffer → concession؟
2. **مرونة التفاوض** (0-10): هل يظهر النظام مرونة في تعديل العروض؟
3. **إدارة التوقعات** (0-10): هل يدير البائع توقعات العميل بشكل واقعي؟
4. **التقدم نحو الصفقة** (0-10): هل تتقدم المحادثة بشكل منطقي نحو إتمام الصفقة؟

**المحادثة الأصلية (Human Seller):**
{human_conversation}

**المحادثة المولدة (Generated Seller):**
{generated_conversation}

**قدم تقييمك بصيغة JSON:**
{{
  "offer_counteroffer_pattern": {{
    "score": <0-10>,
    "explanation": "<شرح مختصر بالعربية>"
  }},
  "negotiation_flexibility": {{
    "score": <0-10>,
    "explanation": "<شرح مختصر بالعربية>"
  }},
  "expectation_management": {{
    "score": <0-10>,
    "explanation": "<شرح مختصر بالعربية>"
  }},
  "deal_progression": {{
    "score": <0-10>,
    "explanation": "<شرح مختصر بالعربية>"
  }},
  "overall_negotiation_score": <متوسط الدرجات>,
  "overall_comment": "<تعليق عام بالعربية>"
}}
"""

ANSWER_QUALITY_PROMPT = """أنت خبير في تقييم جودة الإجابات في محادثات خدمة العملاء. سيتم تقديم محادثتين لك:
1. المحادثة الأصلية (من بائع بشري)
2. المحادثة المولدة (من نظام آلي)

قم بتقييم المحادثة المولدة مقارنة بالمحادثة الأصلية من حيث **جودة الإجابات** على المعايير التالية:

**معايير التقييم:**
1. **الملاءمة** (0-10): هل الإجابات ذات صلة مباشرة بأسئلة العميل؟
2. **الدقة** (0-10): هل المعلومات المقدمة دقيقة ومحددة؟
3. **الوضوح** (0-10): هل الإجابات واضحة وسهلة الفهم؟
4. **الاكتمال** (0-10): هل تجيب الردود بشكل كامل على استفسارات العميل؟

**المحادثة الأصلية (Human Seller):**
{human_conversation}

**المحادثة المولدة (Generated Seller):**
{generated_conversation}

**قدم تقييمك بصيغة JSON:**
{{
  "relevance": {{
    "score": <0-10>,
    "explanation": "<شرح مختصر بالعربية>"
  }},
  "accuracy": {{
    "score": <0-10>,
    "explanation": "<شرح مختصر بالعربية>"
  }},
  "clarity": {{
    "score": <0-10>,
    "explanation": "<شرح مختصر بالعربية>"
  }},
  "completeness": {{
    "score": <0-10>,
    "explanation": "<شرح مختصر بالعربية>"
  }},
  "overall_answer_quality_score": <متوسط الدرجات>,
  "overall_comment": "<تعليق عام بالعربية>"
}}
"""

STRATEGY_REASONING_PROMPT = """أنت خبير في تقييم استراتيجيات البيع والتسويق. سيتم تقديم محادثتين لك:
1. المحادثة الأصلية (من بائع بشري)
2. المحادثة المولدة (من نظام آلي)

قم بتقييم المحادثة المولدة مقارنة بالمحادثة الأصلية من حيث **الاستراتيجية والمنطق** على المعايير التالية:

**معايير التقييم:**
1. **تماسك الاستراتيجية** (0-10): هل تتبع الردود استراتيجية بيع متماسكة؟
2. **التكيف مع العميل** (0-10): هل يتكيف النظام مع احتياجات ونمط العميل؟
3. **المنطق التسلسلي** (0-10): هل كل رد يبني منطقياً على الردود السابقة؟
4. **التوجيه نحو الشراء** (0-10): هل توجه الردود العميل تدريجياً نحو قرار الشراء؟

**المحادثة الأصلية (Human Seller):**
{human_conversation}

**المحادثة المولدة (Generated Seller):**
{generated_conversation}

**قدم تقييمك بصيغة JSON:**
{{
  "strategy_coherence": {{
    "score": <0-10>,
    "explanation": "<شرح مختصر بالعربية>"
  }},
  "customer_adaptation": {{
    "score": <0-10>,
    "explanation": "<شرح مختصر بالعربية>"
  }},
  "sequential_logic": {{
    "score": <0-10>,
    "explanation": "<شرح مختصر بالعربية>"
  }},
  "purchase_guidance": {{
    "score": <0-10>,
    "explanation": "<شرح مختصر بالعربية>"
  }},
  "overall_strategy_score": <متوسط الدرجات>,
  "overall_comment": "<تعليق عام بالعربية>"
}}
"""


def format_conversation_for_evaluation(turns: List[Dict], role: str) -> str:
    """
    Format conversation turns into readable text for LLM evaluation.
    
    Args:
        turns: List of turn dictionaries
        role: Either 'human' or 'generated'
    """
    conversation_text = ""
    for turn in turns:
        customer_msg = turn['customer_message']
        
        if role == 'human':
            seller_msg = turn['human_seller_response']
        else:
            seller_msg = turn['generated_seller_response']
        
        conversation_text += f"\n👤 العميل (Turn {turn['turn_number']}): {customer_msg}\n"
        conversation_text += f"🛍️ البائع (Turn {turn['turn_number']}): {seller_msg}\n"
        conversation_text += "-" * 80 + "\n"
    
    return conversation_text


def evaluate_with_llm(prompt: str, model: str = "gpt-4o-mini") -> Dict:
    """
    Send evaluation prompt to LLM and parse JSON response.
    
    Args:
        prompt: The evaluation prompt
        model: OpenAI model to use (gpt-4, gpt-4o-mini, etc.)
    
    Returns:
        Parsed JSON evaluation
    """
    client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
    
    try:
        response = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": "أنت خبير في تقييم المحادثات التجارية. قدم تقييماً دقيقاً بصيغة JSON."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.3,
            response_format={"type": "json_object"}
        )
        
        result = json.loads(response.choices[0].message.content)
        return result
        
    except Exception as e:
        print(f"❌ Error calling LLM: {e}")
        return {"error": str(e)}


def evaluate_conversation(conversation: Dict, model: str = "gpt-4o-mini") -> Dict:
    """
    Evaluate a single conversation on all three dimensions.
    
    Args:
        conversation: Conversation dictionary with turns
        model: LLM model to use for evaluation
    
    Returns:
        Complete evaluation results
    """
    conv_id = conversation['conversation_id']
    turns = conversation['turns']
    
    print(f"\n{'='*80}")
    print(f"🔍 Evaluating Conversation #{conv_id}")
    print(f"{'='*80}")
    
    # Format conversations
    human_conv = format_conversation_for_evaluation(turns, 'human')
    generated_conv = format_conversation_for_evaluation(turns, 'generated')
    
    evaluation_results = {
        'conversation_id': conv_id,
        'num_turns': len(turns),
        'model_used': model
    }
    
    # 1. Negotiation Quality
    print("\n📊 Evaluating Negotiation Quality...")
    negotiation_prompt = NEGOTIATION_QUALITY_PROMPT.format(
        human_conversation=human_conv,
        generated_conversation=generated_conv
    )
    negotiation_eval = evaluate_with_llm(negotiation_prompt, model)
    evaluation_results['negotiation_quality'] = negotiation_eval
    print(f"✓ Negotiation Score: {negotiation_eval.get('overall_negotiation_score', 'N/A')}/10")
    
    # 2. Answer Quality
    print("\n📝 Evaluating Answer Quality...")
    answer_prompt = ANSWER_QUALITY_PROMPT.format(
        human_conversation=human_conv,
        generated_conversation=generated_conv
    )
    answer_eval = evaluate_with_llm(answer_prompt, model)
    evaluation_results['answer_quality'] = answer_eval
    print(f"✓ Answer Quality Score: {answer_eval.get('overall_answer_quality_score', 'N/A')}/10")
    
    # 3. Strategy Reasoning
    print("\n🎯 Evaluating Strategy Reasoning...")
    strategy_prompt = STRATEGY_REASONING_PROMPT.format(
        human_conversation=human_conv,
        generated_conversation=generated_conv
    )
    strategy_eval = evaluate_with_llm(strategy_prompt, model)
    evaluation_results['strategy_reasoning'] = strategy_eval
    print(f"✓ Strategy Score: {strategy_eval.get('overall_strategy_score', 'N/A')}/10")
    
    # Calculate overall score
    scores = [
        negotiation_eval.get('overall_negotiation_score', 0),
        answer_eval.get('overall_answer_quality_score', 0),
        strategy_eval.get('overall_strategy_score', 0)
    ]
    evaluation_results['overall_score'] = sum(scores) / len(scores) if scores else 0
    
    print(f"\n✅ Overall Score: {evaluation_results['overall_score']:.2f}/10")
    
    return evaluation_results


def evaluate_all_conversations(json_file: Path, model: str = "gpt-4o-mini") -> Dict:
    """
    Evaluate all conversations in the parallel conversations JSON file.
    
    Args:
        json_file: Path to parallel_conversations JSON file
        model: LLM model to use
    
    Returns:
        Complete evaluation results for all conversations
    """
    print("🚀 Starting LLM-as-Judge Evaluation")
    print("="*80)
    
    # Load parallel conversations
    with open(json_file, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    conversations = data['conversations']
    print(f"📊 Loaded {len(conversations)} conversations")
    print(f"🤖 Using model: {model}")
    
    # Evaluate each conversation
    all_evaluations = []
    for conversation in conversations:
        evaluation = evaluate_conversation(conversation, model)
        all_evaluations.append(evaluation)
    
    # Calculate aggregate statistics
    overall_scores = [e['overall_score'] for e in all_evaluations]
    negotiation_scores = [e['negotiation_quality'].get('overall_negotiation_score', 0) for e in all_evaluations]
    answer_scores = [e['answer_quality'].get('overall_answer_quality_score', 0) for e in all_evaluations]
    strategy_scores = [e['strategy_reasoning'].get('overall_strategy_score', 0) for e in all_evaluations]
    
    aggregate_stats = {
        'num_conversations': len(conversations),
        'model_used': model,
        'timestamp': datetime.now().isoformat(),
        'average_overall_score': sum(overall_scores) / len(overall_scores),
        'average_negotiation_score': sum(negotiation_scores) / len(negotiation_scores),
        'average_answer_quality_score': sum(answer_scores) / len(answer_scores),
        'average_strategy_score': sum(strategy_scores) / len(strategy_scores),
        'min_score': min(overall_scores),
        'max_score': max(overall_scores)
    }
    
    results = {
        'metadata': aggregate_stats,
        'evaluations': all_evaluations
    }
    
    return results


def save_evaluation_results(results: Dict, output_dir: str = "eval") -> Path:
    """Save evaluation results to JSON file"""
    output_path = Path(output_dir)
    output_path.mkdir(exist_ok=True)
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_file = output_path / f"llm_judge_evaluation_{timestamp}.json"
    
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    
    print(f"\n💾 Evaluation results saved to: {output_file}")
    return output_file


def generate_evaluation_report_html(results: Dict, output_dir: str = "eval") -> Path:
    """Generate HTML report of evaluation results"""
    output_path = Path(output_dir)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    html_file = output_path / f"llm_judge_report_{timestamp}.html"
    
    metadata = results['metadata']
    evaluations = results['evaluations']
    
    html_content = f"""<!DOCTYPE html>
<html dir="rtl" lang="ar">
<head>
    <meta charset="UTF-8">
    <title>LLM-as-Judge Evaluation Report</title>
    <style>
        body {{ font-family: Arial, sans-serif; margin: 20px; background: #f5f5f5; }}
        .container {{ max-width: 1400px; margin: 0 auto; background: white; padding: 30px; border-radius: 10px; }}
        h1 {{ color: #2c3e50; border-bottom: 3px solid #3498db; padding-bottom: 10px; }}
        h2 {{ color: #34495e; margin-top: 30px; }}
        .summary {{ background: #ecf0f1; padding: 20px; border-radius: 5px; margin: 20px 0; }}
        .metric {{ display: inline-block; margin: 10px 20px; }}
        .metric-value {{ font-size: 2em; font-weight: bold; color: #3498db; }}
        .metric-label {{ color: #7f8c8d; }}
        .conversation {{ margin: 30px 0; padding: 20px; background: #f9f9f9; border-radius: 8px; }}
        .score-box {{ display: inline-block; padding: 10px 15px; margin: 5px; background: #fff; 
                      border-radius: 5px; border-left: 4px solid #3498db; }}
        .score {{ font-size: 1.5em; font-weight: bold; color: #27ae60; }}
        .dimension {{ margin: 15px 0; padding: 15px; background: white; border-radius: 5px; }}
        .explanation {{ color: #555; line-height: 1.6; margin-top: 8px; }}
    </style>
</head>
<body>
    <div class="container">
        <h1>🎯 LLM-as-Judge Evaluation Report</h1>
        <p>Generated: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}</p>
        <p>Model: {metadata['model_used']}</p>
        
        <div class="summary">
            <h2>إجمالي النتائج</h2>
            <div class="metric">
                <div class="metric-value">{metadata['average_overall_score']:.2f}/10</div>
                <div class="metric-label">المعدل الكلي</div>
            </div>
            <div class="metric">
                <div class="metric-value">{metadata['average_negotiation_score']:.2f}/10</div>
                <div class="metric-label">جودة التفاوض</div>
            </div>
            <div class="metric">
                <div class="metric-value">{metadata['average_answer_quality_score']:.2f}/10</div>
                <div class="metric-label">جودة الإجابات</div>
            </div>
            <div class="metric">
                <div class="metric-value">{metadata['average_strategy_score']:.2f}/10</div>
                <div class="metric-label">الاستراتيجية والمنطق</div>
            </div>
        </div>
        
        <h2>تفاصيل المحادثات</h2>
"""
    
    for eval_data in evaluations:
        conv_id = eval_data['conversation_id']
        overall = eval_data['overall_score']
        
        html_content += f"""
        <div class="conversation">
            <h3>💬 المحادثة #{conv_id} | الدرجة الكلية: {overall:.2f}/10</h3>
            
            <div class="dimension">
                <h4>📊 جودة التفاوض</h4>
                <div class="score-box">
                    <span class="score">{eval_data['negotiation_quality'].get('overall_negotiation_score', 0):.1f}/10</span>
                </div>
                <div class="explanation">{eval_data['negotiation_quality'].get('overall_comment', '')}</div>
            </div>
            
            <div class="dimension">
                <h4>📝 جودة الإجابات</h4>
                <div class="score-box">
                    <span class="score">{eval_data['answer_quality'].get('overall_answer_quality_score', 0):.1f}/10</span>
                </div>
                <div class="explanation">{eval_data['answer_quality'].get('overall_comment', '')}</div>
            </div>
            
            <div class="dimension">
                <h4>🎯 الاستراتيجية والمنطق</h4>
                <div class="score-box">
                    <span class="score">{eval_data['strategy_reasoning'].get('overall_strategy_score', 0):.1f}/10</span>
                </div>
                <div class="explanation">{eval_data['strategy_reasoning'].get('overall_comment', '')}</div>
            </div>
        </div>
"""
    
    html_content += """
    </div>
</body>
</html>
"""
    
    with open(html_file, 'w', encoding='utf-8') as f:
        f.write(html_content)
    
    print(f"📄 HTML report saved to: {html_file}")
    return html_file


def main():
    import argparse
    
    parser = argparse.ArgumentParser(description="LLM-as-Judge Evaluation System")
    parser.add_argument("--input", required=True, help="Path to parallel_conversations JSON file")
    parser.add_argument("--model", default="gpt-4o-mini", choices=["gpt-4", "gpt-4o", "gpt-4o-mini"], 
                        help="OpenAI model to use as judge")
    
    args = parser.parse_args()
    
    # Load and evaluate
    json_file = Path(args.input)
    if not json_file.exists():
        print(f"❌ File not found: {json_file}")
        return
    
    results = evaluate_all_conversations(json_file, args.model)
    
    # Save results
    print("\n💾 Saving results...")
    json_output = save_evaluation_results(results)
    html_output = generate_evaluation_report_html(results)
    
    # Summary
    print("\n" + "="*80)
    print("✅ EVALUATION COMPLETE!")
    print("="*80)
    print(f"📊 Evaluated {results['metadata']['num_conversations']} conversations")
    print(f"🎯 Average Overall Score: {results['metadata']['average_overall_score']:.2f}/10")
    print(f"📈 Negotiation: {results['metadata']['average_negotiation_score']:.2f}/10")
    print(f"📝 Answer Quality: {results['metadata']['average_answer_quality_score']:.2f}/10")
    print(f"🎯 Strategy: {results['metadata']['average_strategy_score']:.2f}/10")
    print(f"\n📁 Output files:")
    print(f"   - JSON: {json_output}")
    print(f"   - HTML: {html_output}")


if __name__ == "__main__":
    main()
