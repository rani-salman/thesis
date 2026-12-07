"""
Extract Automated Conversation Metrics

Analyzes both human and generated conversations to extract:
- Number of turns
- Offer/Counteroffer patterns
- Deal reached status
- Clarification requests
- Product mentions
"""

import sys
import json
from pathlib import Path
from typing import List, Dict, Tuple
from datetime import datetime
import re

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))


# Arabic negotiation keywords
OFFER_KEYWORDS = [
    'سعر', 'يورو', 'دولار', 'جنيه', 'ريال', 'درهم',
    'تكلف', 'يكلف', 'ثمن', 'مبلغ', 'price', 'cost'
]

COUNTEROFFER_KEYWORDS = [
    'غالي', 'غالية', 'مكلف', 'مكلفة', 'رخيص', 'أرخص',
    'تخفيض', 'خصم', 'عرض', 'أفضل', 'expensive', 'cheap', 'discount'
]

ACCEPTANCE_KEYWORDS = [
    'موافق', 'تمام', 'نعم', 'أوافق', 'هاخد', 'هاخذ', 'أشتري',
    'اشتري', 'احجز', 'ok', 'yes', 'agree', 'deal'
]

REJECTION_KEYWORDS = [
    'لا', 'رفض', 'لا أريد', 'لا يعجبني', 'غير مناسب',
    'no', 'reject', 'not interested'
]

CLARIFICATION_KEYWORDS = [
    'هل', 'ماذا', 'ما هو', 'ما هي', 'كيف', 'أين', 'متى',
    'من فضلك', 'يرجى', 'أخبرني', 'وضح', 'اشرح',
    'what', 'how', 'where', 'when', 'please', 'tell me', 'explain'
]

PRODUCT_KEYWORDS = [
    'هاتف', 'جوال', 'موبايل', 'كمبيوتر', 'لابتوب', 'محمول',
    'تابلت', 'ايباد', 'سامسونج', 'آيفون', 'phone', 'laptop', 'tablet'
]


def contains_keywords(text: str, keywords: List[str]) -> bool:
    """Check if text contains any of the keywords"""
    text_lower = text.lower()
    return any(keyword.lower() in text_lower for keyword in keywords)


def extract_price_mentions(text: str) -> List[float]:
    """Extract price mentions from text"""
    # Pattern for numbers followed by currency
    patterns = [
        r'(\d+(?:\.\d+)?)\s*(?:يورو|دولار|جنيه|ريال|درهم)',
        r'(?:يورو|دولار|جنيه|ريال|درهم)\s*(\d+(?:\.\d+)?)',
        r'(\d+(?:\.\d+)?)\s*(?:euro|dollar|pound|riyal|dirham)'
    ]
    
    prices = []
    for pattern in patterns:
        matches = re.findall(pattern, text, re.IGNORECASE)
        prices.extend([float(m) for m in matches])
    
    return prices


def analyze_conversation_metrics(conversation: Dict) -> Dict:
    """
    Extract automated metrics from a single conversation.
    
    Args:
        conversation: Conversation dictionary with turns
    
    Returns:
        Dictionary of extracted metrics
    """
    turns = conversation['turns']
    conv_id = conversation['conversation_id']
    
    metrics = {
        'conversation_id': conv_id,
        'num_turns': len(turns),
        'human_metrics': {},
        'generated_metrics': {}
    }
    
    # Analyze both human and generated responses
    for role in ['human', 'generated']:
        role_key = f'{role}_metrics'
        
        offer_count = 0
        counteroffer_count = 0
        acceptance_count = 0
        rejection_count = 0
        clarification_count = 0
        product_mentions = 0
        prices_mentioned = []
        
        for turn in turns:
            if role == 'human':
                seller_response = turn['human_seller_response']
            else:
                seller_response = turn['generated_seller_response']
            
            customer_message = turn['customer_message']
            
            # Check seller response for offers
            if contains_keywords(seller_response, OFFER_KEYWORDS):
                offer_count += 1
                prices = extract_price_mentions(seller_response)
                prices_mentioned.extend(prices)
            
            # Check customer message for counteroffers
            if contains_keywords(customer_message, COUNTEROFFER_KEYWORDS):
                counteroffer_count += 1
            
            # Check for acceptance/rejection
            if contains_keywords(customer_message, ACCEPTANCE_KEYWORDS):
                acceptance_count += 1
            if contains_keywords(customer_message, REJECTION_KEYWORDS):
                rejection_count += 1
            
            # Check for clarifications
            if contains_keywords(seller_response, CLARIFICATION_KEYWORDS):
                clarification_count += 1
            
            # Check for product mentions
            if contains_keywords(seller_response, PRODUCT_KEYWORDS):
                product_mentions += 1
        
        # Determine if deal was reached
        deal_reached = acceptance_count > 0 and acceptance_count >= rejection_count
        
        # Calculate offer-to-counteroffer ratio
        offer_counteroffer_ratio = counteroffer_count / offer_count if offer_count > 0 else 0
        
        metrics[role_key] = {
            'offer_count': offer_count,
            'counteroffer_count': counteroffer_count,
            'acceptance_count': acceptance_count,
            'rejection_count': rejection_count,
            'clarification_count': clarification_count,
            'product_mentions': product_mentions,
            'prices_mentioned': prices_mentioned,
            'unique_prices': len(set(prices_mentioned)),
            'deal_reached': deal_reached,
            'offer_counteroffer_ratio': offer_counteroffer_ratio
        }
    
    return metrics


def compare_metrics(human_metrics: Dict, generated_metrics: Dict) -> Dict:
    """
    Compare human and generated metrics to calculate similarity.
    
    Returns:
        Dictionary with comparison scores
    """
    comparison = {}
    
    # Compare numerical metrics
    numerical_metrics = [
        'offer_count', 'counteroffer_count', 'acceptance_count',
        'rejection_count', 'clarification_count', 'product_mentions',
        'unique_prices'
    ]
    
    for metric in numerical_metrics:
        human_val = human_metrics.get(metric, 0)
        generated_val = generated_metrics.get(metric, 0)
        
        # Calculate percentage similarity
        if human_val == 0 and generated_val == 0:
            similarity = 100.0
        elif human_val == 0:
            similarity = 0.0
        else:
            similarity = max(0, 100 - abs(human_val - generated_val) / human_val * 100)
        
        comparison[f'{metric}_similarity'] = similarity
        comparison[f'{metric}_human'] = human_val
        comparison[f'{metric}_generated'] = generated_val
    
    # Compare boolean metrics
    deal_match = human_metrics['deal_reached'] == generated_metrics['deal_reached']
    comparison['deal_reached_match'] = deal_match
    comparison['deal_reached_human'] = human_metrics['deal_reached']
    comparison['deal_reached_generated'] = generated_metrics['deal_reached']
    
    # Overall similarity score
    similarities = [v for k, v in comparison.items() if k.endswith('_similarity')]
    comparison['overall_similarity'] = sum(similarities) / len(similarities) if similarities else 0
    
    return comparison


def analyze_all_conversations(json_file: Path) -> Dict:
    """
    Analyze all conversations in the parallel conversations JSON file.
    
    Args:
        json_file: Path to parallel_conversations JSON file
    
    Returns:
        Complete analysis results
    """
    print("🚀 Starting Automated Metrics Extraction")
    print("="*80)
    
    # Load parallel conversations
    with open(json_file, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    conversations = data['conversations']
    print(f"📊 Loaded {len(conversations)} conversations")
    
    # Analyze each conversation
    all_metrics = []
    all_comparisons = []
    
    for conversation in conversations:
        conv_id = conversation['conversation_id']
        print(f"\n📝 Analyzing Conversation #{conv_id}...")
        
        metrics = analyze_conversation_metrics(conversation)
        comparison = compare_metrics(
            metrics['human_metrics'],
            metrics['generated_metrics']
        )
        
        all_metrics.append(metrics)
        all_comparisons.append(comparison)
        
        print(f"   ✓ Offers (H/G): {metrics['human_metrics']['offer_count']}/{metrics['generated_metrics']['offer_count']}")
        print(f"   ✓ Deal Reached (H/G): {metrics['human_metrics']['deal_reached']}/{metrics['generated_metrics']['deal_reached']}")
        print(f"   ✓ Overall Similarity: {comparison['overall_similarity']:.1f}%")
    
    # Calculate aggregate statistics
    avg_similarity = sum(c['overall_similarity'] for c in all_comparisons) / len(all_comparisons)
    
    human_deals = sum(1 for m in all_metrics if m['human_metrics']['deal_reached'])
    generated_deals = sum(1 for m in all_metrics if m['generated_metrics']['deal_reached'])
    deal_match_rate = sum(1 for c in all_comparisons if c['deal_reached_match']) / len(all_comparisons) * 100
    
    aggregate_stats = {
        'num_conversations': len(conversations),
        'timestamp': datetime.now().isoformat(),
        'average_overall_similarity': avg_similarity,
        'human_deal_success_rate': human_deals / len(conversations) * 100,
        'generated_deal_success_rate': generated_deals / len(conversations) * 100,
        'deal_outcome_match_rate': deal_match_rate,
        'average_turns': sum(m['num_turns'] for m in all_metrics) / len(all_metrics)
    }
    
    results = {
        'metadata': aggregate_stats,
        'conversation_metrics': all_metrics,
        'comparisons': all_comparisons
    }
    
    return results


def save_metrics_results(results: Dict, output_dir: str = "eval") -> Path:
    """Save metrics results to JSON file"""
    output_path = Path(output_dir)
    output_path.mkdir(exist_ok=True)
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_file = output_path / f"automated_metrics_{timestamp}.json"
    
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    
    print(f"\n💾 Metrics results saved to: {output_file}")
    return output_file


def generate_metrics_report_html(results: Dict, output_dir: str = "eval") -> Path:
    """Generate HTML report of metrics analysis"""
    output_path = Path(output_dir)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    html_file = output_path / f"automated_metrics_report_{timestamp}.html"
    
    metadata = results['metadata']
    metrics = results['conversation_metrics']
    comparisons = results['comparisons']
    
    html_content = f"""<!DOCTYPE html>
<html dir="rtl" lang="ar">
<head>
    <meta charset="UTF-8">
    <title>Automated Metrics Report</title>
    <style>
        body {{ font-family: Arial, sans-serif; margin: 20px; background: #f5f5f5; }}
        .container {{ max-width: 1400px; margin: 0 auto; background: white; padding: 30px; border-radius: 10px; }}
        h1 {{ color: #2c3e50; border-bottom: 3px solid #3498db; padding-bottom: 10px; }}
        .summary {{ background: #ecf0f1; padding: 20px; border-radius: 5px; margin: 20px 0; }}
        .metric {{ display: inline-block; margin: 10px 20px; }}
        .metric-value {{ font-size: 2em; font-weight: bold; color: #3498db; }}
        .metric-label {{ color: #7f8c8d; }}
        .conversation {{ margin: 20px 0; padding: 20px; background: #f9f9f9; border-radius: 8px; }}
        table {{ width: 100%; border-collapse: collapse; margin: 15px 0; }}
        th, td {{ padding: 10px; text-align: center; border: 1px solid #ddd; }}
        th {{ background: #34495e; color: white; }}
        .match {{ background: #d4edda; }}
        .mismatch {{ background: #f8d7da; }}
    </style>
</head>
<body>
    <div class="container">
        <h1>📊 Automated Metrics Analysis Report</h1>
        <p>Generated: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}</p>
        
        <div class="summary">
            <h2>إجمالي النتائج</h2>
            <div class="metric">
                <div class="metric-value">{metadata['average_overall_similarity']:.1f}%</div>
                <div class="metric-label">التشابه الكلي</div>
            </div>
            <div class="metric">
                <div class="metric-value">{metadata['deal_outcome_match_rate']:.1f}%</div>
                <div class="metric-label">تطابق نتائج الصفقات</div>
            </div>
            <div class="metric">
                <div class="metric-value">{metadata['human_deal_success_rate']:.1f}%</div>
                <div class="metric-label">نجاح الصفقات (بشري)</div>
            </div>
            <div class="metric">
                <div class="metric-value">{metadata['generated_deal_success_rate']:.1f}%</div>
                <div class="metric-label">نجاح الصفقات (مولد)</div>
            </div>
        </div>
        
        <h2>تفاصيل المحادثات</h2>
"""
    
    for i, (metric, comparison) in enumerate(zip(metrics, comparisons)):
        conv_id = metric['conversation_id']
        h_metrics = metric['human_metrics']
        g_metrics = metric['generated_metrics']
        
        deal_class = 'match' if comparison['deal_reached_match'] else 'mismatch'
        
        html_content += f"""
        <div class="conversation">
            <h3>💬 المحادثة #{conv_id} | التشابه: {comparison['overall_similarity']:.1f}%</h3>
            
            <table>
                <tr>
                    <th>المقياس</th>
                    <th>البائع البشري</th>
                    <th>البائع المولد</th>
                    <th>التشابه</th>
                </tr>
                <tr>
                    <td>عدد العروض</td>
                    <td>{h_metrics['offer_count']}</td>
                    <td>{g_metrics['offer_count']}</td>
                    <td>{comparison['offer_count_similarity']:.1f}%</td>
                </tr>
                <tr>
                    <td>العروض المضادة</td>
                    <td>{h_metrics['counteroffer_count']}</td>
                    <td>{g_metrics['counteroffer_count']}</td>
                    <td>{comparison['counteroffer_count_similarity']:.1f}%</td>
                </tr>
                <tr>
                    <td>القبول</td>
                    <td>{h_metrics['acceptance_count']}</td>
                    <td>{g_metrics['acceptance_count']}</td>
                    <td>{comparison['acceptance_count_similarity']:.1f}%</td>
                </tr>
                <tr>
                    <td>الرفض</td>
                    <td>{h_metrics['rejection_count']}</td>
                    <td>{g_metrics['rejection_count']}</td>
                    <td>{comparison['rejection_count_similarity']:.1f}%</td>
                </tr>
                <tr>
                    <td>طلبات التوضيح</td>
                    <td>{h_metrics['clarification_count']}</td>
                    <td>{g_metrics['clarification_count']}</td>
                    <td>{comparison['clarification_count_similarity']:.1f}%</td>
                </tr>
                <tr>
                    <td>ذكر المنتجات</td>
                    <td>{h_metrics['product_mentions']}</td>
                    <td>{g_metrics['product_mentions']}</td>
                    <td>{comparison['product_mentions_similarity']:.1f}%</td>
                </tr>
                <tr class="{deal_class}">
                    <td><strong>تم إتمام الصفقة</strong></td>
                    <td><strong>{'نعم' if h_metrics['deal_reached'] else 'لا'}</strong></td>
                    <td><strong>{'نعم' if g_metrics['deal_reached'] else 'لا'}</strong></td>
                    <td><strong>{'✓ تطابق' if comparison['deal_reached_match'] else '✗ عدم تطابق'}</strong></td>
                </tr>
            </table>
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
    
    parser = argparse.ArgumentParser(description="Extract Automated Conversation Metrics")
    parser.add_argument("--input", required=True, help="Path to parallel_conversations JSON file")
    
    args = parser.parse_args()
    
    # Load and analyze
    json_file = Path(args.input)
    if not json_file.exists():
        print(f"❌ File not found: {json_file}")
        return
    
    results = analyze_all_conversations(json_file)
    
    # Save results
    print("\n💾 Saving results...")
    json_output = save_metrics_results(results)
    html_output = generate_metrics_report_html(results)
    
    # Summary
    print("\n" + "="*80)
    print("✅ ANALYSIS COMPLETE!")
    print("="*80)
    print(f"📊 Analyzed {results['metadata']['num_conversations']} conversations")
    print(f"📈 Average Similarity: {results['metadata']['average_overall_similarity']:.1f}%")
    print(f"🤝 Deal Match Rate: {results['metadata']['deal_outcome_match_rate']:.1f}%")
    print(f"✓ Human Deal Success: {results['metadata']['human_deal_success_rate']:.1f}%")
    print(f"🤖 Generated Deal Success: {results['metadata']['generated_deal_success_rate']:.1f}%")
    print(f"\n📁 Output files:")
    print(f"   - JSON: {json_output}")
    print(f"   - HTML: {html_output}")


if __name__ == "__main__":
    main()
