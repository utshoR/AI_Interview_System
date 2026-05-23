from datetime import datetime
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Float
from sqlalchemy.orm import relationship
from app.database import Base

class Interview(Base):
    __tablename__ = "interviews"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    status = Column(String, default="active")                  # "active", "completed"
    current_difficulty = Column(Integer, default=1)           # Tracks current difficulty level (1-3)
    current_question_index = Column(Integer, default=0)        # Question progression counter
    
    # Multi-Round Tracking
    current_round = Column(Integer, default=1)                 # 1: Objective, 2: Advanced NLP
    round_1_score = Column(Float, nullable=True)               # Aggregated percentage score for round 1
    is_qualified = Column(Integer, nullable=True)              # 1 for pass, 0 for fail (SQLite boolean proxy)

    start_time = Column(DateTime, default=datetime.utcnow)
    end_time = Column(DateTime, nullable=True)

    # Relationships
    user = relationship("User", back_populates="interviews")
    responses = relationship("Response", back_populates="interview", cascade="all, delete-orphan")
