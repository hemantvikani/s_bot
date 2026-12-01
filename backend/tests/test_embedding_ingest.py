import json
from pathlib import Path
from unittest.mock import MagicMock, patch

import pandas as pd
import pytest
from pydantic import ValidationError

from app.config.settings import Settings
from app.services.csv_loader import CSVLoader
from app.services.embedding_service import OllamaEmbedding


def test_settings_reject_embedding_only_model_as_chat_model() -> None:
    with pytest.raises(ValidationError, match="embedding-only model"):
        Settings(
            _env_file=None,
            LLM_MODEL="granite-embedding:278m",
            EMBEDDING_MODEL_NAME="granite-embedding:278m",
        )


class FakeEmbeddingProvider:
    def __init__(self) -> None:
        self.batch_sizes: list[int] = []

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        self.batch_sizes.append(len(texts))
        return [[float(index), 1.0] for index, _ in enumerate(texts)]

    def embed_query(self, text: str) -> list[float]:
        return [1.0, 1.0]


class FakeVectorStore:
    def __init__(self) -> None:
        self.records: dict[str, tuple[str, list[float], dict[str, str | int]]] = {
            "old-record": ("old", [0.0, 1.0], {})
        }
        self.cleared = False

    def add_documents(
        self,
        ids: list[str],
        documents: list[str],
        embeddings: list[list[float]],
        metadatas: list[dict[str, str | int]],
    ) -> int:
        for record_id, document, embedding, metadata in zip(
            ids,
            documents,
            embeddings,
            metadatas,
            strict=True,
        ):
            self.records[record_id] = (document, embedding, metadata)
        return len(ids)

    def clear(self) -> None:
        self.records.clear()
        self.cleared = True

    def count(self) -> int:
        return len(self.records)

    def query(self, query_embedding: list[float], top_k: int) -> list:
        return []

    def get_last_ingest_time(self) -> str | None:
        return None


def test_ollama_embedding_sends_batch_to_embed_api() -> None:
    settings = Settings(
        _env_file=None,
        EMBEDDING_MODEL_NAME="granite-embedding:278m",
        OLLAMA_BASE_URL="http://localhost:11434/",
        EMBEDDING_TIMEOUT_SECONDS=15,
    )
    provider = OllamaEmbedding(settings)
    response = MagicMock()
    response.__enter__.return_value.read.return_value = json.dumps(
        {"embeddings": [[0.1, 0.2], [0.3, 0.4]]}
    ).encode()

    with patch("app.services.embedding_service.urlopen", return_value=response) as open_url:
        embeddings = provider.embed_texts(["question one", "question two"])

    assert embeddings == [[0.1, 0.2], [0.3, 0.4]]
    request = open_url.call_args.args[0]
    assert request.full_url == "http://localhost:11434/api/embed"
    assert json.loads(request.data) == {
        "model": "granite-embedding:278m",
        "input": ["question one", "question two"],
    }


def test_csv_loader_batches_rows_clears_old_data_and_preserves_row_numbers(
    tmp_path: Path,
    monkeypatch,
) -> None:
    csv_path = tmp_path / "BMC_Last_4months_data_along_with_faq.csv"
    pd.DataFrame(
        [
            {"DETAILED_DESCRIPTION": "first issue", "RESOLUTION": "first fix"},
            {"DETAILED_DESCRIPTION": " ", "RESOLUTION": "skip empty issue"},
            {"DETAILED_DESCRIPTION": "third issue", "RESOLUTION": "third fix"},
            {"DETAILED_DESCRIPTION": "fourth issue", "RESOLUTION": ""},
            {"DETAILED_DESCRIPTION": "fifth issue", "RESOLUTION": "fifth fix"},
            {"DETAILED_DESCRIPTION": "sixth issue", "RESOLUTION": "N/A"},
            {"DETAILED_DESCRIPTION": "N/A", "RESOLUTION": "seventh fix"},
        ]
    ).to_csv(csv_path, index=False)
    monkeypatch.setattr("app.services.csv_loader.CSV_CHUNK_SIZE", 2)
    embeddings = FakeEmbeddingProvider()
    vector_store = FakeVectorStore()
    loader = CSVLoader(embeddings, vector_store, batch_size=2)

    count = loader.load_from_path(csv_path, clear_existing=True)

    assert count == 3
    assert embeddings.batch_sizes == [1, 1, 1]
    assert vector_store.cleared
    assert vector_store.count() == 3
    assert sorted(vector_store.records) == [
        "bmc_last_4months_data_along_with_faq-row-2",
        "bmc_last_4months_data_along_with_faq-row-4",
        "bmc_last_4months_data_along_with_faq-row-6",
    ]
    assert vector_store.records[
        "bmc_last_4months_data_along_with_faq-row-4"
    ][2]["resolution"] == "third fix"
