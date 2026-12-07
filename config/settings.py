"""
Arabic E-commerce Chatbot Configuration
Contains all configuration settings for the chatbot system
"""

import os
from typing import Dict, Any
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Project root directory
PROJECT_ROOT = Path(__file__).parent.parent

# Data paths
DATA_DIR = PROJECT_ROOT / "data"
PRODUCTS_JSON_PATH = DATA_DIR / "phone_db_processed.json"

# Model configuration
MODEL_CONFIG = {
    "arabic_model": "aubmindlab/bert-base-arabert",  # Fallback Arabic model
    # Pinned snapshot (the "gpt-4o" alias moves); every LLM call in the pipeline uses it
    "openai_model": os.getenv("OPENAI_MODEL", "gpt-4o-2024-08-06"),
    "max_tokens": 512,
    "temperature": 0.7,
}

# Arabic prompt templates
ARABIC_PROMPTS = {
    "intent_extraction": """استخرج متطلبات الشراء من النص التالي بصيغة JSON:
"{buyer_message}"
يجب أن تحتوي النتيجة على الحقول التالية:
{{"Brand": "", "Colour": "", "Price": "", "RAM": "", "Camera": "", "device_type": ""}}

اكتب القيم كما وردت في نص العميل وباللغة نفسها، دون ترجمة.
ملاحظة مهمة عن Price: احتفظ بعبارة السعر كاملة كما كتبها العميل، بما فيها أي كلمة تبيّن إن كان الرقم حداً أعلى أو حداً أدنى أو تقديراً تقريبياً، ولا تكتب الرقم وحده إلا إذا ذكره العميل وحده.

ملاحظة مهمة جداً عن device_type:
- ضع "laptop" إذا ذكر العميل: كمبيوتر محمول، لابتوب، laptop، computer، أو معالج (i3، i5، i7، i9، CPU، processor، Intel Core)، أو بطاقة رسومات (GPU، graphics card، AMD، NVIDIA)
- ضع "phone" إذا ذكر العميل: هاتف، موبايل، smartphone، جوال، فون، mobile
- ضع "camera" إذا ذكر العميل: كاميرا، camera، أو ميزات تصوير (zoom، lens، optical)
- ضع "unsupported" فقط إذا ذكر العميل: تابلت، tablet، ساعة، smartwatch، سماعات، headphones، earbuds
- اترك الحقل فارغاً "" إذا لم يذكر العميل أي شيء يدل على نوع الجهاز

أمثلة:
- "أبحث عن معالج i7" → "laptop"
- "أريد كمبيوتر بمعالج Intel" → "laptop"
- "هل لديك هاتف سامسونج" → "phone"
- "كاميرا نيكون" → "camera"
- "كم السعر؟" → ""
- "أريد تابلت" → "unsupported"

⚠️ مهم: المعالج (CPU/i3/i5/i7/i9) يعني دائماً كمبيوتر محمول، ليس هاتف.""",
    
    "slot_extraction": """من الجملة التالية، استخرج القيم المفقودة للحقول: Brand, Colour, Price, RAM إن وجدت:
"{buyer_message}"
أعدها بصيغة JSON: {{"Brand":"", "Colour":"", "Price":"", "RAM":""}}""",
    
    "clarification_questions": """بناءً على طلبك، لدينا {num_products} من الخيارات المناسبة.
لمساعدتك في اختيار الأنسب، أحتاج لمعرفة المزيد:

متطلبات العميل الحالية: {current_slots}

المنتجات المتاحة (عينة):
{retrieved_products}

اكتب 2-3 أسئلة توضيحية لتضييق الخيارات، مع التركيز على:
- الميزانية المحددة إذا لم تُذكر
- الاستخدام المطلوب (ألعاب، تصوير، عمل)
- المواصفات المهمة (البطارية، الكاميرا، التخزين)

أعد الرد كمحادثة طبيعية باللغة العربية، لا تستخدم JSON.""",
    
    "action_selection": """الحالة الحالية:
- متطلبات العميل: {slots}
- عدد المنتجات المطابقة: {num_products}

قواعد اختيار الإجراء:
- إذا كان عدد المنتجات 0: اختر "طرح سؤال توضيحي"
- إذا كان عدد المنتجات 1: اختر "عرض المنتج" 
- إذا كان عدد المنتجات بين 2-3: اختر "عرض المنتج" (عدد قليل، يمكن عرضه)
- إذا كان عدد المنتجات بين 4-10: اختر "طرح سؤال توضيحي" لتضييق الخيارات
- إذا كان عدد المنتجات أكثر من 10: اختر "طرح سؤال توضيحي" لتحديد المتطلبات أكثر

إشارات خاصة من العميل:
- إذا ذكر العميل "الخيار الأول" أو "مناسب" أو "أريد هذا": اختر "عرض المنتج"
- إذا ذكر العميل "كيف يمكنني الحصول" أو "شراء": اختر "عرض المنتج"

أعد النتيجة بصيغة JSON: {{"action": "عرض المنتج", "سبب": "العميل أظهر اهتماماً بخيار معين"}}""",
    
    "response_generation": """أنت وكيل مبيعات خبير في الهواتف المحمولة. 

الإجراء المطلوب: {selected_action}
سياق المحادثة: {context}

إرشادات الرد:
- إذا كان الإجراء "عرض المنتج": اعرض المنتجات بتفاصيل جذابة مع المواصفات المهمة
- إذا كان الإجراء "طرح سؤال توضيحي": اطرح أسئلة ذكية لفهم احتياجات العميل أكثر
- إذا كان الإجراء "الإقناع": اقنع العميل بمنتج معين مع ذكر المميزات

اكتب ردًا طبيعيًا ومهذبًا باللغة العربية، كن مساعدًا ومفيدًا."""
}

# Product filtering configuration
FILTER_CONFIG = {
    "price_tolerance": 0.1,  # 10% price tolerance
    "brand_similarity_threshold": 0.8,
    "color_mapping": {
        "أسود": "black",
        "أبيض": "white", 
        "أزرق": "blue",
        "أحمر": "red",
        "ذهبي": "gold",
        "أخضر": "green",
        "فضي": "silver",
        "رمادي": "gray",
        "وردي": "pink"
    },
    "brand_mapping": {
        "سامسونج": "samsung",
        "آيفون": "apple",
        "أبل": "apple", 
        "هواوي": "huawei",
        "شاومي": "xiaomi",
        "أوبو": "oppo",
        "فيفو": "vivo",
        "ريلمي": "realme",
        "ون بلس": "oneplus",
        "سوني": "sony",
        "ال جي": "lg",
        "إتش تي سي": "htc",
        "موتورولا": "motorola",
        "نوكيا": "nokia",
        # catalogue brands that were missing
        "آبل": "apple",
        "إل جي": "lg",
        "لينوفو": "lenovo",
        "أسوس": "asus",
        "أيسر": "acer",
        "زد تي إي": "zte",
        "ألكاتيل": "alcatel",
        "ميزو": "meizu",
        "باناسونيك": "panasonic",
        "بلاك بيري": "blackberry",
        # laptop and camera brands in the catalogue
        "ديل": "dell",
        "إتش بي": "hp",
        "اتش بي": "hp",
        "مايكروسوفت": "microsoft",
        "كانون": "canon",
        "نيكون": "nikon",
        "أوليمبوس": "olympus",
        "كوداك": "kodak",
        "فوجي فيلم": "fujifilm",
        "بنتاكس": "pentax",
        "كاسيو": "casio",
        # common spelling variants
        "ابل": "apple",
        "سامسونغ": "samsung",
        "هواوى": "huawei",
        "شاومى": "xiaomi"
    }
}

# Environment variables
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
HUGGINGFACE_API_KEY = os.getenv("HUGGINGFACE_API_KEY")

# Logging configuration
LOGGING_CONFIG = {
    "level": "INFO",
    "format": "%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    "log_file": PROJECT_ROOT / "logs" / "chatbot.log"
}
