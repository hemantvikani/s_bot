from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.auth import get_current_user, get_db, require_active_user_session
from app.models.schemas import (
    AgentObservabilityResponse,
    AgentWorkflowEventRequest,
    AgentWorkflowEventResponse,
)
from app.models.user import AgentWorkflowEvent, User, UserSession

router = APIRouter(prefix="/api", tags=["agent-observability"])

PERIOD_DAYS = 30


def _require_admin(user: User) -> None:
    if not user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrator access is required.",
        )


@router.post(
    "/workflow-events",
    response_model=AgentWorkflowEventResponse,
    status_code=status.HTTP_201_CREATED,
)
def record_workflow_event(
    request: AgentWorkflowEventRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    active_session: UserSession = Depends(require_active_user_session),
) -> AgentWorkflowEvent:
    workflow_action = (
        db.query(AgentWorkflowEvent)
        .filter(
            AgentWorkflowEvent.workflow_id == request.workflow_id,
            AgentWorkflowEvent.session_id == active_session.id,
            AgentWorkflowEvent.event_type == "action_selected",
        )
        .first()
    )
    if not workflow_action:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Workflow not found for the current session.",
        )

    previous_events = (
        db.query(AgentWorkflowEvent.event_type)
        .filter(
            AgentWorkflowEvent.workflow_id == request.workflow_id,
            AgentWorkflowEvent.session_id == active_session.id,
        )
        .all()
    )
    event_types = {event_type for (event_type,) in previous_events}
    if request.event_type in {"incident_offer_accepted", "incident_offer_declined"}:
        if event_types.intersection({"incident_offer_accepted", "incident_offer_declined"}):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An incident offer decision has already been recorded for this workflow.",
            )
        if workflow_action.next_action not in {"answer", "offer_incident"}:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This workflow did not offer an incident.",
            )
    elif request.event_type.startswith("incident_bmc_auth_"):
        if "incident_offer_accepted" not in event_types:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Accept the incident offer before authenticating.",
            )
    elif request.event_type == "incident_details_reviewed":
        if "incident_offer_accepted" not in event_types:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Accept the incident offer before reviewing details.",
            )
    elif request.event_type == "incident_submission_confirmed":
        if "incident_details_reviewed" not in event_types:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Review incident details before confirming submission.",
            )

    event = AgentWorkflowEvent(
        workflow_id=request.workflow_id,
        session_id=active_session.id,
        event_type=request.event_type,
        outcome=request.outcome,
        duration_ms=request.duration_ms,
    )
    db.add(event)
    db.commit()
    db.refresh(event)
    return event


@router.get("/admin/agent-observability", response_model=AgentObservabilityResponse)
def get_agent_observability(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    active_session: UserSession = Depends(require_active_user_session),
) -> AgentObservabilityResponse:
    _require_admin(current_user)
    cutoff = datetime.utcnow() - timedelta(days=PERIOD_DAYS)
    period_events = db.query(AgentWorkflowEvent).filter(
        AgentWorkflowEvent.created_at >= cutoff
    )
    action_counts = (
        db.query(
            AgentWorkflowEvent.next_action,
            func.count(AgentWorkflowEvent.id),
        )
        .filter(
            AgentWorkflowEvent.created_at >= cutoff,
            AgentWorkflowEvent.event_type == "action_selected",
        )
        .group_by(AgentWorkflowEvent.next_action)
        .all()
    )
    actions = {action: count for action, count in action_counts}

    def count_event(event_type: str) -> int:
        return period_events.filter(AgentWorkflowEvent.event_type == event_type).count()

    recent_events = (
        period_events.order_by(AgentWorkflowEvent.created_at.desc())
        .limit(100)
        .all()
    )
    return AgentObservabilityResponse(
        period_days=PERIOD_DAYS,
        total_queries=sum(actions.values()),
        answers=actions.get("answer", 0),
        clarifications=actions.get("clarify", 0),
        incident_offers=actions.get("offer_incident", 0),
        incidents_accepted=count_event("incident_offer_accepted"),
        details_reviewed=count_event("incident_details_reviewed"),
        submissions_confirmed=count_event("incident_submission_confirmed"),
        submissions_succeeded=count_event("incident_submission_succeeded"),
        submissions_failed=count_event("incident_submission_failed"),
        recent_events=recent_events,
    )
