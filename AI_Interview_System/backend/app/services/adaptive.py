import logging

logger = logging.getLogger("adaptive_engine")
logging.basicConfig(level=logging.INFO)

def determine_next_difficulty(
    current_difficulty: int,
    technical_score: float,
    communication_score: float,
    sentiment: str,
    word_count: int
) -> tuple[int, str]:
    """
    Deterministic rule-based adaptive difficulty logic.
    Returns:
        tuple (next_difficulty, change_direction)
        next_difficulty: int (1, 2, or 3)
        change_direction: str ("increased", "decreased", "unchanged")
    """
    logger.info(f"Calculating adaptive step. Current Difficulty: {current_difficulty}. "
                f"Tech Score: {technical_score}, Comm Score: {communication_score}, Sentiment: {sentiment}")
                
    # Thresholds:
    # High Performance: Technical Score >= 7.5 and Communication Score >= 7.0
    # Low Performance: Technical Score < 5.0
    # Low Confidence: Word count < 15 or negative sentiment with low scores
    
    if technical_score >= 7.5 and communication_score >= 7.0:
        if current_difficulty < 3:
            return current_difficulty + 1, "increased"
        return 3, "unchanged"  # already max difficulty
        
    elif technical_score < 5.0 or (word_count < 15 and technical_score < 6.0):
        if current_difficulty > 1:
            return current_difficulty - 1, "decreased"
        return 1, "unchanged"  # already lowest difficulty
        
    # Standard stable state
    return current_difficulty, "unchanged"

def select_next_question(
    question_pool: list,
    asked_question_ids: list,
    target_category: str,
    target_difficulty: int,
    last_technical_score: float = None,
    last_communication_score: float = None
) -> dict:
    """
    Select the optimal next question from the pool.
    Filters:
        - Category matches target_category
        - Difficulty matches target_difficulty
        - Has not been asked in this session yet
    Fallback behavior:
        - If no question matches difficulty, search in adjacent difficulties.
        - If no question matches category, search in other categories.
        - Never repeat an asked question if possible.
    """
    # Filter questions not yet asked
    available = [q for q in question_pool if q.id not in asked_question_ids]
    if not available:
        # If all questions asked, repeat allowed (rare in normal interview sessions)
        available = question_pool

    def sort_by_weight(questions):
        if not questions:
            return questions
        # If communication failed, prioritize questions that test communication heavily
        if last_communication_score is not None and last_communication_score < 6.0:
            return sorted(questions, key=lambda q: getattr(q, 'communication_weight', 1.0), reverse=True)
        # If technical failed, prioritize questions that test technical depth
        if last_technical_score is not None and last_technical_score < 6.0:
            return sorted(questions, key=lambda q: getattr(q, 'technical_weight', 1.0), reverse=True)
        # Default behavior: no special sorting
        return questions

    # Tier 1: Perfect match (Category and Difficulty)
    perfect_match = [q for q in available if q.category == target_category and q.difficulty == target_difficulty]
    if perfect_match:
        return sort_by_weight(perfect_match)[0]

    # Tier 2: Same category, any difficulty (prefer closest to target)
    same_category = [q for q in available if q.category == target_category]
    if same_category:
        # Sort by proximity to target difficulty, then by weight
        same_category.sort(key=lambda q: (abs(q.difficulty - target_difficulty), -getattr(q, 'communication_weight', 1.0) if last_communication_score is not None and last_communication_score < 6.0 else -getattr(q, 'technical_weight', 1.0)))
        return same_category[0]

    # Tier 3: Any category, target difficulty
    same_difficulty = [q for q in available if q.difficulty == target_difficulty]
    if same_difficulty:
        return sort_by_weight(same_difficulty)[0]

    # Tier 4: Absolutely any available question
    return sort_by_weight(available)[0]
