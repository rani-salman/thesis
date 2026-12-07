"""
Image Understanding Agent: brand and colour of the product in the buyer's photo.

The model is Florence-2 fine-tuned with LoRA (finetune_florence2.py): the base model plus the adapter
in FLORENCE_CONFIG["adapter_path"], prompted with the custom task token used in training
("<PRODUCT_ATTR>") and answering "brand: <brand>, color: <colour>". The output is passed to the
Persona Tracker as {"Brand": ..., "Colour": ...}. Without the adapter (or with use_florence=False) the
agent returns no attributes rather than falling back to a different model.
"""

import re
import logging
from pathlib import Path
from typing import Dict, Any, Optional, List
from io import BytesIO
import requests
from PIL import Image

from config.settings import FLORENCE_CONFIG

try:  # AVIF product images
    from pillow_avif import AvifImagePlugin  # noqa: F401
except ImportError:
    pass

logger = logging.getLogger(__name__)

URL_PATTERN = re.compile(
    r'http[s]?://(?:[a-zA-Z]|[0-9]|[$-_@.&+]|[!*\\(\\),]|(?:%[0-9a-fA-F][0-9a-fA-F]))+'
    r'|www\.(?:[a-zA-Z]|[0-9]|[$-_@.&+]|[!*\\(\\),]|(?:%[0-9a-fA-F][0-9a-fA-F]))+'
)


class ImageUnderstandingAgent:
    """Fine-tuned Florence-2 (LoRA) brand/colour extractor."""

    def __init__(self, use_florence: bool = True, base_model: str = None, adapter_path: str = None):
        self.base_model = base_model or FLORENCE_CONFIG["base_model"]
        self.adapter_path = adapter_path or FLORENCE_CONFIG["adapter_path"]
        self.task_prompt = FLORENCE_CONFIG["task_prompt"]
        self.model = None
        self.processor = None
        self.use_florence = use_florence
        self.load_requested = use_florence
        if use_florence:
            self._load_model()

    def _load_model(self):
        """Load the base model and attach the LoRA adapter."""
        if not Path(self.adapter_path).exists():
            logger.warning(f"Florence-2 adapter not found at {self.adapter_path}: the image agent returns no attributes")
            self.use_florence = False
            return
        try:
            import torch
            from transformers import AutoProcessor, AutoModelForCausalLM
            from peft import PeftModel
            self.processor = AutoProcessor.from_pretrained(self.base_model, trust_remote_code=True)
            base = AutoModelForCausalLM.from_pretrained(self.base_model, trust_remote_code=True)
            self.model = PeftModel.from_pretrained(base, self.adapter_path).eval()
            if torch.cuda.is_available():
                self.model = self.model.cuda()
            logger.info(f"Florence-2 + LoRA adapter loaded ({self.adapter_path})")
        except Exception as e:  # noqa: BLE001
            logger.error(f"Failed to load Florence-2 with adapter: {e}")
            self.use_florence = False
            self.model = None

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
    
    @staticmethod
    def parse_output(text: str) -> Dict[str, str]:
        """'brand: samsung, color: black' -> {"Brand": "samsung", "Colour": "black"}."""
        out = {}
        for part in (text or "").split(","):
            if ":" in part:
                k, v = part.split(":", 1)
                k, v = k.strip().lower(), v.strip().lower()
                if k == "brand" and v:
                    out["Brand"] = v
                elif k in ("color", "colour") and v:
                    out["Colour"] = v
        return out

    def extract_attributes(self, image: Image.Image) -> Dict[str, str]:
        """Run the fine-tuned model on one image."""
        if not self.use_florence or self.model is None:
            return {}
        try:
            import torch
            device = next(self.model.parameters()).device
            inputs = self.processor(text=self.task_prompt, images=image.convert("RGB"), return_tensors="pt").to(device)
            with torch.no_grad():
                ids = self.model.generate(input_ids=inputs["input_ids"], pixel_values=inputs["pixel_values"],
                                          max_new_tokens=32, num_beams=3)
            text = self.processor.batch_decode(ids, skip_special_tokens=True)[0]
            logger.info(f"Florence-2 output: {text}")
            return self.parse_output(text)
        except Exception as e:  # noqa: BLE001
            logger.error(f"Error during Florence-2 extraction: {e}")
            return {}

    def extract_from_image(self, image: Any) -> Dict[str, str]:
        """image: a PIL image, a file path or a URL. Returns {"Brand": ..., "Colour": ...} (possibly empty)."""
        if isinstance(image, Image.Image):
            img = image
        elif isinstance(image, (str, Path)) and str(image).startswith(("http://", "https://", "www.")):
            img = self.download_image(str(image))
        elif isinstance(image, (str, Path)) and Path(image).exists():
            img = Image.open(image)
        else:
            logger.warning(f"Unusable image input: {str(image)[:100]}")
            img = None
        return self.extract_attributes(img) if img is not None else {}

    def process_message(self, user_message: str) -> Dict[str, Any]:
        """Find the first image URL in a message and extract its attributes."""
        result = {"has_image": False, "image_url": None, "extracted_attributes": {}, "error": None}
        urls = self.extract_urls(user_message)
        if not urls:
            return result
        result["image_url"] = urls[0]
        image = self.download_image(urls[0])
        if image is None:
            result["error"] = "download_failed"
            return result
        result["has_image"] = True
        result["extracted_attributes"] = self.extract_attributes(image)
        return result


_image_agent_instance = None


def get_image_understanding_agent(use_florence: bool = True) -> ImageUnderstandingAgent:
    """Shared instance, so the model is loaded once; asking for the model after a text-only
    instance was made loads it then."""
    global _image_agent_instance
    if _image_agent_instance is None or (use_florence and not _image_agent_instance.load_requested):
        _image_agent_instance = ImageUnderstandingAgent(use_florence=use_florence)
    return _image_agent_instance
