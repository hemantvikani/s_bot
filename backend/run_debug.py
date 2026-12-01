#!/usr/bin/env python3
"""Backend server with detailed logging for debugging."""

import logging
import sys

# Configure detailed logging
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    stream=sys.stdout
)

# Suppress verbose libraries
logging.getLogger("chromadb").setLevel(logging.INFO)
logging.getLogger("sentence_transformers").setLevel(logging.INFO)

import uvicorn

if __name__ == "__main__":
    print("=" * 70)
    print("Starting backend with DEBUG logging...")
    print("=" * 70)
    uvicorn.run(
        "app.main:app",
        host="127.0.0.1",
        port=8001,
        log_level="debug",
        reload=False,
    )
