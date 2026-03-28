import asyncio
import logging
from typing import Dict, Optional
from app.config import settings

logger = logging.getLogger(__name__)

try:
    from twilio.rest import Client
    from twilio.request_validator import RequestValidator
    from twilio.twiml.voice_response import VoiceResponse, Gather, Say
    TWILIO_AVAILABLE = True
except ImportError:
    TWILIO_AVAILABLE = False

class TwilioService:
    def __init__(self):
        if settings.TWILIO_ACCOUNT_SID and settings.TWILIO_AUTH_TOKEN and TWILIO_AVAILABLE:
            self.client = Client(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN)
            self.validator = RequestValidator(settings.TWILIO_AUTH_TOKEN)
        else:
            self.client = None
            self.validator = None
            logger.warning("Twilio not available or credentials not configured")

    def validate_signature(self, request_url: str, form_data: Dict[str, str], signature: Optional[str]) -> bool:
        """Validate Twilio webhook signature (optionally disabled for local dev)."""
        if not settings.TWILIO_VALIDATE_SIGNATURE:
            return True

        if not self.validator:
            logger.error("Twilio signature validation enabled but auth token is not configured")
            return False

        if not signature:
            return False

        try:
            return self.validator.validate(request_url, form_data, signature)
        except Exception as e:
            logger.error(f"Error validating Twilio signature: {str(e)}")
            return False
    
    def create_initial_response(self, language_code: str = "en-US") -> str:
        """Create initial TwiML response when call is received"""
        if not TWILIO_AVAILABLE:
            return "<Response><Say>Service temporarily unavailable</Say><Hangup/></Response>"
            
        response = VoiceResponse()
        
        # Welcome message based on language
        welcome_messages = {
            "en-US": f"Hello! You've reached {settings.COLLEGE_NAME}. I'm your AI assistant. Please speak your query after the beep.",
            "hi-IN": f"नमस्ते! आपने {settings.COLLEGE_NAME} को फोन किया है। मैं आपका AI सहायक हूँ। कृपया बीप के बाद अपनी बात कहें।",
            "mr-IN": f"नमस्कार! तुम्ही {settings.COLLEGE_NAME} ला फोन केला आहे। मी तुमचा AI सहाय्यक आहे। कृपया बीप नंतर तुमचा प्रश्न सांगा."
        }
        
        welcome_text = welcome_messages.get(language_code, welcome_messages["en-US"])
        
        # Configure gather to collect speech
        gather = Gather(
            input='speech',
            action=f'{settings.BASE_URL}/voice/process',
            method='POST',
            speech_timeout='3',  # 3 seconds of silence to end recording
            language=language_code,
            enhanced='true'
        )
        
        gather.say(welcome_text, voice='alice', language=language_code[:2])
        response.append(gather)
        
        # Fallback if no input received
        response.say("I didn't receive any input. Goodbye!", voice='alice', language='en')
        response.hangup()
        
        return str(response)
    
    def create_response_with_answer(self, answer_text: str, language_code: str = "en-US", should_continue: bool = True) -> str:
        """Create TwiML response with AI answer"""
        if not TWILIO_AVAILABLE:
            return f"<Response><Say>{answer_text}</Say><Hangup/></Response>"
        
        response = VoiceResponse()
        
        # Say the answer
        response.say(answer_text, voice='alice', language=language_code[:2])
        
        if should_continue:
            # Ask for follow-up
            followup_messages = {
                "en-US": "Is there anything else I can help you with? Please speak after the beep, or say goodbye to end the call.",
                "hi-IN": "क्या मैं आपकी और कोई मदद कर सकता हूँ? कृपया बीप के बाद बोलें, या कॉल समाप्त करने के लिए अलविदा कहें।",
                "mr-IN": "मी तुमची आणखी काही मदत करू शकतो का? कृपया बीप नंतर बोला, किंवा कॉल संपवण्यासाठी अलविदा म्हणा."
            }
            
            followup_text = followup_messages.get(language_code, followup_messages["en-US"])
            
            gather = Gather(
                input='speech',
                action=f'{settings.BASE_URL}/voice/process',
                method='POST',
                speech_timeout='3',
                language=language_code,
                enhanced='true'
            )
            
            gather.say(followup_text, voice='alice', language=language_code[:2])
            response.append(gather)
            
            # Fallback
            response.say("Thank you for calling! Goodbye!", voice='alice', language='en')
            response.hangup()
        else:
            # End the call
            goodbye_messages = {
                "en-US": "Thank you for calling! Goodbye!",
                "hi-IN": "कॉल करने के लिए धन्यवाद! अलविदा!",
                "mr-IN": "कॉल केल्याबद्दल धन्यवाद! अलविदा!"
            }
            
            goodbye_text = goodbye_messages.get(language_code, goodbye_messages["en-US"])
            response.say(goodbye_text, voice='alice', language=language_code[:2])
            response.hangup()
        
        return str(response)
    
    def create_transfer_response(self, transfer_number: str, language_code: str = "en-US") -> str:
        """Create TwiML response to transfer call to human"""
        if not TWILIO_AVAILABLE:
            return f"<Response><Say>Transferring to {transfer_number}</Say><Hangup/></Response>"
        
        response = VoiceResponse()
        
        transfer_messages = {
            "en-US": "Let me connect you with our staff member. Please hold on.",
            "hi-IN": "मैं आपको हमारे कर्मचारी से जोड़ता हूँ। कृपया प्रतीक्षा करें।",
            "mr-IN": "मी तुम्हाला आमच्या कर्मचाऱ्यांशी जोडतो. कृपया थांबा."
        }
        
        transfer_text = transfer_messages.get(language_code, transfer_messages["en-US"])
        response.say(transfer_text, voice='alice', language=language_code[:2])
        
        # Dial to transfer
        response.dial(transfer_number, timeout=30)
        
        return str(response)
    
    def create_error_response(self, language_code: str = "en-US") -> str:
        """Create TwiML response for errors"""
        if not TWILIO_AVAILABLE:
            return "<Response><Say>Service error occurred</Say><Hangup/></Response>"
        
        response = VoiceResponse()
        
        error_messages = {
            "en-US": "I apologize, but I'm experiencing technical difficulties. Please try calling again later or contact our office directly. Goodbye!",
            "hi-IN": "मुझे खेद है, लेकिन मुझे तकनीकी समस्याओं का सामना करना पड़ रहा है। कृपया बाद में फिर से कॉल करने का प्रयास करें या सीधे हमारे कार्यालय से संपर्क करें। अलविदा!",
            "mr-IN": "मला माफ करा, पण मला तांत्रिक अडचणींचा सामना करावा लागत आहे. कृपया नंतर पुन्हा कॉल करण्याचा प्रयत्न करा किंवा आमच्या कार्यालयाशी थेट संपर्क साधा. अलविदा!"
        }
        
        error_text = error_messages.get(language_code, error_messages["en-US"])
        response.say(error_text, voice='alice', language=language_code[:2])
        response.hangup()
        
        return str(response)
    
    def detect_goodbye(self, text: str) -> bool:
        """Detect if user wants to end the call"""
        goodbye_patterns = [
            'goodbye', 'bye', 'thank you', 'thanks', 'that\'s all', 'no more questions',
            'अलविदा', 'बाय', 'धन्यवाद', 'शुक्रिया', 'बस', 'और कुछ नहीं',
            'अलविदा', 'धन्यवाद', 'बस एवढेच', 'आणखी काही नाही'
        ]
        
        text_lower = text.lower()
        return any(pattern in text_lower for pattern in goodbye_patterns)
    
    async def get_call_details(self, call_sid: str) -> Optional[Dict]:
        """Get call details from Twilio"""
        if not self.client:
            return None
            
        try:
            loop = asyncio.get_event_loop()
            call = await loop.run_in_executor(
                None,
                self.client.calls(call_sid).fetch
            )
            
            return {
                "call_sid": call.sid,
                "from": call.from_,
                "to": call.to,
                "status": call.status,
                "duration": call.duration,
                "start_time": call.start_time,
                "end_time": call.end_time,
                "direction": call.direction
            }
            
        except Exception as e:
            logger.error(f"Error fetching call details: {str(e)}")
            return None
    
    async def get_recording_url(self, call_sid: str) -> Optional[str]:
        """Get recording URL for a call"""
        if not self.client:
            return None
            
        try:
            loop = asyncio.get_event_loop()
            recordings = await loop.run_in_executor(
                None,
                lambda: list(self.client.recordings.list(call_sid=call_sid, limit=1))
            )
            
            if recordings:
                return f"https://api.twilio.com{recordings[0].uri.replace('.json', '.wav')}"
            
            return None
            
        except Exception as e:
            logger.error(f"Error fetching recording: {str(e)}")
            return None

# Initialize Twilio service
twilio_service = TwilioService()
