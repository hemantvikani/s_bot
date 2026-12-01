import json
import logging
import math
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from app.config.settings import Settings
from app.core.interfaces import EmbeddingProvider

logger = logging.getLogger(__name__)


class OllamaEmbedding(EmbeddingProvider):
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._base_url = settings.ollama_base_url.rstrip("/")
        self._model_name = settings.embedding_model_name

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []

        response = self._post_json(
            "/api/embed",
            {"model": self._model_name, "input": texts},
        )
        raw_embeddings = response.get("embeddings")
        if not isinstance(raw_embeddings, list) or len(raw_embeddings) != len(texts):
            raise ValueError(
                "Ollama returned an unexpected number of embeddings "
                f"(expected {len(texts)})."
            )

        embeddings: list[list[float]] = []
        expected_dimensions: int | None = None
        for index, raw_embedding in enumerate(raw_embeddings):
            if not isinstance(raw_embedding, list) or not raw_embedding:
                raise ValueError(f"Ollama returned an invalid embedding at index {index}.")
            if expected_dimensions is None:
                expected_dimensions = len(raw_embedding)
            elif len(raw_embedding) != expected_dimensions:
                raise ValueError("Ollama returned embeddings with inconsistent dimensions.")

            if any(
                not isinstance(value, (int, float))
                or isinstance(value, bool)
                or not math.isfinite(value)
                for value in raw_embedding
            ):
                raise ValueError(f"Ollama returned non-numeric values at index {index}.")
            embeddings.append([float(value) for value in raw_embedding])

        return embeddings

    def embed_query(self, text: str) -> list[float]:
        return self.embed_texts([text])[0]

    @property
    def is_ready(self) -> bool:
        try:
            response = self._get_json("/api/tags", timeout=5.0)
        except (ConnectionError, RuntimeError, TimeoutError, ValueError) as exc:
            logger.warning("Ollama embedding service is not ready: %s", exc)
            return False

        models = response.get("models")
        if not isinstance(models, list):
            logger.warning("Ollama /api/tags response did not include a models list.")
            return False
        return any(
            isinstance(model, dict)
            and isinstance(model.get("name"), str)
            and (
                model["name"] == self._model_name
                or model["name"].startswith(f"{self._model_name}:")
            )
            for model in models
        )

    def _post_json(self, path: str, payload: dict[str, object]) -> dict[str, object]:
        request = Request(
            f"{self._base_url}{path}",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        return self._read_json(request)

    def _get_json(self, path: str, timeout: float) -> dict[str, object]:
        return self._read_json(Request(f"{self._base_url}{path}"), timeout=timeout)

    def _read_json(
        self,
        request: Request,
        timeout: float | None = None,
    ) -> dict[str, object]:
        try:
            with urlopen(
                request,
                timeout=timeout or self._settings.embedding_timeout_seconds,
            ) as response:
                result = json.loads(response.read())
        except HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace").strip()
            raise RuntimeError(
                f"Ollama request failed with HTTP {exc.code}: {detail or exc.reason}"
            ) from exc
        except URLError as exc:
            raise ConnectionError(
                f"Could not connect to Ollama at {self._base_url}: {exc.reason}"
            ) from exc
        except json.JSONDecodeError as exc:
            raise ValueError("Ollama returned invalid JSON.") from exc

        if not isinstance(result, dict):
            raise ValueError("Ollama returned an unexpected response format.")
        return result
