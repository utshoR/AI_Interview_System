from datetime import datetime
from sqlalchemy import Column, Integer, String, Text, DateTime, JSON, Float
from app.database import Base

class Question(Base):
    __tablename__ = "questions"

    id = Column(Integer, primary_key=True, index=True)
    round_type = Column(Integer, default=2)                # 1: Objective (MCQ/Short), 2: Descriptive NLP
    category = Column(String, nullable=False, index=True)  # e.g., "technical", "HR", "communication"
    difficulty = Column(Integer, default=1, index=True)    # 1: Easy, 2: Medium, 3: Hard
    question_text = Column(Text, nullable=False)
    options = Column(JSON, nullable=True)                  # List of strings for MCQs (Round 1)
    expected_answer = Column(Text, nullable=False)
    keywords = Column(JSON, default=list)                  # List of key terms to verify
    follow_up_mappings = Column(JSON, default=dict)        # Rule-based paths for follow-ups
    communication_weight = Column(Float, default=1.0)
    technical_weight = Column(Float, default=1.0)
    behavioral_weight = Column(Float, default=1.0)
    evaluation_focus = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
