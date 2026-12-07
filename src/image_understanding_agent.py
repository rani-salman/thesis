"""
Image Understanding Agent using Florence-2
Detects URLs in messages, downloads images, and extracts product attributes
"""

import re
import logging
from typing import Dict, Any, Optional, List
from io import BytesIO
import requests
from PIL import Image

# Register AVIF plugin if available
try:
    from pillow_avif import AvifImagePlugin
    logging.info("AVIF plugin registered successfully")
except ImportError:
    logging.warning("pillow-avif-plugin not installed, AVIF images won't be supported")

logger = logging.getLogger(__name__)

# URL detection regex pattern
URL_PATTERN = re.compile(
    r'http[s]?://(?:[a-zA-Z]|[0-9]|[$-_@.&+]|[!*\\(\\),]|(?:%[0-9a-fA-F][0-9a-fA-F]))+'
    r'|www\.(?:[a-zA-Z]|[0-9]|[$-_@.&+]|[!*\\(\\),]|(?:%[0-9a-fA-F][0-9a-fA-F]))+'
)


class ImageUnderstandingAgent:
    """
    Agent responsible for detecting product images in messages and extracting attributes.
    Uses pretrained Florence-2 model for vision-language understanding.
    """
    
    def __init__(self, model_name: str = "microsoft/florence-2-base", use_florence: bool = True):
        """
        Initialize the Image Understanding Agent.
        
        Args:
            model_name: HuggingFace model name for Florence-2
            use_florence: If True, load Florence-2 model; if False, use mock extraction
        """
        self.model_name = model_name
        self.use_florence = use_florence
        self.model = None
        self.processor = None
        
        if use_florence:
            self._load_model()
    
    def _load_model(self):
        """Load Florence-2 model and processor from HuggingFace"""
        try:
            from transformers import AutoProcessor, AutoModelForCausalLM
            import torch
            
            logger.info(f"Loading Florence-2 model: {self.model_name}")
            self.processor = AutoProcessor.from_pretrained(
                self.model_name, 
                trust_remote_code=True
            )
            self.model = AutoModelForCausalLM.from_pretrained(
                self.model_name,
                trust_remote_code=True,
                torch_dtype=torch.float16 if torch.cuda.is_available() else torch.float32
            )
            
            # Move to GPU if available
            if torch.cuda.is_available():
                self.model = self.model.cuda()
                logger.info("Florence-2 model loaded on GPU")
            else:
                logger.info("Florence-2 model loaded on CPU")
                
        except Exception as e:
            logger.error(f"Failed to load Florence-2 model: {e}")
            logger.warning("Falling back to mock extraction mode")
            self.use_florence = False
    
    def extract_urls(self, message: str) -> List[str]:
        """
        Extract URLs from a message using regex.
        
        Args:
            message: User message that may contain URLs
            
        Returns:
            List of detected URLs
        """
        urls = URL_PATTERN.findall(message)
        if urls:
            logger.info(f"Detected {len(urls)} URL(s) in message")
        return urls
    
    def download_image(self, url: str, timeout: int = 10, max_size_mb: int = 5) -> Optional[Image.Image]:
        """
        Download image from URL with basic validation.
        
        Args:
            url: Image URL
            timeout: Request timeout in seconds
            max_size_mb: Maximum file size in MB
            
        Returns:
            PIL Image object or None if download fails
        """
        try:
            # Add http:// if URL starts with www.
            if url.startswith('www.'):
                url = 'http://' + url
            
            # Add headers to avoid 403 Forbidden errors
            # Note: Exclude AVIF from Accept header to force JPEG/PNG response
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
                'Accept': 'image/webp,image/png,image/jpeg,image/*;q=0.8',
                'Accept-Language': 'en-US,en;q=0.9',
                'Referer': 'https://www.google.com/',
            }
            
            logger.info(f"Downloading image from: {url}")
            response = requests.get(url, timeout=timeout, stream=True, headers=headers)
            response.raise_for_status()
            
            # Check content type
            content_type = response.headers.get('content-type', '')
            if not content_type.startswith('image/'):
                logger.warning(f"URL does not point to an image: {content_type}")
                return None
            
            # Check file size
            content_length = response.headers.get('content-length')
            if content_length and int(content_length) > max_size_mb * 1024 * 1024:
                logger.warning(f"Image too large: {int(content_length) / 1024 / 1024:.2f} MB")
                return None
            
            # Load image from bytes
            try:
                # Create BytesIO object from response content
                image_data = BytesIO(response.content)
                
                # Try to open with PIL
                image = Image.open(image_data)
                
                # Load the image data into memory (verify it's valid)
                try:
                    image.load()
                except Exception as load_error:
                    logger.error(f"Failed to load image data: {load_error}")
                    return None
                
                # Convert to RGB if necessary
                if image.mode not in ('RGB', 'L'):  # RGB or grayscale
                    image = image.convert('RGB')
                
                logger.info(f"Successfully loaded image: {image.size} ({image.mode})")
                return image
            except Exception as img_error:
                logger.error(f"Failed to open/process image: {img_error}")
                logger.debug(f"Image content length: {len(response.content)} bytes")
                logger.debug(f"Image content type: {content_type}")
                return None
            
        except requests.exceptions.Timeout:
            logger.error(f"Timeout while downloading image from {url}")
            return None
        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to download image: {e}")
            return None
        except Exception as e:
            logger.error(f"Error processing image: {e}")
            return None
    
    def extract_attributes_with_florence(self, image: Image.Image) -> Dict[str, Any]:
        """
        Extract product attributes from image using Florence-2 model.
        
        Args:
            image: PIL Image object
            
        Returns:
            Dictionary with extracted attributes and confidence
        """
        if not self.use_florence or self.model is None:
            return self._mock_extraction(image)
        
        try:
            import torch
            
            # Prepare prompt for attribute extraction
            prompt = "<DETAILED_CAPTION>"
            
            # Process image and generate caption
            inputs = self.processor(text=prompt, images=image, return_tensors="pt")
            
            # Move to same device as model and ensure correct dtype
            device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
            
            # Ensure inputs match model dtype
            if hasattr(self.model, 'dtype'):
                model_dtype = self.model.dtype
            else:
                model_dtype = torch.float32
                
            inputs = {
                k: v.to(device=device, dtype=model_dtype if v.dtype == torch.float32 else v.dtype) 
                for k, v in inputs.items()
            }
            
            # Generate description
            with torch.no_grad():
                generated_ids = self.model.generate(
                    input_ids=inputs["input_ids"],
                    pixel_values=inputs["pixel_values"],
                    max_new_tokens=100,
                    num_beams=3,
                    early_stopping=True
                )
            
            generated_text = self.processor.batch_decode(
                generated_ids, 
                skip_special_tokens=False
            )[0]
            
            # Parse the generated text
            parsed_answer = self.processor.post_process_generation(
                generated_text,
                task=prompt,
                image_size=(image.width, image.height)
            )
            
            # Extract caption
            caption = parsed_answer.get("<DETAILED_CAPTION>", "").lower()
            logger.info(f"Florence-2 caption: {caption}")
            
            # Parse attributes from caption
            attributes = self._parse_attributes_from_caption(caption)
            
            # Compute confidence (placeholder - would need fine-tuned model for real scores)
            confidence = 0.75  # Base confidence for pretrained model
            
            return {
                "Brand": attributes.get("brand", ""),
                "Model": attributes.get("model", ""),
                "Colour": attributes.get("color", ""),
                "DeviceType": attributes.get("device_type", ""),
                "confidence": confidence,
                "raw_caption": caption
            }
            
        except Exception as e:
            logger.error(f"Error during Florence-2 extraction: {e}")
            return self._mock_extraction(image)
    
    def _parse_attributes_from_caption(self, caption: str) -> Dict[str, str]:
        """
        Parse product attributes from Florence-2 caption.
        
        Args:
            caption: Generated caption from Florence-2
            
        Returns:
            Dictionary with parsed attributes
        """
        attributes = {}
        
        # Brand detection (phones and laptops)
        brands = [
            'iphone', 'apple', 'samsung', 'galaxy', 'huawei', 'xiaomi', 
            'oppo', 'vivo', 'realme', 'oneplus', 'sony', 'lg', 'nokia',
            'motorola', 'google', 'pixel', 'htc', 'hp', 'dell', 'lenovo',
            'asus', 'acer', 'microsoft', 'surface', 'thinkpad', 'macbook'
        ]
        for brand in brands:
            if brand in caption:
                attributes['brand'] = brand.upper() if brand == 'hp' else brand.capitalize()
                if brand == 'iphone':
                    attributes['brand'] = 'Apple'
                elif brand == 'galaxy':
                    attributes['brand'] = 'Samsung'
                elif brand == 'thinkpad':
                    attributes['brand'] = 'Lenovo'
                elif brand == 'macbook':
                    attributes['brand'] = 'Apple'
                break
        
        # Device type detection
        if 'phone' in caption or 'smartphone' in caption or 'mobile' in caption:
            attributes['device_type'] = 'phone'
        elif 'laptop' in caption or 'notebook' in caption:
            attributes['device_type'] = 'laptop'
        elif 'tablet' in caption or 'ipad' in caption:
            attributes['device_type'] = 'tablet'
        elif 'watch' in caption or 'smartwatch' in caption:
            attributes['device_type'] = 'watch'
        else:
            attributes['device_type'] = 'phone'  # Default assumption
        
        # Color detection
        colors = [
            'black', 'white', 'blue', 'red', 'green', 'yellow', 
            'gold', 'silver', 'grey', 'gray', 'pink', 'purple'
        ]
        for color in colors:
            if color in caption:
                attributes['color'] = color
                break
        
        # Model detection (basic pattern matching)
        # Look for model numbers like "14 Pro", "S23", "P50"
        model_patterns = [
            r'\b\d+\s*pro\b', r'\b\d+\s*plus\b', r'\b\d+\s*ultra\b',
            r'\bs\d+\b', r'\bp\d+\b', r'\bnote\s*\d+\b'
        ]
        for pattern in model_patterns:
            match = re.search(pattern, caption, re.IGNORECASE)
            if match:
                attributes['model'] = match.group(0).strip()
                break
        
        return attributes
    
    def _mock_extraction(self, image: Image.Image) -> Dict[str, Any]:
        """
        Mock attribute extraction when Florence-2 is not available.
        Returns empty attributes to indicate processing occurred but no extraction.
        
        Args:
            image: PIL Image object
            
        Returns:
            Dictionary with empty attributes
        """
        logger.warning("Using mock extraction (Florence-2 not available)")
        return {
            "Brand": "",
            "Model": "",
            "Colour": "",
            "DeviceType": "",
            "confidence": 0.0,
            "raw_caption": "Mock extraction - Florence-2 not loaded"
        }
    
    def process_message(self, user_message: str) -> Dict[str, Any]:
        """
        Main processing method: detect URLs, download images, extract attributes.
        
        Args:
            user_message: User's message that may contain image URLs
            
        Returns:
            Dictionary with image understanding results
        """
        result = {
            "has_image": False,
            "image_url": None,
            "extracted_attributes": {},
            "confidence": 0.0,
            "error": None
        }
        
        # Step 1: Extract URLs from message
        urls = self.extract_urls(user_message)
        
        if not urls:
            logger.debug("No URLs detected in message")
            return result
        
        # Process first URL only
        url = urls[0]
        result["image_url"] = url
        
        # Step 2: Download image
        image = self.download_image(url)
        
        if image is None:
            result["error"] = "download_failed"
            logger.warning(f"Failed to download image from {url}")
            return result
        
        # Step 3: Extract attributes
        extracted = self.extract_attributes_with_florence(image)
        
        result["has_image"] = True
        result["extracted_attributes"] = {
            "Brand": extracted.get("Brand", ""),
            "Model": extracted.get("Model", ""),
            "Colour": extracted.get("Colour", ""),
            "DeviceType": extracted.get("DeviceType", "")
        }
        result["confidence"] = extracted.get("confidence", 0.0)
        result["raw_caption"] = extracted.get("raw_caption", "")
        
        logger.info(f"Image understanding complete: {result['extracted_attributes']}")
        return result


# Singleton instance for easy access
_image_agent_instance = None

def get_image_understanding_agent(use_florence: bool = True) -> ImageUnderstandingAgent:
    """
    Get or create singleton instance of ImageUnderstandingAgent.
    
    Args:
        use_florence: Whether to use Florence-2 model (True) or mock extraction (False)
        
    Returns:
        ImageUnderstandingAgent instance
    """
    global _image_agent_instance
    if _image_agent_instance is None:
        _image_agent_instance = ImageUnderstandingAgent(use_florence=use_florence)
    return _image_agent_instance
