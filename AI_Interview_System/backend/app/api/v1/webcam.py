from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.database import get_db
from app.schemas.analytics import WebcamFrameSubmit, EmotionTelemetryResponse
from app.services.facial_analytics import process_base64_frame
from app.models.analytics import EmotionLog
from app.models.interview import Interview

router = APIRouter()

@router.post("/frame", response_model=EmotionTelemetryResponse)
def submit_webcam_frame(payload: WebcamFrameSubmit, db: Session = Depends(get_db)):
    """
    Process a base64 encoded webcam frame using DeepFace.
    Extracts emotions, calculates confidence, and saves the telemetry.
    """
    interview = db.query(Interview).filter(Interview.id == payload.interview_id).first()
    if not interview or interview.status == "completed":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Active interview session not found.")
        
    # Fetch previous confidences for temporal smoothing
    past_logs = db.query(EmotionLog).filter(EmotionLog.interview_id == payload.interview_id).order_by(EmotionLog.timestamp.desc()).limit(4).all()
    previous_confidences = [log.confidence_heuristic for log in reversed(past_logs)]

    result = process_base64_frame(payload.frame_base64, previous_confidences)
    
    if result["status"] == "error":
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=result["message"])
        
    # Save telemetry to database
    emotion_log = EmotionLog(
        interview_id=payload.interview_id,
        happy=result["happy"],
        sad=result["sad"],
        angry=result["angry"],
        fear=result["fear"],
        surprise=result["surprise"],
        neutral=result["neutral"],
        confidence_heuristic=result["confidence_heuristic"]
    )
    db.add(emotion_log)
    db.commit()
    
    return EmotionTelemetryResponse(
        status="success",
        dominant_emotion=result["dominant_emotion"],
        confidence_heuristic=result["confidence_heuristic"]
    )
