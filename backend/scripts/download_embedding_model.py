"""Download the embedding model to a local directory for offline use."""

from __future__ import annotations

import argparse
import os
from pathlib import Path

from sentence_transformers import SentenceTransformer


def download_model(model_name: str, output_path: Path) -> None:
    output_path.mkdir(parents=True, exist_ok=True)

    if any(output_path.iterdir()):
        print(f"Model already exists at {output_path}. Skipping download.")
        return

    print(f"Downloading {model_name} to {output_path}...")
    model = SentenceTransformer(model_name)
    model.save(str(output_path))
    print("Download complete.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Download embedding model locally.")
    parser.add_argument(
        "--model-name",
        default=os.getenv("EMBEDDING_MODEL_NAME", "all-MiniLM-L6-v2"),
    )
    parser.add_argument(
        "--output-path",
        default=os.getenv("EMBEDDING_MODEL_PATH", "./models/all-MiniLM-L6-v2"),
    )
    args = parser.parse_args()

    backend_root = Path(__file__).resolve().parents[1]
    output_path = Path(args.output_path)
    if not output_path.is_absolute():
        output_path = backend_root / output_path

    download_model(args.model_name, output_path.resolve())


if __name__ == "__main__":
    main()
