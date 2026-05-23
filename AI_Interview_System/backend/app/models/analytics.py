from datetime import datetime
from sqlalchemy import Column, Integer, String, Float, DateTime, ForeignKey, JSON
from sqlalchemy.orm import relationship
from app.database import Base

class EmotionLog(Base):
    __tablename__ = "emotion_logs"

    id = Column(Integer, primary_key=True, index=True)
    interview_id = Column(Integer, ForeignKey("interviews.id", ondelete="CASCADE"), nullable=False)
    
    # Tracked Emotions (0.0 to 1.0)
    happy = Column(Float, default=0.0)
    sad = Column(Float, default=0.0)
    angry = Column(Float, default=0.0)
    fear = Column(Float, default=0.0)
    surprise = Column(Float, default=0.0)
    neutral = Column(Float, default=0.0)
    
    # Aggregated Heuristics
    confidence_heuristic = Column(Float, default=0.0) # E.g., based on (happy + neutral) - (fear + sad)
    
    timestamp = Column(DateTime, default=datetime.utcnow)

    # Relationships
    interview = relationship("Interview")

class SpeechLog(Base):
    __tablename__ = "speech_logs"

    id = Column(Integer, primary_key=True, index=True)
    response_id = Column(Integer, ForeignKey("responses.id", ondelete="CASCADE"), nullable=False)
    
    transcript = Column(String, nullable=False)
    duration_seconds = Column(Float, default=0.0)
    words_per_minute = Column(Float, default=0.0)
    filler_words_count = Column(Integer, default=0)
    
    timestamp = Column(DateTime, default=datetime.utcnow)

    # Relationships
    response = relationship("Response")
