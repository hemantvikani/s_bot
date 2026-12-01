import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from app.api.routes.agent_observability import _require_admin
from app.api.routes.bmc_proxy import _record_submission_outcome
from app.api.routes.chat import get_config
from app.config.settings import Settings
from app.models.schemas import AgentWorkflowEventRequest, ChatResponse


@pytest.mark.parametrize(("env_value", "expected"), [("false", False), ("true", True)])
def test_agent_observability_feature_flag_is_exposed_in_app_config(
    monkeypatch, env_value, expected
) -> None:
    monkeypatch.setenv("AGENT_OBSERVABILITY_ENABLED", env_value)

    response = get_config(Settings(_env_file=None))

    assert response.agent_observability_enabled is expected


def test_chat_response_derives_bounded_next_action() -> None:
    assert ChatResponse(answered=True, message="Answer").next_action == "answer"
    assert ChatResponse(answered=False, message="Clarify").next_action == "clarify"
    assert ChatResponse(
        answered=False,
        message="Escalate",
        requires_incident=True,
    ).next_action == "offer_incident"


def test_workflow_event_ingestion_only_accepts_user_interaction_events() -> None:
    event = AgentWorkflowEventRequest(
        workflow_id="f8f46bf0-93d9-4910-9437-8052b3c1a30c",
        event_type="incident_submission_confirmed",
    )
    assert event.event_type == "incident_submission_confirmed"

    with pytest.raises(ValidationError):
        AgentWorkflowEventRequest(
            workflow_id="f8f46bf0-93d9-4910-9437-8052b3c1a30c",
            event_type="incident_submission_succeeded",
        )


def test_observability_requires_admin_user() -> None:
    class User:
        is_admin = False

    with pytest.raises(HTTPException) as error:
        _require_admin(User())

    assert error.value.status_code == 403

    User.is_admin = True
    _require_admin(User())


def test_bmc_submission_outcome_is_recorded_without_incident_contents() -> None:
    class Session:
        def __init__(self) -> None:
            self.events = []
            self.committed = False

        def add(self, event) -> None:
            self.events.append(event)

        def commit(self) -> None:
            self.committed = True

    db = Session()
    _record_submission_outcome(
        db,
        "f8f46bf0-93d9-4910-9437-8052b3c1a30c",
        12,
        success=True,
        incident_id="INC-123",
    )

    assert db.committed is True
    assert len(db.events) == 1
    assert db.events[0].event_type == "incident_submission_succeeded"
    assert db.events[0].incident_id == "INC-123"
    assert not hasattr(db.events[0], "form_data")
