from datetime import datetime, timezone
import logging
from pathlib import Path
import re

import pandas as pd

from app.core.interfaces import EmbeddingProvider, VectorStore

REQUIRED_COLUMNS = ("DETAILED_DESCRIPTION", "RESOLUTION")
CSV_CHUNK_SIZE = 1000
PROGRESS_INTERVAL = 10_000
logger = logging.getLogger(__name__)


class CSVLoader:
    def __init__(
        self,
        embedding_provider: EmbeddingProvider,
        vector_store: VectorStore,
        batch_size: int = 128,
    ) -> None:
        if batch_size < 1:
            raise ValueError("Embedding batch size must be greater than zero.")
        self._embedding_provider = embedding_provider
        self._vector_store = vector_store
        self._batch_size = batch_size

    def load_from_path(self, csv_path: Path, clear_existing: bool = False) -> int:
        if not csv_path.exists():
            raise FileNotFoundError(f"CSV file not found: {csv_path}")

        header = pd.read_csv(csv_path, nrows=0)
        self._validate_columns(header.columns.tolist())
        initial_count = self._vector_store.count()

        logger.info(
            "Starting CSV ingestion: path=%s, replace_existing=%s, existing_documents=%d, batch_size=%d",
            csv_path,
            clear_existing,
            initial_count,
            self._batch_size,
        )

        if clear_existing:
            logger.info(
                "Clearing %d existing Chroma documents before ingestion.",
                initial_count,
            )
            self._vector_store.clear()

        ingested_at = datetime.now(timezone.utc).isoformat()
        source_rows = 0
        valid_rows = 0
        ingested_rows = 0
        next_progress_log = PROGRESS_INTERVAL
        source_prefix = re.sub(r"[^a-zA-Z0-9_-]+", "-", csv_path.stem).strip("-").lower()
        source_prefix = source_prefix or "csv"

        try:
            for dataframe in pd.read_csv(
                csv_path,
                usecols=list(REQUIRED_COLUMNS),
                dtype=str,
                chunksize=CSV_CHUNK_SIZE,
            ):
                records = self._prepare_records(dataframe)
                source_rows += len(dataframe)
                valid_rows += len(records)

                for start in range(0, len(records), self._batch_size):
                    batch = records[start : start + self._batch_size]
                    documents = [str(record["document"]) for record in batch]
                    embeddings = self._embedding_provider.embed_texts(documents)
                    if len(embeddings) != len(batch):
                        raise ValueError(
                            "Embedding provider returned "
                            f"{len(embeddings)} vectors for {len(batch)} records."
                        )

                    ids = [
                        f"{source_prefix}-row-{record['source_row']}"
                        for record in batch
                    ]
                    metadatas: list[dict[str, str | int]] = [
                        {
                            "resolution": str(record["resolution"]),
                            "source_row": int(record["source_row"]),
                            "ingested_at": ingested_at,
                        }
                        for record in batch
                    ]
                    stored = self._vector_store.add_documents(
                        ids=ids,
                        documents=documents,
                        embeddings=embeddings,
                        metadatas=metadatas,
                    )
                    if stored != len(batch):
                        raise RuntimeError(
                            f"Chroma stored {stored} of {len(batch)} records in a batch."
                        )
                    ingested_rows += stored

                    if ingested_rows >= next_progress_log:
                        logger.info(
                            "CSV ingestion progress: source_rows=%d, valid_rows=%d, stored=%d",
                            source_rows,
                            valid_rows,
                            ingested_rows,
                        )
                        next_progress_log = (
                            ingested_rows // PROGRESS_INTERVAL + 1
                        ) * PROGRESS_INTERVAL
        except Exception:
            logger.exception(
                "CSV ingestion failed: path=%s, source_rows=%d, valid_rows=%d, stored=%d",
                csv_path,
                source_rows,
                valid_rows,
                ingested_rows,
            )
            raise

        skipped_rows = source_rows - valid_rows
        final_count = self._vector_store.count()
        if clear_existing and final_count != ingested_rows:
            raise RuntimeError(
                "Chroma document count does not match the ingestion result "
                f"(expected {ingested_rows}, found {final_count})."
            )
        logger.info(
            "CSV ingestion completed successfully: path=%s, source_rows=%d, "
            "valid_rows=%d, skipped_rows=%d, stored=%d, collection_documents=%d",
            csv_path,
            source_rows,
            valid_rows,
            skipped_rows,
            ingested_rows,
            final_count,
        )
        return ingested_rows

    def _validate_columns(self, columns: list[str]) -> None:
        missing = [column for column in REQUIRED_COLUMNS if column not in columns]
        if missing:
            raise ValueError(
                f"CSV is missing required columns: {', '.join(missing)}"
            )

    def _prepare_records(self, dataframe: pd.DataFrame) -> list[dict[str, str | int]]:
        records: list[dict[str, str | int]] = []
        for index, row in dataframe.iterrows():
            description = str(row["DETAILED_DESCRIPTION"]).strip()
            resolution = str(row["RESOLUTION"]).strip()
            if (
                not description
                or not resolution
                or description.lower() == "nan"
                or resolution.lower() == "nan"
            ):
                continue
            records.append(
                {
                    "document": description,
                    "resolution": resolution,
                    "source_row": int(index) + 2,
                }
            )
        return records
