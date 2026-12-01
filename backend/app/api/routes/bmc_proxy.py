import json
import hmac
import logging
import re
import secrets
import subprocess
import time
from typing import Any
from urllib.parse import quote

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from jose import JWTError, jwt
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.config.settings import get_settings
from app.core.auth import get_active_user_session, get_db, get_user_by_username, settings as auth_settings
from app.models.user import AgentWorkflowEvent

router = APIRouter(prefix="/api", tags=["bmc"])
logger = logging.getLogger(__name__)
MOCK_BMC_TOKEN = "mock-bmc-authenticated"


def _normalize_bmc_incident_values(values: dict[str, Any]) -> dict[str, Any]:
    normalized = dict(values)
    normalized.pop("PNB_RelatedDetailRefNo", None)
    for field_name in (
        "Assigned Support Company",
        "Assigned Support Organization",
        "Assigned Group",
    ):
        normalized.pop(field_name, None)

    issue_related_detail = normalized.get("PNB_IssueRelatedDetail")
    if issue_related_detail is None or str(issue_related_detail).strip() == "":
        normalized["PNB_IssueRelatedDetail"] = "Others"
    return normalized


def _validate_user_entered_incident_details(values: dict[str, Any]) -> None:
    for field_name in ("Description", "Detailed_Decription"):
        value = values.get(field_name)
        if not isinstance(value, str) or not value.strip():
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"{field_name} must be entered by the user before submitting the incident.",
            )

    contact_number = values.get("PNB_AffectedEndUserContactNumber")
    if (
        contact_number is not None
        and str(contact_number).strip()
        and not re.fullmatch(r"[0-9]{10}", str(contact_number).strip())
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Contact number must contain exactly 10 digits.",
        )


def _get_workflow_session_id(
    db: Session,
    app_token: str | None,
    workflow_id: str | None,
) -> int | None:
    if not app_token and not workflow_id:
        return None
    if not app_token or not workflow_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Both workflow ID and application session token are required for workflow tracking.",
        )

    try:
        claims = jwt.decode(
            app_token,
            auth_settings.jwt_secret_key,
            algorithms=[auth_settings.jwt_algorithm],
        )
    except JWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid application session token.",
        ) from exc

    username = claims.get("sub")
    user = get_user_by_username(db, username) if isinstance(username, str) else None
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid application session token.",
        )

    active_session = get_active_user_session(db, user)
    if active_session is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Application session expired. Sign in again.",
        )

    owns_workflow = (
        db.query(AgentWorkflowEvent.id)
        .filter(
            AgentWorkflowEvent.workflow_id == workflow_id,
            AgentWorkflowEvent.session_id == active_session.id,
            AgentWorkflowEvent.event_type == "action_selected",
        )
        .first()
    )
    if not owns_workflow:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Workflow not found for the current application session.",
        )
    confirmation = (
        db.query(AgentWorkflowEvent.id)
        .filter(
            AgentWorkflowEvent.workflow_id == workflow_id,
            AgentWorkflowEvent.session_id == active_session.id,
            AgentWorkflowEvent.event_type == "incident_submission_confirmed",
        )
        .first()
    )
    if not confirmation:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Confirm the reviewed incident details in the chat before submitting.",
        )
    return active_session.id


def _record_submission_outcome(
    db: Session,
    workflow_id: str | None,
    session_id: int | None,
    *,
    success: bool,
    incident_id: str | None = None,
    duration_ms: int | None = None,
) -> None:
    if workflow_id is None or session_id is None:
        return
    try:
        db.add(
            AgentWorkflowEvent(
                workflow_id=workflow_id,
                session_id=session_id,
                event_type=(
                    "incident_submission_succeeded"
                    if success
                    else "incident_submission_failed"
                ),
                outcome="submitted" if success else "failed",
                duration_ms=duration_ms,
                incident_id=incident_id,
            )
        )
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        logger.exception(
            "Unable to persist incident submission observability for workflow_id=%s",
            workflow_id,
        )


def _extract_http_status(headers_block: str) -> int:
    matches = re.findall(r"HTTP/\S+\s+(\d{3})", headers_block)
    return int(matches[-1]) if matches else 0


def _upstream_error_status(curl_exit_code: int, http_status: int) -> int:
    if curl_exit_code == 28 and http_status < 400:
        return status.HTTP_504_GATEWAY_TIMEOUT
    if curl_exit_code != 0 and http_status < 400:
        return status.HTTP_502_BAD_GATEWAY
    return http_status


def _upstream_error_detail(
    curl_exit_code: int,
    http_status: int,
    payload: Any,
    response_text: str,
) -> str:
    if curl_exit_code == 28 and http_status < 400:
        return "BMC request timed out. Check connectivity to the BMC service and try again."
    if curl_exit_code != 0 and http_status < 400:
        return "Unable to connect to the BMC service. Check connectivity and try again."
    return _extract_bmc_error_detail(payload, response_text)


def _run_curl_request(
    method: str,
    path: str,
    *,
    json_body: dict[str, Any] | None = None,
    form_data: dict[str, str] | None = None,
    token: str | None = None,
) -> tuple[int, dict[str, Any] | None, str, str]:
    settings = get_settings()
    safe_url_chars = "/?:&=()%[]"
    encoded_path = quote(path, safe=safe_url_chars)
    command = [
        "curl",
        "-sS",
        "-k",
        "-D",
        "-",
        "-o",
        "-",
        "-w",
        "\n__HTTP_STATUS__:%{http_code}",
        "--max-time",
        str(int(settings.bmc_timeout_seconds)),
        "--resolve",
        f"{settings.bmc_host}:443:{settings.bmc_resolve_ip}",
        f"https://{settings.bmc_host}{encoded_path}",
    ]

    if method.upper() == "POST":
        command.append("-X")
        command.append("POST")

    if json_body is not None:
        command.extend(["-H", "Content-Type: application/json"])
        command.extend(["-H", "Accept: application/json"])
        if token:
            normalized_token = token.strip()
            if normalized_token.startswith("AR-JWT="):
                normalized_token = normalized_token.split("=", 1)[1]
            command.extend(["-H", f"Authorization: AR-JWT {normalized_token}"])
            command.extend(["-H", f"Cookie: AR-JWT={normalized_token}"])
        command.extend(["--data", json.dumps(json_body)])
    elif form_data is not None:
        command.extend(["-H", "Content-Type: application/x-www-form-urlencoded"])
        # The BMC login endpoint rejects JSON Accept negotiation; keep it aligned
        # with the working curl command that uses form-urlencoded credentials.
        for key, value in form_data.items():
            command.extend(["--data-urlencode", f"{key}={value}"])

    completed = subprocess.run(command, capture_output=True, text=True)
    raw_output = completed.stdout.strip()

    headers_block = ""
    body = raw_output
    status_code = 0

    if "__HTTP_STATUS__:" in raw_output:
        parts = raw_output.rsplit("__HTTP_STATUS__:", 1)
        body = parts[0].strip()
        status_code = int(parts[1].strip() or "0")

    if body and "\r\n\r\n" in body:
        header_and_body = body.split("\r\n\r\n", 1)
        if len(header_and_body) == 2:
            headers_block = header_and_body[0]
            body = header_and_body[1].strip()
    elif body and "\n\n" in body:
        header_and_body = body.split("\n\n", 1)
        if len(header_and_body) == 2:
            headers_block = header_and_body[0]
            body = header_and_body[1].strip()

    try:
        parsed = json.loads(body) if body else None
    except json.JSONDecodeError:
        parsed = None

    return completed.returncode, parsed, body, headers_block


def _extract_token_from_response(payload: dict[str, Any] | None, response_text: str, headers_block: str) -> str | None:
    if isinstance(payload, dict):
        for key in ("token", "access_token", "jwt", "AR_JWT", "authorization_token"):
            value = payload.get(key)
            if isinstance(value, str) and value.strip():
                return value.strip()

        nested = payload.get("data")
        if isinstance(nested, dict):
            for key in ("token", "access_token", "jwt", "AR_JWT"):
                value = nested.get(key)
                if isinstance(value, str) and value.strip():
                    return value.strip()

    for header_line in headers_block.splitlines():
        if "set-cookie" in header_line.lower() or "Set-Cookie" in header_line:
            cookie_match = re.search(r"AR-JWT=([^;]+)", header_line)
            if cookie_match:
                return cookie_match.group(1)

    cleaned = response_text.strip()
    if cleaned.startswith("eyJ"):
        return cleaned

    return None


def _extract_incident_number(payload: dict[str, Any] | None, response_text: str) -> str | None:
    if isinstance(payload, dict):
        values = payload.get("values")
        if isinstance(values, dict):
            incident = values.get("Incident Number") or values.get("incident_number")
            if isinstance(incident, str) and incident.strip():
                return incident.strip()

    match = re.search(r'"Incident Number"\s*:\s*"([^"]+)"', response_text)
    if match:
        return match.group(1)

    return None


def _extract_bmc_error_detail(payload: Any, fallback_text: str) -> str:
    if isinstance(payload, list):
        details = []
        for item in payload:
            detail = _extract_bmc_error_detail(item, "")
            if detail:
                details.append(detail)
        if details:
            return " ".join(details)

    if isinstance(payload, dict):
        for key in ("messageText", "message", "detail", "error"):
            value = payload.get(key)
            if isinstance(value, str) and value.strip():
                return value.strip()

        message_text = payload.get("messageText")
        if isinstance(message_text, str) and message_text.strip():
            return message_text.strip()

        appended_text = payload.get("messageAppendedText")
        if isinstance(appended_text, str) and appended_text.strip():
            return appended_text.strip()

        nested = payload.get("data")
        if nested is not None:
            nested_detail = _extract_bmc_error_detail(nested, "")
            if nested_detail:
                return nested_detail

    if isinstance(fallback_text, str) and fallback_text.strip():
        return fallback_text.strip()

    return "Unable to submit incident."


@router.post("/bmc/login")
async def bmc_login(request: Request) -> dict[str, str]:
    try:
        payload = await request.json()
    except Exception as exc:  # pragma: no cover - defensive
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Request body must be valid JSON.") from exc

    if not isinstance(payload, dict):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Request body must be a JSON object.")

    username = str(payload.get("username", "")).strip()
    password = str(payload.get("password", "")).strip()
    if not username or not password:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Username and password are required.")

    settings = get_settings()
    if settings.bmc_mock_mode:
        allowed_credentials = (
            (settings.bmc_mock_username_1, settings.bmc_mock_password_1),
            (settings.bmc_mock_username_2, settings.bmc_mock_password_2),
        )
        configured_credentials = [
            (allowed_username, allowed_password)
            for allowed_username, allowed_password in allowed_credentials
            if allowed_username and allowed_password
        ]
        if not configured_credentials:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Mock BMC credentials are not configured.",
            )
        if not any(
            hmac.compare_digest(username, allowed_username)
            and hmac.compare_digest(password, allowed_password)
            for allowed_username, allowed_password in configured_credentials
        ):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Incorrect username or password",
            )
        return {
            "token": MOCK_BMC_TOKEN,
            "message": "Mock authentication successful. No BMC account was checked.",
        }

    curl_exit_code, parsed, text, headers_block = _run_curl_request(
        "POST",
        get_settings().bmc_login_path,
        form_data={"username": username, "password": password},
    )

    http_status = _extract_http_status(headers_block)

    print("[BMC_LOGIN_DEBUG] curl_exit_code=", curl_exit_code)
    print("[BMC_LOGIN_DEBUG] http_status=", http_status)
    print("[BMC_LOGIN_DEBUG] headers=", headers_block)
    print("[BMC_LOGIN_DEBUG] response_body=", text)
    print("[BMC_LOGIN_DEBUG] parsed_payload=", parsed)

    if http_status >= 400 or curl_exit_code != 0:
        error_status = _upstream_error_status(curl_exit_code, http_status)
        detail = _upstream_error_detail(curl_exit_code, http_status, parsed, text)
        raise HTTPException(
            status_code=error_status or status.HTTP_401_UNAUTHORIZED,
            detail=detail,
        )

    token = _extract_token_from_response(parsed, text, headers_block)
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Incorrect username or password")

    return {"token": token, "message": "Authenticated successfully."}


@router.post("/bmc/incident")
async def bmc_create_incident(
    request: Request,
    authorization: str | None = Header(default=None, alias="Authorization"),
    x_spsd_token: str | None = Header(default=None, alias="X-SPSD-Token"),
    x_workflow_id: str | None = Header(default=None, alias="X-Workflow-ID"),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    workflow_session_id = _get_workflow_session_id(
        db,
        x_spsd_token,
        x_workflow_id,
    )
    submission_started = time.perf_counter()
    mock_mode = get_settings().bmc_mock_mode
    token = authorization.replace("Bearer ", "", 1).strip() if authorization else ""
    if not mock_mode:
        if not authorization or not token:
            _record_submission_outcome(
                db,
                x_workflow_id,
                workflow_session_id,
                success=False,
                duration_ms=round((time.perf_counter() - submission_started) * 1000),
            )
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing BMC authentication token.")

    try:
        payload = await request.json()
    except Exception as exc:  # pragma: no cover - defensive
        _record_submission_outcome(
            db,
            x_workflow_id,
            workflow_session_id,
            success=False,
            duration_ms=round((time.perf_counter() - submission_started) * 1000),
        )
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Request body must be valid JSON.") from exc

    if not isinstance(payload, dict):
        _record_submission_outcome(
            db,
            x_workflow_id,
            workflow_session_id,
            success=False,
            duration_ms=round((time.perf_counter() - submission_started) * 1000),
        )
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Request body must be a JSON object.")

    values = payload.get("values")
    if not isinstance(values, dict):
        _record_submission_outcome(
            db,
            x_workflow_id,
            workflow_session_id,
            success=False,
            duration_ms=round((time.perf_counter() - submission_started) * 1000),
        )
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Request body must contain a values object.")

    try:
        _validate_user_entered_incident_details(values)
    except HTTPException:
        _record_submission_outcome(
            db,
            x_workflow_id,
            workflow_session_id,
            success=False,
            duration_ms=round((time.perf_counter() - submission_started) * 1000),
        )
        raise
    values = _normalize_bmc_incident_values(values)

    if mock_mode:
        incident_number = f"INC00000{secrets.randbelow(10_000_000):07d}"
        _record_submission_outcome(
            db,
            x_workflow_id,
            workflow_session_id,
            success=True,
            incident_id=incident_number,
            duration_ms=round((time.perf_counter() - submission_started) * 1000),
        )
        return {
            "success": True,
            "message": f"Mock incident submitted successfully. Test incident ID: {incident_number}.",
            "incident_id": incident_number,
        }

    curl_exit_code, parsed, text, headers_block = _run_curl_request(
        "POST",
        get_settings().bmc_incident_path,
        json_body={"values": values},
        token=token,
    )

    http_status = _extract_http_status(headers_block)

    print("[BMC_INCIDENT_DEBUG] curl_exit_code=", curl_exit_code)
    print("[BMC_INCIDENT_DEBUG] http_status=", http_status)
    print("[BMC_INCIDENT_DEBUG] headers=", headers_block)
    print("[BMC_INCIDENT_DEBUG] request_body=", json.dumps({"values": values}, default=str))
    print("[BMC_INCIDENT_DEBUG] response_body=", text)
    print("[BMC_INCIDENT_DEBUG] parsed_payload=", parsed)

    if http_status >= 400 or curl_exit_code != 0:
        _record_submission_outcome(
            db,
            x_workflow_id,
            workflow_session_id,
            success=False,
            duration_ms=round((time.perf_counter() - submission_started) * 1000),
        )
        error_status = _upstream_error_status(curl_exit_code, http_status)
        detail = _upstream_error_detail(curl_exit_code, http_status, parsed, text)
        raise HTTPException(
            status_code=error_status or status.HTTP_502_BAD_GATEWAY,
            detail=detail,
        )

    incident_number = _extract_incident_number(parsed, text)
    if not incident_number:
        _record_submission_outcome(
            db,
            x_workflow_id,
            workflow_session_id,
            success=False,
            duration_ms=round((time.perf_counter() - submission_started) * 1000),
        )
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Incident created but no incident number was returned.")

    _record_submission_outcome(
        db,
        x_workflow_id,
        workflow_session_id,
        success=True,
        incident_id=incident_number,
        duration_ms=round((time.perf_counter() - submission_started) * 1000),
    )
    return {
        "success": True,
        "message": f"Incident submitted successfully. Your incident ID is {incident_number}.",
        "incident_id": incident_number,
    }
