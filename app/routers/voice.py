from fastapi import APIRouter, Depends, Request, Form, HTTPException
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from datetime import datetime
import logging
from typing import Optional

from app.db import AsyncSessionLocal
from app.models import CallLog, CallInteraction
from app.services.twilio_service import twilio_service
from app.services.stt import stt_service
from app.services.nlu import nlu_service
from app.services.tts import tts_service
from app.config import settings

router = APIRouter()
logger = logging.getLogger(__name__)

async def get_db():
    async with AsyncSessionLocal() as session:
        yield session


async def _validate_twilio_webhook(request: Request) -> bool:
    signature = request.headers.get("X-Twilio-Signature")
    form_data = {k: v for k, v in (await request.form()).items()}
    return twilio_service.validate_signature(str(request.url), form_data, signature)

@router.post("/voice/incoming")
async def handle_incoming_call(
    request: Request,
    CallSid: str = Form(...),
    From: str = Form(...),
    To: str = Form(...),
    CallStatus: str = Form(...),
    db: AsyncSession = Depends(get_db)
):
    """Handle incoming Twilio voice call webhook"""
    try:
        if not await _validate_twilio_webhook(request):
            raise HTTPException(status_code=403, detail="Invalid Twilio signature")

        logger.info(f"Incoming call: {CallSid} from {From}")
        
        # Create call log entry
        call_log = CallLog(
            call_sid=CallSid,
            from_number=From,
            to_number=To,
            call_status=CallStatus,
            started_at=datetime.utcnow()
        )
        
        db.add(call_log)
        await db.commit()
        await db.refresh(call_log)
        
        # Detect language preference (could be based on caller location or default)
        language_code = "en-US"  # Default, can be enhanced with caller detection
        
        # Create initial TwiML response
        twiml_response = twilio_service.create_initial_response(language_code)
        
        return Response(content=twiml_response, media_type="application/xml")
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error handling incoming call: {str(e)}")
        twiml_response = twilio_service.create_error_response()
        return Response(content=twiml_response, media_type="application/xml")

@router.post("/voice/process")
async def process_speech(
    request: Request,
    CallSid: str = Form(...),
    SpeechResult: Optional[str] = Form(None),
    Confidence: Optional[float] = Form(None),
    From: str = Form(...),
    RecordingUrl: Optional[str] = Form(None),
    db: AsyncSession = Depends(get_db)
):
    """Process speech input and generate AI response"""
    try:
        if not await _validate_twilio_webhook(request):
            raise HTTPException(status_code=403, detail="Invalid Twilio signature")

        logger.info(f"Processing speech for call: {CallSid}")
        
        # Get existing call log
        query = select(CallLog).where(CallLog.call_sid == CallSid)
        result = await db.execute(query)
        call_log = result.scalars().first()
        
        if not call_log:
            logger.error(f"Call log not found for CallSid: {CallSid}")
            twiml_response = twilio_service.create_error_response()
            return Response(content=twiml_response, media_type="application/xml")
        
        # Get transcript from Twilio or STT service
        transcript = SpeechResult or ""
        confidence = Confidence or 0.0
        
        # If no direct transcript, try to get from recording
        if not transcript and RecordingUrl:
            stt_result = await stt_service.transcribe_audio_url(RecordingUrl)
            transcript = stt_result.get("transcript", "")
            confidence = stt_result.get("confidence", 0.0)
        
        if not transcript:
            # No speech detected
            twiml_response = twilio_service.create_response_with_answer(
                "I didn't hear anything. Could you please repeat your question?",
                should_continue=True
            )
            return Response(content=twiml_response, media_type="application/xml")
        
        # Detect language from transcript
        language_code = stt_service.detect_language(transcript)
        
        # Update call log with transcript
        call_log.transcript = transcript
        call_log.language_detected = language_code
        call_log.confidence_score = confidence
        
        # Check if user wants to end call
        if twilio_service.detect_goodbye(transcript):
            call_log.call_status = "completed"
            call_log.ended_at = datetime.utcnow()
            await db.commit()
            
            twiml_response = twilio_service.create_response_with_answer(
                "Thank you for calling! Have a great day!",
                language_code,
                should_continue=False
            )
            return Response(content=twiml_response, media_type="application/xml")
        
        # Process with NLU
        nlu_result = await nlu_service.predict_intent(transcript, language_code)
        
        # Update call log with NLU results
        call_log.matched_intent = nlu_result.get("intent")
        call_log.matched_answer = nlu_result.get("answer")
        call_log.raw_nlu_response = nlu_result
        
        # Create call interaction record
        interaction = CallInteraction(
            call_log_id=call_log.id,
            sequence_number=1,  # Could be incremented for multi-turn conversations
            user_input=transcript,
            ai_response=nlu_result.get("answer", ""),
            intent_detected=nlu_result.get("intent"),
            confidence_score=nlu_result.get("confidence", 0.0)
        )
        
        db.add(interaction)
        
        # Check if should transfer to human
        if nlu_result.get("should_transfer", False):
            call_log.was_transferred = True
            call_log.transfer_reason = nlu_result.get("transfer_reason", "Complex query")
            call_log.transferred_to = settings.COLLEGE_PHONE
            await db.commit()
            
            # Transfer to human
            twiml_response = twilio_service.create_transfer_response(
                settings.COLLEGE_PHONE,
                language_code
            )
            return Response(content=twiml_response, media_type="application/xml")
        
        # Generate AI response
        ai_answer = nlu_result.get("answer", "I'm sorry, I don't understand. Let me connect you with our staff.")
        
        await db.commit()
        
        # Create TwiML response with AI answer
        twiml_response = twilio_service.create_response_with_answer(
            ai_answer,
            language_code,
            should_continue=True
        )
        
        return Response(content=twiml_response, media_type="application/xml")
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error processing speech: {str(e)}")
        # Update call log with error
        try:
            if 'call_log' in locals():
                call_log.call_status = "failed"
                call_log.ended_at = datetime.utcnow()
                await db.commit()
        except:
            pass
        
        twiml_response = twilio_service.create_error_response()
        return Response(content=twiml_response, media_type="application/xml")

@router.post("/voice/status")
async def handle_call_status(
    request: Request,
    CallSid: str = Form(...),
    CallStatus: str = Form(...),
    CallDuration: Optional[int] = Form(None),
    db: AsyncSession = Depends(get_db)
):
    """Handle call status updates from Twilio"""
    try:
        if not await _validate_twilio_webhook(request):
            raise HTTPException(status_code=403, detail="Invalid Twilio signature")

        logger.info(f"Call status update: {CallSid} - {CallStatus}")
        
        # Get existing call log
        query = select(CallLog).where(CallLog.call_sid == CallSid)
        result = await db.execute(query)
        call_log = result.scalars().first()
        
        if call_log:
            call_log.call_status = CallStatus
            if CallDuration:
                call_log.call_duration = CallDuration
            
            if CallStatus in ["completed", "failed", "busy", "no-answer"]:
                call_log.ended_at = datetime.utcnow()
            
            await db.commit()
            
            # Try to get recording URL if call completed
            if CallStatus == "completed":
                recording_url = await twilio_service.get_recording_url(CallSid)
                if recording_url:
                    call_log.audio_url = recording_url
                    await db.commit()
        
        return {"status": "success"}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error handling call status: {str(e)}")
        return {"status": "error", "message": str(e)}

@router.get("/voice/test")
async def test_voice_endpoint():
    """Test endpoint to check if voice service is working"""
    return {
        "status": "Voice service is running",
        "twilio_configured": bool(settings.TWILIO_ACCOUNT_SID and settings.TWILIO_AUTH_TOKEN),
        "base_url": settings.BASE_URL,
        "college_name": settings.COLLEGE_NAME
    }
