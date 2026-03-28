from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.future import select
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional, List

from app.db import AsyncSessionLocal
from app.dependencies.auth import require_admin_api_key
from app.models import FAQ
from app.schemas import FAQCreate, FAQUpdate, FAQOut

router = APIRouter(dependencies=[Depends(require_admin_api_key)])

async def get_db():
    async with AsyncSessionLocal() as session:
        yield session

@router.get("/", response_model=List[FAQOut])
async def list_faqs(
    language: Optional[str] = Query(None),
    active_only: bool = Query(True),
    db: AsyncSession = Depends(get_db)
):
    """List FAQs with optional filtering"""
    query = select(FAQ)
    
    if language:
        query = query.where(FAQ.language == language)
    if active_only:
        query = query.where(FAQ.is_active == True)
    
    query = query.order_by(FAQ.intent)
    
    result = await db.execute(query)
    return result.scalars().all()

@router.post("/", response_model=FAQOut)
async def create_faq(faq: FAQCreate, db: AsyncSession = Depends(get_db)):
    """Create a new FAQ"""
    
    # Check if FAQ with same intent and language already exists
    existing_query = select(FAQ).where(
        FAQ.intent == faq.intent,
        FAQ.language == faq.language
    )
    existing_result = await db.execute(existing_query)
    existing_faq = existing_result.scalars().first()
    
    if existing_faq:
        raise HTTPException(
            status_code=400,
            detail=f"FAQ with intent '{faq.intent}' already exists for language '{faq.language}'"
        )
    
    db_faq = FAQ(**faq.dict())
    db.add(db_faq)
    await db.commit()
    await db.refresh(db_faq)
    return db_faq

@router.get("/{faq_id}", response_model=FAQOut)
async def get_faq(faq_id: int, db: AsyncSession = Depends(get_db)):
    """Get a specific FAQ by ID"""
    query = select(FAQ).where(FAQ.id == faq_id)
    result = await db.execute(query)
    faq = result.scalars().first()
    
    if not faq:
        raise HTTPException(status_code=404, detail="FAQ not found")
    
    return faq

@router.put("/{faq_id}", response_model=FAQOut)
async def update_faq(faq_id: int, faq_update: FAQUpdate, db: AsyncSession = Depends(get_db)):
    """Update an existing FAQ"""
    query = select(FAQ).where(FAQ.id == faq_id)
    result = await db.execute(query)
    faq = result.scalars().first()
    
    if not faq:
        raise HTTPException(status_code=404, detail="FAQ not found")
    
    # Update only provided fields
    update_data = faq_update.dict(exclude_unset=True)
    for field, value in update_data.items():
        setattr(faq, field, value)
    
    await db.commit()
    await db.refresh(faq)
    return faq

@router.delete("/{faq_id}")
async def delete_faq(faq_id: int, db: AsyncSession = Depends(get_db)):
    """Delete an FAQ (soft delete by setting is_active to False)"""
    query = select(FAQ).where(FAQ.id == faq_id)
    result = await db.execute(query)
    faq = result.scalars().first()
    
    if not faq:
        raise HTTPException(status_code=404, detail="FAQ not found")
    
    faq.is_active = False
    await db.commit()
    
    return {"message": "FAQ deleted successfully"}

@router.get("/intent/{intent}", response_model=List[FAQOut])
async def get_faqs_by_intent(intent: str, db: AsyncSession = Depends(get_db)):
    """Get all FAQs for a specific intent (all languages)"""
    query = select(FAQ).where(FAQ.intent == intent, FAQ.is_active == True)
    result = await db.execute(query)
    faqs = result.scalars().all()
    
    if not faqs:
        raise HTTPException(status_code=404, detail=f"No FAQs found for intent '{intent}'")
    
    return faqs
