import asyncio
import json
import re
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from starlette.requests import Request

from app.api.routes.bmc_proxy import (
    MOCK_BMC_TOKEN,
    _extract_http_status,
    _normalize_bmc_incident_values,
    _upstream_error_detail,
    _upstream_error_status,
    _validate_user_entered_incident_details,
    bmc_create_incident,
    bmc_login,
)


def test_normalize_incident_values_uses_default_issue_related_detail():
    payload = {
        "First_Name": "Test",
        "Login_ID": "user123",
        "PNB_IssueRelatedDetail": "",
    }

    result = _normalize_bmc_incident_values(payload)

    assert result["PNB_IssueRelatedDetail"] == "Others"


def test_normalize_incident_values_keeps_existing_issue_related_detail_when_present():
    payload = {
        "First_Name": "Test",
        "Login_ID": "user123",
        "PNB_IssueRelatedDetail": "Service Request",
    }

    result = _normalize_bmc_incident_values(payload)

    assert result["PNB_IssueRelatedDetail"] == "Service Request"


def test_normalize_incident_values_omits_assignment_fields():
    payload = {
        "Assigned Support Company": "Punjab National Bank",
        "Assigned Support Organization": "HO_BMC ITSM",
        "Assigned Group": "REMEDY SUPPORT TEAM",
    }

    result = _normalize_bmc_incident_values(payload)

    assert "Assigned Support Company" not in result
    assert "Assigned Support Organization" not in result
    assert "Assigned Group" not in result


def test_normalize_incident_values_omits_related_detail_reference():
    payload = {
        "Description": "Issue summary",
        "PNB_RelatedDetailRefNo": "REF-123",
    }

    result = _normalize_bmc_incident_values(payload)

    assert "PNB_RelatedDetailRefNo" not in result
    assert payload["PNB_RelatedDetailRefNo"] == "REF-123"


def test_bmc_submission_requires_user_entered_issue_details():
    with pytest.raises(HTTPException) as error:
        _validate_user_entered_incident_details(
            {
                "Description": "   ",
                "Detailed_Decription": "Manually entered details",
            }
        )

    assert error.value.status_code == 422
    assert "Description" in error.value.detail


@pytest.mark.parametrize("contact_number", ["123456789", "12345678901", "12345abcde"])
def test_bmc_submission_rejects_invalid_contact_numbers(contact_number):
    with pytest.raises(HTTPException) as error:
        _validate_user_entered_incident_details(
            {
                "Description": "Issue summary",
                "Detailed_Decription": "Issue details",
                "PNB_AffectedEndUserContactNumber": contact_number,
            }
        )

    assert error.value.status_code == 422
    assert "exactly 10 digits" in error.value.detail


@pytest.mark.parametrize("contact_number", ["", None, "0123456789"])
def test_bmc_submission_accepts_empty_or_ten_digit_contact_numbers(contact_number):
    _validate_user_entered_incident_details(
        {
            "Description": "Issue summary",
            "Detailed_Decription": "Issue details",
            "PNB_AffectedEndUserContactNumber": contact_number,
        }
    )


def test_extract_http_status_uses_last_response_header_block():
    headers = (
        "HTTP/1.1 100 Continue\r\n\r\n"
        "HTTP/1.1 200 OK\r\nContent-Type: application/json"
    )

    assert _extract_http_status(headers) == 200


def test_curl_timeout_maps_to_gateway_timeout_with_clear_message():
    assert _upstream_error_status(28, 0) == 504
    assert _upstream_error_detail(28, 0, None, "") == (
        "BMC request timed out. Check connectivity to the BMC service and try again."
    )


def test_other_curl_connection_failure_maps_to_bad_gateway():
    assert _upstream_error_status(7, 0) == 502
    assert _upstream_error_detail(7, 0, None, "") == (
        "Unable to connect to the BMC service. Check connectivity and try again."
    )


def test_upstream_http_error_status_and_detail_are_preserved():
    payload = {"message": "Incorrect username or password"}

    assert _upstream_error_status(0, 401) == 401
    assert _upstream_error_detail(0, 401, payload, "") == (
        "Incorrect username or password"
    )


def _json_request(payload):
    body = json.dumps(payload).encode()

    async def receive():
        return {"type": "http.request", "body": body, "more_body": False}

    return Request(
        {"type": "http", "method": "POST", "headers": [], "receive": receive},
        receive,
    )


@pytest.mark.parametrize(
    ("username", "password"),
    [
        ("test-user-one", "TestPassword1@"),
        ("test-user-two", "TestPassword2@@"),
    ],
)
def test_mock_bmc_login_accepts_configured_credentials_without_calling_bmc(
    monkeypatch, username, password
):
    monkeypatch.setattr(
        "app.api.routes.bmc_proxy.get_settings",
        lambda: SimpleNamespace(
            bmc_mock_mode=True,
            bmc_mock_username_1="test-user-one",
            bmc_mock_password_1="TestPassword1@",
            bmc_mock_username_2="test-user-two",
            bmc_mock_password_2="TestPassword2@@",
        ),
    )
    monkeypatch.setattr(
        "app.api.routes.bmc_proxy._run_curl_request",
        lambda *args, **kwargs: pytest.fail("Mock login must not call BMC"),
    )

    result = asyncio.run(
        bmc_login(_json_request({"username": username, "password": password}))
    )

    assert result["token"] == MOCK_BMC_TOKEN
    assert "No BMC account was checked" in result["message"]


def test_mock_bmc_login_rejects_unconfigured_credentials(monkeypatch):
    monkeypatch.setattr(
        "app.api.routes.bmc_proxy.get_settings",
        lambda: SimpleNamespace(
            bmc_mock_mode=True,
            bmc_mock_username_1="test-user-one",
            bmc_mock_password_1="TestPassword1@",
            bmc_mock_username_2="test-user-two",
            bmc_mock_password_2="TestPassword2@@",
        ),
    )

    with pytest.raises(HTTPException) as error:
        asyncio.run(
            bmc_login(
                _json_request({"username": "wrong-user", "password": "wrong-password"})
            )
        )

    assert error.value.status_code == 401


def test_mock_bmc_incident_returns_test_id_without_calling_bmc(monkeypatch):
    monkeypatch.setattr(
        "app.api.routes.bmc_proxy.get_settings",
        lambda: SimpleNamespace(bmc_mock_mode=True),
    )
    monkeypatch.setattr(
        "app.api.routes.bmc_proxy._get_workflow_session_id",
        lambda *args: None,
    )
    monkeypatch.setattr(
        "app.api.routes.bmc_proxy._run_curl_request",
        lambda *args, **kwargs: pytest.fail("Mock incident creation must not call BMC"),
    )

    result = asyncio.run(
        bmc_create_incident(
            _json_request(
                {
                    "values": {
                        "Description": "Test issue",
                        "Detailed_Decription": "Mock incident submission",
                    }
                }
            ),
            authorization=f"Bearer {MOCK_BMC_TOKEN}",
            x_spsd_token=None,
            x_workflow_id=None,
            db=object(),
        )
    )

    assert result["success"] is True
    assert re.fullmatch(r"INC00000\d{7}", result["incident_id"])
    assert "Mock incident submitted" in result["message"]


def test_mock_bmc_incident_rejects_non_mock_token(monkeypatch):
    monkeypatch.setattr(
        "app.api.routes.bmc_proxy.get_settings",
        lambda: SimpleNamespace(bmc_mock_mode=True),
    )
    monkeypatch.setattr(
        "app.api.routes.bmc_proxy._get_workflow_session_id",
        lambda *args: None,
    )

    with pytest.raises(HTTPException) as error:
        asyncio.run(
            bmc_create_incident(
                _json_request(
                    {
                        "values": {
                            "Description": "Test issue",
                            "Detailed_Decription": "Mock incident submission",
                        }
                    }
                ),
                authorization="Bearer not-a-mock-token",
                x_spsd_token=None,
                x_workflow_id=None,
                db=object(),
            )
        )

    assert error.value.status_code == 401
