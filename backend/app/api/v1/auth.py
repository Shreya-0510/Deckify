import logging
from urllib.parse import urlencode

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import get_db
from app.core.security import create_access_token, get_current_user, hash_password, verify_password
from app.models.user import User

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/auth", tags=["auth"])


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8)


class UserResponse(BaseModel):
    id: int
    email: EmailStr
    role: str
    provider: str | None = None


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


def to_user_response(user: User) -> UserResponse:
    return UserResponse(id=user.id, email=user.email, role=user.role or "user", provider=user.provider)


@router.post("/register", response_model=AuthResponse)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    existing = db.query(User).filter(User.email == payload.email.lower()).first()
    if existing:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Email already registered")

    user = User(
        email=payload.email.lower(),
        password_hash=hash_password(payload.password),
        role="user",
        provider="local",
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    logger.info('{"event":"auth_register","user_id":%s,"email":"%s"}', user.id, user.email)

    token = create_access_token(str(user.id), role=user.role or "user")
    return AuthResponse(access_token=token, user=to_user_response(user))


@router.post("/login", response_model=AuthResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email.lower()).first()
    if not user or not user.password_hash:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")

    if not user.role:
        user.role = "user"
        db.add(user)
        db.commit()
        db.refresh(user)

    if not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")

    token = create_access_token(str(user.id), role=user.role or "user")
    return AuthResponse(access_token=token, user=to_user_response(user))


@router.get("/me", response_model=UserResponse)
def me(current_user: User = Depends(get_current_user)):
    return to_user_response(current_user)


@router.get("/oauth/google/login")
def google_oauth_login():
    settings = get_settings()

    if not settings.google_client_id or not settings.google_redirect_uri:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Google OAuth is not configured")

    query = urlencode(
        {
            "client_id": settings.google_client_id,
            "redirect_uri": settings.google_redirect_uri,
            "response_type": "code",
            "scope": "openid email profile",
            "access_type": "online",
            "prompt": "consent",
        }
    )
    return RedirectResponse(url=f"https://accounts.google.com/o/oauth2/v2/auth?{query}")


@router.get("/oauth/google/callback")
def google_oauth_callback(code: str = Query(...), db: Session = Depends(get_db)):
    settings = get_settings()

    if not settings.google_client_id or not settings.google_client_secret or not settings.google_redirect_uri:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Google OAuth is not configured")

    try:
        token_response = httpx.post(
            "https://oauth2.googleapis.com/token",
            data={
                "code": code,
                "client_id": settings.google_client_id,
                "client_secret": settings.google_client_secret,
                "redirect_uri": settings.google_redirect_uri,
                "grant_type": "authorization_code",
            },
            timeout=15,
        )
        token_response.raise_for_status()
        access_token = token_response.json().get("access_token")

        if not access_token:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Google OAuth token exchange failed")

        profile_response = httpx.get(
            "https://openidconnect.googleapis.com/v1/userinfo",
            headers={"Authorization": f"Bearer {access_token}"},
            timeout=15,
        )
        profile_response.raise_for_status()
        profile = profile_response.json()
    except HTTPException:
        raise
    except Exception as exc:
        logger.error('{"event":"auth_google_oauth_error","error":"%s"}', str(exc))
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Google OAuth failed") from exc

    email = (profile.get("email") or "").lower().strip()
    provider_user_id = profile.get("sub")

    if not email:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Google account email is required")
    if not provider_user_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Google account id is required")

    user = db.query(User).filter(User.provider == "google", User.provider_user_id == provider_user_id).first()

    if not user:
        user = db.query(User).filter(User.email == email).first()
        if user:
            user.provider = "google"
            user.provider_user_id = provider_user_id
        else:
            user = User(
                email=email,
                role="user",
                provider="google",
                provider_user_id=provider_user_id,
                password_hash=None,
            )
            db.add(user)

        db.commit()
        db.refresh(user)

    token = create_access_token(str(user.id), role=user.role or "user")
    frontend_redirect = f"{settings.frontend_url.rstrip('/')}/login?token={token}"
    return RedirectResponse(url=frontend_redirect)
