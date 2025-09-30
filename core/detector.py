# core/detector.py - Core detection engine
import os
import json
import requests
import base64
import time
from ultralytics import YOLO
from typing import Dict, List, Any, Optional
import logging
from llm_response_log import llm_logger

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class ImageCounterAI:
    """Core detection engine for counting objects in images"""
    
    def __init__(self):
        logger.info("🚀 Initializing ImageCounterAI detector...")
        
        # Initialize YOLO model
        try:
            self.yolo_model = YOLO("yolov8n.pt")
            self.yolo_available = True
            self.coco_classes = set(self.yolo_model.model.names.values())
            logger.info(f"✅ YOLO model loaded successfully. Classes: {len(self.coco_classes)}")
        except Exception as e:
            logger.error(f"❌ YOLO model failed to load: {e}")
            self.yolo_available = False
            self.yolo_model = None
            self.coco_classes = set()
        
        # Cloudflare API configuration
        self.cloudflare_api_token = os.environ.get("CLOUDFLARE_API_TOKEN")
        self.cloudflare_account_id = os.environ.get("CLOUDFLARE_ACCOUNT_ID")
        self.cloudflare_model = os.environ.get("CLOUDFLARE_MODEL", "@cf/llava-hf/llava-1.5-7b-hf")
        self.cloudflare_api_url = os.environ.get("CLOUDFLARE_API_URL")
        self.llm_available = bool(self.cloudflare_api_token and self.cloudflare_account_id)
        
        # Detection thresholds
        self.yolo_confidence_threshold = 0.25
        self.yolo_success_threshold = 0.3
        
        logger.info("✅ ImageCounterAI detector initialization complete")
    
    def detect_with_yolo(self, image_path: str) -> Optional[Dict[str, Any]]:
        """Detect objects using YOLO COCO model"""
        if not self.yolo_available:
            return None
        
        try:
            results = self.yolo_model(image_path, conf=self.yolo_confidence_threshold, verbose=False)
            result = results[0]
            
            if result.boxes is None or len(result.boxes) == 0:
                return None
            
            # Process detections
            detections = []
            object_counts = {}
            
            for box in result.boxes.data.tolist():
                x1, y1, x2, y2, conf, cls = box
                cls_name = self.yolo_model.model.names[int(cls)]
                confidence = float(conf)
                
                detections.append({
                    "class": cls_name,
                    "confidence": confidence,
                    "bbox": [float(x1), float(y1), float(x2), float(y2)]
                })
                
                object_counts[cls_name] = object_counts.get(cls_name, 0) + 1
            
            if detections:
                max_confidence = max(det["confidence"] for det in detections)
                logger.info(f"✅ YOLO detected: {object_counts}")
                return {
                    "detections": detections,
                    "object_counts": object_counts,
                    "total_count": sum(object_counts.values()),
                    "max_confidence": max_confidence,
                    "source": "COCO"
                }
            
            return None
            
        except Exception as e:
            logger.error(f"❌ YOLO detection failed: {e}")
            return None
    
    def detect_with_llm(self, image_path: str) -> Optional[Dict[str, Any]]:
        """Detect objects using LLM Vision API"""
        if not self.llm_available:
            logger.warning("❌ LLM not available - check API configuration")
            return None
        
        start_time = time.time()
        
        try:
            # Read and encode image
            with open(image_path, 'rb') as f:
                image_bytes = f.read()
            
            base64_image = base64.b64encode(image_bytes).decode('utf-8')
            
            # Prepare API request
            headers = {
                "Authorization": f"Bearer {self.cloudflare_api_token}",
                "Content-Type": "application/json"
            }
         
            prompt = """Count the ACTUAL number of physical objects in this image. Do NOT count the same item multiple times under different names.

{
  "objects": [
    {"name": "chocolate_bar", "count": 10}
  ],
  "description": "brief description"
}

CRITICAL RULES:
- Count each physical item only ONCE
- Do NOT create separate counts for brand names, colors, or synonyms
- If you see 10 chocolate bars, return count: 10 (not 10+10+10 for different attributes)
- Use the most generic category name (chocolate_bar, not Dairy_Milk AND Cadbury AND chocolate)
- Return exact JSON only, no extra text"""   
         
            payload = {
                "prompt": prompt,
                "image": [int(b) for b in base64.b64decode(base64_image)],
                "max_tokens": 300
            }
            
            # Log request details
            image_info = {
                "path": image_path,
                "size_bytes": len(image_bytes),
                "base64_length": len(base64_image)
            }
            
            request_data = {
                "api_url": self.cloudflare_api_url,
                "prompt": prompt,
                "model": self.cloudflare_model,
                "api_provider": "cloudflare"
            }
            
            response = requests.post(
                self.cloudflare_api_url,
                headers=headers,
                json=payload,
                timeout=30,
                verify=False
            )
            
            processing_time = time.time() - start_time
            
            # Prepare response data
            response_data = {
                "status_code": response.status_code,
                "success": False,
                "raw_response": "",
                "parsed_objects": [],
                "total_count": 0,
                "error_message": ""
            }
            
            if response.status_code == 200:
                result = response.json()
                content = result.get('result', {}).get('description', '')
                
                response_data.update({
                    "raw_response": content,
                    "success": True
                })
                
                try:
                    # Clean up common JSON issues in the response
                    cleaned_content = content.strip()
                    
                    # Fix common escape sequence issues
                    cleaned_content = cleaned_content.replace('\\_', '_')  # Fix total\_count -> total_count
                    cleaned_content = cleaned_content.replace('\\n', '\n')  # Fix newlines
                    
                    # Try to parse the cleaned JSON
                    llm_result = json.loads(cleaned_content)
                    
                    # Convert to standard format and merge duplicates
                    object_counts = {}
                    total_count = 0
                    
                    if "objects" in llm_result:
                        # First pass: collect all objects
                        raw_objects = {}
                        for obj in llm_result["objects"]:
                            name = obj.get("name", "unknown").lower().strip()
                            count = obj.get("count", 0)
                            raw_objects[name] = raw_objects.get(name, 0) + count
                        
                        # Second pass: merge similar categories
                        merged_objects = self._merge_duplicate_categories(raw_objects)
                        
                        # Final pass: use proper capitalization
                        for name, count in merged_objects.items():
                            # Capitalize properly
                            proper_name = name.replace('_', ' ').title().replace(' ', '_')
                            object_counts[proper_name] = count
                            total_count += count
                    
                    response_data.update({
                        "parsed_objects": list(object_counts.keys()),
                        "total_count": total_count
                    })
                    
                    # Log the response
                    llm_logger.log_response(image_info, request_data, response_data, processing_time)
                    
                    logger.info(f"✅ LLM detected: {object_counts} (total: {total_count})")
                    return {
                        "object_counts": object_counts,
                        "total_count": total_count,
                        "description": llm_result.get("description", ""),
                        "source": "LLM",
                        "raw_response": content
                    }
                    
                except json.JSONDecodeError as e:
                    logger.error(f"❌ JSON parsing failed: {e}")
                    logger.error(f"Raw content: {content[:500]}...")
                    
                    # Try to extract numbers manually as fallback
                    fallback_result = self._extract_fallback_count(content)
                    if fallback_result:
                        logger.info(f"✅ Fallback extraction successful: {fallback_result}")
                        
                        # Log the fallback response
                        response_data.update({
                            "parsed_objects": list(fallback_result.keys()),
                            "total_count": sum(fallback_result.values()),
                            "error_message": f"JSON parsing failed, used fallback: {e}"
                        })
                        llm_logger.log_response(image_info, request_data, response_data, processing_time)
                        
                        return {
                            "object_counts": fallback_result,
                            "total_count": sum(fallback_result.values()),
                            "description": "Extracted from malformed JSON",
                            "source": "LLM",
                            "raw_response": content
                        }
                    
                    response_data.update({
                        "error_message": f"JSON parsing failed: {e}",
                        "raw_response": content
                    })
                    llm_logger.log_response(image_info, request_data, response_data, processing_time)
                    return None
            else:
                error_msg = f"API error {response.status_code}: {response.text}"
                logger.error(f"❌ {error_msg}")
                response_data["error_message"] = error_msg
                llm_logger.log_response(image_info, request_data, response_data, processing_time)
                return None
                
        except Exception as e:
            logger.error(f"❌ LLM detection failed: {e}")
            return None
    
    def _extract_fallback_count(self, content: str) -> Dict[str, int]:
        """Extract object counts from malformed JSON as fallback"""
        import re
        
        try:
            # Look for patterns like "name": "object", "count": number
            pattern = r'"name":\s*"([^"]+)"[^}]*"count":\s*(\d+)'
            matches = re.findall(pattern, content)
            
            object_counts = {}
            for name, count_str in matches:
                count = int(count_str)
                if name in object_counts:
                    object_counts[name] += count
                else:
                    object_counts[name] = count
            
            # Also look for simpler patterns like "Dairy Milk": 11
            simple_pattern = r'"([^"]+)":\s*(\d+)'
            simple_matches = re.findall(simple_pattern, content)
            
            for name, count_str in simple_matches:
                # Skip technical fields
                if name.lower() in ['count', 'total_count', 'total', 'status_code']:
                    continue
                count = int(count_str)
                if name not in object_counts:
                    object_counts[name] = count
            
            return object_counts if object_counts else {}
            
        except Exception as e:
            logger.error(f"❌ Fallback extraction failed: {e}")
            return {}
    
    def _merge_duplicate_categories(self, raw_objects: Dict[str, int]) -> Dict[str, int]:
        """Merge objects that refer to the same physical items"""
        
        # Define synonym groups for common objects
        synonym_groups = {
            'chocolate': ['chocolate', 'chocolate_bar', 'candy_bar', 'dairy_milk', 'cadbury', 'candy', 'sweet'],
            'bottle': ['bottle', 'water_bottle', 'plastic_bottle', 'drink_bottle'],
            'can': ['can', 'soda_can', 'drink_can', 'aluminum_can'],
            'box': ['box', 'package', 'container', 'carton'],
            'bag': ['bag', 'packet', 'pouch', 'wrapper']
        }
        
        merged = {}
        used_items = set()
        
        # Process each synonym group
        for main_category, synonyms in synonym_groups.items():
            total_count = 0
            found_any = False
            
            for synonym in synonyms:
                for raw_name, count in raw_objects.items():
                    # Check if this raw name matches this synonym
                    if (synonym in raw_name or raw_name in synonym or 
                        raw_name.replace('_', '') == synonym.replace('_', '') or
                        raw_name.replace(' ', '') == synonym.replace(' ', '')):
                        
                        if raw_name not in used_items:
                            total_count = max(total_count, count)  # Take the highest count, not sum
                            used_items.add(raw_name)
                            found_any = True
            
            if found_any and total_count > 0:
                merged[main_category] = total_count
        
        # Add any remaining items that didn't match synonym groups
        for raw_name, count in raw_objects.items():
            if raw_name not in used_items:
                merged[raw_name] = count
        
        logger.info(f"📊 Merged categories: {raw_objects} → {merged}")
        return merged
    
    def detect(self, image_path: str) -> Dict[str, Any]:
        """Main detection method - tries YOLO first, falls back to LLM"""
        logger.info(f"🔍 Starting detection for: {image_path}")
        
        if not os.path.exists(image_path):
            return {
                "error": f"Image file not found: {image_path}",
                "objects": [],
                "count": 0,
                "detection_method": "error"
            }
        
        # Step 1: Try YOLO detection
        yolo_result = self.detect_with_yolo(image_path)
        
        if yolo_result and yolo_result["total_count"] > 0:
            objects = list(yolo_result["object_counts"].keys())
            return {
                "objects": objects,
                "count": yolo_result["total_count"],
                "detection_method": "COCO",
                "details": yolo_result["object_counts"],
                "confidence": yolo_result["max_confidence"]
            }
        
        # Step 2: Fallback to LLM
        logger.info("🧠 YOLO found nothing, using LLM...")
        llm_result = self.detect_with_llm(image_path)
        
        if llm_result:
            objects = list(llm_result["object_counts"].keys())
            return {
                "objects": objects,
                "count": llm_result["total_count"],
                "detection_method": "LLM",
                "details": llm_result["object_counts"],
                "description": llm_result.get("description", "")
            }
        
        # Step 3: Both failed
        return {
            "objects": [],
            "count": 0,
            "detection_method": "FAILED",
            "error": "Both YOLO and LLM detection failed"
        }
