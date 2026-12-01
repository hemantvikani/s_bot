from datetime import date, datetime
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator, validator


def validate_password(value: str) -> str:
    if len(value) < 8:
        raise ValueError("Password must be at least 8 characters long.")
    if not any(char.isalpha() for char in value) or not any(char.isdigit() for char in value):
        raise ValueError(
            "Password must include both letters and numbers for strength."
        )
    return value


class ChatRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=4000)


class ChatResponse(BaseModel):
    answered: bool
    message: str
    next_action: Literal["answer", "clarify", "offer_incident"] = "clarify"
    workflow_id: str | None = None
    response: str | None = None
    matched_query: str | None = None
    confidence: float | None = None
    incident_suggestion: str | None = None
    requires_incident: bool = False

    @model_validator(mode="after")
    def set_next_action(self) -> "ChatResponse":
        if self.requires_incident:
            self.next_action = "offer_incident"
        elif self.answered:
            self.next_action = "answer"
        else:
            self.next_action = "clarify"
        return self


class IngestResponse(BaseModel):
    success: bool
    message: str
    documents_ingested: int


class IngestStatusResponse(BaseModel):
    collection_name: str
    document_count: int
    last_ingest_time: str | None
    csv_path: str


class HealthResponse(BaseModel):
    status: str
    embedding_model_ready: bool
    chroma_connected: bool
    document_count: int


class ConfigResponse(BaseModel):
    app_name: str
    agent_observability_enabled: bool = False


class InsightRow(BaseModel):
    month: str
    total_users: int
    active_users: int
    query_hits: int
    correct_output: int
    feedback_captured: int
    incidents_raised: int


class InsightsResponse(BaseModel):
    rows: list[InsightRow]


class AgentWorkflowEventRequest(BaseModel):
    workflow_id: str = Field(..., min_length=1, max_length=36)
    event_type: Literal[
        "incident_bmc_auth_succeeded",
        "incident_bmc_auth_failed",
        "incident_offer_accepted",
        "incident_offer_declined",
        "incident_details_reviewed",
        "incident_submission_confirmed",
    ]
    outcome: Literal[
        "authenticated",
        "authentication_failed",
        "reviewed",
        "confirmed",
    ] | None = None
    duration_ms: int | None = Field(default=None, ge=0, le=86_400_000)


class AgentWorkflowEventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    workflow_id: str
    session_id: int
    event_type: str
    next_action: str | None = None
    outcome: str | None = None
    duration_ms: int | None = None
    incident_id: str | None = None
    created_at: datetime


class AgentObservabilityResponse(BaseModel):
    period_days: int
    total_queries: int
    answers: int
    clarifications: int
    incident_offers: int
    incidents_accepted: int
    details_reviewed: int
    submissions_confirmed: int
    submissions_succeeded: int
    submissions_failed: int
    recent_events: list[AgentWorkflowEventResponse]


class LoginRequest(BaseModel):
    username: str = Field(..., min_length=1, max_length=64)
    password: str = Field(..., min_length=1)


class RegisterRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=255)
    full_name: str = Field(..., min_length=1, max_length=255)
    date_of_birth: date = Field(...)
    username: str = Field(..., min_length=1, max_length=64)
    password: str = Field(..., min_length=8)
    is_admin: bool = False

    _validate_password = validator("password", allow_reuse=True)(validate_password)


class ForgotPasswordRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=255)


class ForgotPasswordResponse(BaseModel):
    message: str
    debug_otp: str | None = None


class ResetPasswordRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=255)
    otp: str = Field(..., min_length=4, max_length=8)
    new_password: str = Field(..., min_length=8)

    _validate_password = validator("new_password", allow_reuse=True)(validate_password)


class ResetPasswordResponse(BaseModel):
    success: bool
    message: str | None = None


class ChangePasswordRequest(BaseModel):
    new_password: str = Field(..., min_length=8)

    _validate_password = validator("new_password", allow_reuse=True)(validate_password)


class ChangePasswordResponse(BaseModel):
    success: bool
    message: str | None = None


class AdminSetPasswordRequest(BaseModel):
    new_password: str = Field(..., min_length=8)
    must_change_password: bool | None = False
    is_admin: bool | None = None

    _validate_password = validator("new_password", allow_reuse=True)(validate_password)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str
    session_id: int | None = None
    must_change_password: bool | None = False
    is_admin: bool | None = False


class UserResponse(BaseModel):
    username: str
    email: str
    full_name: str
    date_of_birth: str
    is_admin: bool | None = False


class FeedbackRequest(BaseModel):
    is_positive: bool
    comment: str | None = None


class IncidentSubmissionValues(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    First_Name: str | None = Field(default=None, min_length=1, max_length=255)
    Last_Name: str | None = Field(default=None, min_length=1, max_length=255)
    Login_ID: str | None = Field(default=None, min_length=1, max_length=255)
    PNB_AffectedEndUserContactName: str | None = Field(default=None, min_length=1, max_length=255)
    PNB_AffectedEndUserContactNumber: str | None = Field(default=None, min_length=1, max_length=255)
    PNB_IssueRelatedDetail: str = Field(default="Others", min_length=1, max_length=255)
    Description: str = Field(..., min_length=1, max_length=4000)
    Detailed_Decription: str = Field(..., min_length=1, max_length=4000)
    Impact: str = Field(default="2000", min_length=1, max_length=2000)
    Urgency: str = Field(default="2000", min_length=1, max_length=2000)
    Status: str = Field(default="Assigned", min_length=1, max_length=255)
    Reported_Source: str = Field(default="Other", alias="Reported Source")
    Service_Type: str = Field(default="1", min_length=1, max_length=255)
    Assigned_Support_Company: str = Field(default="Punjab National Bank", alias="Assigned Support Company")
    Assigned_Support_Organization: str = Field(default="HO_BMC ITSM", alias="Assigned Support Organization")
    Assigned_Group: str = Field(default="REMEDY SUPPORT TEAM", alias="Assigned Group")
    z1D_Action: str = Field(default="CREATE", alias="z1D_Action")
    Flag_Create_Request: str = Field(default="No", alias="Flag_Create_Request")

    def __getitem__(self, key):
        if hasattr(self, key):
            return getattr(self, key)
        return self.model_dump(by_alias=True).get(key)

    def get(self, key, default=None):
        try:
            return self[key]
        except KeyError:
            return default

    def as_dict(self):
        return self.model_dump(by_alias=True)

    @model_validator(mode="after")
    def validate_human_entered_issue_details(self) -> "IncidentSubmissionValues":
        for field_name in ("Description", "Detailed_Decription"):
            value = getattr(self, field_name)
            if not value.strip():
                raise ValueError(f"{field_name} must be provided by the user.")
            setattr(self, field_name, value.strip())
        return self


class IncidentSubmissionRequest(BaseModel):
    user_query: str | None = Field(default=None, max_length=4000)
    values: IncidentSubmissionValues = Field(default_factory=IncidentSubmissionValues)


class IncidentSubmissionResponse(BaseModel):
    success: bool
    message: str
    incident_id: str | None = None


class BotHitCount(BaseModel):
    username: str
    hits: int


class StatsResponse(BaseModel):
    active_sessions: int
    ended_sessions: int
    bot_hits_by_user: list[BotHitCount]
    positive_feedback: int
    negative_feedback: int
