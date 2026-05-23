import logging
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from app.config import settings
from app.services.nlp_pipeline import extract_nlp_features

logger = logging.getLogger("evaluator")
logging.basicConfig(level=logging.INFO)

# Dynamic loading of sentence-transformers
model = None
try:
    logger.info(f"Loading SentenceTransformer model: {settings.SENTENCE_TRANSFORMER_MODEL}...")
    from sentence_transformers import SentenceTransformer
    model = SentenceTransformer(settings.SENTENCE_TRANSFORMER_MODEL)
    logger.info("SentenceTransformer loaded successfully.")
except Exception as e:
    logger.warning(f"Could not load SentenceTransformer ('{settings.SENTENCE_TRANSFORMER_MODEL}'). Using scikit-learn TF-IDF fallback. Error: {e}")

def calculate_embedding_similarity(text1: str, text2: str) -> float:
    """Calculate semantic similarity using sentence embeddings or TF-IDF fallback."""
    if not text1.strip() or not text2.strip():
        return 0.0

    # Tier 1: Local SentenceTransformer
    if model:
        try:
            embeddings = model.encode([text1, text2], convert_to_tensor=True)
            from sentence_transformers import util
            sim = util.cos_sim(embeddings[0], embeddings[1]).item()
            return max(0.0, min(1.0, float(sim)))
        except Exception as e:
            logger.error(f"SentenceTransformer encoding failed, falling back to TF-IDF: {e}")

    # Tier 2: TF-IDF Cosine Similarity Fallback (robust, local, ultra-fast)
    try:
        vectorizer = TfidfVectorizer()
        tfidf = vectorizer.fit_transform([text1, text2])
        sim = cosine_similarity(tfidf[0:1], tfidf[1:2])[0][0]
        return max(0.0, min(1.0, float(sim)))
    except Exception as e:
        logger.error(f"TF-IDF similarity calculation failed: {e}")

    # Tier 3: Direct token Jaccard Overlap Fallback (never fails)
    try:
        set1 = set(text1.lower().split())
        set2 = set(text2.lower().split())
        if not set1 or not set2:
            return 0.0
        intersection = set1.intersection(set2)
        union = set1.union(set2)
        return len(intersection) / len(union)
    except Exception:
        return 0.0

def evaluate_keyword_coverage(candidate_text: str, keywords: list) -> dict:
    """
    Check matching expected keywords in candidate answer.
    Supports simple stem/lemma matching for higher accuracy.
    """
    if not keywords:
        return {"score": 1.0, "matched": [], "missing": []}

    candidate_features = extract_nlp_features(candidate_text)
    candidate_lemmas = [l.lower() for l in candidate_features["lemmas"]]
    candidate_words = [t.lower() for t in candidate_features["tokens"]]

    matched = []
    missing = []

    for kw in keywords:
        kw_clean = kw.lower().strip()
        # Direct word match, substring match, or lemma match
        if kw_clean in candidate_words or any(kw_clean in w for w in candidate_words) or kw_clean in candidate_lemmas:
            matched.append(kw)
        else:
            missing.append(kw)

    coverage_score = len(matched) / len(keywords)
    return {
        "score": coverage_score,
        "matched": matched,
        "missing": missing
    }

def evaluate_completeness(similarity_score: float, keyword_score: float, word_count: int) -> float:
    """
    Evaluate candidate response completeness.
    Combines semantic score (50%), keyword coverage (30%), and length completeness (20%).
    """
    length_factor = min(1.0, word_count / 50.0)
    completeness = (similarity_score * 0.5) + (keyword_score * 0.3) + (length_factor * 0.2)
    return max(0.0, min(1.0, float(completeness)))

def evaluate_answer(candidate_answer: str, expected_answer: str, keywords: list, technical_weight: float = 1.0) -> dict:
    """
    Perform total evaluation of candidate response against the reference.
    Returns technical score out of 10, semantic details, and completeness metrics.
    """
    features = extract_nlp_features(candidate_answer)
    word_count = features["word_count"]

    # 1. Semantic Similarity (Relevance)
    semantic_sim = calculate_embedding_similarity(candidate_answer, expected_answer)

    # 2. Keyword Coverage
    kw_eval = evaluate_keyword_coverage(candidate_answer, keywords)

    # 3. Completeness
    completeness = evaluate_completeness(semantic_sim, kw_eval["score"], word_count)

    # 4. Contextual clustering
    context_score = semantic_sim * kw_eval["score"]

    # Technical Score: primarily based on semantic understanding and keyword coverage
    base_tech_score = (semantic_sim * 6.0) + (kw_eval["score"] * 3.0) + (completeness * 1.0)

    # Adjust scoring strictness based on technical_weight
    if technical_weight > 1.0:
        # Penalize more for missing information on highly technical questions
        technical_score = base_tech_score * (1.0 - (0.15 * (technical_weight - 1.0) * (1.0 - kw_eval["score"])))
    else:
        # Boost slightly for low technical weight questions (HR/Behavioral)
        technical_score = base_tech_score + ((1.0 - technical_weight) * 2.0)

    technical_score = max(0.0, min(10.0, float(technical_score)))

    return {
        "technical_score": round(technical_score, 1),
        "semantic_similarity": round(semantic_sim, 2),
        "keyword_coverage": round(kw_eval["score"], 2),
        "matched_keywords": kw_eval["matched"],
        "missing_keywords": kw_eval["missing"],
        "completeness_score": round(completeness, 2),
        "relevance_score": round(semantic_sim, 2),
        "context_score": round(context_score, 2),
        "word_count": word_count
    }
