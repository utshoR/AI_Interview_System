from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.database import get_db
from app.services import analytics

router = APIRouter()

@router.get("/report/{interview_id}")
def get_interview_report(interview_id: int, db: Session = Depends(get_db)):
    """
    Retrieve aggregated evaluation results, trend data, radar mappings,
    and semantic insights for a specific interview session.
    """
    try:
        report = analytics.generate_interview_analytics(db, interview_id)
        return report
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Failed to generate analytics report: {str(e)}")
