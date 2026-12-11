
from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

import jwt

from app.database import get_db
from app.logging_config import logger
from app.models import User
from app.services.auth_service import (
    hash_password,
    verify_password,
    create_access_token,
    decode_access_token
)

router = APIRouter(prefix="/api/auth", tags=["Authentication"])

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")


class SignupRequest(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db)
):
    credentials_error = HTTPException(
        status_code=401,
        detail="Invalid or expired authentication token.",
        headers={"WWW-Authenticate": "Bearer"}
    )

    try:
        payload = decode_access_token(token)
        user_id = int(payload.get("sub"))
    except (jwt.InvalidTokenError, TypeError, ValueError):
        logger.warning("Rejected invalid or expired authentication token")
        raise credentials_error

    user = db.query(User).filter(User.id == user_id).first()

    if not user:
        logger.warning("Rejected authentication token for missing user_id=%s", user_id)
        raise credentials_error

    return user


@router.post("/signup")
def signup(
    data: SignupRequest,
    db: Session = Depends(get_db)
):
    cleaned_name = data.name.strip()
    if len(cleaned_name) < 2:
        raise HTTPException(
            status_code=422,
            detail="Name must be at least 2 characters."
        )

    normalized_email = str(data.email).strip().lower()

    existing = db.query(User).filter(
        User.email == normalized_email
    ).first()

    if existing:
        logger.warning("Signup rejected: duplicate email")
        raise HTTPException(
            status_code=409,
            detail="An account with this email already exists."
        )

    user = User(
        name=cleaned_name,
        email=normalized_email,
        password_hash=hash_password(data.password)
    )

    try:
        db.add(user)
        db.commit()
        db.refresh(user)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="An account with this email already exists."
        )

    token = create_access_token(user.id)
    logger.info("User signup succeeded user_id=%s", user.id)

    return {
        "message": "Account created successfully.",
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "id": user.id,
            "name": user.name,
            "email": user.email
        }
    }


@router.post("/login")
def login(
    data: LoginRequest,
    db: Session = Depends(get_db)
):
    email = str(data.email).strip().lower()

    user = db.query(User).filter(
        User.email == email
    ).first()

    if not user or not verify_password(
        data.password,
        user.password_hash
    ):
        logger.warning("Login failed: invalid credentials")
        raise HTTPException(
            status_code=401,
            detail="Incorrect email or password."
        )

    logger.info("User login succeeded user_id=%s", user.id)

    return {
        "message": "Login successful.",
        "access_token": create_access_token(user.id),
        "token_type": "bearer",
        "user": {
            "id": user.id,
            "name": user.name,
            "email": user.email
        }
    }


@router.get("/me")
def get_profile(
    current_user: User = Depends(get_current_user)
):
    return {
        "id": current_user.id,
        "name": current_user.name,
        "email": current_user.email
    }
