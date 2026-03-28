"""
telephony_service.py — Exotel integration (replaces twilio_service.py)

ExoML uses the same root tags as TwiML (<Response>, <Say>, <Dial>, <Hangup>, <Play>)
but speech capture is done via <Record> + callback instead of real-time <Gather>.
Exotel webhook fields:
  CallSid, From, To, Status (was CallStatus), RecordingUrl, Duration (was CallDuration)
"""

import asyncio
import hashlib
import hmac
import logging
from typing import Dict, Optional

import httpx

from app.config import settings

logger = logging.getLogger(__name__)


class ExotelService:
    """Builds ExoML responses and calls the Exotel REST API."""

    # ------------------------------------------------------------------ #
    #  Signature validation                                                #
    # ------------------------------------------------------------------ #

    def validate_signature(
        self,
        request_url: str,
        form_data: Dict[str, str],
        signature: Optional[str],
    ) -> bool:
        """
        Validate Exotel webhook HMAC-SHA1 signature.
        Set EXOTEL_VALIDATE_SIGNATURE=False in .env to skip for local dev.
        """
        if not settings.EXOTEL_VALIDATE_SIGNATURE:
            return True

        if not settings.EXOTEL_API_TOKEN:
            logger.error("Signature validation enabled but EXOTEL_API_TOKEN is not set")
            return False

        if not signature:
            return False

        try:
            # Exotel signs: sorted POST params concatenated, keyed by API token
            sorted_params = "".join(
                f"{k}{v}" for k, v in sorted(form_data.items())
            )
            expected = hmac.new(
                settings.EXOTEL_API_TOKEN.encode("utf-8"),
                sorted_params.encode("utf-8"),
                hashlib.sha1,
            ).hexdigest()
            return hmac.compare_digest(expected, signature)
        except Exception as e:
            logger.error(f"Error validating Exotel signature: {e}")
            return False

    # ------------------------------------------------------------------ #
    #  ExoML builders                                                      #
    # ------------------------------------------------------------------ #

    def create_initial_response(self, language_code: str = "en-US") -> str:
        """
        ExoML for the first webhook (call arrives).
        Greets the caller then starts a <Record> to capture their question.
        Exotel POSTs the recording URL to /voice/process when done.
        """
        welcome_messages = {
            "en-US": f"Hello! You have reached {settings.COLLEGE_NAME}. "
                     f"I am your AI assistant. Please speak your question after the beep.",
            "hi-IN": f"नमस्ते! आपने {settings.COLLEGE_NAME} को फोन किया है। "
                     f"मैं आपका AI सहायक हूँ। कृपया बीप के बाद अपना प्रश्न बोलें।",
            "mr-IN": f"नमस्कार! तुम्ही {settings.COLLEGE_NAME} ला फोन केला आहे। "
                     f"मी तुमचा AI सहाय्यक आहे. कृपया बीप नंतर तुमचा प्रश्न सांगा.",
        }
        welcome_text = welcome_messages.get(language_code, welcome_messages["en-US"])

        return (
            f"<?xml version=\"1.0\" encoding=\"UTF-8\"?>"
            f"<Response>"
            f"<Say>{welcome_text}</Say>"
            f"<Record action=\"{settings.BASE_URL}/voice/process\" "
            f"method=\"POST\" "
            f"maxLength=\"30\" "
            f"finishOnKey=\"#\" "
            f"playBeep=\"true\" "
            f"transcribe=\"false\"/>"
            f"<Say>I did not receive any input. Goodbye!</Say>"
            f"<Hangup/>"
            f"</Response>"
        )

    def create_response_with_answer(
        self,
        answer_text: str,
        language_code: str = "en-US",
        should_continue: bool = True,
    ) -> str:
        """
        ExoML that speaks the AI answer.
        If should_continue=True, record follow-up question.
        """
        if should_continue:
            followup_messages = {
                "en-US": "Is there anything else I can help you with? "
                         "Please speak after the beep, or press hash to end the call.",
                "hi-IN": "क्या मैं आपकी और कोई मदद कर सकता हूँ? "
                         "कृपया बीप के बाद बोलें, या कॉल समाप्त करने के लिए हैश दबाएं।",
                "mr-IN": "मी तुमची आणखी काही मदत करू शकतो का? "
                         "कृपया बीप नंतर बोला, किंवा कॉल संपवण्यासाठी हॅश दाबा.",
            }
            followup_text = followup_messages.get(language_code, followup_messages["en-US"])

            return (
                f"<?xml version=\"1.0\" encoding=\"UTF-8\"?>"
                f"<Response>"
                f"<Say>{answer_text}</Say>"
                f"<Record action=\"{settings.BASE_URL}/voice/process\" "
                f"method=\"POST\" "
                f"maxLength=\"30\" "
                f"finishOnKey=\"#\" "
                f"playBeep=\"true\" "
                f"transcribe=\"false\"/>"
                f"<Say>{followup_text}</Say>"
                f"<Say>Thank you for calling. Goodbye!</Say>"
                f"<Hangup/>"
                f"</Response>"
            )
        else:
            goodbye_messages = {
                "en-US": "Thank you for calling! Goodbye!",
                "hi-IN": "कॉल करने के लिए धन्यवाद! अलविदा!",
                "mr-IN": "कॉल केल्याबद्दल धन्यवाद! अलविदा!",
            }
            goodbye_text = goodbye_messages.get(language_code, goodbye_messages["en-US"])

            return (
                f"<?xml version=\"1.0\" encoding=\"UTF-8\"?>"
                f"<Response>"
                f"<Say>{answer_text}</Say>"
                f"<Say>{goodbye_text}</Say>"
                f"<Hangup/>"
                f"</Response>"
            )

    def create_transfer_response(
        self, transfer_number: str, language_code: str = "en-US"
    ) -> str:
        """ExoML to transfer the caller to a human staff number."""
        transfer_messages = {
            "en-US": "Let me connect you with our staff member. Please hold on.",
            "hi-IN": "मैं आपको हमारे कर्मचारी से जोड़ता हूँ। कृपया प्रतीक्षा करें।",
            "mr-IN": "मी तुम्हाला आमच्या कर्मचाऱ्यांशी जोडतो. कृपया थांबा.",
        }
        transfer_text = transfer_messages.get(language_code, transfer_messages["en-US"])

        return (
            f"<?xml version=\"1.0\" encoding=\"UTF-8\"?>"
            f"<Response>"
            f"<Say>{transfer_text}</Say>"
            f"<Dial>"
            f"<Number>{transfer_number}</Number>"
            f"</Dial>"
            f"</Response>"
        )

    def create_error_response(self, language_code: str = "en-US") -> str:
        """ExoML polite error message."""
        error_messages = {
            "en-US": "I apologize, but I am experiencing technical difficulties. "
                     "Please call again later or contact our office directly. Goodbye!",
            "hi-IN": "मुझे खेद है, लेकिन मुझे तकनीकी समस्याओं का सामना करना पड़ रहा है। "
                     "कृपया बाद में फिर से कॉल करें या सीधे हमारे कार्यालय से संपर्क करें। अलविदा!",
            "mr-IN": "मला माफ करा, पण मला तांत्रिक अडचणींचा सामना करावा लागत आहे. "
                     "कृपया नंतर पुन्हा कॉल करा किंवा आमच्या कार्यालयाशी थेट संपर्क साधा. अलविदा!",
        }
        error_text = error_messages.get(language_code, error_messages["en-US"])

        return (
            f"<?xml version=\"1.0\" encoding=\"UTF-8\"?>"
            f"<Response>"
            f"<Say>{error_text}</Say>"
            f"<Hangup/>"
            f"</Response>"
        )

    # ------------------------------------------------------------------ #
    #  Utility helpers                                                     #
    # ------------------------------------------------------------------ #

    def detect_goodbye(self, text: str) -> bool:
        """Detect if the caller wants to end the call."""
        goodbye_patterns = [
            "goodbye", "bye", "thank you", "thanks", "that's all",
            "no more questions", "end call", "stop",
            "अलविदा", "बाय", "धन्यवाद", "शुक्रिया", "बस", "और कुछ नहीं",
            "धन्यवाद", "बस एवढेच", "आणखी काही नाही",
        ]
        text_lower = text.lower()
        return any(p in text_lower for p in goodbye_patterns)

    async def get_recording_url(self, call_sid: str) -> Optional[str]:
        """
        Fetch the recording URL from the Exotel API for a completed call.
        Exotel API endpoint:
          GET https://<sid>:<token>@api.exotel.com/v1/Accounts/<sid>/Calls/<CallSid>/Recordings
        """
        if not settings.EXOTEL_ACCOUNT_SID or not settings.EXOTEL_API_KEY or not settings.EXOTEL_API_TOKEN:
            return None

        url = (
            f"https://api.exotel.com/v1/Accounts/{settings.EXOTEL_ACCOUNT_SID}"
            f"/Calls/{call_sid}/Recordings.json"
        )

        try:
            async with httpx.AsyncClient(timeout=10) as client:
                resp = await client.get(
                    url,
                    auth=(settings.EXOTEL_API_KEY, settings.EXOTEL_API_TOKEN),
                )
                if resp.status_code == 200:
                    data = resp.json()
                    recordings = data.get("RecordingList", {}).get("Recording", [])
                    if isinstance(recordings, dict):
                        recordings = [recordings]
                    if recordings:
                        return recordings[0].get("Url")
        except Exception as e:
            logger.error(f"Error fetching Exotel recording: {e}")

        return None

    async def get_call_details(self, call_sid: str) -> Optional[Dict]:
        """Fetch call details from the Exotel REST API."""
        if not settings.EXOTEL_ACCOUNT_SID or not settings.EXOTEL_API_KEY or not settings.EXOTEL_API_TOKEN:
            return None

        url = (
            f"https://api.exotel.com/v1/Accounts/{settings.EXOTEL_ACCOUNT_SID}"
            f"/Calls/{call_sid}.json"
        )

        try:
            async with httpx.AsyncClient(timeout=10) as client:
                resp = await client.get(
                    url,
                    auth=(settings.EXOTEL_API_KEY, settings.EXOTEL_API_TOKEN),
                )
                if resp.status_code == 200:
                    call = resp.json().get("Call", {})
                    return {
                        "call_sid": call.get("Sid"),
                        "from": call.get("From"),
                        "to": call.get("To"),
                        "status": call.get("Status"),
                        "duration": call.get("Duration"),
                        "start_time": call.get("StartTime"),
                        "end_time": call.get("EndTime"),
                        "direction": call.get("Direction"),
                    }
        except Exception as e:
            logger.error(f"Error fetching Exotel call details: {e}")

        return None


# Module-level singleton — imported as `telephony_service` everywhere
telephony_service = ExotelService()
