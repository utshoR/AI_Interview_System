import re
from textblob import TextBlob
from app.services.nlp_pipeline import extract_nlp_features

def count_syllables_in_word(word: str) -> int:
    """Deterministic local syllable counter using linguistic vowel clustering."""
    word = word.lower().strip()
    if not word:
        return 0
    if word.endswith('e'):
        word = word[:-1]
    syllables = len(re.findall(r'[aeiouy]+', word))
    return max(1, syllables)

def calculate_flesch_reading_ease(words_count: int, sentences_count: int, syllables_count: int) -> float:
    """Calculate standard Flesch Reading Ease score."""
    if words_count == 0 or sentences_count == 0:
        return 0.0

    asl = words_count / sentences_count
    asw = syllables_count / words_count

    score = 206.835 - (1.015 * asl) - (84.6 * asw)
    return max(0.0, min(100.0, float(score)))

def analyze_communication(text: str) -> dict:
    """
    Evaluate candidate's communication quality.
    Produces:
        - readability_score (0-100 Flesch)
        - grammar_score (0-10 scale based on style rules)
        - vocabulary_richness (0-1.0 Type-Token Ratio)
        - filler_word_ratio (percentage of filler words)
        - final_communication_score (0-10 scale)
    """
    if not text.strip():
        return {
            "communication_score": 0.0,
            "readability_score": 0.0,
            "grammar_score": 0.0,
            "vocabulary_richness": 0.0,
            "filler_words_count": 0,
            "average_sentence_length": 0.0,
            "readability_label": "Very Hard",
            "clarity_score": 0.0,
            "fluency_score": 0.0,
            "professionalism_score": 0.0
        }

    features = extract_nlp_features(text)
    tokens = features["tokens"]
    word_count = len(tokens)

    # 1. Readability & Sentence Complexity
    sentences = [s.strip() for s in re.split(r'[.!?]+', text) if s.strip()]
    sentence_count = max(1, len(sentences))

    total_syllables = sum(count_syllables_in_word(t) for t in tokens if t.isalpha())
    readability = calculate_flesch_reading_ease(word_count, sentence_count, total_syllables)

    if readability >= 90:
        readability_label = "Very Easy"
    elif readability >= 80:
        readability_label = "Easy"
    elif readability >= 70:
        readability_label = "Fairly Easy"
    elif readability >= 60:
        readability_label = "Standard"
    elif readability >= 50:
        readability_label = "Fairly Difficult"
    elif readability >= 30:
        readability_label = "Difficult"
    else:
        readability_label = "Very Confusing"

    # 2. Vocabulary Richness (Type-Token Ratio)
    words_only = [t.lower() for t in tokens if t.isalpha()]
    unique_words = set(words_only)
    vocabulary_richness = len(unique_words) / len(words_only) if words_only else 0.0

    # 3. Fluency & Filler Words Checks
    filler_words = {"um", "uh", "like", "actually", "basically", "literally", "hmmm"}
    filler_count = 0
    words_lower = [w.lower() for w in tokens]

    for word in words_lower:
        if word in filler_words:
            filler_count += 1

    # Check for consecutive identical words (stuttering/hesitation)
    repetitions = 0
    for i in range(len(words_lower) - 1):
        if words_lower[i] == words_lower[i + 1] and words_lower[i].isalpha():
            repetitions += 1

    total_fluency_penalties = (filler_count * 3) + (repetitions * 5)
    filler_ratio = total_fluency_penalties / len(words_only) if words_only else 0.0

    # 4. Deterministic Grammar & Style Score
    grammar_deductions = 0

    # Rule A: Sentences starting with lowercase
    for sent in sentences:
        if sent and sent[0].isalpha() and sent[0].islower():
            grammar_deductions += 1.5

    # Rule B: Run-on sentences (extremely long sentences without breaks)
    for sent in sentences:
        words_in_sent = sent.split()
        if len(words_in_sent) > 35:
            grammar_deductions += 1.0

    # Rule C: Punctuation spacing
    if re.search(r'\s[,\.!\?]', text):
        grammar_deductions += 0.5
    if re.search(r'[,\.!\?][a-zA-Z]', text):
        grammar_deductions += 0.5

    grammar_score = max(2.0, min(10.0, 10.0 - grammar_deductions))

    # 5. Composite Communication Score (out of 10)
    readability_factor = (readability / 100.0) * 10.0
    richness_factor = vocabulary_richness * 10.0
    
    # Heavier penalty for fluency issues (filler words & stuttering)
    fluency_factor = max(0.0, 10.0 - (filler_ratio * 40.0))

    composite_score = (readability_factor * 0.2) + (grammar_score * 0.4) + (richness_factor * 0.2) + (fluency_factor * 0.2)
    composite_score = max(0.0, min(10.0, composite_score))

    clarity_score = readability_factor
    professionalism_score = (grammar_score * 0.6) + (richness_factor * 0.4)

    return {
        "communication_score": round(composite_score, 1),
        "readability_score": round(readability, 1),
        "grammar_score": round(grammar_score, 1),
        "vocabulary_richness": round(vocabulary_richness, 2),
        "filler_words_count": filler_count,
        "average_sentence_length": round(word_count / sentence_count, 1),
        "readability_label": readability_label,
        "clarity_score": round(clarity_score, 1),
        "fluency_score": round(fluency_factor, 1),
        "professionalism_score": round(professionalism_score, 1)
    }
