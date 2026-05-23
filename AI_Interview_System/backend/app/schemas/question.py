from datetime import datetime
from typing import List, Dict, Any
from pydantic import BaseModel

class QuestionBase(BaseModel):
    round_type: int
    category: str
    difficulty: int
    question_text: str
    options: List[str] | None = None

class QuestionResponse(QuestionBase):
    id: int

    class Config:
        from_attributes = True
        orm_mode = True
