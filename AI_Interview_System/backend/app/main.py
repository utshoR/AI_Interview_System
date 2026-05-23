import os
import json
import logging
# pyrefly: ignore [missing-import]
from fastapi import FastAPI
# pyrefly: ignore [missing-import]
from fastapi.responses import HTMLResponse
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from app.config import settings
from app.database import engine, Base, SessionLocal
from app.models.question import Question
from app.api.v1 import auth, interview, analytics, webcam

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("main")

app = FastAPI(
    title=settings.APP_NAME,
    description="Adaptive NLP-based Intelligent Interview Evaluation Platform backend",
    version="1.0.0"
)

# Enable CORS for frontend API calls
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Permits connection from Vite dev server
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Auto-Initialize DB and seed questions on startup
@app.on_event("startup")
def startup_event():
    logger.info("Initializing database tables...")
    try:
        Base.metadata.create_all(bind=engine)
        logger.info("Database tables verified.")
        
        # Verify if Question seed data exists
        db: Session = SessionLocal()
        try:
            q_count = db.query(Question).count()
            if q_count == 0:
                logger.info("No questions detected in database. Triggering automatic seeding...")
                current_dir = os.path.dirname(os.path.abspath(__file__))
                json_path = os.path.join(current_dir, "db", "seed_data.json")
                
                if os.path.exists(json_path):
                    with open(json_path, "r", encoding="utf-8") as f:
                        questions_data = json.load(f)
                    
                    for q_dict in questions_data:
                        q = Question(
                            id=q_dict["id"],
                            round_type=q_dict["round_type"],
                            category=q_dict["category"],
                            difficulty=q_dict["difficulty"],
                            question_text=q_dict["question_text"],
                            options=q_dict.get("options", None),
                            expected_answer=q_dict["expected_answer"],
                            keywords=q_dict["keywords"],
                            follow_up_mappings=q_dict["follow_up_mappings"]
                        )
                        db.add(q)
                    db.commit()
                    logger.info(f"Successfully seeded {len(questions_data)} questions.")
                else:
                    logger.warning(f"Seed question file not found at {json_path}!")
            else:
                logger.info(f"Database already contains {q_count} questions. Seeding skipped.")
        except Exception as err:
            logger.error(f"Error checking or seeding questions database: {err}")
            db.rollback()
        finally:
            db.close()
    except Exception as e:
        logger.error(f"Failed to initialize database tables: {e}")

# Include Routers
app.include_router(auth.router, prefix="/api/v1/auth", tags=["Authentication"])
app.include_router(interview.router, prefix="/api/v1/interview", tags=["Interview Flow"])
app.include_router(analytics.router, prefix="/api/v1/analytics", tags=["Reporting & Analytics"])
app.include_router(webcam.router, prefix="/api/v1/webcam", tags=["Facial Analytics"])

@app.get("/", response_class=HTMLResponse)
def read_root():
    from fastapi.responses import HTMLResponse
    static_file_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static", "index.html")
    try:
        with open(static_file_path, "r", encoding="utf-8") as f:
            html_content = f.read()
        return HTMLResponse(content=html_content)
    except Exception as e:
        return HTMLResponse(content=f"<h1>Error loading frontend</h1><p>{str(e)}</p>", status_code=500)
