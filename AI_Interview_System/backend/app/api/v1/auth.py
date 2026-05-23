from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.database import get_db
from app.models.user import User
from app.schemas.user import UserCreate, UserResponse

router = APIRouter()

@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def register_candidate(user_data: UserCreate, db: Session = Depends(get_db)):
    """
    Onboard a candidate. If the email already exists in our database,
    logs in the candidate and returns the existing profile gracefully.
    """
    existing_user = db.query(User).filter(User.email == user_data.email).first()
    if existing_user:
        return existing_user

    try:
        new_user = User(
            name=user_data.name,
            email=user_data.email,
            role="candidate"
        )
        db.add(new_user)
        db.commit()
        db.refresh(new_user)
        return new_user
    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Registration failed: {str(e)}"
        )
