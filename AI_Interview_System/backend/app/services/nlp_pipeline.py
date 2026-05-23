import logging
import spacy
import nltk
from nltk.corpus import stopwords
from nltk.tokenize import word_tokenize
from app.config import settings

logger = logging.getLogger("nlp_pipeline")
logging.basicConfig(level=logging.INFO)

# Automatic dynamic loading and downloading of spaCy and NLTK models
nlp = None
try:
    logger.info(f"Loading spaCy model: {settings.SPACY_MODEL}...")
    nlp = spacy.load(settings.SPACY_MODEL)
except Exception:
    logger.warning(f"spaCy model '{settings.SPACY_MODEL}' not found. Attempting to download...")
    try:
        import spacy.cli
        spacy.cli.download(settings.SPACY_MODEL)
        nlp = spacy.load(settings.SPACY_MODEL)
        logger.info(f"Successfully downloaded and loaded '{settings.SPACY_MODEL}'.")
    except Exception as e:
        logger.error(f"Failed to download spaCy model. NLP pipeline will use basic tokenization. Error: {e}")

# Load NLTK assets
nltk_resources = ["punkt", "punkt_tab", "stopwords", "averaged_perceptron_tagger", "averaged_perceptron_tagger_eng", "wordnet"]
for resource in nltk_resources:
    try:
        if resource in ["punkt", "punkt_tab"]:
            nltk.data.find(f"tokenizers/{resource}")
        elif resource in ["stopwords", "wordnet"]:
            nltk.data.find(f"corpora/{resource}")
        else:
            nltk.data.find(f"taggers/{resource}")
    except LookupError:
        logger.info(f"Downloading NLTK resource: {resource}...")
        try:
            nltk.download(resource, quiet=True)
        except Exception as e:
            logger.error(f"Failed to download NLTK resource {resource}: {e}")

def preprocess_text(text: str) -> str:
    """Normalize input text, remove extraneous whitespaces."""
    if not text:
        return ""
    return " ".join(text.strip().split())

def extract_nlp_features(text: str) -> dict:
    """
    Extract tokenization, lemmas, POS tags, and named entities from text.
    Returns:
        dict: containing processed tokens, lemmas, pos_tags, entities, and word_count.
    """
    clean_text = preprocess_text(text)

    # Defaults in case spaCy fails completely
    tokens = []
    lemmas = []
    pos_tags = []
    entities = []

    if nlp:
        try:
            doc = nlp(clean_text)
            for token in doc:
                tokens.append(token.text)
                lemmas.append(token.lemma_)
                pos_tags.append((token.text, token.pos_))

            for ent in doc.ents:
                entities.append({
                    "text": ent.text,
                    "label": ent.label_
                })
        except Exception as e:
            logger.error(f"spaCy analysis failed: {e}")

    # NLTK Fallback for basic operations if spaCy doc failed or wasn't loaded
    if not tokens:
        try:
            words = word_tokenize(clean_text)
            tokens = words
            lemmas = words  # basic fallback
            try:
                pos_tags = nltk.pos_tag(words)
            except Exception:
                pos_tags = [(w, "UNK") for w in words]
        except Exception as e:
            logger.error(f"NLTK analysis failed: {e}")
            tokens = clean_text.split()
            lemmas = tokens
            pos_tags = [(t, "UNK") for t in tokens]

    # Compute clean tokens without stopwords for keyword density checks
    try:
        stop_words = set(stopwords.words("english"))
    except Exception:
        stop_words = {"the", "a", "an", "and", "or", "but", "in", "on", "at", "to", "for", "of", "with"}

    filtered_tokens = [t.lower() for t in tokens if t.lower() not in stop_words and t.isalnum()]

    return {
        "text": clean_text,
        "tokens": tokens,
        "lemmas": lemmas,
        "pos_tags": pos_tags,
        "entities": entities,
        "filtered_tokens": filtered_tokens,
        "word_count": len(tokens)
    }
