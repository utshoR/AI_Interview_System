import logging
from sqlalchemy.orm import Session
from app.models.interview import Interview
from app.models.response import Response
from app.models.question import Question
from app.models.analytics import EmotionLog

logger = logging.getLogger("analytics")
logging.basicConfig(level=logging.INFO)

def generate_interview_analytics(db: Session, interview_id: int) -> dict:
    """
    Query all answers for the interview session, aggregate performance scores,
    and output highly visual, structured datasets for Chart.js/Recharts.
    """
    logger.info(f"Generating analytics for Interview Session: {interview_id}...")

    interview = db.query(Interview).filter(Interview.id == interview_id).first()
    if not interview:
        raise ValueError("Interview session not found.")

    responses = db.query(Response).filter(Response.interview_id == interview_id).all()
    if not responses:
        return {
            "interview_id": interview_id,
            "status": interview.status,
            "aggregate_scores": {
                "technical_score": 0.0,
                "semantic_score": 0.0,
                "communication_score": 0.0,
                "sentiment_score": 0.0,
                "composite_score": 0.0
            },
            "radar_data": {},
            "trend_data": [],
            "insights": {
                "strengths": ["Not enough data yet."],
                "weaknesses": ["Not enough data yet."]
            }
        }

    # 1. Simple Aggregates
    num_responses = len(responses)
    total_tech = sum(r.technical_score for r in responses)
    total_sem = sum(r.semantic_score for r in responses)
    total_comm = sum(r.communication_score for r in responses)
    total_sent = sum(r.sentiment_score for r in responses)

    avg_tech = round(total_tech / num_responses, 1)
    avg_sem = round(total_sem / num_responses, 1)
    avg_comm = round(total_comm / num_responses, 1)
    avg_sent = round(total_sent / num_responses, 1)

    composite = (avg_tech * 0.5) + (avg_comm * 0.35) + ((avg_sem) * 0.15)
    avg_composite = round(composite, 1)

    avg_clarity = round(sum((r.raw_nlp_analysis or {}).get("clarity_score", 0.0) for r in responses) / num_responses, 1) if num_responses > 0 else 0.0
    avg_fluency = round(sum((r.raw_nlp_analysis or {}).get("fluency_score", 0.0) for r in responses) / num_responses, 1) if num_responses > 0 else 0.0
    avg_professionalism = round(sum((r.raw_nlp_analysis or {}).get("professionalism_score", 0.0) for r in responses) / num_responses, 1) if num_responses > 0 else 0.0

    # 2. Topic-wise (Category) Performance for Radar Chart
    category_scores = {}
    for r in responses:
        q = db.query(Question).filter(Question.id == r.question_id).first()
        if q:
            cat = q.category
            if cat not in category_scores:
                category_scores[cat] = {"tech": [], "comm": [], "sem": []}
            category_scores[cat]["tech"].append(r.technical_score)
            category_scores[cat]["comm"].append(r.communication_score)
            category_scores[cat]["sem"].append(r.semantic_score)

    radar_labels = []
    radar_tech = []
    radar_comm = []
    radar_sem = []

    for cat, score_lists in category_scores.items():
        radar_labels.append(cat.capitalize())
        radar_tech.append(round(sum(score_lists["tech"]) / len(score_lists["tech"]), 1))
        radar_comm.append(round(sum(score_lists["comm"]) / len(score_lists["comm"]), 1))
        radar_sem.append(round(sum(score_lists["sem"]) / len(score_lists["sem"]), 1))

    radar_data = {
        "labels": radar_labels,
        "datasets": [
            {"label": "Technical Score", "data": radar_tech},
            {"label": "Communication Score", "data": radar_comm},
            {"label": "Understanding/Semantic Score", "data": radar_sem}
        ]
    }

    # 3. Interview progression Trend Data (Line/Bar Charts)
    trend_data = []
    for idx, r in enumerate(responses):
        q = db.query(Question).filter(Question.id == r.question_id).first()
        q_text = q.question_text if q else f"Question {idx+1}"
        q_cat = q.category if q else "unknown"

        trend_data.append({
            "question_number": idx + 1,
            "category": q_cat.capitalize(),
            "question_text": q_text[:50] + "..." if len(q_text) > 50 else q_text,
            "technical_score": r.technical_score,
            "communication_score": r.communication_score,
            "semantic_score": r.semantic_score,
            "sentiment_score": r.sentiment_score,
            "time_taken": r.time_taken
        })

    # 4. Generate structured heuristic feedback (insights)
    strengths = []
    weaknesses = []

    if avg_tech >= 7.5:
        strengths.append("Demonstrated solid analytical capability and strong conceptual alignment on core questions.")
    elif avg_tech < 5.0:
        weaknesses.append("Struggled to articulate technical specifics; answers lacked crucial conceptual keywords.")

    if avg_comm >= 7.5:
        strengths.append("Highly fluent and professional delivery with excellent vocabulary variety and sentence structure.")
    elif avg_comm < 5.5:
        weaknesses.append("Communication lacked clarity or structure. Review Flesch readability indicators or work on vocabulary variance.")

    total_fillers = sum((r.raw_nlp_analysis or {}).get("filler_words_count", 0) for r in responses)
    if total_fillers > num_responses * 2:
        weaknesses.append("Frequent filler word patterns detected. Try practicing pauses to reduce verbal stumbles.")

    if not strengths:
        strengths.append("Consistent, balanced performance throughout the core segments of the interview.")
    if not weaknesses:
        weaknesses.append("No major communicative or knowledge weaknesses identified. Maintain this foundation.")

    # 4. Fetch Emotional Analytics
    emotions = db.query(EmotionLog).filter(EmotionLog.interview_id == interview_id).order_by(EmotionLog.timestamp.asc()).all()
    avg_confidence = 0.0
    emotion_timeline = []
    if emotions:
        total_conf = sum(e.confidence_heuristic for e in emotions)
        avg_confidence = round((total_conf / len(emotions)) * 10.0, 1) # Scale up to 10
        if avg_confidence >= 7.0:
            strengths.append("High emotional confidence and composure maintained during video interactions.")
        elif avg_confidence < 4.0:
            weaknesses.append("Facial analytics detected significant nervousness or negative emotion. Work on maintaining a relaxed, confident posture.")
        
        for idx, e in enumerate(emotions):
            emotion_timeline.append({
                "index": idx + 1,
                "timestamp": e.timestamp.isoformat() if e.timestamp else None,
                "happy": round(e.happy, 3),
                "sad": round(e.sad, 3),
                "angry": round(e.angry, 3),
                "fear": round(e.fear, 3),
                "surprise": round(e.surprise, 3),
                "neutral": round(e.neutral, 3),
                "confidence": round(e.confidence_heuristic, 3)
            })
    
    # 5. Speech Metrics Aggregate
    speech_metrics = {"avg_wpm": 0.0, "total_fillers": 0, "avg_duration": 0.0, "entries": 0}
    if num_responses > 0:
        total_words = sum((r.raw_nlp_analysis or {}).get("word_count", 0) for r in responses)
        total_time = sum(r.time_taken for r in responses)
        total_fillers = sum((r.raw_nlp_analysis or {}).get("filler_words_count", 0) for r in responses)
        
        speech_metrics["entries"] = num_responses
        speech_metrics["avg_wpm"] = round((total_words / total_time) * 60, 1) if total_time > 0 else 0.0
        speech_metrics["total_fillers"] = total_fillers
        speech_metrics["avg_duration"] = round(total_time / num_responses, 1)
        
        if speech_metrics["avg_wpm"] >= 120:
            strengths.append(f"Strong speech fluency at {speech_metrics['avg_wpm']} WPM with confident delivery pace.")
        elif speech_metrics["avg_wpm"] < 80 and speech_metrics["avg_wpm"] > 0:
            weaknesses.append(f"Speech pace ({speech_metrics['avg_wpm']} WPM) is below optimal fluency thresholds.")

    # Also grab Round 1 Score if it exists
    round_1_score = interview.round_1_score if getattr(interview, "round_1_score", None) else None
    is_qualified = getattr(interview, "is_qualified", None)
    
    if round_1_score is not None:
        if round_1_score >= 80:
            strengths.append(f"Excellent baseline knowledge demonstrated in Round 1 screening ({round_1_score}%).")
        else:
            weaknesses.append(f"Round 1 objective score ({round_1_score}%) indicates potential gaps in fundamental technical definitions.")

    return {
        "interview_id": interview_id,
        "status": interview.status,
        "aggregate_scores": {
            "technical_score": avg_tech,
            "semantic_score": avg_sem,
            "communication_score": avg_comm,
            "sentiment_score": avg_sent,
            "composite_score": avg_composite,
            "facial_confidence_score": avg_confidence,
            "round_1_score": round_1_score,
            "clarity_score": avg_clarity,
            "fluency_score": avg_fluency,
            "professionalism_score": avg_professionalism
        },
        "round_1": {
            "score": round_1_score,
            "is_qualified": is_qualified,
            "total_questions": 10,
            "pass_threshold": 70
        },
        "emotion_timeline": emotion_timeline,
        "speech_metrics": speech_metrics,
        "radar_data": radar_data,
        "trend_data": trend_data,
        "insights": {
            "strengths": strengths,
            "weaknesses": weaknesses
        }
    }
