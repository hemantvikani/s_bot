from datetime import datetime
import json
import logging
import secrets
import time
import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from openai import APIConnectionError, APITimeoutError
from sqlalchemy.orm import Session

from app.core.auth import get_current_user, get_db, require_active_user_session
from app.core.dependencies import get_app_settings, get_rag_service, get_vector_store
from app.config.settings import Settings
from app.models.schemas import (
    ChatRequest,
    ChatResponse,
    ConfigResponse,
    FeedbackRequest,
    IncidentSubmissionRequest,
    IncidentSubmissionResponse,
)
from app.models.user import (
    AgentWorkflowEvent,
    ChatFeedback,
    ChatHit,
    IncidentCase,
    User,
    UserSession,
)
from app.services.chroma_vector_store import ChromaVectorStore
from app.services.rag_service import RAGService

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["chat"])


@router.post("/chat", response_model=ChatResponse)
def chat(
    request: ChatRequest,
    rag_service: RAGService = Depends(get_rag_service),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    active_session: UserSession = Depends(require_active_user_session),
) -> ChatResponse:
    try:
        print("DEBUG: /api/chat hit with query:", request.query)
    except Exception:
        print("DEBUG: /api/chat hit")

    logger.info(f"🔔 Chat request received: {request.query}")
    started_at = time.perf_counter()
    try:
        response = rag_service.answer_query(request.query.strip())
    except (APITimeoutError, APIConnectionError) as exc:
        logger.error("LLM gateway unavailable: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The LLM service is unavailable. Check LLM_BASE_URL and network/VPN access.",
        ) from exc

    workflow_id = str(uuid.uuid4())
    chat_hit = ChatHit(
        session_id=active_session.id,
        user_username=current_user.username,
        query=request.query.strip(),
        answered=response.answered,
        confidence=response.confidence,
    )
    db.add(chat_hit)
    db.add(
        AgentWorkflowEvent(
            workflow_id=workflow_id,
            session_id=active_session.id,
            event_type="action_selected",
            next_action=response.next_action,
            outcome="completed",
            duration_ms=round((time.perf_counter() - started_at) * 1000),
        )
    )
    db.commit()

    logger.info(f"💬 Response: answered={response.answered}, confidence={response.confidence}")
    response.workflow_id = workflow_id
    return response


@router.post("/chat/feedback")
def submit_feedback(
    request: FeedbackRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    active_session: UserSession = Depends(require_active_user_session),
) -> dict[str, bool]:
    feedback = ChatFeedback(
        session_id=active_session.id,
        user_username=current_user.username,
        is_positive=request.is_positive,
        comment=request.comment,
    )
    db.add(feedback)
    db.commit()

    return {"success": True}


@router.post("/chat/incident", response_model=IncidentSubmissionResponse)
def submit_incident(
    request: IncidentSubmissionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    active_session: UserSession = Depends(require_active_user_session),
) -> IncidentSubmissionResponse:
    try:
        payload = request.values.as_dict() if hasattr(request.values, "as_dict") else request.values.model_dump(by_alias=True)
    except Exception:
        payload = dict(request.values)

    incident_id = f"INC-{datetime.utcnow().strftime('%Y%m%d%H%M%S')}-{secrets.token_hex(3).upper()}"
    summary = (
        request.user_query
        or payload.get("Description")
        or payload.get("Detailed_Decription")
        or "User submitted an incident request."
    )
    service_name = payload.get("Service_Type") or payload.get("service_name") or "Unknown"

    incident_record = IncidentCase(
        incident_id=incident_id,
        session_id=active_session.id,
        user_username=current_user.username,
        user_query=request.user_query or summary,
        summary=summary,
        service_name=str(service_name),
        form_data=json.dumps(payload, ensure_ascii=False),
        status="Submitted",
    )
    db.add(incident_record)
    db.commit()
    db.refresh(incident_record)

    logger.info(
        "Incident captured for user=%s session=%s service=%s summary=%s incident_id=%s",
        current_user.username,
        active_session.id,
        service_name,
        summary,
        incident_id,
    )
    return IncidentSubmissionResponse(
        success=True,
        message=f"Incident submitted successfully. Your incident ID is {incident_id}.",
        incident_id=incident_id,
    )


@router.get("/config", response_model=ConfigResponse)
def get_config(settings: Settings = Depends(get_app_settings)) -> ConfigResponse:
    return ConfigResponse(
        app_name=settings.app_name,
        agent_observability_enabled=settings.agent_observability_enabled,
    )
