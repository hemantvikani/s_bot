from datetime import datetime, timedelta
from typing import Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
import bcrypt
import hashlib
from sqlalchemy.orm import Session

from app.config.settings import get_settings
from app.core.database import SessionLocal
from app.models.user import User, UserSession

settings = get_settings()
security = HTTPBearer()


def get_active_user_session(db: Session, user: User) -> Optional[UserSession]:
    active_session = (
        db.query(UserSession)
        .filter(UserSession.user_username == user.username, UserSession.ended_at.is_(None))
        .order_by(UserSession.created_at.desc())
        .first()
    )
    if not active_session:
        return None

    expiration_at = active_session.last_activity_at + timedelta(
        minutes=settings.session_inactive_timeout_minutes,
    )
    if datetime.utcnow() > expiration_at:
        active_session.ended_at = datetime.utcnow()
        db.add(active_session)
        db.commit()
        return None

    return active_session


def get_db() -> Session:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _prepare_password(password: str) -> bytes:
    encoded = password.encode("utf-8")
    if len(encoded) > 72:
        return hashlib.sha256(encoded).digest()
    return encoded


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return bcrypt.checkpw(
        _prepare_password(plain_password),
        hashed_password.encode("utf-8"),
    )


def get_password_hash(password: str) -> str:
    hashed = bcrypt.hashpw(_prepare_password(password), bcrypt.gensalt())
    return hashed.decode("utf-8")


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    encode = data.copy()
    expire = datetime.utcnow() + (expires_delta or timedelta(minutes=settings.access_token_expire_minutes))
    encode.update({"exp": expire})
    return jwt.encode(encode, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def get_user_by_username(db: Session, username: str) -> Optional[User]:
    return db.query(User).filter(User.username == username).first()


def authenticate_user(db: Session, username: str, password: str) -> Optional[User]:
    user = get_user_by_username(db, username)
    if not user or not verify_password(password, user.hashed_password):
        return None
    return user


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db),
) -> User:
    token = credentials.credentials
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )

    try:
        payload = jwt.decode(token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm])
        username: str | None = payload.get("sub")
        if username is None:
            raise credentials_exception
    except JWTError:
        raise credentials_exception

    user = get_user_by_username(db, username)
    if not user:
        raise credentials_exception
    return user


def require_active_user_session(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> UserSession:
    active_session = get_active_user_session(db, current_user)
    if not active_session:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired due to inactivity. Please sign in again.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    active_session.last_activity_at = datetime.utcnow()
    db.add(active_session)
    db.commit()
    db.refresh(active_session)
    return active_session
