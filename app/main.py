from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import logging
from app.routers import simulate, faqs, call_logs, voice
from app.db import init_models, migrate_faq_uniqueness
from app.config import settings

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="College AI Agent Backend",
    description="AI-powered voice calling agent for college inquiries",
    version="1.0.0"
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, replace with specific origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(voice.router, prefix="", tags=["Voice"])
app.include_router(simulate.router, prefix="", tags=["Simulation"])
app.include_router(faqs.router, prefix="/faqs", tags=["FAQs"])
app.include_router(call_logs.router, prefix="/call-logs", tags=["Call Logs"])

@app.on_event("startup")
async def startup():
    logger.info("Starting College AI Agent Backend...")
    await init_models()
    await migrate_faq_uniqueness()
    logger.info("Database initialized")
    
    # Initialize default FAQs if none exist
    await init_default_faqs()
    logger.info("Default FAQs initialized")

async def init_default_faqs():
    """Initialize default FAQs in the database"""
    from app.db import AsyncSessionLocal
    from app.models import FAQ
    from sqlalchemy.future import select
    
    default_faqs = [
        {
            "intent": "admission",
            "question": "What are the admission requirements?",
            "answer": f"For admissions to {settings.COLLEGE_NAME}, please visit our admissions office during {settings.OFFICE_HOURS}. You can also call us at {settings.COLLEGE_PHONE} for detailed information about specific courses and requirements.",
            "language": "en",
            "keywords": ["admission", "apply", "application", "enroll", "requirements"]
        },
        {
            "intent": "fees",
            "question": "What are the course fees?",
            "answer": f"Course fees vary by program. Please contact our fees office at {settings.COLLEGE_PHONE} or visit during {settings.OFFICE_HOURS} for detailed fee structure of specific courses.",
            "language": "en",
            "keywords": ["fee", "fees", "tuition", "cost", "charges"]
        },
        {
            "intent": "timings",
            "question": "What are the office hours?",
            "answer": f"Our office hours are {settings.OFFICE_HOURS}. You can visit us during these hours or call {settings.COLLEGE_PHONE} for any inquiries.",
            "language": "en",
            "keywords": ["time", "timings", "hours", "schedule", "open", "close"]
        },
        {
            "intent": "location",
            "question": "Where is the college located?",
            "answer": f"{settings.COLLEGE_NAME} campus is located at [College Address]. For directions, please call us at {settings.COLLEGE_PHONE}.",
            "language": "en",
            "keywords": ["where", "location", "address", "campus", "directions"]
        },
        {
            "intent": "courses",
            "question": "What courses do you offer?",
            "answer": f"{settings.COLLEGE_NAME} offers various undergraduate and postgraduate programs. For detailed course information, please visit our office during {settings.OFFICE_HOURS} or call {settings.COLLEGE_PHONE}.",
            "language": "en",
            "keywords": ["course", "courses", "program", "degree", "study"]
        }
    ]
    
    async with AsyncSessionLocal() as session:
        for faq_data in default_faqs:
            # Check if FAQ with this intent already exists
            query = select(FAQ).where(FAQ.intent == faq_data["intent"], FAQ.language == faq_data["language"])
            result = await session.execute(query)
            existing_faq = result.scalars().first()
            
            if not existing_faq:
                faq = FAQ(**faq_data)
                session.add(faq)
        
        await session.commit()

@app.get("/")
async def root():
    return {
        "status": "Backend running",
        "message": f"{settings.COLLEGE_NAME} AI Agent API",
        "version": "1.0.0",
        "services": {
            "voice": "/voice/test",
            "faqs": "/faqs/",
            "call_logs": "/call-logs/",
            "simulate": "/simulate-call"
        },
        "college": {
            "name": settings.COLLEGE_NAME,
            "phone": settings.COLLEGE_PHONE,
            "office_hours": settings.OFFICE_HOURS
        }
    }

@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "services": {
            "database": "connected",
            "twilio": "configured" if settings.TWILIO_ACCOUNT_SID else "not configured",
            "google_cloud": "configured" if settings.GOOGLE_CLOUD_CREDENTIALS_PATH else "not configured"
        }
    }
