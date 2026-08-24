from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User, CitizenProfile, UserRole
from app.schemas.auth import (
    UserRegister,
    UserLogin,
    UserResponse,
    UserProfileResponse,
    CitizenProfileResponse,
    Token
)
from app.auth.security import hash_password, verify_password, create_access_token
from app.auth.dependencies import get_current_user
from app.utils.crypto import encrypt_pii, decrypt_pii

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register", response_model=Token, status_code=status.HTTP_201_CREATED)
def register(user_in: UserRegister, db: Session = Depends(get_db)):
    """
    Register a new user account (Citizen, Police Official, Panchayat Official, Admin).
    Citizen PII is securely encrypted at rest.
    """
    existing_user = db.query(User).filter(User.username == user_in.username).first()
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Username is already registered."
        )

    # 1. Create base User
    new_user = User(
        username=user_in.username.strip(),
        password_hash=hash_password(user_in.password),
        role=user_in.role
    )
    db.add(new_user)
    db.flush()

    # 2. If Citizen, create encrypted CitizenProfile
    if user_in.role == UserRole.CITIZEN:
        profile = CitizenProfile(
            user_id=new_user.id,
            encrypted_name=encrypt_pii(user_in.name),
            encrypted_phone=encrypt_pii(user_in.phone),
            encrypted_email=encrypt_pii(user_in.email)
        )
        db.add(profile)

    db.commit()
    db.refresh(new_user)

    # 3. Generate JWT Token
    token_payload = {
        "sub": new_user.username,
        "user_id": new_user.id,
        "role": new_user.role.value
    }
    access_token = create_access_token(data=token_payload)

    return Token(
        access_token=access_token,
        token_type="bearer",
        user=UserResponse.model_validate(new_user)
    )


@router.post("/login", response_model=Token)
def login(credentials: UserLogin, db: Session = Depends(get_db)):
    """
    Authenticate a user with username and password, returning a signed JWT.
    """
    user = db.query(User).filter(User.username == credentials.username).first()
    if not user or not verify_password(credentials.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password.",
            headers={"WWW-Authenticate": "Bearer"}
        )

    token_payload = {
        "sub": user.username,
        "user_id": user.id,
        "role": user.role.value
    }
    access_token = create_access_token(data=token_payload)

    return Token(
        access_token=access_token,
        token_type="bearer",
        user=UserResponse.model_validate(user)
    )


@router.get("/me", response_model=UserProfileResponse)
def get_current_user_profile(current_user: User = Depends(get_current_user)):
    """
    Get profile information of currently authenticated user.
    If Citizen, decrypted identity information is returned only to the citizen themselves.
    """
    profile_response = None
    if current_user.citizen_profile:
        profile_response = CitizenProfileResponse(
            name=decrypt_pii(current_user.citizen_profile.encrypted_name),
            phone=decrypt_pii(current_user.citizen_profile.encrypted_phone),
            email=decrypt_pii(current_user.citizen_profile.encrypted_email)
        )

    return UserProfileResponse(
        id=current_user.id,
        username=current_user.username,
        role=current_user.role,
        created_at=current_user.created_at,
        profile=profile_response
    )
