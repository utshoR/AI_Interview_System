from pydantic import BaseModel

class WebcamFrameSubmit(BaseModel):
    interview_id: int
    frame_base64: str

class EmotionTelemetryResponse(BaseModel):
    status: str
    dominant_emotion: str
    confidence_heuristic: float
