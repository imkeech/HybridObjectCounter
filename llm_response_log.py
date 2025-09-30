# llm_response_log.py - Logger for LLM responses
import json
import os
from datetime import datetime
from typing import Dict, Any

class LLMResponseLogger:
    """Logger to save all LLM responses with timestamps"""
    
    def __init__(self, log_file_path: str = "llm_responses.jsonl"):
        self.log_file_path = log_file_path
        
    def log_response(self, 
                    image_info: Dict[str, Any], 
                    request_data: Dict[str, Any], 
                    response_data: Dict[str, Any], 
                    processing_time: float = None):
        """
        Log LLM response with timestamp and metadata
        
        Args:
            image_info: Information about the image (size, path, etc.)
            request_data: The request sent to LLM
            response_data: The response received from LLM
            processing_time: Time taken to process (optional)
        """
        
        log_entry = {
            "timestamp": datetime.now().isoformat(),
            "date_readable": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "image_info": image_info,
            "request": {
                "api_url": request_data.get("api_url", ""),
                "prompt": request_data.get("prompt", ""),
                "model": request_data.get("model", ""),
                "image_size_bytes": image_info.get("size_bytes", 0)
            },
            "response": {
                "status_code": response_data.get("status_code", 0),
                "raw_response": response_data.get("raw_response", ""),
                "parsed_objects": response_data.get("parsed_objects", []),
                "total_count": response_data.get("total_count", 0),
                "success": response_data.get("success", False),
                "error_message": response_data.get("error_message", "")
            },
            "performance": {
                "processing_time_seconds": processing_time,
                "api_provider": request_data.get("api_provider", "unknown")
            }
        }
        
        # Append to JSONL file (each line is a separate JSON object)
        try:
            with open(self.log_file_path, 'a', encoding='utf-8') as f:
                f.write(json.dumps(log_entry, ensure_ascii=False) + '\n')
        except Exception as e:
            print(f"❌ Failed to log LLM response: {e}")
    
    def get_recent_responses(self, limit: int = 10) -> list:
        """Get the most recent LLM responses"""
        responses = []
        try:
            if os.path.exists(self.log_file_path):
                with open(self.log_file_path, 'r', encoding='utf-8') as f:
                    lines = f.readlines()
                    for line in lines[-limit:]:
                        responses.append(json.loads(line.strip()))
        except Exception as e:
            print(f"❌ Failed to read LLM responses: {e}")
        return responses
    
    def get_responses_by_date(self, date_str: str) -> list:
        """Get all responses from a specific date (YYYY-MM-DD)"""
        responses = []
        try:
            if os.path.exists(self.log_file_path):
                with open(self.log_file_path, 'r', encoding='utf-8') as f:
                    for line in f:
                        entry = json.loads(line.strip())
                        if entry['date_readable'].startswith(date_str):
                            responses.append(entry)
        except Exception as e:
            print(f"❌ Failed to read LLM responses by date: {e}")
        return responses
    
    def print_summary(self):
        """Print a summary of logged responses"""
        try:
            if not os.path.exists(self.log_file_path):
                print("📝 No LLM responses logged yet.")
                return
                
            with open(self.log_file_path, 'r', encoding='utf-8') as f:
                lines = f.readlines()
                
            total_requests = len(lines)
            successful_requests = 0
            failed_requests = 0
            
            for line in lines:
                entry = json.loads(line.strip())
                if entry['response']['success']:
                    successful_requests += 1
                else:
                    failed_requests += 1
            
            print(f"📊 LLM Response Log Summary:")
            print(f"   Total Requests: {total_requests}")
            print(f"   Successful: {successful_requests}")
            print(f"   Failed: {failed_requests}")
            print(f"   Success Rate: {(successful_requests/total_requests*100):.1f}%" if total_requests > 0 else "   Success Rate: 0%")
            
        except Exception as e:
            print(f"❌ Failed to generate summary: {e}")

# Global logger instance
llm_logger = LLMResponseLogger()
