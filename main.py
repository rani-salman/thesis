"""
Main Application Entry Point
Provides both CLI and API interfaces for the Arabic e-commerce chatbot
"""

import sys
import logging
from pathlib import Path
from typing import Optional

# Add project root to path
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from src.enhanced_chatbot_pipeline import EnhancedArabicEcommerceChatbot
from config.settings import LOGGING_CONFIG


def setup_logging():
    """Setup logging configuration"""
    log_dir = project_root / "logs"
    log_dir.mkdir(exist_ok=True)
    
    logging.basicConfig(
        level=getattr(logging, LOGGING_CONFIG["level"]),
        format=LOGGING_CONFIG["format"],
        handlers=[
            logging.FileHandler(LOGGING_CONFIG["log_file"], encoding='utf-8'),
            logging.StreamHandler(sys.stdout)
        ]
    )


def _json_safe(obj):
    """Catalogue rows hold NaN for missing fields, which JSON cannot carry."""
    if isinstance(obj, float) and obj != obj:
        return None
    if isinstance(obj, dict):
        return {k: _json_safe(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_json_safe(v) for v in obj]
    return obj


def run_cli_interface():
    """Run command line interface for testing"""
    print("🤖 Arabic E-commerce Chatbot")
    print("=" * 40)
    print("اكتب رسالتك بالعربية (أو 'quit' للخروج)")
    print()
    
    chatbot = EnhancedArabicEcommerceChatbot(use_florence=True)
    user_id = "cli_user"
    
    while True:
        try:
            user_input = input("👤 أنت: ").strip()
            
            if user_input.lower() in ['quit', 'exit', 'خروج']:
                print("وداعاً! شكراً لاستخدام الخدمة")
                break
            
            if not user_input:
                continue
            
            # Process message
            response = chatbot.process_message(user_input, user_id)
            
            # Display response
            print(f"🤖 البوت: {response['response']}")
            print()
            
            # Display debug info
            if response.get('products'):
                print("📋 المنتجات المطابقة:")
                for i, product in enumerate(response['products'], 1):
                    print(f"  {i}. {product.get('brand', '')} {product.get('model', '')} - {product.get('price', '')}$"
                          f" [{product.get('_match_type', '')}]")
                print()
            
        except KeyboardInterrupt:
            print("\nوداعاً!")
            break
        except Exception as e:
            print(f"خطأ: {e}")


def run_api_server():
    """Run FastAPI server"""
    try:
        from fastapi import FastAPI, HTTPException
        from fastapi.middleware.cors import CORSMiddleware
        from pydantic import BaseModel
        import uvicorn
        
        app = FastAPI(
            title="Arabic E-commerce Chatbot API",
            description="API for Arabic e-commerce chatbot system",
            version="1.0.0"
        )
        
        # Add CORS middleware
        app.add_middleware(
            CORSMiddleware,
            allow_origins=["*"],
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )
        
        # Initialize chatbot (loads the fine-tuned Florence-2 adapter if it is present)
        chatbot = EnhancedArabicEcommerceChatbot(use_florence=True)
        
        class ChatRequest(BaseModel):
            message: str
            user_id: str = "default"
            image_url: Optional[str] = None  # a photo for the Image Understanding Agent
            image_attributes: Optional[dict] = None  # or its output given directly, e.g. {"Brand": "apple", "Colour": "black"}
        
        class ChatResponse(BaseModel):
            response: str
            action: str
            products: list
            slots: dict
            metadata: dict
            trace: Optional[dict] = None
        
        @app.post("/chat", response_model=ChatResponse)
        async def chat_endpoint(request: ChatRequest):
            """Process chat message"""
            try:
                result = chatbot.process_message(request.message, request.user_id,
                                                 image_attributes=request.image_attributes,
                                                 image=request.image_url)
                return ChatResponse(**_json_safe({k: result.get(k) for k in ChatResponse.model_fields}))
            except Exception as e:
                raise HTTPException(status_code=500, detail=str(e))
        
        @app.get("/stats")
        async def stats_endpoint():
            """Get product database statistics"""
            return chatbot.get_product_stats()
        
        @app.post("/reset/{user_id}")
        async def reset_endpoint(user_id: str):
            """Reset conversation for user"""
            chatbot.reset_conversation(user_id)
            return {"message": "Conversation reset successfully"}
        
        @app.get("/")
        async def root():
            return {"message": "Arabic E-commerce Chatbot API", "version": "1.0.0"}
        
        print("🚀 Starting API server...")
        print("📖 API Documentation: http://localhost:8000/docs")
        print("🔗 API Endpoint: http://localhost:8000/chat")
        
        uvicorn.run(app, host="0.0.0.0", port=8000)
        
    except ImportError as e:
        print(f"Error: Missing required packages for API server: {e}")
        print("Install with: pip install fastapi uvicorn")
        return False
    except Exception as e:
        print(f"Error starting API server: {e}")
        return False


def main():
    """Main entry point"""
    setup_logging()
    
    if len(sys.argv) > 1:
        mode = sys.argv[1].lower()
        
        if mode == "api":
            run_api_server()
        elif mode == "cli":
            run_cli_interface()
        elif mode == "test":
            # Run a quick test
            chatbot = EnhancedArabicEcommerceChatbot()
            test_message = "أريد هاتف سامسونج أزرق بسعر أقل من 500 دولار"
            print(f"🧪 Test message: {test_message}")
            result = chatbot.process_message(test_message)
            print(f"🤖 Response: {result['response']}")
            print(f"📊 Found {len(result['products'])} products")
        else:
            print("Usage: python main.py [cli|api|test]")
    else:
        # Default to CLI interface
        run_cli_interface()


if __name__ == "__main__":
    main()
