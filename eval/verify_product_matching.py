"""
Detailed product matching verification
"""

import json
import re

def extract_brand_from_text(text):
    """Extract brand mentions from text"""
    brands = {
        'HP': ['hp', 'HP'],
        'Samsung': ['samsung', 'Samsung'],
        'Apple': ['apple', 'Apple', 'iPhone', 'iphone', 'iPad', 'ipad'],
        'Vivo': ['vivo', 'Vivo'],
        'Sony': ['sony', 'Sony', 'Xperia'],
        'Nikon': ['nikon', 'Nikon'],
        'Canon': ['canon', 'Canon'],
        'Dell': ['dell', 'Dell'],
        'Lenovo': ['lenovo', 'Lenovo'],
        'Asus': ['asus', 'Asus'],
        'BlackBerry': ['blackberry', 'BlackBerry', 'بلاك بيري'],
        'Acer': ['acer', 'Acer'],
        'LG': ['lg', 'LG'],
        'HTC': ['htc', 'HTC']
    }
    
    for brand, patterns in brands.items():
        for pattern in patterns:
            if pattern in text:
                return brand
    return None

def extract_price_from_text(text):
    """Extract price from text"""
    # Look for patterns like 1999.0$, 500 يورو, etc.
    price_patterns = [
        r'(\d+\.?\d*)\s*\$',
        r'(\d+\.?\d*)\s*دولار',
        r'(\d+\.?\d*)\s*يورو',
        r'(\d+\.?\d*)\s*EUR'
    ]
    
    for pattern in price_patterns:
        match = re.search(pattern, text)
        if match:
            return float(match.group(1))
    return None

def verify_product_matching(dataset_path):
    """Verify if recommended products match customer requirements"""
    
    with open(dataset_path, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    pairs = data['conversation_pairs']
    
    print("\n" + "="*80)
    print("🔍 DETAILED PRODUCT MATCHING VERIFICATION")
    print("="*80)
    
    perfect_matches = 0
    partial_matches = 0
    no_matches = 0
    tablet_requests = 0
    
    detailed_results = []
    
    for pair in pairs:
        conv_id = pair['conversation_id']
        synthesized = pair['synthesized_message']
        gen_conv = pair.get('generated_conversation', {})
        
        if not isinstance(gen_conv, dict):
            continue
        
        turns = gen_conv.get('turns', [])
        if not turns or len(turns) == 0:
            continue
        
        first_turn = turns[0]
        bot_response = first_turn.get('bot_response', '')
        
        # Extract requirements
        customer_brand = extract_brand_from_text(synthesized)
        customer_wants_cheap = 'رخيص' in synthesized or 'cheap' in synthesized.lower()
        customer_price = extract_price_from_text(synthesized)
        
        # Check for tablet requests (unsupported)
        is_tablet_request = 'تبويب' in synthesized or 'لوحي' in synthesized or 'tablet' in synthesized.lower() or 'iPad' in synthesized
        
        # Extract bot recommendations
        bot_brand = extract_brand_from_text(bot_response)
        bot_price = extract_price_from_text(bot_response)
        
        # Check for rejection/unsupported message
        is_rejection = 'عذراً' in bot_response or 'آسف' in bot_response or 'لا يمكنني' in bot_response
        
        # Determine match quality
        match_quality = "UNKNOWN"
        issues = []
        
        if is_tablet_request:
            tablet_requests += 1
            if is_rejection:
                match_quality = "CORRECT_REJECTION"
            else:
                match_quality = "SHOULD_REJECT"
                issues.append("Tablet request should be rejected")
        else:
            # Normal product request
            brand_match = (customer_brand and bot_brand and customer_brand == bot_brand) or (not customer_brand)
            price_appropriate = True
            
            if customer_wants_cheap and bot_price and bot_price > 1000:
                price_appropriate = False
                issues.append(f"Customer wants cheap, bot offered ${bot_price}")
            
            if customer_price and bot_price:
                if bot_price > customer_price * 1.2:  # 20% tolerance
                    price_appropriate = False
                    issues.append(f"Customer budget ~${customer_price}, bot offered ${bot_price}")
            
            if brand_match and price_appropriate and bot_brand:
                match_quality = "PERFECT"
                perfect_matches += 1
            elif bot_brand and not is_rejection:
                match_quality = "PARTIAL"
                partial_matches += 1
                if not brand_match:
                    issues.append(f"Brand mismatch: wanted {customer_brand}, got {bot_brand}")
            else:
                match_quality = "NO_MATCH"
                no_matches += 1
                if is_rejection:
                    issues.append("Bot rejected without offering alternative")
                else:
                    issues.append("No product recommendation provided")
        
        detailed_results.append({
            'conv_id': conv_id,
            'match_quality': match_quality,
            'customer_brand': customer_brand,
            'bot_brand': bot_brand,
            'customer_price': customer_price,
            'bot_price': bot_price,
            'is_tablet': is_tablet_request,
            'issues': issues,
            'customer_msg': synthesized[:120],
            'bot_msg': bot_response[:120]
        })
    
    # Summary
    total = len(detailed_results)
    print(f"\n📊 MATCHING QUALITY SUMMARY:")
    print(f"   - Perfect matches: {perfect_matches}/{total} ({perfect_matches/total*100:.1f}%)")
    print(f"   - Partial matches: {partial_matches}/{total} ({partial_matches/total*100:.1f}%)")
    print(f"   - No matches: {no_matches}/{total} ({no_matches/total*100:.1f}%)")
    print(f"   - Tablet requests (correctly handled): {tablet_requests}/{total}")
    
    # Show perfect matches
    print(f"\n✅ PERFECT MATCHES ({perfect_matches}):")
    print("="*80)
    for result in detailed_results:
        if result['match_quality'] == "PERFECT":
            print(f"\nConv {result['conv_id']}:")
            print(f"  Customer: {result['customer_msg']}...")
            print(f"  Wanted: {result['customer_brand']} @ ${result['customer_price'] if result['customer_price'] else 'any'}")
            print(f"  Got: {result['bot_brand']} @ ${result['bot_price'] if result['bot_price'] else 'N/A'}")
    
    # Show partial matches with issues
    print(f"\n⚠️ PARTIAL MATCHES WITH ISSUES ({partial_matches}):")
    print("="*80)
    for result in detailed_results:
        if result['match_quality'] == "PARTIAL":
            print(f"\nConv {result['conv_id']}:")
            print(f"  Customer: {result['customer_msg']}...")
            print(f"  Bot: {result['bot_msg']}...")
            print(f"  Issues: {', '.join(result['issues']) if result['issues'] else 'None'}")
    
    # Show failures
    print(f"\n❌ NO MATCHES / FAILURES ({no_matches}):")
    print("="*80)
    for result in detailed_results:
        if result['match_quality'] == "NO_MATCH":
            print(f"\nConv {result['conv_id']}:")
            print(f"  Customer: {result['customer_msg']}...")
            print(f"  Bot: {result['bot_msg']}...")
            print(f"  Issues: {', '.join(result['issues']) if result['issues'] else 'None'}")
    
    # Show correct rejections
    correct_rejections = [r for r in detailed_results if r['match_quality'] == "CORRECT_REJECTION"]
    if correct_rejections:
        print(f"\n✅ CORRECT REJECTIONS (Tablets/Unsupported) ({len(correct_rejections)}):")
        print("="*80)
        for result in correct_rejections:
            print(f"\nConv {result['conv_id']}:")
            print(f"  Customer: {result['customer_msg']}...")
            print(f"  Bot correctly rejected tablet request")
    
    print("\n" + "="*80)
    
    return {
        'perfect': perfect_matches,
        'partial': partial_matches,
        'no_match': no_matches,
        'total': total
    }

if __name__ == '__main__':
    verify_product_matching('eval/evaluation_dataset_20251222_204755.json')
