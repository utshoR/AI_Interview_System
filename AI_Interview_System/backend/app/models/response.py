from datetime import datetime
from sqlalchemy import Column, Integer, Text, Float, DateTime, ForeignKey, JSON
from sqlalchemy.orm import relationship
from app.database import Base

class Response(Base):
    __tablename__ = "responses"

    id = Column(Integer, primary_key=True, index=True)
    interview_id = Column(Integer, ForeignKey("interviews.id", ondelete="CASCADE"), nullable=False)
    question_id = Column(Integer, ForeignKey("questions.id", ondelete="CASCADE"), nullable=False)
    candidate_answer = Column(Text, nullable=False)
    time_taken = Column(Integer, default=0)                # in seconds

    # Detailed Scores
    semantic_score = Column(Float, default=0.0)
    technical_score = Column(Float, default=0.0)
    communication_score = Column(Float, default=0.0)
    sentiment_score = Column(Float, default=0.0)

    # Full telemetry from NLP engines
    raw_nlp_analysis = Column(JSON, default=dict)

    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    interview = relationship("Interview", back_populates="responses")
    question = relationship("Question")
