from datetime import datetime
from typing import Optional, Dict, Any
from pydantic import BaseModel
from app.schemas.question import QuestionResponse

class AnswerSubmit(BaseModel):
    interview_id: int
    question_id: int
    candidate_answer: str
    time_taken: int  # in seconds

class ScoreBreakdown(BaseModel):
    semantic_score: float
    technical_score: float
    communication_score: float
    sentiment_score: float

class AnswerEvaluationResponse(BaseModel):
    id: int
    interview_id: int
    question_id: int
    candidate_answer: str
    scores: ScoreBreakdown
    sentiment: str
    readability_feedback: str
    completeness_feedback: str
    difficulty_change: str  # "increased", "decreased", "unchanged"
    next_question: Optional[QuestionResponse] = None
    is_completed: bool

class Round1EvaluationResponse(BaseModel):
    id: int
    interview_id: int
    is_completed: bool
    is_qualified: Optional[int] = None
    qualification_message: Optional[str] = None
    next_question: Optional[QuestionResponse] = None

    class Config:
        from_attributes = True
        orm_mode = True

    class Config:
        from_attributes = True
        orm_mode = True
