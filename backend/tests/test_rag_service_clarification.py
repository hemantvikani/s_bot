from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from pydantic import ValidationError

from app.config.settings import Settings
from app.core.interfaces import EmbeddingProvider, LLMProvider, VectorStore, VectorSearchResult
from app.services.rag_service import RAGService


class StubEmbeddingProvider(EmbeddingProvider):
    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        return [[1.0] for _ in texts]

    def embed_query(self, text: str) -> list[float]:
        return [1.0]


class StubLLMProvider(LLMProvider):
    def __init__(self) -> None:
        self.enhanced_queries: list[str] = []
        self.rephrase_calls = 0

    def enhance_query(
        self,
        user_query: str,
        context_query: str | None = None,
        context_resolution: str | None = None,
    ) -> str:
        self.enhanced_queries.append(user_query)
        return f"enhanced: {user_query}"

    def generate_clarification_message(self, user_query: str) -> str:
        return "I’m not sure I understood that fully — could you help me make it a little clearer? I’d love to help, but I need a bit more context to find the right solution."

    def rephrase_solution(self, user_query: str, matched_query: str, resolution: str) -> str:
        self.rephrase_calls += 1
        return f"{resolution.strip().rstrip('.')}."

    def should_suggest_incident(self, user_query: str, answer: str | None = None) -> bool:
        text = f"{user_query} {answer or ''}".lower()
        completed_action = (
            any(token in user_query.lower() for token in ["kindly skip", "please skip"])
            and (answer or "").strip().lower().rstrip(".!") in {
                "done",
                "needful done",
                "dn",
                "completed",
                "resolved",
                "skipped",
            }
        )
        return completed_action or any(
            token in text for token in ["backend", "api", "system", "not working", "error", "failed"]
        )

    def build_incident_suggestion_message(self, user_query: str, answer: str | None = None) -> str:
        return "This looks like a backend/system issue in BMC. Do you want to raise an incident? If yes, I will ask for the required details and help you submit it."


def _mock_openai_classifications(llm_provider, *labels: str) -> None:
    llm_provider._client = MagicMock()
    llm_provider._client.chat.completions.create.side_effect = [
        SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=label))]
        )
        for label in labels
    ]


class StubVectorStore(VectorStore):
    def __init__(self, results: list[list[VectorSearchResult]] | None = None) -> None:
        self._results_by_call = list(results or [])
        self.last_query: str | None = None
        self.query_calls = 0

    def add_documents(self, ids: list[str], documents: list[str], embeddings: list[list[float]], metadatas: list[dict[str, object]]) -> int:
        return len(ids)

    def query(self, query_embedding: list[float], top_k: int) -> list[VectorSearchResult]:
        self.query_calls += 1
        self.last_query = str(query_embedding)
        if self._results_by_call:
            return self._results_by_call.pop(0)
        return []

    def clear(self) -> None:
        return None

    def count(self) -> int:
        return 1

    def get_last_ingest_time(self) -> str | None:
        return None


def test_rag_service_tries_original_query_before_enhancing() -> None:
    llm_provider = StubLLMProvider()
    vector_store = StubVectorStore(
        results=[
            [],
            [VectorSearchResult(id="1", document="login issue", metadata={"resolution": "Reset password"}, distance=0.05)],
        ]
    )
    rag_service = RAGService(
        settings=Settings(),
        embedding_provider=StubEmbeddingProvider(),
        vector_store=vector_store,
        llm_provider=llm_provider,
    )

    response = rag_service.answer_query("login")

    assert response.answered is True
    assert response.next_action == "answer"
    assert llm_provider.enhanced_queries == ["login"]
    assert vector_store.query_calls == 2
    assert response.response == "Reset password."


def test_rag_service_lightly_polishes_retrieved_resolution() -> None:
    resolution = "Please Suspend The CIF Using CUMMSUSP"
    llm_provider = StubLLMProvider()
    vector_store = StubVectorStore(
        results=[
            [
                VectorSearchResult(
                    id="corporate-cif-delete",
                    document="How To Delete A Corporate Customer ID",
                    metadata={"resolution": resolution},
                    distance=0.0,
                )
            ]
        ]
    )
    rag_service = RAGService(
        settings=Settings(),
        embedding_provider=StubEmbeddingProvider(),
        vector_store=vector_store,
        llm_provider=llm_provider,
    )

    response = rag_service.answer_query("How To Delete A Corporate Customer ID")

    assert response.answered is True
    assert response.response == resolution + "."
    assert llm_provider.rephrase_calls == 1


def test_rag_service_offers_incident_for_completed_backend_action() -> None:
    llm_provider = StubLLMProvider()
    vector_store = StubVectorStore(
        results=[
            [
                VectorSearchResult(
                    id="dms-ckyc-skip",
                    document="Sir, Kindly skip DMS and CKYC Check Work in Progress",
                    metadata={"resolution": "done"},
                    distance=0.0,
                )
            ]
        ]
    )
    rag_service = RAGService(
        settings=Settings(),
        embedding_provider=StubEmbeddingProvider(),
        vector_store=vector_store,
        llm_provider=llm_provider,
    )

    response = rag_service.answer_query(
        "Sir, Kindly skip DMS and CKYC Check Work in Progress"
    )

    assert response.answered is False
    assert response.requires_incident is True
    assert "backend/system issue" in response.message
    assert llm_provider.rephrase_calls == 0


def test_rag_service_does_not_show_completed_verification_as_guidance() -> None:
    from app.services.llm_service import OpenAILLMService

    llm_provider = OpenAILLMService(Settings(_env_file=None))
    _mock_openai_classifications(llm_provider, "ACTION")
    vector_store = StubVectorStore(
        results=[
            [
                VectorSearchResult(
                    id="hupm-verify",
                    document="Verify HUPM",
                    metadata={"resolution": "User ID has been verified successfully."},
                    distance=0.0,
                )
            ]
        ]
    )
    rag_service = RAGService(
        settings=Settings(),
        embedding_provider=StubEmbeddingProvider(),
        vector_store=vector_store,
        llm_provider=llm_provider,
    )

    response = rag_service.answer_query(
        "HUPM 5223727.Office order attached."
    )

    assert response.answered is False
    assert response.response is None
    assert response.requires_incident is True
    assert "raise an incident in the BMC portal" in response.message


def test_rag_service_routes_backend_account_lookup_result_to_incident() -> None:
    from app.services.llm_service import OpenAILLMService

    llm_provider = OpenAILLMService(Settings(_env_file=None))
    _mock_openai_classifications(llm_provider, "ACTION")
    question = (
        "Kindly provide details of remittances from India and the account used "
        "to transfer money to the following foreign bank account."
    )
    historical_answer = "We do not possess details of foreign accounts."
    vector_store = StubVectorStore(
        results=[
            [
                VectorSearchResult(
                    id="foreign-remittance-lookup",
                    document="Details of remittance to foreign bank account",
                    metadata={"resolution": historical_answer},
                    distance=0.0,
                )
            ]
        ]
    )
    rag_service = RAGService(
        settings=Settings(),
        embedding_provider=StubEmbeddingProvider(),
        vector_store=vector_store,
        llm_provider=llm_provider,
    )

    response = rag_service.answer_query(question)

    assert response.answered is False
    assert response.response is None
    assert response.requires_incident is True
    assert historical_answer not in response.message
    assert "raise an incident in the BMC portal" in response.message
    classification_prompt = (
        llm_provider._client.chat.completions.create.call_args.kwargs["messages"][0]["content"]
    )
    assert "backend account-information lookup" in classification_prompt


def test_rag_service_hides_vendor_work_in_progress_status() -> None:
    from app.services.llm_service import OpenAILLMService

    llm_provider = OpenAILLMService(Settings(_env_file=None))
    _mock_openai_classifications(llm_provider, "GUIDANCE")
    user_query = (
        "QC user 513xxx at CO Kxxxxx is not able to modify MIS codes in HACM. "
        "Please guide."
    )
    historical_answer = (
        "The issue has been reported to the Infosys team, who are currently "
        "working on a resolution."
    )
    vector_store = StubVectorStore(
        results=[
            [
                VectorSearchResult(
                    id="hacm-mis-vendor-escalation",
                    document="Unable to modify MIS codes in HACM",
                    metadata={"resolution": historical_answer},
                    distance=0.0,
                )
            ]
        ]
    )
    rag_service = RAGService(
        settings=Settings(),
        embedding_provider=StubEmbeddingProvider(),
        vector_store=vector_store,
        llm_provider=llm_provider,
    )

    response = rag_service.answer_query(user_query)

    assert response.answered is False
    assert response.response is None
    assert response.requires_incident is True
    assert historical_answer not in response.message
    assert "raise an incident in the BMC portal" in response.message
    llm_provider._client.chat.completions.create.assert_not_called()


def test_rag_service_hides_persistent_technical_error_pf_triage_answer() -> None:
    from app.services.llm_service import OpenAILLMService

    llm_provider = OpenAILLMService(Settings(_env_file=None))
    _mock_openai_classifications(llm_provider, "GUIDANCE")
    user_query = (
        "We are facing issues in LENS application 189xxxxxxx. "
        "'Due to technical problem error occurred.' Please guide."
    )
    historical_answer = (
        "If the issue persists, please try again. If the problem continues, "
        "kindly provide the PF NO."
    )
    vector_store = StubVectorStore(
        results=[
            [
                VectorSearchResult(
                    id="lens-technical-error-pf-followup",
                    document="Technical error in LENS application",
                    metadata={"resolution": historical_answer},
                    distance=0.0,
                )
            ]
        ]
    )
    rag_service = RAGService(
        settings=Settings(),
        embedding_provider=StubEmbeddingProvider(),
        vector_store=vector_store,
        llm_provider=llm_provider,
    )

    response = rag_service.answer_query(user_query)

    assert response.answered is False
    assert response.response is None
    assert response.requires_incident is True
    assert historical_answer not in response.message
    assert "raise an incident in the BMC portal" in response.message
    llm_provider._client.chat.completions.create.assert_not_called()


def test_rag_service_hides_ho_outage_status_and_prompts_incident() -> None:
    from app.services.llm_service import OpenAILLMService

    llm_provider = OpenAILLMService(Settings(_env_file=None))
    _mock_openai_classifications(llm_provider, "GUIDANCE")
    user_query = (
        "Unable to verify HACM for account 207xxxx. We modified the cheque "
        "allow field but cannot proceed. Please guide."
    )
    historical_answer = (
        "Cannot be verified today due to HO issues. Kindly cancel or wait "
        "for restoration of the issue."
    )
    vector_store = StubVectorStore(
        results=[
            [
                VectorSearchResult(
                    id="hacm-ho-outage",
                    document="Unable to verify HACM due to HO issues",
                    metadata={"resolution": historical_answer},
                    distance=0.0,
                )
            ]
        ]
    )
    rag_service = RAGService(
        settings=Settings(),
        embedding_provider=StubEmbeddingProvider(),
        vector_store=vector_store,
        llm_provider=llm_provider,
    )

    response = rag_service.answer_query(user_query)

    assert response.answered is False
    assert response.response is None
    assert response.requires_incident is True
    assert historical_answer not in response.message
    assert "raise an incident in the BMC portal" in response.message
    llm_provider._client.chat.completions.create.assert_not_called()


def test_rag_service_hides_guidance_match_for_direct_action_request() -> None:
    from app.services.llm_service import OpenAILLMService

    llm_provider = OpenAILLMService(Settings(_env_file=None))
    _mock_openai_classifications(llm_provider, "ACTION")
    vector_store = StubVectorStore(
        results=[
            [
                VectorSearchResult(
                    id="user-transfer",
                    document="How to transfer a request",
                    metadata={"resolution": "Open the request menu and choose Transfer."},
                    distance=0.0,
                )
            ]
        ]
    )
    rag_service = RAGService(
        settings=Settings(),
        embedding_provider=StubEmbeddingProvider(),
        vector_store=vector_store,
        llm_provider=llm_provider,
    )

    response = rag_service.answer_query("Please transfer this request.")

    assert response.answered is False
    assert response.response is None
    assert response.requires_incident is True
    assert "raise an incident in the BMC portal" in response.message


def test_rag_service_shows_error_explanation_for_guidance_question() -> None:
    from app.services.llm_service import OpenAILLMService

    llm_provider = StubLLMProvider()
    llm_provider.should_suggest_incident = lambda user_query, answer=None: False
    vector_store = StubVectorStore(
        results=[
            [
                VectorSearchResult(
                    id="hacmtd-error",
                    document="What does the HACMTD error mean?",
                    metadata={"resolution": "The error indicates the certificate must be uploaded again."},
                    distance=0.0,
                )
            ]
        ]
    )
    rag_service = RAGService(
        settings=Settings(),
        embedding_provider=StubEmbeddingProvider(),
        vector_store=vector_store,
        llm_provider=llm_provider,
    )

    response = rag_service.answer_query("Explain the error shown in HACMTD.")

    assert response.answered is True
    assert response.response == "The error indicates the certificate must be uploaded again."
    assert response.requires_incident is False


def test_rag_service_shows_guidance_for_mixed_help_and_action_request() -> None:
    from app.services.llm_service import OpenAILLMService

    llm_provider = OpenAILLMService(Settings(_env_file=None))
    _mock_openai_classifications(llm_provider, "GUIDANCE")
    llm_provider.rephrase_solution = lambda user_query, matched_query, resolution: resolution
    user_query = (
        "For overdraft against FD, call inquiry in LENS shows an error. "
        "Kindly guide us or do the needful to sanction OD against FD."
    )
    guidance = "Kindly raise BMC in CBS."
    vector_store = StubVectorStore(
        results=[
            [
                VectorSearchResult(
                    id="od-against-fd-guidance",
                    document="Error while sanctioning overdraft against FD",
                    metadata={"resolution": guidance},
                    distance=0.0,
                )
            ]
        ]
    )
    rag_service = RAGService(
        settings=Settings(),
        embedding_provider=StubEmbeddingProvider(),
        vector_store=vector_store,
        llm_provider=llm_provider,
    )

    response = rag_service.answer_query(user_query)

    assert response.answered is True
    assert response.response == guidance
    assert response.requires_incident is False
    assert llm_provider._client.chat.completions.create.call_count == 1


def test_rag_service_enhances_when_first_query_is_too_low_similarity() -> None:
    llm_provider = StubLLMProvider()
    vector_store = StubVectorStore(
        results=[
            [VectorSearchResult(id="1", document="wrong match", metadata={"resolution": "Wrong answer"}, distance=0.8)],
            [VectorSearchResult(id="2", document="login issue", metadata={"resolution": "Reset password"}, distance=0.05)],
        ]
    )
    rag_service = RAGService(
        settings=Settings(),
        embedding_provider=StubEmbeddingProvider(),
        vector_store=vector_store,
        llm_provider=llm_provider,
    )

    response = rag_service.answer_query("login")

    assert response.answered is True
    assert llm_provider.enhanced_queries == ["login"]
    assert vector_store.query_calls == 2
    assert response.response == "Reset password."


def test_rag_service_enhances_when_longer_query_has_low_similarity() -> None:
    llm_provider = StubLLMProvider()
    vector_store = StubVectorStore(
        results=[
            [VectorSearchResult(id="1", document="wrong match", metadata={"resolution": "Wrong answer"}, distance=0.8)],
            [VectorSearchResult(id="2", document="hacmtd certificate issue", metadata={"resolution": "Upload the certificate again"}, distance=0.05)],
        ]
    )
    rag_service = RAGService(
        settings=Settings(),
        embedding_provider=StubEmbeddingProvider(),
        vector_store=vector_store,
        llm_provider=llm_provider,
    )

    response = rag_service.answer_query("when i am doing hacmtd to get the")

    assert response.answered is True
    assert llm_provider.enhanced_queries == ["when i am doing hacmtd to get the"]
    assert vector_store.query_calls == 2
    assert response.response == "Upload the certificate again."


def test_rag_service_returns_clarification_when_no_close_match_is_found() -> None:
    llm_provider = StubLLMProvider()
    vector_store = StubVectorStore(results=[[], []])
    rag_service = RAGService(
        settings=Settings(),
        embedding_provider=StubEmbeddingProvider(),
        vector_store=vector_store,
        llm_provider=llm_provider,
    )

    response = rag_service.answer_query("help")

    assert response.answered is False
    assert "I’m not sure I understood that fully" in response.message


def test_rag_service_adds_incident_suggestion_for_unresolved_backend_issue() -> None:
    llm_provider = StubLLMProvider()
    vector_store = StubVectorStore(results=[[], []])
    rag_service = RAGService(
        settings=Settings(),
        embedding_provider=StubEmbeddingProvider(),
        vector_store=vector_store,
        llm_provider=llm_provider,
    )

    text = rag_service.build_incident_suggestion_message("The login API is failing for all users")

    assert "BMC" in text
    assert "raise an incident" in text.lower()
    assert "backend" in text.lower()


def test_rag_service_asks_user_if_they_want_to_raise_incident() -> None:
    llm_provider = StubLLMProvider()
    vector_store = StubVectorStore(results=[[], []])
    rag_service = RAGService(
        settings=Settings(),
        embedding_provider=StubEmbeddingProvider(),
        vector_store=vector_store,
        llm_provider=llm_provider,
    )

    response = rag_service.answer_query("The login API is failing for all users")

    assert response.requires_incident is True
    assert response.next_action == "offer_incident"
    assert "Do you want to raise an incident" in response.message


def test_incident_payload_requires_user_entered_details_without_copying_chat_query() -> None:
    from app.models.schemas import IncidentSubmissionRequest

    request = IncidentSubmissionRequest(
        values={
            "First_Name": "John",
            "Last_Name": "Doe",
            "Login_ID": "jdoe",
            "ABC_AffectedEndUserContactName": "Jane",
            "ABC_AffectedEndUserContactNumber": "9876543210",
            "ABC_RelatedDetailRefNo": "INC-123",
            "Description": "User entered summary",
            "Detailed_Decription": "User entered issue details",
        },
        user_query="The login API is failing for all users",
    )

    assert request.values.Description == "User entered summary"
    assert request.values.Detailed_Decription == "User entered issue details"

    with pytest.raises(ValidationError):
        IncidentSubmissionRequest(
            values={
                "Description": "",
                "Detailed_Decription": "",
            },
            user_query="This chat text must not fill incident details",
        )


def test_submit_incident_route_returns_success_and_generated_id() -> None:
    from app.api.routes.chat import submit_incident
    from app.models.schemas import IncidentSubmissionRequest

    class DummySession:
        def __init__(self) -> None:
            self.added = []

        def add(self, obj):
            self.added.append(obj)

        def commit(self):
            return None

        def refresh(self, obj):
            return None

    class DummyUser:
        username = "demo-user"

    class DummyActiveSession:
        id = 42

    request = IncidentSubmissionRequest(
        user_query="The login API is failing for all users",
        values={
            "First_Name": "John",
            "Last_Name": "Doe",
            "Login_ID": "jdoe",
            "ABC_AffectedEndUserContactName": "Jane",
            "ABC_AffectedEndUserContactNumber": "9876543210",
            "ABC_RelatedDetailRefNo": "INC-123",
            "ABC_IssueRelatedDetail": "Others",
            "Service_Type": "1",
            "Description": "The login API is failing for all users",
            "Detailed_Decription": "The login API is failing for all users",
        },
    )
    db = DummySession()

    response = submit_incident(
        request=request,
        db=db,
        current_user=DummyUser(),
        active_session=DummyActiveSession(),
    )

    assert response.success is True
    assert response.incident_id.startswith("INC-")
    assert len(db.added) == 1
