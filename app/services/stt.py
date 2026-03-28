import os
import io
import asyncio
from typing import Dict, Optional, Tuple
import logging
import httpx
from app.config import settings

logger = logging.getLogger(__name__)

try:
    from google.cloud import speech
    GOOGLE_CLOUD_AVAILABLE = True
except ImportError:
    GOOGLE_CLOUD_AVAILABLE = False

class STTService:
    def __init__(self):
        if settings.GOOGLE_CLOUD_CREDENTIALS_PATH and GOOGLE_CLOUD_AVAILABLE:
            os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = settings.GOOGLE_CLOUD_CREDENTIALS_PATH
            self.client = speech.SpeechClient()
        else:
            self.client = None
    
    async def transcribe_audio_url(self, audio_url: str, language_code: str = "en-US") -> Dict:
        """Transcribe audio from URL"""
        try:
            # Download audio from URL
            async with httpx.AsyncClient() as client:
                response = await client.get(audio_url)
                audio_content = response.content
            
            return await self.transcribe_bytes(audio_content, language_code)
        
        except Exception as e:
            logger.error(f"Error transcribing audio from URL {audio_url}: {str(e)}")
            return {
                "transcript": "",
                "confidence": 0.0,
                "language_detected": language_code,
                "error": str(e)
            }
    
    async def transcribe_bytes(self, audio_bytes: bytes, language_code: str = "en-US") -> Dict:
        """Transcribe audio from bytes"""
        if not self.client:
            return await MockSTTService().transcribe_bytes(audio_bytes, language_code)
        
        try:
            # Configure recognition request
            audio = speech.RecognitionAudio(content=audio_bytes)
            
            config = speech.RecognitionConfig(
                encoding=speech.RecognitionConfig.AudioEncoding.MULAW,  # Twilio uses MULAW
                sample_rate_hertz=8000,  # Twilio phone calls are 8kHz
                language_code=language_code,
                alternative_language_codes=["hi-IN", "mr-IN"] if language_code == "en-US" else [],
                enable_automatic_punctuation=True,
                enable_word_confidence=True,
                enable_word_time_offsets=True,
                model="phone_call",  # Optimized for phone calls
            )
            
            # Run synchronous operation in thread pool
            loop = asyncio.get_event_loop()
            response = await loop.run_in_executor(
                None, 
                self.client.recognize, 
                config, 
                audio
            )
            
            if not response.results:
                return {
                    "transcript": "",
                    "confidence": 0.0,
                    "language_detected": language_code,
                    "error": "No speech detected"
                }
            
            # Get the best result
            result = response.results[0]
            alternative = result.alternatives[0]
            
            return {
                "transcript": alternative.transcript,
                "confidence": alternative.confidence,
                "language_detected": result.language_code if hasattr(result, 'language_code') else language_code,
                "words": [
                    {
                        "word": word.word,
                        "start_time": word.start_time.total_seconds(),
                        "end_time": word.end_time.total_seconds(),
                        "confidence": word.confidence
                    } for word in alternative.words
                ] if alternative.words else []
            }
            
        except Exception as e:
            logger.error(f"Error transcribing audio: {str(e)}")
            return {
                "transcript": "",
                "confidence": 0.0,
                "language_detected": language_code,
                "error": str(e)
            }
    
    def detect_language(self, text: str) -> str:
        """Simple language detection based on script"""
        # Check for Devanagari script (Hindi/Marathi)
        devanagari_range = range(0x0900, 0x097F)
        has_devanagari = any(ord(char) in devanagari_range for char in text)
        
        if has_devanagari:
            # Could be Hindi or Marathi, defaulting to Hindi
            return "hi-IN"
        
        return "en-US"

# Mock STT for development/testing
class MockSTTService:
    async def transcribe_audio_url(self, audio_url: str, language_code: str = "en-US") -> Dict:
        return await self.transcribe_bytes(b"", language_code)
    
    async def transcribe_bytes(self, audio_bytes: bytes, language_code: str = "en-US") -> Dict:
        # Mock responses based on language
        mock_responses = {
            "en-US": "What are the admission requirements for computer science?",
            "hi-IN": "कंप्यूटर साइंस में प्रवेश की क्या आवश्यकताएं हैं?",
            "mr-IN": "संगणक शास्त्रात प्रवेशाची आवश्यकता काय आहेत?"
        }
        
        return {
            "transcript": mock_responses.get(language_code, mock_responses["en-US"]),
            "confidence": 0.95,
            "language_detected": language_code,
            "words": []
        }
    
    def detect_language(self, text: str) -> str:
        return "en-US"

# Initialize STT service
def get_stt_service():
    if GOOGLE_CLOUD_AVAILABLE and settings.GOOGLE_CLOUD_CREDENTIALS_PATH and os.path.exists(settings.GOOGLE_CLOUD_CREDENTIALS_PATH):
        return STTService()
    else:
        logger.warning("Google Cloud STT not available, using mock STT service")
        return MockSTTService()

stt_service = get_stt_service()
