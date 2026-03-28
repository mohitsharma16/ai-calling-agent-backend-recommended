from sqlalchemy import Column, Integer, String, Text, DateTime, func, JSON, Boolean, Float, UniqueConstraint
from sqlalchemy.orm import declarative_base

Base = declarative_base()

class FAQ(Base):
    __tablename__ = "faqs"
    __table_args__ = (UniqueConstraint("intent", "language", name="uq_faq_intent_language"),)
    
    id = Column(Integer, primary_key=True, index=True)
    intent = Column(String(128), index=True)
    question = Column(Text)
    answer = Column(Text)
    language = Column(String(10), default="en")
    is_active = Column(Boolean, default=True)
    keywords = Column(JSON, default=list)  # Store keywords for better matching
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

class CallLog(Base):
    __tablename__ = "call_logs"
    
    id = Column(Integer, primary_key=True, index=True)
    call_sid = Column(String(64), unique=True)
    from_number = Column(String(32))
    to_number = Column(String(32))
    call_status = Column(String(32))  # in-progress, completed, failed
    call_duration = Column(Integer, default=0)  # in seconds
    
    # Audio and Transcript
    audio_url = Column(String(512))
    transcript = Column(Text)
    language_detected = Column(String(10))
    confidence_score = Column(Float)
    
    # NLP Results
    matched_intent = Column(String(128))
    matched_answer = Column(Text)
    raw_nlu_response = Column(JSON)
    
    # Call Flow
    was_transferred = Column(Boolean, default=False)
    transferred_to = Column(String(32), nullable=True)
    transfer_reason = Column(String(255))
    
    # Timestamps
    started_at = Column(DateTime, server_default=func.now())
    ended_at = Column(DateTime)
    created_at = Column(DateTime, server_default=func.now())

class CallInteraction(Base):
    __tablename__ = "call_interactions"
    
    id = Column(Integer, primary_key=True, index=True)
    call_log_id = Column(Integer, index=True)
    sequence_number = Column(Integer)  # Order of interactions in call
    
    # Interaction Data
    user_input = Column(Text)  # What caller said
    ai_response = Column(Text)  # What AI responded
    intent_detected = Column(String(128))
    confidence_score = Column(Float)
    
    # Audio URLs
    user_audio_url = Column(String(512))
    ai_audio_url = Column(String(512))
    
    created_at = Column(DateTime, server_default=func.now())

class CollegeInfo(Base):
    __tablename__ = "college_info"
    
    id = Column(Integer, primary_key=True, index=True)
    category = Column(String(128))  # admission, fees, facilities, etc.
    key = Column(String(128))
    value = Column(Text)
    language = Column(String(10), default="en")
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
