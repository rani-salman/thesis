# Arabic E-commerce Chatbot

An intelligent Arabic chatbot system for e-commerce mobile phone sales using AraGPT and advanced NLP techniques.

## 🌟 Features

- **Arabic Language Support**: Native Arabic conversation interface with RTL text support
- **Intent Recognition**: Extracts customer purchase intent from Arabic messages
- **Slot Filling**: Identifies product requirements (brand, color, price, RAM, etc.)
- **Product Matching**: JSON-based product database with intelligent filtering
- **Dialogue Management**: Context-aware conversation flow with multi-turn support
- **AraGPT Integration**: Uses Arabic language models for natural conversations
- **Fallback Mechanisms**: Rule-based processing when LLMs are unavailable

## 🏗️ Architecture

```
├── src/
│   ├── chatbot_pipeline.py    # Main orchestrator
│   ├── arabic_nlp.py          # Arabic NLP processing
│   └── data_manager.py        # Product data management
├── data/
│   └── products.json          # Product database
├── config/
│   └── settings.py            # Configuration settings
├── tests/
│   └── test_chatbot.py        # Test cases
└── main.py                    # Application entry point
```

## 📋 Requirements

- Python 3.8+
- OpenAI API key (optional, has fallbacks)
- Required packages (see requirements.txt)

## 🚀 Quick Start

### 1. Setup Environment

```bash
# Install dependencies
python setup_env.py

# Set OpenAI API key (optional)
export OPENAI_API_KEY=your_key_here
```

### 2. Run the Chatbot

**CLI Interface:**
```bash
python main.py cli
```

**API Server:**
```bash
python main.py api
# Access: http://localhost:8000/docs
```

**Quick Test:**
```bash
python main.py test
```

### 3. Run Tests

```bash
python tests/test_chatbot.py
```

## 💬 Usage Examples

**Arabic Conversations:**
```
👤 أريد هاتف سامسونج أزرق بسعر أقل من 500 دولار
🤖 بناءً على طلبك، إليك المنتجات المناسبة:
   📱 Samsung Galaxy S23 - 499$ - أزرق - 8GB RAM

👤 ما هي الألوان المتاحة؟
🤖 الألوان المتاحة: أسود، أبيض، أزرق، ذهبي

👤 أريد الأسود
🤖 ممتاز! Samsung Galaxy S23 باللون الأسود متوفر بسعر 499$
```

## 🔧 Configuration

### Product Database
Edit `data/products.json` to add/modify products:
```json
{
  "Brand": "Samsung",
  "Model": "Galaxy S23",
  "Battery": 4000.0,
  "RAM": 8,
  "P_Camera": 50,
  "Colour": "Blue",
  "Price": 499,
  "Rating": 4.5
}
```

### Arabic Prompts
Modify prompts in `config/settings.py`:
```python
ARABIC_PROMPTS = {
    "intent_extraction": "استخرج متطلبات الشراء...",
    "response_generation": "كوكيل مبيعات..."
}
```

## 🎯 Pipeline Steps

1. **Intent Extraction**: Parse Arabic message for purchase requirements
2. **Slot Filling**: Extract missing product attributes
3. **Product Matching**: Filter JSON database using slot values
4. **Query Generation**: Create clarifying questions when needed
5. **Dialogue Planning**: Decide next action (offer/ask/persuade)
6. **Response Generation**: Generate natural Arabic responses

## 🔌 API Endpoints

- `POST /chat`: Process chat message
- `GET /stats`: Get product database statistics  
- `POST /reset/{user_id}`: Reset conversation
- `GET /`: API information

### API Example
```python
import requests

response = requests.post("http://localhost:8000/chat", json={
    "message": "أريد هاتف آيفون",
    "user_id": "user123"
})

print(response.json()["response"])
```

## 🧪 Testing

The test suite includes:
- Data manager functionality
- Arabic NLP processing
- Complete pipeline flow
- Multi-turn conversations

## 🌍 Localization

- **Primary Language**: Arabic (العربية)
- **RTL Support**: Right-to-left text processing
- **Fallback**: English for system messages
- **Color Mapping**: Arabic color names to English

## 📊 Product Features

Supported product attributes:
- Brand, Model, Price
- RAM, Storage, Camera
- Battery, Display Size
- Color, Weight, OS
- Release Year, Rating

## ⚡ Performance

- **Memory Efficient**: JSON-based in-memory filtering
- **Fast Response**: < 2 seconds per query
- **Scalable**: Supports multiple concurrent users
- **Robust**: Fallback mechanisms for reliability

## 🔮 Future Enhancements

- **Image Processing**: CNN/CLIP for product image analysis
- **Voice Support**: Arabic speech recognition
- **Recommendation Engine**: ML-based product suggestions
- **Analytics Dashboard**: Conversation insights
- **Multi-language**: Support for other Arabic dialects

## 📝 License

This project is provided as an educational example for Arabic NLP and e-commerce chatbot development.

## 🤝 Contributing

Contributions welcome! Areas for improvement:
- Enhanced Arabic language models
- Better product matching algorithms
- UI/UX improvements
- Additional test cases

---

**Made with ❤️ for Arabic e-commerce**
