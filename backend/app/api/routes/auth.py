import json
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, status, Header, Request
from sqlalchemy.orm import Session

from app.core.auth import (
    authenticate_user,
    create_access_token,
    get_current_user,
    get_db,
    get_password_hash,
    get_user_by_username,
    get_active_user_session,
    require_active_user_session,
)
from jose import jwt
from app.core.auth import settings
from app.models.schemas import (
    FeedbackRequest,
    LoginRequest,
    RegisterRequest,
    StatsResponse,
    TokenResponse,
    UserResponse,
    ChangePasswordRequest,
    ChangePasswordResponse,
    AdminSetPasswordRequest,
)
from app.models.user import ChatHit, ChatFeedback, User, UserSession
from sqlalchemy import case, func

router = APIRouter(prefix="/api", tags=["auth"])


async def _parse_request_payload(request_obj: Request, field_name: str) -> dict:
    raw_body = await request_obj.body()

    if raw_body is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Missing JSON body for {field_name}.")

    try:
        payload = json.loads(raw_body.decode("utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError, AttributeError):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Malformed JSON body for {field_name}. Send a normal JSON object, not a double-stringified payload.",
        )

    if isinstance(payload, str):
        try:
            payload = json.loads(payload)
        except json.JSONDecodeError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Malformed JSON body for {field_name}. Send a normal JSON object, not a double-stringified payload.",
            )

    if not isinstance(payload, dict):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Malformed JSON body for {field_name}. Send a normal JSON object.",
        )

    return payload


@router.post("/admin/users", response_model=UserResponse)
async def admin_create_user(request_obj: Request, admin_key: str | None = Header(None, alias="X-Admin-Key"), db: Session = Depends(get_db)) -> UserResponse:
    try:
        payload = await _parse_request_payload(request_obj, "user creation")
        request = RegisterRequest.parse_obj(payload)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    # Admin-protected user creation. Allow either X-Admin-Key or a logged-in admin user (JWT with is_admin=True).
    allowed = False
    if admin_key is not None and admin_key == settings.admin_api_key and settings.admin_api_key:
        allowed = True
    else:
        # Try Authorization header
        auth_header = request_obj.headers.get("authorization")
        if auth_header and auth_header.lower().startswith("bearer "):
            token = auth_header.split(" ", 1)[1]
            try:
                payload = jwt.decode(token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm])
                token_username: str | None = payload.get("sub")
                if token_username:
                    token_user = get_user_by_username(db, token_username)
                    if token_user and getattr(token_user, "is_admin", False):
                        allowed = True
            except Exception:
                allowed = False

    if not allowed:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing or invalid admin credentials")

    if get_user_by_username(db, request.username):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Username already registered")

    if db.query(User).filter(User.email == request.email).first():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Email already registered")

    try:
        hashed_password = get_password_hash(request.password)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    user = User(
        email=request.email,
        full_name=request.full_name,
        date_of_birth=request.date_of_birth,
        username=request.username,
        hashed_password=hashed_password,
        must_change_password=True,
        is_admin=bool(request.is_admin),
    )

    db.add(user)
    db.commit()
    db.refresh(user)

    return UserResponse(
        username=user.username,
        email=user.email,
        full_name=user.full_name,
        date_of_birth=user.date_of_birth.isoformat(),
        is_admin=user.is_admin,
    )


@router.post("/auth/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def register(request: RegisterRequest, db: Session = Depends(get_db)) -> UserResponse:
    # Public registration disabled; only admin may create users
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Registration is disabled. Contact your administrator.")



@router.post("/auth/login", response_model=TokenResponse)
def login(request: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    try:
        user = authenticate_user(db, request.username, request.password)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )

    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    access_token = create_access_token({"sub": user.username})
    user_session = UserSession(user_username=user.username)
    db.add(user_session)
    db.commit()
    db.refresh(user_session)

    return TokenResponse(
        access_token=access_token,
        token_type="bearer",
        session_id=user_session.id,
        must_change_password=user.must_change_password,
        is_admin=user.is_admin,
    )



@router.post("/auth/change-password", response_model=ChangePasswordResponse)
def change_password(new: ChangePasswordRequest, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> ChangePasswordResponse:
    # Reuse ResetPasswordRequest schema's validation for new_password field
    try:
        current_user.hashed_password = get_password_hash(new.new_password)
        current_user.must_change_password = False
        db.add(current_user)
        db.commit()
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    return ChangePasswordResponse(success=True, message="Password changed successfully.")


@router.post("/admin/users/{username}/password", response_model=ChangePasswordResponse)
async def admin_set_user_password(username: str, request_obj: Request, admin_key: str | None = Header(None, alias="X-Admin-Key"), db: Session = Depends(get_db)) -> ChangePasswordResponse:
    try:
        payload = await _parse_request_payload(request_obj, "password update")
        request = AdminSetPasswordRequest.parse_obj(payload)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    # Admin-only password set for a user. Allow either X-Admin-Key or a logged-in admin user (JWT with is_admin=True).
    allowed = False
    if admin_key is not None and admin_key == settings.admin_api_key and settings.admin_api_key:
        allowed = True
    else:
        auth_header = request_obj.headers.get("authorization")
        if auth_header and auth_header.lower().startswith("bearer "):
            token = auth_header.split(" ", 1)[1]
            try:
                payload = jwt.decode(token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm])
                token_username: str | None = payload.get("sub")
                if token_username:
                    token_user = get_user_by_username(db, token_username)
                    if token_user and getattr(token_user, "is_admin", False):
                        allowed = True
            except Exception:
                allowed = False

    if not allowed:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing or invalid admin credentials")

    user = get_user_by_username(db, username)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    try:
        user.hashed_password = get_password_hash(request.new_password)
        user.must_change_password = bool(request.must_change_password)
        if request.is_admin is not None:
            user.is_admin = bool(request.is_admin)
        db.add(user)
        db.commit()
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    return ChangePasswordResponse(success=True, message="Password updated by admin.")


@router.post("/auth/logout")
def logout(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, bool]:
    session = get_active_user_session(db, current_user)
    if session:
        session.ended_at = datetime.utcnow()
        db.add(session)
        db.commit()

    return {"success": True}


@router.get("/auth/stats", response_model=StatsResponse)
def stats(
    db: Session = Depends(get_db),
    active_session: UserSession = Depends(require_active_user_session),
) -> StatsResponse:
    active_sessions = db.query(UserSession).filter(UserSession.ended_at.is_(None)).count()
    ended_sessions = db.query(UserSession).filter(UserSession.ended_at.is_not(None)).count()

    bot_hits = (
        db.query(User.username, func.count(ChatHit.id))
        .join(ChatHit, ChatHit.user_username == User.username)
        .group_by(User.username)
        .all()
    )
    bot_hits_by_user = [
        {
            "username": username,
            "hits": hits,
        }
        for username, hits in bot_hits
    ]

    feedback_counts = db.query(
        func.sum(case((ChatFeedback.is_positive == True, 1), else_=0)),
        func.sum(case((ChatFeedback.is_positive == False, 1), else_=0)),
    ).one()
    positive_feedback = feedback_counts[0] or 0
    negative_feedback = feedback_counts[1] or 0

    return StatsResponse(
        active_sessions=active_sessions,
        ended_sessions=ended_sessions,
        bot_hits_by_user=bot_hits_by_user,
        positive_feedback=positive_feedback,
        negative_feedback=negative_feedback,
    )


@router.get("/auth/me", response_model=UserResponse)
def read_current_user(
    current_user: User = Depends(get_current_user),
    active_session: UserSession = Depends(require_active_user_session),
) -> UserResponse:
    return UserResponse(
        username=current_user.username,
        email=current_user.email,
        full_name=current_user.full_name,
        date_of_birth=current_user.date_of_birth.isoformat(),
        is_admin=current_user.is_admin,
    )
