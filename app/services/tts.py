import os
import asyncio
import io
import base64
from typing import Optional, Dict
import logging
from app.config import settings

logger = logging.getLogger(__name__)

try:
    from google.cloud import texttospeech
    GOOGLE_CLOUD_AVAILABLE = True
except ImportError:
    GOOGLE_CLOUD_AVAILABLE = False

class TTSService:
    def __init__(self):
        if settings.GOOGLE_CLOUD_CREDENTIALS_PATH and GOOGLE_CLOUD_AVAILABLE:
            os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = settings.GOOGLE_CLOUD_CREDENTIALS_PATH
            self.client = texttospeech.TextToSpeechClient()
        else:
            self.client = None
            
        # Voice configurations for different languages
        self.voice_configs = {
            "en-US": {
                "language_code": "en-US",
                "voice_name": "en-US-Journey-F",  # Good for phone calls
                "ssml_gender": texttospeech.SsmlVoiceGender.FEMALE if GOOGLE_CLOUD_AVAILABLE else None
            },
            "hi-IN": {
                "language_code": "hi-IN",
                "voice_name": "hi-IN-Wavenet-A",
                "ssml_gender": texttospeech.SsmlVoiceGender.FEMALE if GOOGLE_CLOUD_AVAILABLE else None
            },
            "mr-IN": {
                "language_code": "mr-IN",
                "voice_name": "mr-IN-Wavenet-A",
                "ssml_gender": texttospeech.SsmlVoiceGender.FEMALE if GOOGLE_CLOUD_AVAILABLE else None
            }
        }
    
    async def synthesize_speech(self, text: str, language_code: str = "en-US", voice_name: Optional[str] = None) -> Dict:
        """Convert text to speech"""
        if not self.client:
            return await MockTTSService().synthesize_speech(text, language_code, voice_name)
            
        try:
            # Get voice config
            voice_config = self.voice_configs.get(language_code, self.voice_configs["en-US"])
            
            # Use provided voice name or default
            if voice_name:
                voice_config["voice_name"] = voice_name
            
            # Prepare the text input
            synthesis_input = texttospeech.SynthesisInput(text=text)
            
            # Build the voice request
            voice = texttospeech.VoiceSelectionParams(
                language_code=voice_config["language_code"],
                name=voice_config["voice_name"],
                ssml_gender=voice_config["ssml_gender"],
            )
            
            # Select the audio file type and quality
            audio_config = texttospeech.AudioConfig(
                audio_encoding=texttospeech.AudioEncoding.MULAW,  # Twilio compatible
                sample_rate_hertz=8000,  # Phone call quality
            )
            
            # Perform the text-to-speech request
            loop = asyncio.get_event_loop()
            response = await loop.run_in_executor(
                None,
                self.client.synthesize_speech,
                synthesis_input,
                voice,
                audio_config
            )
            
            # Encode audio content as base64 for easy transport
            audio_base64 = base64.b64encode(response.audio_content).decode('utf-8')
            
            return {
                "audio_content": response.audio_content,
                "audio_base64": audio_base64,
                "content_type": "audio/basic",  # MULAW format
                "language_code": language_code,
                "voice_name": voice_config["voice_name"],
                "success": True
            }
            
        except Exception as e:
            logger.error(f"Error synthesizing speech: {str(e)}")
            return {
                "audio_content": b"",
                "audio_base64": "",
                "content_type": "audio/basic",
                "language_code": language_code,
                "voice_name": voice_name or "unknown",
                "success": False,
                "error": str(e)
            }

class MockTTSService:
    """Mock TTS service for development/testing"""
    
    async def synthesize_speech(self, text: str, language_code: str = "en-US", voice_name: Optional[str] = None) -> Dict:
        # Return mock audio (empty bytes but valid response structure)
        mock_audio = b"MOCK_AUDIO_DATA"
        
        return {
            "audio_content": mock_audio,
            "audio_base64": base64.b64encode(mock_audio).decode('utf-8'),
            "content_type": "audio/basic",
            "language_code": language_code,
            "voice_name": voice_name or "mock-voice",
            "success": True
        }

# Initialize TTS service
def get_tts_service():
    if GOOGLE_CLOUD_AVAILABLE and settings.GOOGLE_CLOUD_CREDENTIALS_PATH and os.path.exists(settings.GOOGLE_CLOUD_CREDENTIALS_PATH):
        return TTSService()
    else:
        logger.warning("Google Cloud TTS not available, using mock TTS service")
        return MockTTSService()

tts_service = get_tts_service()
