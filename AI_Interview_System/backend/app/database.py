import logging
from sqlalchemy import create_engine, text
from sqlalchemy.orm import declarative_base, sessionmaker
from app.config import settings

logger = logging.getLogger("database")
logging.basicConfig(level=logging.INFO)

Base = declarative_base()
SessionLocal = None
engine = None

db_url = settings.DATABASE_URL

try:
    if db_url.startswith("postgresql"):
        logger.info(f"Connecting to PostgreSQL database at {db_url.split('@')[-1]}")
        engine = create_engine(db_url, pool_pre_ping=True)
        # Verify connection
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        logger.info("Successfully connected to PostgreSQL database.")
    else:
        logger.info("Using non-PostgreSQL database. Initializing engine...")
        engine = create_engine(db_url)
except Exception as e:
    logger.warning(f"Failed to connect to PostgreSQL database: {e}")
    logger.info("Falling back to local SQLite database (sqlite:///./interview.db) for development.")
    sqlite_url = "sqlite:///./interview.db"
    engine = create_engine(
        sqlite_url,
        connect_args={"check_same_thread": False}
    )

# Setup SessionLocal
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def get_db():
    """FastAPI dependency for providing database session per request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
