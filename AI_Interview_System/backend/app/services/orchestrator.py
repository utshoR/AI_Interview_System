import logging
from datetime import datetime
from sqlalchemy.orm import Session
from textblob import TextBlob

from app.models.interview import Interview
from app.models.question import Question
from app.models.response import Response
from app.services.nlp_pipeline import extract_nlp_features
from app.services.evaluator import evaluate_answer
from app.services.communication import analyze_communication
from app.services.adaptive import determine_next_difficulty, select_next_question

logger = logging.getLogger("orchestrator")
logging.basicConfig(level=logging.INFO)

# Define structured category sequence for a 6-question comprehensive interview
CATEGORY_SEQUENCE = ["technical", "communication", "HR", "technical", "communication", "HR"]
MAX_QUESTIONS = len(CATEGORY_SEQUENCE)

def start_interview_session(db: Session, user_id: int) -> Interview:
    """Initialize a brand-new adaptive interview session."""
    logger.info(f"Starting new interview session for user {user_id}...")
    interview = Interview(
        user_id=user_id,
        status="active",
        current_difficulty=1,
        current_question_index=0,
        current_round=1,
        start_time=datetime.utcnow()
    )
    db.add(interview)
    db.commit()
    db.refresh(interview)
    return interview

def get_current_question_for_session(db: Session, interview_id: int) -> Question:
    """
    Retrieve the active question for the interview session.
    """
    interview = db.query(Interview).filter(Interview.id == interview_id).first()
    if not interview or interview.status == "completed":
        raise ValueError("Interview session not found or already completed.")

    # Get all previously asked questions in this session
    responses = db.query(Response).filter(Response.interview_id == interview_id).all()
    asked_question_ids = [r.question_id for r in responses]

    # Determine the target category based on sequence
    idx = min(interview.current_question_index, MAX_QUESTIONS - 1)
    target_category = CATEGORY_SEQUENCE[idx]

    # Load all questions for the current round type
    all_questions = db.query(Question).filter(Question.round_type == interview.current_round).all()
    if not all_questions:
        raise ValueError("The question database is empty for this round. Please run the seed script first.")

    # If it's round 1, just pick sequentially from objective questions pool
    if interview.current_round == 1:
        available = [q for q in all_questions if q.id not in asked_question_ids]
        if not available:
            raise ValueError("No more objective questions available.")
        return available[0]

    # Extract previous scores for adaptive targeting
    last_response = responses[-1] if responses else None
    last_tech = last_response.technical_score if last_response else None
    last_comm = last_response.communication_score if last_response else None

    # If it's round 2, choose optimal question using Adaptive engine
    next_q = select_next_question(
        question_pool=all_questions,
        asked_question_ids=asked_question_ids,
        target_category=target_category,
        target_difficulty=interview.current_difficulty,
        last_technical_score=last_tech,
        last_communication_score=last_comm
    )
    return next_q

def process_candidate_answer(
    db: Session,
    interview_id: int,
    question_id: int,
    candidate_answer: str,
    time_taken: int
) -> dict:
    """
    Executes the entire NLP evaluation pipeline on the candidate's answer:
      1. Preprocessing, tokenization, lemmatization, POS (nlp_pipeline)
      2. Semantic and keyword analysis (evaluator)
      3. Communication style and readability metric (communication)
      4. Sentiment analysis (TextBlob)
      5. Save Response and update session state (DB persistence)
      6. Adaptive difficulty selection for next round (adaptive)
    """
    logger.info(f"Processing response for Interview {interview_id}, Question {question_id}...")

    # 1. Fetch related session and question records
    interview = db.query(Interview).filter(Interview.id == interview_id).first()
    if not interview or interview.status == "completed":
        raise ValueError("Active interview session not found.")

    question = db.query(Question).filter(Question.id == question_id).first()
    if not question:
        raise ValueError("Referenced question not found.")

    # 2. Extract raw NLP features
    nlp_features = extract_nlp_features(candidate_answer)

    # 3. Technical & Semantic similarity scoring
    tech_eval = evaluate_answer(
        candidate_answer=candidate_answer,
        expected_answer=question.expected_answer,
        keywords=question.keywords,
        technical_weight=question.technical_weight
    )

    # 4. Communication scoring
    comm_eval = analyze_communication(candidate_answer)

    # 5. Sentiment analysis (polarity between -1.0 and 1.0)
    try:
        blob = TextBlob(candidate_answer)
        sentiment_polarity = float(blob.sentiment.polarity)
        sentiment_score = (sentiment_polarity + 1.0) * 5.0

        if sentiment_polarity > 0.15:
            sentiment_label = "Positive"
        elif sentiment_polarity < -0.15:
            sentiment_label = "Negative"
        else:
            sentiment_label = "Neutral"
    except Exception as e:
        logger.error(f"Sentiment analysis failed: {e}")
        sentiment_score = 5.0
        sentiment_label = "Neutral"

    # 6. Collate evaluation telemetry and raw features
    raw_nlp_telemetry = {
        "tokens": nlp_features["tokens"][:50],  # cap for DB storage
        "lemmas": nlp_features["lemmas"][:50],
        "entities": nlp_features["entities"],
        "average_sentence_length": comm_eval["average_sentence_length"],
        "readability_label": comm_eval["readability_label"],
        "matched_keywords": tech_eval["matched_keywords"],
        "missing_keywords": tech_eval["missing_keywords"],
        "word_count": tech_eval["word_count"],
        "filler_words_count": comm_eval["filler_words_count"],
        "clarity_score": comm_eval.get("clarity_score", 0.0),
        "fluency_score": comm_eval.get("fluency_score", 0.0),
        "professionalism_score": comm_eval.get("professionalism_score", 0.0)
    }

    # 7. Persist Response to database
    response_record = Response(
        interview_id=interview_id,
        question_id=question_id,
        candidate_answer=candidate_answer,
        time_taken=time_taken,
        semantic_score=round(tech_eval["semantic_similarity"] * 10.0, 1),
        technical_score=tech_eval["technical_score"],
        communication_score=comm_eval["communication_score"],
        sentiment_score=round(sentiment_score, 1),
        raw_nlp_analysis=raw_nlp_telemetry
    )
    db.add(response_record)

    # 8. Adaptive decision scoring
    old_difficulty = interview.current_difficulty
    new_difficulty, difficulty_change = determine_next_difficulty(
        current_difficulty=old_difficulty,
        technical_score=tech_eval["technical_score"],
        communication_score=comm_eval["communication_score"],
        sentiment=sentiment_label,
        word_count=tech_eval["word_count"]
    )

    # Increment progression counter
    interview.current_question_index += 1
    interview.current_difficulty = new_difficulty

    # Check if interview is now complete
    is_completed = interview.current_question_index >= MAX_QUESTIONS
    if is_completed:
        interview.status = "completed"
        interview.end_time = datetime.utcnow()
        logger.info(f"Interview {interview_id} completed.")

    db.commit()
    db.refresh(interview)
    db.refresh(response_record)

    # 9. Pre-fetch next question if interview remains active
    next_question_response = None
    if not is_completed:
        try:
            next_q = get_current_question_for_session(db, interview_id)
            next_question_response = {
                "id": next_q.id,
                "round_type": next_q.round_type,
                "category": next_q.category,
                "difficulty": next_q.difficulty,
                "question_text": next_q.question_text,
                "options": next_q.options
            }
        except Exception as e:
            logger.error(f"Failed to pre-fetch next question: {e}")

    # Metric-driven professional feedback
    readability_feedback = f"Communication Profile: '{comm_eval['readability_label']}' (Clarity Index: {comm_eval['clarity_score']}/10). Your vocabulary richness ratio was {comm_eval['vocabulary_richness']}."
    if comm_eval["filler_words_count"] > 2:
        readability_feedback += f" Recommendation: we detected {comm_eval['filler_words_count']} filler terms. Practicing deliberate pauses will improve fluency."

    kw_coverage = tech_eval["keyword_coverage"]
    if kw_coverage >= 0.8:
        completeness_feedback = f"Outstanding technical articulation. You successfully mapped onto core industry concepts, achieving a relevance score of {tech_eval['relevance_score']}/1.0."
    elif kw_coverage >= 0.4:
        completeness_feedback = f"Solid foundational grasp, though some technical depth was missing. Integrating terminology like {', '.join(tech_eval['missing_keywords'][:2])} would strengthen the context."
    else:
        completeness_feedback = f"The response lacked critical architectural density (Completeness: {tech_eval['completeness_score']}/1.0). Ensure you align answers with industry-standard terminology and detailed context."

    return {
        "id": response_record.id,
        "interview_id": interview_id,
        "question_id": question_id,
        "candidate_answer": candidate_answer,
        "scores": {
            "semantic_score": response_record.semantic_score,
            "technical_score": response_record.technical_score,
            "communication_score": response_record.communication_score,
            "sentiment_score": response_record.sentiment_score
        },
        "sentiment": sentiment_label,
        "readability_feedback": readability_feedback,
        "completeness_feedback": completeness_feedback,
        "difficulty_change": difficulty_change,
        "next_question": next_question_response,
        "is_completed": is_completed
    }

def process_round_1_answer(
    db: Session,
    interview_id: int,
    question_id: int,
    candidate_answer: str,
    time_taken: int
) -> dict:
    """
    Process objective screening answers for Round 1.
    Scores 10 points for exact match or substring match, 0 otherwise.
    Returns NO detailed feedback per the requirements.
    """
    logger.info(f"Processing Round 1 response for Interview {interview_id}, Question {question_id}...")

    interview = db.query(Interview).filter(Interview.id == interview_id).first()
    if not interview or interview.status == "completed":
        raise ValueError("Active interview session not found.")

    question = db.query(Question).filter(Question.id == question_id).first()
    if not question or question.round_type != 1:
        raise ValueError("Invalid question for Round 1.")

    # Simple matching logic for MCQs/Short answers
    is_correct = candidate_answer.strip().lower() == question.expected_answer.strip().lower()
    score = 10.0 if is_correct else 0.0

    response_record = Response(
        interview_id=interview_id,
        question_id=question_id,
        candidate_answer=candidate_answer,
        time_taken=time_taken,
        technical_score=score,
        semantic_score=score,
        communication_score=score,
        sentiment_score=5.0
    )
    db.add(response_record)

    interview.current_question_index += 1
    
    # Check if Round 1 is complete (10 questions max)
    is_completed = interview.current_question_index >= 10
    qualification_message = None

    if is_completed:
        # Calculate qualification
        responses = db.query(Response).filter(Response.interview_id == interview_id).all()
        # Including the one we just added
        responses.append(response_record)
        total_score = sum([r.technical_score for r in responses])
        percentage = (total_score / 100.0) * 100.0
        
        interview.round_1_score = percentage
        if percentage >= 70.0:
            interview.is_qualified = 1
            interview.current_round = 2
            interview.current_question_index = 0
            qualification_message = f"Qualified for Round 2! You scored {percentage}%."
        else:
            interview.is_qualified = 0
            interview.status = "completed"
            interview.end_time = datetime.utcnow()
            qualification_message = f"Screening Failed. You scored {percentage}%. 70% required."
            
    db.commit()
    db.refresh(interview)
    db.refresh(response_record)

    next_question_response = None
    if not is_completed:
        try:
            next_q = get_current_question_for_session(db, interview_id)
            next_question_response = {
                "id": next_q.id,
                "round_type": next_q.round_type,
                "category": next_q.category,
                "difficulty": next_q.difficulty,
                "question_text": next_q.question_text,
                "options": next_q.options
            }
        except Exception as e:
            logger.error(f"Failed to pre-fetch next question: {e}")

    return {
        "id": response_record.id,
        "interview_id": interview_id,
        "is_completed": is_completed,
        "is_qualified": interview.is_qualified,
        "qualification_message": qualification_message,
        "next_question": next_question_response
    }
