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
    # Pinned snapshot (the "gpt-4o" alias moves); every LLM call in the pipeline uses it
    "openai_model": os.getenv("OPENAI_MODEL", "gpt-4o-2024-08-06"),
    "max_tokens": 512,
    "temperature": 0.7,            # User Intent Generator
    "planner_temperature": 0.3,    # Dialogue Planning Agent
    "response_temperature": 0.7,   # Response Generation Agent
    # the image-conflict resolver uses temperature 0
    "language": os.getenv("PIPELINE_LANG", "ar"),
}

# Image Understanding Agent: the LoRA adapter produced by finetune_florence2.py (not in the repository:
# weights are released separately). Without it the agent returns no attributes.
FLORENCE_CONFIG = {
    "base_model": os.getenv("FLORENCE_BASE_MODEL", "microsoft/Florence-2-base"),
    "adapter_path": os.getenv("FLORENCE_ADAPTER", str(Path(__file__).parent.parent / "checkpoints" / "florence2-lora-product")),
    "task_prompt": "<PRODUCT_ATTR>",
}

# Prompts and user-facing strings live in prompts/<lang>/ (src/prompts.py); PIPELINE_LANG picks the language

# Product filtering configuration
FILTER_CONFIG = {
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
        "شاومى": "xiaomi",
        "زتي إي": "zte",
        "زد تي اي": "zte",
        "زي تي إي": "zte",
        "ون بلاس": "oneplus",
        "لينوفا": "lenovo",
        "أسس": "asus"
    }
}

# Environment variables
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

# Logging configuration
LOGGING_CONFIG = {
    "level": "INFO",
    "format": "%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    "log_file": PROJECT_ROOT / "logs" / "chatbot.log"
}
