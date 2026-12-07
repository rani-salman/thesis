"""
Customer Response Simulator
Extracted from pipeline_demo_turnbased.py for use in evaluation
Simulates realistic customer responses in multi-turn conversations
"""

from typing import Optional
import logging

logger = logging.getLogger(__name__)


def determine_customer_intent_from_seller_action(seller_action: str, turn_num: int) -> str:
    """
    Determine appropriate customer intent based on seller's action and conversation stage
    
    Args:
        seller_action: The action taken by seller (in Arabic)
        turn_num: Current turn number in conversation
        
    Returns:
        String describing the customer's likely intent
    """
    # After several turns of MAKE_OFFER, customer should accept
    if turn_num >= 5 and ("تقديم عرض" in seller_action or "MAKE_OFFER" in seller_action):
        return "Accept offer explicitly (use موافق or تمام)"
    
    if "عرض المنتجات" in seller_action or "SHOW_PRODUCTS" in seller_action:
        return "React to product presentation, ask about features"
    elif "تقديم عرض" in seller_action or "MAKE_OFFER" in seller_action:
        if turn_num >= 3:
            return "Show interest and ask final question before accepting"
        return "Ask about specific features or specifications"
    elif "طلب التوضيح" in seller_action or "ASK_CLARIFY" in seller_action:
        return "Provide clarification or additional requirements"
    elif "عرض مضاد" in seller_action or "COUNTER_OFFER" in seller_action:
        return "Accept the counter-offer (use موافق or أوافق)"
    elif "إتمام الصفقة" in seller_action or "CLOSE_DEAL" in seller_action:
        return "Confirm purchase details or thank seller"
    else:
        return "Continue conversation naturally"


def generate_customer_response_from_seller_message(
    seller_message: str, 
    intent_context: str, 
    openai_client
) -> str:
    """
    Generate customer response using GPT-4 based on seller's message and intent
    
    Args:
        seller_message: The seller's last message
        intent_context: The customer's intent/context for this turn
        openai_client: OpenAI client instance for generating responses
        
    Returns:
        Generated customer response in Arabic
    """
    # Context prompts for different customer intents
    context_prompts = {
        "React to product presentation, ask about features": "العميل يرد على عرض المنتجات ويسأل عن المواصفات",
        "Ask about specific features or specifications": "العميل يسأل عن مواصفات محددة (البطارية، الكاميرا، المعالج)",
        "Show interest and ask final question before accepting": "العميل يبدي اهتمام قوي ويسأل سؤال أخير قبل القبول",
        "Accept offer explicitly (use موافق or تمام)": "العميل يوافق على العرض صراحة - استخدم (موافق أو تمام أو أوافق أو هاخده)",
        "Provide clarification or additional requirements": "العميل يوضح متطلباته أو يضيف تفاصيل جديدة",
        "Negotiate price or ask for discount": "العميل يفاوض على السعر أو يطلب خصم",
        "Accept the counter-offer (use موافق or أوافق)": "العميل يوافق على العرض المضاد - استخدم (موافق أو أوافق أو تمام)",
        "Consider offer or ask for alternatives": "العميل يفكر في العرض أو يطلب بدائل",
        "Confirm purchase details or thank seller": "العميل يؤكد تفاصيل الشراء أو يشكر البائع",
        "Continue conversation naturally": "العميل يواصل المحادثة بشكل طبيعي"
    }
    
    prompt = f"""أنت عميل في محادثة مع وكيل مبيعات إلكترونيات. 

رسالة البائع كانت:
"{seller_message[:500]}"

السياق المطلوب: {context_prompts.get(intent_context, intent_context)}

اكتب رد عميل طبيعي ومناسب باللغة العربية (جملة أو جملتين فقط):
"""
    
    try:
        response = openai_client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}],
            max_tokens=80,
            temperature=0.8
        )
        customer_response = response.choices[0].message.content.strip()
        logger.info(f"Generated customer response: {customer_response[:100]}...")
        return customer_response
        
    except Exception as e:
        logger.error(f"Error generating customer response: {e}")
        # Fallback responses based on context
        fallback_responses = {
            "React to product presentation, ask about features": "ممتاز، هل يمكنك إخباري المزيد عن المواصفات؟",
            "Ask about specific features or specifications": "كم سعر أرخص خيار متاح؟", 
            "Show interest and ask final question before accepting": "يبدو جيداً، ما هي مدة الضمان؟",
            "Accept offer explicitly (use موافق or تمام)": "موافق، أريد شراء هذا المنتج",
            "Provide clarification or additional requirements": "أريد شيئاً بمواصفات أفضل",
            "Accept the counter-offer (use موافق or أوافق)": "أوافق على هذا العرض",
            "Confirm purchase details or thank seller": "شكراً جزيلاً، متى سيصل المنتج؟",
            "Continue conversation naturally": "شكراً لك، دعني أفكر"
        }
        return fallback_responses.get(intent_context, "شكراً، هل لديك خيارات أخرى؟")


def should_customer_accept_offer(turn_num: int, seller_action: str, products_count: int) -> bool:
    """
    Determine if customer should accept the offer based on conversation progress
    
    Args:
        turn_num: Current turn number
        seller_action: Seller's action
        products_count: Number of products offered
        
    Returns:
        True if customer should accept, False otherwise
    """
    # Accept after 5+ turns with valid offer
    if turn_num >= 5 and products_count > 0:
        if "تقديم عرض" in seller_action or "MAKE_OFFER" in seller_action:
            return True
    
    # Accept counter-offers after turn 3
    if turn_num >= 3 and "عرض مضاد" in seller_action:
        return True
    
    return False
