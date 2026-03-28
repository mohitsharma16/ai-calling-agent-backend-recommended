# Add shared helper functions here
import logging
from typing import Dict, Any
import json

logger = logging.getLogger(__name__)

def safe_json_loads(json_str: str, default: Dict = None) -> Dict[str, Any]:
    """Safely load JSON string, return default if invalid"""
    if default is None:
        default = {}
    
    try:
        return json.loads(json_str) if json_str else default
    except (json.JSONDecodeError, TypeError):
        logger.warning(f"Invalid JSON string: {json_str}")
        return default

def format_phone_number(phone: str) -> str:
    """Format phone number for display"""
    if not phone:
        return ""
    
    # Remove non-digit characters
    digits = ''.join(filter(str.isdigit, phone))
    
    if len(digits) == 10:
        return f"({digits[:3]}) {digits[3:6]}-{digits[6:]}"
    elif len(digits) == 11 and digits[0] == '1':
        return f"+1 ({digits[1:4]}) {digits[4:7]}-{digits[7:]}"
    else:
        return phone

def calculate_confidence_level(score: float) -> str:
    """Convert confidence score to human readable level"""
    if score >= 0.9:
        return "Very High"
    elif score >= 0.7:
        return "High"
    elif score >= 0.5:
        return "Medium"
    elif score >= 0.3:
        return "Low"
    else:
        return "Very Low"