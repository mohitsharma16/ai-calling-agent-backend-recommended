from pydantic import BaseModel
from typing import Optional, List, Any
from datetime import datetime

# FAQ Schemas
class FAQCreate(BaseModel):
    intent: str
    question: str
    answer: str
    language: Optional[str] = "en"
    keywords: Optional[List[str]] = []

class FAQUpdate(BaseModel):
    intent: Optional[str] = None
    question: Optional[str] = None
    answer: Optional[str] = None
    language: Optional[str] = None
    keywords: Optional[List[str]] = None
    is_active: Optional[bool] = None

class FAQOut(BaseModel):
    id: int
    intent: str
    question: str
    answer: str
    language: str
    is_active: bool
    keywords: List[str]
    created_at: datetime
    updated_at: datetime
    
    class Config:
        orm_mode = True

# Call Log Schemas
class CallLogOut(BaseModel):
    id: int
    call_sid: str
    from_number: Optional[str]
    to_number: Optional[str]
    call_status: Optional[str]
    call_duration: Optional[int]
    transcript: Optional[str]
    language_detected: Optional[str]
    confidence_score: Optional[float]
    matched_intent: Optional[str]
    matched_answer: Optional[str]
    was_transferred: bool
    transferred_to: Optional[str]
    transfer_reason: Optional[str]
    started_at: Optional[datetime]
    ended_at: Optional[datetime]
    created_at: datetime
    
    class Config:
        orm_mode = True

class CallLogCreate(BaseModel):
    call_sid: str
    from_number: Optional[str] = None
    to_number: Optional[str] = None
    transcript: Optional[str] = None

# Call Interaction Schemas
class CallInteractionOut(BaseModel):
    id: int
    call_log_id: int
    sequence_number: int
    user_input: Optional[str]
    ai_response: Optional[str]
    intent_detected: Optional[str]
    confidence_score: Optional[float]
    created_at: datetime
    
    class Config:
        orm_mode = True

# Voice/TTS Schemas
class VoiceRequest(BaseModel):
    text: str
    language: Optional[str] = "en-US"
    voice_name: Optional[str] = None

class TranscriptionRequest(BaseModel):
    audio_url: str
    language: Optional[str] = "en-US"

class SimulateCallRequest(BaseModel):
    transcript: str
    language: Optional[str] = "en-US"
    from_number: Optional[str] = "test_user"

# NLU Response Schema
class NLUResponse(BaseModel):
    intent: str
    confidence: float
    answer: Optional[str] = None
    should_transfer: bool
    transfer_reason: Optional[str] = None
    language_detected: Optional[str] = None
    raw_response: Optional[Any] = None

# College Info Schemas
class CollegeInfoCreate(BaseModel):
    category: str
    key: str
    value: str
    language: Optional[str] = "en"

class CollegeInfoOut(BaseModel):
    id: int
    category: str
    key: str
    value: str
    language: str
    is_active: bool
    created_at: datetime
    
    class Config:
        orm_mode = True

# Dashboard/Stats Schema
class DashboardStats(BaseModel):
    total_calls: int
    calls_today: int
    resolved_calls: int
    transferred_calls: int
    top_intents: List[dict]
    average_call_duration: float
    success_rate: float
