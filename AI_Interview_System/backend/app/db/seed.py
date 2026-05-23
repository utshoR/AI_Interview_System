import os
import json
import logging
from sqlalchemy.orm import Session
from backend.app.database import engine, Base, SessionLocal
from backend.app.models.question import Question

logger = logging.getLogger("seed")
logging.basicConfig(level=logging.INFO)

def seed_database():
    # 1. Recreate all tables
    logger.info("Recreating database tables...")
    try:
        # Drop all tables first for a clean environment during initial dev rebuild
        Base.metadata.drop_all(bind=engine)
        Base.metadata.create_all(bind=engine)
        logger.info("Database tables initialized successfully.")
    except Exception as e:
        logger.error(f"Error initializing tables: {e}")
        return

    # 2. Seed questions
    db: Session = SessionLocal()
    try:
        current_dir = os.path.dirname(os.path.abspath(__file__))
        json_path = os.path.join(current_dir, "seed_data.json")
        
        logger.info(f"Loading seed questions from {json_path}...")
        with open(json_path, "r", encoding="utf-8") as f:
            questions_data = json.load(f)
            
        count = 0
        for q_dict in questions_data:
            # Create question
            q = Question(
                id=q_dict["id"],
                category=q_dict["category"],
                difficulty=q_dict["difficulty"],
                question_text=q_dict["question_text"],
                expected_answer=q_dict["expected_answer"],
                keywords=q_dict["keywords"],
                follow_up_mappings=q_dict["follow_up_mappings"]
            )
            db.add(q)
            count += 1
            
        db.commit()
        logger.info(f"Successfully seeded {count} questions in the database.")
    except Exception as e:
        db.rollback()
        logger.error(f"Error seeding questions: {e}")
    finally:
        db.close()

if __name__ == "__main__":
    seed_database()
