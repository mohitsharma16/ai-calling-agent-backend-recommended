from fastapi import APIRouter, Depends, Query
from sqlalchemy.future import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import desc, func
from typing import Optional, List
from datetime import datetime, timedelta

from app.db import AsyncSessionLocal
from app.dependencies.auth import require_admin_api_key
from app.models import CallLog, CallInteraction
from app.schemas import CallLogOut, CallInteractionOut, DashboardStats

router = APIRouter(dependencies=[Depends(require_admin_api_key)])

async def get_db():
    async with AsyncSessionLocal() as session:
        yield session

@router.get("/", response_model=List[CallLogOut])
async def list_call_logs(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    status: Optional[str] = Query(None),
    intent: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db)
):
    """List call logs with pagination and filtering"""
    query = select(CallLog).order_by(desc(CallLog.created_at))
    
    # Apply filters
    if status:
        query = query.where(CallLog.call_status == status)
    if intent:
        query = query.where(CallLog.matched_intent == intent)
    
    # Apply pagination
    query = query.offset(offset).limit(limit)
    
    result = await db.execute(query)
    return result.scalars().all()

@router.get("/stats", response_model=DashboardStats)
async def get_dashboard_stats(db: AsyncSession = Depends(get_db)):
    """Get dashboard statistics"""
    
    # Get total calls
    total_calls_query = select(func.count(CallLog.id))
    total_calls_result = await db.execute(total_calls_query)
    total_calls = total_calls_result.scalar() or 0
    
    # Get today's calls
    today = datetime.utcnow().date()
    today_calls_query = select(func.count(CallLog.id)).where(
        func.date(CallLog.created_at) == today
    )
    today_calls_result = await db.execute(today_calls_query)
    calls_today = today_calls_result.scalar() or 0
    
    # Get resolved calls (not transferred)
    resolved_query = select(func.count(CallLog.id)).where(CallLog.was_transferred == False)
    resolved_result = await db.execute(resolved_query)
    resolved_calls = resolved_result.scalar() or 0
    
    # Get transferred calls
    transferred_query = select(func.count(CallLog.id)).where(CallLog.was_transferred == True)
    transferred_result = await db.execute(transferred_query)
    transferred_calls = transferred_result.scalar() or 0
    
    # Get top intents
    top_intents_query = select(
        CallLog.matched_intent,
        func.count(CallLog.id).label('count')
    ).where(
        CallLog.matched_intent.isnot(None)
    ).group_by(CallLog.matched_intent).order_by(desc('count')).limit(5)
    
    top_intents_result = await db.execute(top_intents_query)
    top_intents = [
        {"intent": row[0], "count": row[1]} 
        for row in top_intents_result.fetchall()
    ]
    
    # Get average call duration
    avg_duration_query = select(func.avg(CallLog.call_duration)).where(
        CallLog.call_duration.isnot(None)
    )
    avg_duration_result = await db.execute(avg_duration_query)
    avg_duration = avg_duration_result.scalar() or 0
    
    # Calculate success rate
    success_rate = (resolved_calls / total_calls * 100) if total_calls > 0 else 0
    
    return DashboardStats(
        total_calls=total_calls,
        calls_today=calls_today,
        resolved_calls=resolved_calls,
        transferred_calls=transferred_calls,
        top_intents=top_intents,
        average_call_duration=float(avg_duration),
        success_rate=success_rate
    )

@router.get("/{call_id}/interactions", response_model=List[CallInteractionOut])
async def get_call_interactions(call_id: int, db: AsyncSession = Depends(get_db)):
    """Get all interactions for a specific call"""
    query = select(CallInteraction).where(
        CallInteraction.call_log_id == call_id
    ).order_by(CallInteraction.sequence_number)
    
    result = await db.execute(query)
    return result.scalars().all()
