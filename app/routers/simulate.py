from uuid import uuid4
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from app.services.nlu import nlu_service
from app.db import AsyncSessionLocal
from app.models import CallLog
from app.schemas import SimulateCallRequest, NLUResponse
from datetime import datetime

router = APIRouter()

async def get_db():
    async with AsyncSessionLocal() as session:
        yield session

@router.post("/simulate-call", response_model=NLUResponse)
async def simulate_call(data: SimulateCallRequest, db: AsyncSession = Depends(get_db)):
    """Simulate a call for testing the AI agent"""
    
    # Get NLU prediction
    nlu_result = await nlu_service.predict_intent(data.transcript, data.language or "en-US")
    
    # Log the simulated call
    log = CallLog(
        call_sid=f"SIMULATED-{uuid4().hex[:16]}",
        from_number=data.from_number,
        to_number="college",
        call_status="completed",
        transcript=data.transcript,
        language_detected=nlu_result.get("language_detected"),
        confidence_score=nlu_result.get("confidence", 0.0),
        matched_intent=nlu_result.get("intent"),
        matched_answer=nlu_result.get("answer"),
        raw_nlu_response=nlu_result,
        was_transferred=nlu_result.get("should_transfer", False),
        transfer_reason=nlu_result.get("transfer_reason"),
        started_at=datetime.utcnow(),
        ended_at=datetime.utcnow(),
        call_duration=1  # Simulated 1 second
    )
    
    db.add(log)
    await db.commit()
    
    return NLUResponse(**nlu_result)
