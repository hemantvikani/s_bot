#!/usr/bin/env python3
"""Minimal test to check Chroma data retrieval."""

import chromadb
from app.config.settings import get_settings

# Use settings from .env
s = get_settings()
client = chromadb.HttpClient(host=s.chroma_host, port=s.chroma_port)

# Get or create collection using configured name
collection = client.get_or_create_collection(
    name=s.chroma_collection,
    metadata={"hnsw:space": "cosine"}
)

# Check count
count = collection.count()
print(f"Documents in Chroma: {count}")

if count > 0:
    print("✓ Data successfully ingested!")
    
    # Get sample document
    sample = collection.get(limit=1, include=["documents", "metadatas"])
    if sample["ids"]:
        print(f"\nSample document:")
        print(f"  ID: {sample['ids'][0]}")
        print(f"  Doc: {sample['documents'][0][:100]}...")
        meta = sample['metadatas'][0] if sample['metadatas'] else {}
        print(f"  Metadata keys: {list(meta.keys())}")
        if 'resolution' in meta:
            print(f"  ✓ Resolution field exists: {len(str(meta['resolution']))} chars")
        else:
            print(f"  ✗ No resolution field!")
else:
    print("✗ No documents ingested in Chroma")
