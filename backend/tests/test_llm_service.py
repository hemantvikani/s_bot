from types import SimpleNamespace
from unittest.mock import MagicMock

from app.config.settings import Settings
from app.services.llm_service import OpenAILLMService


def _set_classifications(service: OpenAILLMService, *labels: str) -> None:
    service._client = MagicMock()
    service._client.chat.completions.create.side_effect = [
        SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=label))]
        )
        for label in labels
    ]


def test_incident_detection_ignores_operational_terms_in_answer() -> None:
    service = OpenAILLMService(Settings(_env_file=None))
    _set_classifications(service, "GUIDANCE")

    assert not service.should_suggest_incident(
        "How To Delete A Corporate Customer ID",
        "Suspend the CIF using CUMMSUSP in the system.",
    )


def test_guidance_and_menu_questions_do_not_suggest_incidents() -> None:
    service = OpenAILLMService(Settings(_env_file=None))

    guidance_queries = [
        "How To Delete A Corporate Customer ID",
        "Which menu option should I use to suspend a CIF?",
        "How do I resolve an error while using HACMTD?",
        "Where is the customer maintenance menu?",
        "Explain the error shown while using HACMTD.",
    ]
    _set_classifications(service, *["GUIDANCE"] * len(guidance_queries))

    assert all(not service.should_suggest_incident(query) for query in guidance_queries)


def test_reported_operational_failures_suggest_incidents() -> None:
    service = OpenAILLMService(Settings(_env_file=None))

    failure_queries = [
        "The BMC API is not responding",
        "I cannot submit the transaction because the system is down",
        "The login page keeps failing",
        "We are receiving an error after submitting the request",
    ]
    _set_classifications(service, *["ACTION"] * len(failure_queries))

    assert all(service.should_suggest_incident(query) for query in failure_queries)


def test_explicit_incident_request_suggests_incident() -> None:
    service = OpenAILLMService(Settings(_env_file=None))
    _set_classifications(service, "ACTION")

    assert service.should_suggest_incident(
        "How to process this in the menu? Please raise an incident if needed."
    )


def test_direct_backend_action_requests_suggest_incident_without_answer() -> None:
    service = OpenAILLMService(Settings(_env_file=None))

    action_requests = [
        "Kindly verify HUPM 5223727.",
        "Please modify the user access.",
        "Can you transfer this request?",
        "Please update the record.",
        "Kindly delete the duplicate entry.",
        "I need you to approve this transaction.",
    ]
    _set_classifications(service, *["ACTION"] * len(action_requests))

    assert all(service.should_suggest_incident(query) for query in action_requests)


def test_classification_prompt_uses_question_and_retrieved_answer() -> None:
    service = OpenAILLMService(Settings(_env_file=None))
    _set_classifications(service, "ACTION")

    assert service.should_suggest_incident(
        "Kindly verify HUPM.",
        "User ID has been verified successfully.",
    )

    call = service._client.chat.completions.create.call_args.kwargs
    assert call["model"] == service._settings.llm_model
    assert call["temperature"] == 0.0
    assert "Classify the request using both" in call["messages"][0]["content"]
    assert "Kindly verify HUPM." in call["messages"][1]["content"]
    assert "User ID has been verified successfully." in call["messages"][1]["content"]
    assert "Label: GUIDANCE because this gives the user a next step." in call["messages"][0]["content"]
    assert "We do not possess details of foreign accounts." in call["messages"][0]["content"]
    assert "backend account-information lookup" in call["messages"][0]["content"]
    assert "currently working on resolving the problem" in call["messages"][0]["content"]


def test_vendor_work_in_progress_is_classified_as_backend_action() -> None:
    service = OpenAILLMService(Settings(_env_file=None))
    _set_classifications(service, "GUIDANCE")

    assert service.should_suggest_incident(
        "QC user cannot modify MIS codes in HACM. Please guide.",
        "The issue has been reported to the Infosys team, who are currently "
        "working on a resolution.",
    )
    service._client.chat.completions.create.assert_not_called()


def test_persistent_technical_error_with_pf_followup_is_backend_action() -> None:
    service = OpenAILLMService(Settings(_env_file=None))
    _set_classifications(service, "GUIDANCE")

    assert service.should_suggest_incident(
        "We are facing issues in LENS application 189xxxxxxx. "
        "'Due to technical problem error occurred.' Please guide.",
        "If the issue persists, please try again. If the problem continues, "
        "kindly provide the PF NO.",
    )
    service._client.chat.completions.create.assert_not_called()


def test_ho_outage_with_wait_for_restoration_is_backend_action() -> None:
    service = OpenAILLMService(Settings(_env_file=None))
    _set_classifications(service, "GUIDANCE")

    assert service.should_suggest_incident(
        "Unable to verify HACM for this account. Please guide.",
        "Cannot be verified today due to HO issues. Kindly cancel or wait "
        "for restoration of the issue.",
    )
    service._client.chat.completions.create.assert_not_called()


def test_routine_retry_instruction_without_identifier_followup_is_guidance() -> None:
    service = OpenAILLMService(Settings(_env_file=None))
    _set_classifications(service, "GUIDANCE")

    assert not service.should_suggest_incident(
        "The application displayed an error. How can I fix it?",
        "Please try again after restarting the application.",
    )
    assert service._client.chat.completions.create.call_count == 1


def test_action_classification_accepts_trailing_model_reasoning() -> None:
    service = OpenAILLMService(Settings(_env_file=None))
    _set_classifications(service, "ACTION\n\nReasoning")

    assert service.should_suggest_incident(
        "Please verify this user.",
        "User ID has been verified successfully.",
    )


def test_guidance_classification_accepts_trailing_model_reasoning() -> None:
    service = OpenAILLMService(Settings(_env_file=None))
    _set_classifications(service, "GUIDANCE\nReasoning: user asks for steps.")

    assert not service.should_suggest_incident(
        "How do I verify this user?",
        "Open the user menu and select Verify.",
    )


def test_invalid_llm_classification_fails_instead_of_returning_guidance() -> None:
    service = OpenAILLMService(Settings(_env_file=None))
    _set_classifications(service, "The answer is probably guidance.")

    try:
        service.should_suggest_incident(
            "Please update the record.",
            "The record was updated successfully.",
        )
    except RuntimeError as exc:
        assert "invalid incident classification" in str(exc)
    else:
        raise AssertionError("Invalid LLM classification must not be accepted.")


def test_action_prompt_requests_backend_incident() -> None:
    service = OpenAILLMService(Settings(_env_file=None))

    message = service.build_incident_suggestion_message("Please transfer this request.")

    assert message == (
        "This request requires backend team action. Would you like to "
        "raise an incident in the BMC portal?"
    )


def test_completed_backend_action_resolution_suggests_incident() -> None:
    service = OpenAILLMService(Settings(_env_file=None))
    _set_classifications(service, "ACTION", "ACTION")

    assert service.should_suggest_incident(
        "Sir, Kindly skip DMS and CKYC Check Work in Progress",
        "done",
    )
    assert service.should_suggest_incident(
        "Please update the request.",
        "will be updated centrally by CHD",
    )


def test_verified_completion_of_direct_action_request_suggests_incident() -> None:
    service = OpenAILLMService(Settings(_env_file=None))
    _set_classifications(service, "ACTION", "ACTION", "ACTION")

    assert service.should_suggest_incident(
        "Sir Kindly verify HUPM 5223727.Office order attached.",
        "User ID has been verified successfully.",
    )
    assert service.should_suggest_incident(
        "Can you verify HUPM?",
        "User ID has been verified successfully.",
    )
    assert service.should_suggest_incident(
        "HUPM 5223727.Office order attached.",
        "User ID has been verified successfully.",
    )


def test_procedural_verification_question_stays_guidance() -> None:
    service = OpenAILLMService(Settings(_env_file=None))
    _set_classifications(service, "GUIDANCE")

    assert not service.should_suggest_incident(
        "How do I verify HUPM?",
        "User ID has been verified successfully.",
    )


def test_completed_resolution_for_non_actionable_guidance_does_not_suggest_incident() -> None:
    service = OpenAILLMService(Settings(_env_file=None))
    _set_classifications(service, "GUIDANCE")

    assert not service.should_suggest_incident(
        "How do I skip the DMS and CKYC check?",
        "done",
    )


def test_how_to_action_question_with_procedural_answer_stays_guidance() -> None:
    service = OpenAILLMService(Settings(_env_file=None))
    _set_classifications(service, "GUIDANCE")

    assert not service.should_suggest_incident(
        "How do I skip the DMS check using the branch menu?",
        "Open the DMS menu and choose Skip Check.",
    )


def test_completed_backend_action_gets_contextual_incident_prompt() -> None:
    service = OpenAILLMService(Settings(_env_file=None))

    message = service.build_incident_suggestion_message(
        "Sir, Kindly skip DMS and CKYC Check Work in Progress",
        "done",
    )

    assert message == (
        "This request requires backend team action. Would you like to "
        "raise an incident in the BMC portal?"
    )


def test_rephrase_solution_returns_a_concise_polish() -> None:
    service = OpenAILLMService(Settings(_env_file=None))
    service._client = MagicMock()
    service._client.chat.completions.create.return_value = SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(
                    content="Please suspend the CIF using CUMMTD."
                ),
                finish_reason="stop",
            )
        ]
    )

    result = service.rephrase_solution(
        "How do I suspend a CIF?",
        "Suspend the CIF",
        "Please Suspend The CIF Using CUMMTD",
    )

    assert result == "Please suspend the CIF using CUMMTD."
    call = service._client.chat.completions.create.call_args.kwargs
    assert call["max_tokens"] == 32
    assert "Do not add steps" in call["messages"][1]["content"]
    assert "Preserve email addresses exactly as written" in call["messages"][0]["content"]
    assert "Preserve official circular numbers and references exactly as written" in call["messages"][0]["content"]


def test_rephrase_solution_preserves_official_circular_reference() -> None:
    resolution = (
        "To resolve the issue, please check and update the browser settings "
        "as per Circular No — ITD/CBS//."
    )
    service = OpenAILLMService(Settings(_env_file=None))
    service._client = MagicMock()
    service._client.chat.completions.create.return_value = SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(content=resolution),
                finish_reason="stop",
            )
        ]
    )

    result = service.rephrase_solution(
        "How do I resolve the browser settings issue?",
        "Browser settings issue",
        resolution,
    )

    assert result == resolution


def test_rephrase_solution_falls_back_when_llm_expands_answer() -> None:
    source = "Please Suspend The CIF Using CUMMTD"
    service = OpenAILLMService(Settings(_env_file=None))
    service._client = MagicMock()
    service._client.chat.completions.create.return_value = SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(
                    content=(
                        "To suspend this CIF, log in to the internal system and navigate "
                        "to Customer Management. Select the customer, open Actions, choose "
                        "Suspend Customer, select Delete CIF as the reason, and confirm. "
                        "Make sure all accounts are closed first."
                    )
                ),
                finish_reason="stop",
            )
        ]
    )

    result = service.rephrase_solution(
        "How do I suspend a CIF?",
        "Suspend the CIF",
        source,
    )

    assert result == source
