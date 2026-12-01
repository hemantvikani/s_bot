import re
import logging

from openai import APIConnectionError, APITimeoutError

from app.config.settings import Settings
from app.core.interfaces import EmbeddingProvider, LLMProvider, VectorStore
from app.models.schemas import ChatResponse
from app.services.csv_loader import CSVLoader
from app.core.pii_masker import mask_pii

logger = logging.getLogger(__name__)


class RAGService:
    NO_MATCH_MESSAGE = "Sorry, I do not know the answer for this query."
    DEFAULT_CLARIFICATION_MESSAGE = "I’m not sure I understood that fully — could you help me make it a little clearer? I’d love to help, but I need a bit more context to find the right solution."
    GREETING_PATTERN = re.compile(
        r"^(hi|hello|hey|hiya|hii|how are you|how r you|good morning|good afternoon|good evening|greetings)([!.,]?\s*)*$",
        re.IGNORECASE,
    )

    def __init__(
        self,
        settings: Settings,
        embedding_provider: EmbeddingProvider,
        vector_store: VectorStore,
        llm_provider: LLMProvider,
    ) -> None:
        self._settings = settings
        self._embedding_provider = embedding_provider
        self._vector_store = vector_store
        self._llm_provider = llm_provider

    def answer_query(self, query: str) -> ChatResponse:
        # Mask incoming query for logs to avoid leaking PII
        masked_query_for_log = mask_pii(query)
        logger.info("📝 Received query: '%s'", masked_query_for_log)

        if self._is_greeting(query):
            logger.info("✓ Detected greeting - returning greeting response")
            return ChatResponse(
                answered=True,
                message="Hi! How are you? How may I help you?",
                response="Hi! How are you? How may I help you?",
            )

        vector_count = self._vector_store.count()
        logger.info(f"🔍 Vector store has {vector_count} documents")

        if vector_count == 0:
            try:
                debug_info = None
                if hasattr(self._vector_store, "debug_info"):
                    debug_info = self._vector_store.debug_info()
                logger.warning("⚠️  Vector store is empty - returning NO_MATCH_MESSAGE; debug_info=%s", debug_info)
            except Exception:
                logger.exception("Failed to fetch vector store debug info")
            requires_incident = self._llm_provider.should_suggest_incident(query)
            incident_message = (
                self._build_incident_suggestion(query) if requires_incident else None
            )
            return ChatResponse(
                answered=False,
                message=(
                    incident_message
                    if incident_message
                    else self.NO_MATCH_MESSAGE
                ),
                incident_suggestion=incident_message,
                requires_incident=requires_incident,
            )

        logger.info("🧭 Trying retrieval with the original query: %s", mask_pii(query))
        logger.info("🧠 Generating query embedding...")
        query_embedding = self._embedding_provider.embed_query(query)
        logger.info(f"✓ Embedding generated: {len(query_embedding)} dimensions")

        logger.info(f"🔎 Querying Chroma for top {self._settings.top_k_results} results...")
        results = self._vector_store.query(
            query_embedding=query_embedding,
            top_k=self._settings.top_k_results,
        )
        logger.info(f"✓ Got {len(results)} results from Chroma")

        search_query = query
        if not results:
            logger.warning("⚠️  No results returned from Chroma for original query '%s'", query)
            results, search_query = self._retry_with_enhanced_query(query)
        else:
            best_match = max(results, key=lambda item: item.similarity)
            similarity = best_match.similarity
            threshold = self._settings.similarity_threshold
            logger.info(f"📊 Best match similarity: {similarity:.4f} (threshold: {threshold})")

            if similarity < threshold:
                context_query = best_match.document
                context_resolution = str(best_match.metadata.get("resolution", ""))
                logger.warning("⚠️  Similarity %.4f below threshold %.4f for original query '%s'", similarity, threshold, mask_pii(query))
                results, search_query = self._retry_with_enhanced_query(query, context_query, context_resolution)
                if results:
                    best_match = max(results, key=lambda item: item.similarity)
                    similarity = best_match.similarity
                    print(f"🔍 Enhanced search query used: '{mask_pii(search_query)}'")
                    logger.debug("🔍 Enhanced search query used: '%s'", mask_pii(search_query))
                    logger.debug(f"📊 Best match similarity after enhanced retry: {similarity:.4f}")
                else:
                    similarity = 0.0

        if not results:
            logger.warning("⚠️  No results returned from Chroma for enhanced query '%s'", mask_pii(search_query))
            clarification_message = self._build_clarification_message(query)
            requires_incident = self._llm_provider.should_suggest_incident(query)
            incident_message = (
                self._build_incident_suggestion(query) if requires_incident else None
            )
            logger.debug("💬 Clarification message sent: %s", mask_pii(clarification_message))
            return ChatResponse(
                answered=False,
                message=incident_message or clarification_message,
                incident_suggestion=incident_message,
                requires_incident=requires_incident,
            )

        best_match = max(results, key=lambda item: item.similarity)
        similarity = best_match.similarity
        threshold = self._settings.similarity_threshold
        logger.info(f"📊 Best match similarity: {similarity:.4f} (threshold: {threshold})")

        if similarity < threshold:
            logger.warning("⚠️  Similarity %.4f below threshold %.4f for query '%s'", similarity, threshold, mask_pii(search_query))
            clarification_message = self._build_clarification_message(query)
            requires_incident = self._llm_provider.should_suggest_incident(query)
            incident_message = (
                self._build_incident_suggestion(query) if requires_incident else None
            )
            logger.info("💬 Clarification message sent: %s", mask_pii(clarification_message))
            return ChatResponse(
                answered=False,
                message=incident_message or clarification_message,
                confidence=round(similarity, 4),
                incident_suggestion=incident_message,
                requires_incident=requires_incident,
            )

        resolution = best_match.metadata.get("resolution", "")
        if not resolution:
            logger.warning("⚠️  Best match has no resolution field for query '%s'", search_query)
            clarification_message = self._build_clarification_message(query)
            requires_incident = self._llm_provider.should_suggest_incident(query)
            incident_message = (
                self._build_incident_suggestion(query) if requires_incident else None
            )
            logger.info("💬 Clarification message sent: %s", clarification_message)
            return ChatResponse(
                answered=False,
                message=incident_message or clarification_message,
                confidence=round(similarity, 4),
                incident_suggestion=incident_message,
                requires_incident=requires_incident,
            )

        raw_resolution = str(resolution).strip()
        if self._llm_provider.should_suggest_incident(query, raw_resolution):
            incident_message = self._build_incident_suggestion(query, raw_resolution)
            logger.info(
                "Retrieved resolution indicates a team-handled action; offering incident escalation."
            )
            return ChatResponse(
                answered=False,
                message=incident_message,
                matched_query=mask_pii(best_match.document or ""),
                confidence=round(similarity, 4),
                incident_suggestion=incident_message,
                requires_incident=True,
            )

        logger.info("✓ Retrieved resolution (masked): %s", mask_pii(str(resolution))[:100])
        logger.info("🤖 Lightly polishing retrieved resolution...")
        try:
            response_text = self._llm_provider.rephrase_solution(
                user_query=query,
                matched_query=best_match.document,
                resolution=str(resolution),
            )
        except (APITimeoutError, APIConnectionError) as exc:
            logger.warning(
                "LLM unavailable; returning the stored resolution unchanged: %s",
                exc,
            )
            response_text = str(resolution).strip()

        masked_response = mask_pii(response_text)
        masked_matched_query = mask_pii(best_match.document or "")
        logger.info("✓ Polished resolution (masked): %s", (masked_response or "")[:100])

        return ChatResponse(
            answered=True,
            message="Answer generated from the closest historical match.",
            response=masked_response,
            matched_query=masked_matched_query,
            confidence=round(similarity, 4),
            incident_suggestion=None,
            requires_incident=False,
        )

    def build_incident_suggestion_message(self, query: str, answer: str | None = None) -> str:
        return self._build_incident_suggestion(query, answer)

    def _build_incident_suggestion(self, query: str, answer: str | None = None) -> str:
        try:
            return self._llm_provider.build_incident_suggestion_message(query, answer) or (
                "This looks like an operational/backend issue in BMC. Do you want to raise an incident? If yes, I will ask for the required details and help you submit it."
            )
        except (APITimeoutError, APIConnectionError) as exc:
            logger.warning("LLM unavailable while generating incident suggestion: %s", exc)
            return "This looks like an operational/backend issue in BMC. Do you want to raise an incident? If yes, I will ask for the required details and help you submit it."

    def _build_clarification_message(self, query: str) -> str:
        try:
            return self._llm_provider.generate_clarification_message(query) or self.DEFAULT_CLARIFICATION_MESSAGE
        except (APITimeoutError, APIConnectionError) as exc:
            logger.warning("LLM unavailable while generating clarification: %s", exc)
            return self._settings.llm_fallback_response

    def _retry_with_enhanced_query(
        self,
        query: str,
        context_query: str | None = None,
        context_resolution: str | None = None,
    ) -> tuple[list[object], str]:
        stripped_query = query.strip()
        if not stripped_query:
            return [], ""

        logger.info("🛠️ First retrieval was weak; asking LLM to enhance the query before retrying retrieval")
        try:
            enhanced_query = self._llm_provider.enhance_query(stripped_query, context_query, context_resolution)
        except (APITimeoutError, APIConnectionError) as exc:
            logger.warning("LLM unavailable while enhancing query: %s", exc)
            return [], stripped_query
        enhanced_text = enhanced_query.strip() or stripped_query
        logger.info("🪄 Enhanced query for retrieval: %s", enhanced_text)
        if context_query and context_resolution:
            logger.info("🧠 Using low-confidence context from previous match: query='%s', resolution='%s'", context_query, context_resolution)
        logger.info("📝 Original query was: %s", stripped_query)
        logger.info("🧠 Generating embedding for enhanced query...")
        enhanced_embedding = self._embedding_provider.embed_query(enhanced_text)
        logger.info("🔎 Querying Chroma again with the enhanced query...")
        results = self._vector_store.query(
            query_embedding=enhanced_embedding,
            top_k=self._settings.top_k_results,
        )
        logger.info(f"✓ Got {len(results)} results from Chroma for the enhanced query")
        return results, enhanced_text

    def _should_enhance_query(self, query: str) -> bool:
        tokens = re.findall(r"\b\w+\b", query.lower())
        return len(tokens) <= 3

    def _build_clarification_message(self, query: str) -> str:
        try:
            return self._llm_provider.generate_clarification_message(query) or self.DEFAULT_CLARIFICATION_MESSAGE
        except (APITimeoutError, APIConnectionError) as exc:
            logger.warning("LLM unavailable while generating clarification: %s", exc)
            return self._settings.llm_fallback_response

    def _is_greeting(self, query: str) -> bool:
        return bool(self.GREETING_PATTERN.match(query.strip()))

    def get_csv_loader(self) -> CSVLoader:
        return CSVLoader(
            embedding_provider=self._embedding_provider,
            vector_store=self._vector_store,
            batch_size=self._settings.embedding_batch_size,
        )
