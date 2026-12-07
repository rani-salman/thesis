"""
Analyze deal closure rate and product matching accuracy
"""

import json
import sys

def analyze_deals_and_matching(dataset_path):
    """Analyze deal closure and product matching in generated conversations"""
    
    with open(dataset_path, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    pairs = data['conversation_pairs']
    total_convs = len(pairs)
    
    deals_closed = 0
    product_matches = []
    mismatches = []
    
    print("\n" + "="*80)
    print("📊 DEAL CLOSURE & PRODUCT MATCHING ANALYSIS")
    print("="*80 + "\n")
    
    for pair in pairs:
        conv_id = pair['conversation_id']
        synthesized = pair['synthesized_message']
        gen_conv = pair.get('generated_conversation', {})
        
        # Check if it's a dict with structure
        if not isinstance(gen_conv, dict):
            continue
        
        final_action = gen_conv.get('final_action', '')
        turns = gen_conv.get('turns', [])
        
        # Check for deal closure
        is_deal_closed = 'إتمام الصفقة' in final_action or 'إتمام' in final_action
        
        if is_deal_closed:
            deals_closed += 1
        
        # Analyze product matching
        if turns and len(turns) > 0:
            first_turn = turns[0]
            bot_response = first_turn.get('bot_response', '')
            
            # Extract key requirements from synthesized message
            requirements = {
                'has_brand': False,
                'has_model': False,
                'has_specs': False,
                'brand_mentioned': '',
                'model_mentioned': ''
            }
            
            # Check for brand mentions in customer request
            brands = ['HP', 'Samsung', 'Apple', 'iPhone', 'Vivo', 'Sony', 'Nikon', 
                     'Canon', 'Dell', 'Lenovo', 'Asus', 'BlackBerry', 'Acer']
            
            for brand in brands:
                if brand.lower() in synthesized.lower() or brand in synthesized:
                    requirements['has_brand'] = True
                    requirements['brand_mentioned'] = brand
                    break
            
            # Check if bot response contains product recommendation
            has_recommendation = any(brand.lower() in bot_response.lower() or brand in bot_response 
                                    for brand in brands)
            
            # Check for price mentions
            has_price_request = any(word in synthesized for word in ['رخيص', 'سعر', 'ميزانية', 'cost', 'budget'])
            has_price_response = '$' in bot_response or 'دولار' in bot_response or 'يورو' in bot_response
            
            # Check for specs mentions
            spec_keywords = ['معالج', 'RAM', 'كاميرا', 'بطارية', 'ذاكرة', 'processor', 'i5', 'i7']
            has_spec_request = any(word in synthesized for word in spec_keywords)
            has_spec_response = any(word in bot_response for word in spec_keywords)
            
            match_info = {
                'conv_id': conv_id,
                'customer_request': synthesized[:100] + '...',
                'bot_response': bot_response[:100] + '...',
                'deal_closed': is_deal_closed,
                'brand_requested': requirements['brand_mentioned'],
                'has_recommendation': has_recommendation,
                'price_requested': has_price_request,
                'price_provided': has_price_response,
                'specs_requested': has_spec_request,
                'specs_provided': has_spec_response
            }
            
            # Determine if it's a good match
            is_good_match = True
            
            if requirements['has_brand'] and not has_recommendation:
                is_good_match = False
            if has_price_request and not has_price_response:
                is_good_match = False
            if has_spec_request and not has_spec_response:
                is_good_match = False
            
            if is_good_match:
                product_matches.append(match_info)
            else:
                mismatches.append(match_info)
    
    # Print results
    print(f"📈 DEAL CLOSURE STATISTICS:")
    print(f"   - Total conversations: {total_convs}")
    print(f"   - Deals closed: {deals_closed}")
    print(f"   - Closure rate: {deals_closed/total_convs*100:.1f}%")
    print(f"   - No deal: {total_convs - deals_closed}")
    
    print(f"\n🎯 PRODUCT MATCHING STATISTICS:")
    print(f"   - Good matches: {len(product_matches)}")
    print(f"   - Mismatches: {len(mismatches)}")
    print(f"   - Match rate: {len(product_matches)/total_convs*100:.1f}%")
    
    # Show mismatches in detail
    if mismatches:
        print(f"\n⚠️ MISMATCHED CONVERSATIONS ({len(mismatches)}):")
        print("="*80)
        for mismatch in mismatches:
            print(f"\nConversation {mismatch['conv_id']}:")
            print(f"  Customer: {mismatch['customer_request']}")
            print(f"  Bot: {mismatch['bot_response']}")
            print(f"  Issues:")
            if mismatch['brand_requested'] and not mismatch['has_recommendation']:
                print(f"    - Requested brand '{mismatch['brand_requested']}' but no recommendation given")
            if mismatch['price_requested'] and not mismatch['price_provided']:
                print(f"    - Price requested but not provided")
            if mismatch['specs_requested'] and not mismatch['specs_provided']:
                print(f"    - Specs requested but not provided")
            print(f"  Deal closed: {'✅ Yes' if mismatch['deal_closed'] else '❌ No'}")
    
    # Show some good matches
    if product_matches:
        print(f"\n✅ GOOD MATCHES (showing first 5):")
        print("="*80)
        for match in product_matches[:5]:
            print(f"\nConversation {match['conv_id']}:")
            print(f"  Customer: {match['customer_request']}")
            print(f"  Bot: {match['bot_response']}")
            print(f"  Deal closed: {'✅ Yes' if match['deal_closed'] else '❌ No'}")
    
    print("\n" + "="*80)
    
    return {
        'total': total_convs,
        'deals_closed': deals_closed,
        'closure_rate': deals_closed/total_convs*100,
        'matches': len(product_matches),
        'mismatches': len(mismatches),
        'match_rate': len(product_matches)/total_convs*100
    }


if __name__ == '__main__':
    dataset_path = 'eval/evaluation_dataset_20251222_204755.json'
    if len(sys.argv) > 1:
        dataset_path = sys.argv[1]
    
    analyze_deals_and_matching(dataset_path)
