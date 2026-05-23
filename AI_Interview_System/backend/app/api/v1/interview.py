from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.database import get_db
from app.schemas.interview import InterviewStart, InterviewResponse
from app.schemas.question import QuestionResponse
from app.schemas.response import AnswerSubmit, AnswerEvaluationResponse, Round1EvaluationResponse
from app.services import orchestrator

router = APIRouter()

@router.post("/start", status_code=status.HTTP_201_CREATED)
def start_interview(payload: InterviewStart, db: Session = Depends(get_db)):
    """
    Initialize a new interview session and fetch the first adaptive question.
    """
    try:
        session = orchestrator.start_interview_session(db, payload.user_id)
        first_q = orchestrator.get_current_question_for_session(db, session.id)

        return {
            "interview": InterviewResponse.from_orm(session),
            "question": QuestionResponse.from_orm(first_q)
        }
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Failed to start interview: {str(e)}")

@router.get("/next/{interview_id}", response_model=QuestionResponse)
def get_next_question(interview_id: int, db: Session = Depends(get_db)):
    """
    Retrieve the next question for an active interview session based on its progression.
    """
    try:
        q = orchestrator.get_current_question_for_session(db, interview_id)
        return q
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Failed to load next question: {str(e)}")

@router.post("/submit", response_model=AnswerEvaluationResponse)
def submit_answer(payload: AnswerSubmit, db: Session = Depends(get_db)):
    """
    Submit candidate response, trigger the full NLP evaluation pipeline,
    and persist evaluation telemetry.
    """
    try:
        evaluation = orchestrator.process_candidate_answer(
            db=db,
            interview_id=payload.interview_id,
            question_id=payload.question_id,
            candidate_answer=payload.candidate_answer,
            time_taken=payload.time_taken
        )
        return evaluation
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Evaluation pipeline failed: {str(e)}")

@router.post("/round1/submit", response_model=Round1EvaluationResponse)
def submit_round_1_answer(payload: AnswerSubmit, db: Session = Depends(get_db)):
    """
    Submit candidate response for Objective Screening (Round 1).
    Scores quickly without deep NLP evaluation.
    """
    try:
        evaluation = orchestrator.process_round_1_answer(
            db=db,
            interview_id=payload.interview_id,
            question_id=payload.question_id,
            candidate_answer=payload.candidate_answer,
            time_taken=payload.time_taken
        )
        return evaluation
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Round 1 processing failed: {str(e)}")
