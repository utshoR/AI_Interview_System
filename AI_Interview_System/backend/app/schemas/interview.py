from datetime import datetime
from typing import Optional
from pydantic import BaseModel

class InterviewStart(BaseModel):
    user_id: int

class InterviewResponse(BaseModel):
    id: int
    user_id: int
    status: str
    current_difficulty: int
    current_question_index: int
    current_round: int
    round_1_score: Optional[float] = None
    is_qualified: Optional[int] = None
    start_time: datetime
    end_time: Optional[datetime] = None

    class Config:
        from_attributes = True
        orm_mode = True
