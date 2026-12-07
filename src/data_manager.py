"""
Data Manager Module
Handles loading and filtering of product data from JSON
Supports multiple device types: phones, laptops, cameras
"""

import json
import pandas as pd
from typing import List, Dict, Any, Optional
from pathlib import Path
import logging

from config.settings import PRODUCTS_JSON_PATH, FILTER_CONFIG

logger = logging.getLogger(__name__)


class ProductDataManager:
    """Manages product data loading and filtering operations"""
    
    def __init__(self, json_path: Path = PRODUCTS_JSON_PATH, device_type: str = "phone"):
        """
        Initialize ProductDataManager
        
        Args:
            json_path: Default path (backward compatibility)
            device_type: Type of device - 'phone', 'laptop', 'camera'
        """
        self.device_type = device_type
        self.json_path = self._get_device_specific_path(json_path, device_type)
        self.products_df = None
        self.products_list = None
        # Field mapping from our expected names to actual data field names
        self.field_mapping = {
            "Brand": "brand",
            "Model": "model", 
            "Battery": "battery",
            "RAM": "ram",
            "P_Camera": "p_camera",
            "S_Camera": "s_camera",
            "Radio": "radio",
            "Display Size": "display size",
            "Status": "status",
            "Sim": "sim",
            "GPS": "gps",
            "OS": "os",
            "Colour": "colour",
            "Weight": "weight",
            "Released": "released",
            "Price": "price",
            "img_url": "img_url",
            "Rating": "rating"
        }
        self.load_data()
    
    def _get_device_specific_path(self, default_path: Path, device_type: str) -> Path:
        """
        Get the appropriate JSON file path based on device type
        
        Args:
            default_path: Default JSON path
            device_type: Device type (phone/laptop/camera)
            
        Returns:
            Path to device-specific JSON file
        """
        data_dir = default_path.parent
        device_files = {
            "phone": data_dir / "phone_db_processed.json",
            "laptop": data_dir / "laptop_db_processed.json",
            "camera": data_dir / "camera_db_processed.json"
        }
        
        device_path = device_files.get(device_type.lower(), default_path)
        logger.info(f"Loading {device_type} database from: {device_path}")
        return device_path
    
    def switch_device_type(self, device_type: str) -> bool:
        """
        Switch to a different device type database
        
        Args:
            device_type: New device type (phone/laptop/camera)
            
        Returns:
            True if successful, False if database not found
        """
        old_device = self.device_type
        old_path = self.json_path
        
        # Get new path
        self.device_type = device_type
        self.json_path = self._get_device_specific_path(old_path, device_type)
        
        # Try to load new data
        try:
            self.load_data()
            if not self.products_list:
                # Failed to load - revert
                logger.warning(f"Failed to load {device_type} database, reverting to {old_device}")
                self.device_type = old_device
                self.json_path = old_path
                self.load_data()
                return False
            logger.info(f"Successfully switched from {old_device} to {device_type} database")
            return True
        except Exception as e:
            logger.error(f"Error switching to {device_type}: {e}")
            # Revert to old device
            self.device_type = old_device
            self.json_path = old_path
            self.load_data()
            return False
    
    def load_data(self) -> None:
        """Load product data from JSON file"""
        try:
            with open(self.json_path, 'r', encoding='utf-8') as file:
                self.products_list = json.load(file)
            
            # Clean and enhance the data
            self.products_list = self._clean_data(self.products_list)
            
            self.products_df = pd.DataFrame(self.products_list)
            logger.info(f"Loaded {len(self.products_list)} products from {self.json_path}")
            
        except FileNotFoundError:
            logger.error(f"Product file not found: {self.json_path}")
            self.products_list = []
            self.products_df = pd.DataFrame()
        except json.JSONDecodeError as e:
            logger.error(f"Error parsing JSON file: {e}")
            self.products_list = []
            self.products_df = pd.DataFrame()
    
    def _clean_data(self, products: List[Dict]) -> List[Dict]:
        """Clean and enhance product data"""
        cleaned_products = []
        
        for product in products:
            # Clean the product data
            cleaned_product = {}
            
            for key, value in product.items():
                # Clean string values
                if isinstance(value, str):
                    # Fix the img_url format
                    if key == "img_url" and "and" in value:
                        value = value.replace(" and ", "/").replace(" : and ", "://")
                    
                    # Clean other string fields
                    value = value.strip()
                
                cleaned_product[key] = value
            
            # Ensure required fields exist
            if cleaned_product.get('brand') and cleaned_product.get('model'):
                cleaned_products.append(cleaned_product)
        
        logger.info(f"Cleaned data: {len(cleaned_products)} valid products")
        return cleaned_products
    
    def filter_products(self, filters: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Filter products based on provided criteria
        
        Args:
            filters: Dictionary containing filter criteria
                - Brand: str
                - Colour: str  
                - Price: int/float (max price)
                - RAM: int (min RAM)
                - etc.
        
        Returns:
            List of matching products
        """
        if self.products_df.empty:
            return []
        
        filtered_df = self.products_df.copy()
        
        # Apply filters using actual field names
        for key, value in filters.items():
            if value is None or value == "":
                continue
            
            # Get the actual field name from mapping
            actual_field = self.field_mapping.get(key, key.lower())
            
            if not actual_field in filtered_df.columns:
                continue
                
            if key == "Brand" and value:
                filtered_df = filtered_df[
                    filtered_df[actual_field].astype(str).str.contains(value, case=False, na=False)
                ]
            
            elif key == "Colour" and value:
                # Handle Arabic color names
                color_value = FILTER_CONFIG["color_mapping"].get(value, value)
                filtered_df = filtered_df[
                    filtered_df[actual_field].astype(str).str.contains(color_value, case=False, na=False)
                ]
            
            elif key == "Price" and value:
                constraint = self._price_constraint(value)
                if constraint is None:
                    logger.warning(f"Invalid price value: {value}")
                else:
                    filtered_df = filtered_df[
                        filtered_df[actual_field].apply(lambda p: self._price_check(constraint, p))
                    ]
            
            elif key == "RAM" and value:
                try:
                    # Extract numeric value from Arabic or English text
                    min_ram = self._parse_number(value)  # keeps 1.5GB as 1.5
                    if min_ram:
                        # Filter for RAM >= min_ram
                        filtered_df = filtered_df[
                            pd.to_numeric(filtered_df[actual_field], errors='coerce') >= min_ram
                        ]
                    else:
                        logger.warning(f"Could not extract RAM value from: {value}")
                        continue
                except (ValueError, TypeError):
                    logger.warning(f"Invalid RAM value: {value}")
                    continue
            
            elif key == "OS" and value:
                filtered_df = filtered_df[
                    filtered_df[actual_field].astype(str).str.contains(value, case=False, na=False)
                ]
        
        results = filtered_df.to_dict('records')
        logger.info(f"Filter applied: {filters}, Found {len(results)} matching products")
        
        return results
    
    def get_product_summary(self, product: Dict[str, Any]) -> str:
        """Generate a summary string for a product"""
        brand = str(product.get('brand', 'Unknown')).title()
        model = str(product.get('model', 'Unknown')).title()
        price = product.get('price', 'N/A')
        ram = product.get('ram', 'N/A')
        colour = str(product.get('colour', 'N/A')).title()
        
        summary = f"{brand} {model}"
        summary += f" - {price}$ "
        summary += f"- {ram}GB RAM"
        summary += f" - {colour}"
        return summary
    
    def get_all_brands(self) -> List[str]:
        """Get list of all available brands"""
        if self.products_df.empty:
            return []
        brands = self.products_df['brand'].dropna().unique()
        return [brand.title() for brand in brands if isinstance(brand, str)]
    
    def get_all_colors(self) -> List[str]:
        """Get list of all available colors"""
        if self.products_df.empty:
            return []
        colors = self.products_df['colour'].dropna().unique()
        return [color.title() for color in colors if isinstance(color, str)]
    
    def get_price_range(self) -> tuple:
        """Get min and max price range"""
        if self.products_df.empty:
            return (0, 0)
        return (
            self.products_df['price'].min(),
            self.products_df['price'].max()
        )

    # ------------------------------------------------------------------
    # New Partial Match / Ranking Logic
    # ------------------------------------------------------------------
    def get_ranked_matches(
        self,
        filters: Dict[str, Any],
        top_n: int = 5,
        min_match_ratio: float = 0.5
    ) -> List[Dict[str, Any]]:
        """Return top-N products ranked by how many filter criteria they satisfy.

        A product does not need to match all criteria. We compute a per-product
        match score = matched_fields / total_non_empty_filters. Products below
        ``min_match_ratio`` are discarded. Remaining products are sorted by:
            1. Highest match_score
            2. Lowest price (if available)
            3. Highest RAM (if available)

        Each returned product dict is augmented with two helper keys:
            _match_score (float) and _matched_fields (List[str])

        Args:
            filters: User filter criteria (Brand, Colour, Price, RAM, Camera, OS ...)
            top_n: Max number of products to return.
            min_match_ratio: Minimum fraction (0..1) of criteria that must match.

        Returns:
            List of up to ``top_n`` product dicts with scoring metadata.
        """
        if self.products_df is None or self.products_df.empty:
            return []

        # Normalize and count effective (non-empty) criteria
        # Only product attributes are criteria: device_type selects the database and used to
        # count as a criterion that no product can match, which lowered every score in the chatbot
        effective_filters = {k: v for k, v in filters.items()
                             if v not in (None, "") and k in ("Brand", "Colour", "Price", "RAM", "Camera", "OS")}
        if not effective_filters:
            # No filters – return cheapest top_n products
            base = self.products_df.sort_values(by=['price'], ascending=True).head(top_n)
            products = base.to_dict('records')
            for p in products:
                p['_match_score'] = 0.0
                p['_matched_fields'] = []
            return products

        total_criteria = len(effective_filters)

        # Camera quality heuristic mapping (Arabic descriptors → min MP)
        camera_quality_thresholds = {
            "ممتازة": 12,
            "عالية الجودة": 12,
            "احترافية": 16,
            "جيدة": 8,
            "متوسطة": 5,
            "عادية": 3,
            # English (E5b); the Arabic entries above are unchanged
            "excellent": 12, "high quality": 12, "professional": 16, "good": 8, "average": 5, "ordinary": 3,
        }

        ranked: List[Dict[str, Any]] = []

        for _, row in self.products_df.iterrows():
            matched_fields = []
            # Early collect numeric conversions
            prod_price = row.get('price')
            prod_ram_raw = row.get('ram')
            try:
                prod_ram = float(prod_ram_raw) if prod_ram_raw not in (None, "") else None
            except ValueError:
                prod_ram = None
            prod_camera_raw = row.get('p_camera')
            # Convert camera to numeric MP if possible
            try:
                prod_camera = float(prod_camera_raw)
            except (TypeError, ValueError):
                # crude parse (e.g., 'vga' -> 0.3)
                prod_camera = 0.3 if isinstance(prod_camera_raw, str) and 'vga' in prod_camera_raw.lower() else None

            # Track if brand was requested
            brand_requested = 'Brand' in effective_filters and effective_filters['Brand']
            brand_matched = False
            
            for key, value in effective_filters.items():
                if key == 'Brand':
                    if isinstance(value, str) and isinstance(row.get('brand'), str) and value.lower() in row.get('brand', '').lower():
                        matched_fields.append(key)
                        brand_matched = True
                elif key == 'Colour':
                    colour_val = value
                    if isinstance(colour_val, str) and isinstance(row.get('colour'), str) and colour_val.lower() in row.get('colour', '').lower():
                        matched_fields.append(key)
                elif key == 'Price':
                    constraint = self._price_constraint(value)
                    if constraint is not None and self._price_check(constraint, prod_price):
                        matched_fields.append(key)
                elif key == 'RAM':
                    # Accept 4, "4", "4GB", "4 جيجا" (intent output is text)
                    min_ram = self._parse_number(value)
                    if min_ram is not None and prod_ram is not None and prod_ram >= min_ram:
                        matched_fields.append(key)
                elif key == 'Camera':
                    # Interpret qualitative descriptor
                    # Qualitative descriptor (e.g. "ممتازة") or a megapixel value (e.g. 12, "12 ميجابكسل", "12MP")
                    threshold = None
                    if isinstance(value, str):
                        for desc, mp in camera_quality_thresholds.items():
                            if desc in value:
                                threshold = mp
                                break
                    if threshold is None:
                        threshold = self._parse_number(value)
                    if threshold is not None and prod_camera is not None and prod_camera >= threshold:
                        matched_fields.append(key)
                elif key == 'OS':
                    if isinstance(value, str) and isinstance(row.get('os'), str) and value.lower() in row.get('os', '').lower():
                        matched_fields.append(key)
                # Additional criteria can be added here

            # If brand was specified, REQUIRE brand match
            if brand_requested and not brand_matched:
                continue
            
            match_score = len(matched_fields) / total_criteria if total_criteria else 0.0
            if match_score >= min_match_ratio:
                product_dict = row.to_dict()
                product_dict['_match_score'] = round(match_score, 3)
                product_dict['_matched_fields'] = matched_fields
                # Label relaxations so downstream agents can say what was not met
                product_dict['_relaxed_fields'] = [k for k in effective_filters if k not in matched_fields]
                product_dict['_match_type'] = 'exact' if not product_dict['_relaxed_fields'] else 'relaxed'
                ranked.append(product_dict)

        if not ranked:
            logger.info(f"Ranked matching found 0 products above ratio {min_match_ratio}")
            return []

        # Sort: highest score desc; then, when the buyer gave a budget, the price
        # closest to that budget (the best phone they can afford, not the cheapest);
        # without a budget, price asc; then RAM desc.
        price_c = self._price_constraint(effective_filters.get('Price'))
        budget = price_c["amount"] if price_c else None

        def sort_key(p: Dict[str, Any]):
            price_val = p.get('price') if isinstance(p.get('price'), (int, float)) else float('inf')
            try:
                ram_val = float(p.get('ram'))
            except (TypeError, ValueError):
                ram_val = -1
            price_rank = abs(budget - price_val) if budget is not None and price_val != float('inf') else price_val
            return (-p.get('_match_score', 0.0), price_rank, -ram_val)

        ranked.sort(key=sort_key)
        top_ranked = ranked[:top_n]
        logger.info(
            f"Ranked match: filters={effective_filters}, returned={len(top_ranked)} (min_ratio={min_match_ratio})"
        )
        return top_ranked
    
    MATCH_FIELDS = {"Brand": "brand", "Colour": "colour", "Price": "price", "RAM": "ram", "Camera": "p_camera", "OS": "os"}

    def canonical_brand(self, value: Any) -> Any:
        """The catalogue brand named in a brand value: "huawei honor 8" (a model given as the brand)
        -> "huawei". Values naming no catalogue brand are returned unchanged."""
        import re
        if not isinstance(value, str) or self.products_df is None or self.products_df.empty:
            return value
        v = value.strip().lower()
        brands = {b.lower() for b in self.products_df["brand"].dropna().astype(str)}
        if v in brands:
            return v
        for b in sorted(brands, key=len, reverse=True):
            if re.search(rf"(?<!\w){re.escape(b)}(?!\w)", v):
                return b
        return value

    def match_products(self, filters: Dict[str, Any], top_n: int = 5, min_match_ratio: float = 0.5) -> Dict[str, Any]:
        """Product Matching Agent, as the pipeline calls it.

        Ranks every product with get_ranked_matches (per-attribute predicates; brand, when stated, is
        required; at least min_match_ratio of the stated attributes must hold; then score, closeness to
        the budget, RAM). Each candidate is labelled:
          exact   - meets every stated attribute
          partial - meets every stated attribute the catalogue records; the others are null in the catalogue
          relaxed - violates at least one stated attribute
        Exact matches are used when there are any; otherwise the best partial and relaxed ones.
        Returns {"candidates": top_n products, "n_candidates": how many qualify, "n_exact": ...}.
        """
        filters = dict(filters)
        if filters.get("Brand"):
            filters["Brand"] = self.canonical_brand(filters["Brand"])
        effective = {k: v for k, v in filters.items() if v not in (None, "") and k in self.MATCH_FIELDS}
        n_products = 0 if self.products_df is None else len(self.products_df)
        if not effective:  # nothing stated: every product qualifies; the cheapest are listed
            candidates = self.get_ranked_matches({}, top_n=top_n)
            for p in candidates:
                p.update({"_match_type": "none", "_relaxed_fields": [], "_unknown_fields": [], "_violated_fields": []})
            return {"candidates": candidates, "n_candidates": n_products, "n_exact": n_products}
        ranked = self.get_ranked_matches(filters, top_n=max(n_products, 1), min_match_ratio=min_match_ratio)
        for p in ranked:
            unknown = [k for k in p.get("_relaxed_fields", []) if _is_null(p.get(self.MATCH_FIELDS[k]))]
            p["_unknown_fields"] = unknown
            p["_violated_fields"] = [k for k in p.get("_relaxed_fields", []) if k not in unknown]
            p["_match_type"] = "exact" if not p["_relaxed_fields"] else "partial" if not p["_violated_fields"] else "relaxed"
        exact = [p for p in ranked if p["_match_type"] == "exact"]
        if exact:
            return {"candidates": exact[:top_n], "n_candidates": len(exact), "n_exact": len(exact)}
        return {"candidates": ranked[:top_n], "n_candidates": len(ranked[:top_n]), "n_exact": 0}

    @classmethod
    def _price_constraint(cls, value: Any) -> Optional[Dict[str, Any]]:
        """Turn a price filter into {"op", "amount"}.

        op is "max" (budget / under / at most), "min" (more than) or "approx" (around).
        A bare number or a phrase with no operator is read as a budget ("max").
        """
        if value is None or value == "":
            return None
        if isinstance(value, dict):
            amount = cls._parse_number(value.get("amount"))
            op = value.get("op", "max")
            op = {"lt": "max", "max": "max", "exact": "max", "gt": "min", "min": "min", "approx": "approx"}.get(op, "max")
            return {"op": op, "amount": amount} if amount is not None else None
        amount = cls._parse_number(value)
        if amount is None:
            return None
        text = str(value).lower()
        if any(w in text for w in ["أكثر من", "اكثر من", "فوق", "more than", "over", "above"]):
            op = "min"
        elif any(w in text for w in ["حوالي", "حوالى", "تقريبا", "تقريباً", "بحدود", "في حدود", "around", "about"]):
            op = "approx"
        else:  # أقل من، بحد أقصى، لا يتجاوز، bare amount ...
            op = "max"
        return {"op": op, "amount": amount}

    @classmethod
    def _price_check(cls, constraint: Dict[str, Any], price: Any) -> bool:
        """Whether one product price satisfies the price constraint."""
        if not isinstance(price, (int, float)):
            return False
        a, op = constraint["amount"], constraint["op"]
        if op == "max":
            return price <= a
        if op == "min":
            return price >= a
        return abs(price - a) <= a * 0.10  # approx: ±10%

    @staticmethod
    def _parse_number(value: Any) -> Optional[float]:
        """First number in value (handles Arabic-Indic digits); None if absent."""
        import re
        if value is None or isinstance(value, bool):
            return None
        if isinstance(value, (int, float)):
            return float(value)
        text = str(value).translate(str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789"))
        m = re.search(r"\d+(?:\.\d+)?", text)
        return float(m.group()) if m else None


def _is_null(value: Any) -> bool:
    return value is None or value == "" or (isinstance(value, float) and value != value)
