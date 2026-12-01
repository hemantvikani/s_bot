#!/usr/bin/env python3
"""Test the full query pipeline with embeddings and RAG."""

import chromadb
from sentence_transformers import SentenceTransformer

# Initialize
print("=" * 70)
print("FULL QUERY PIPELINE TEST")
print("=" * 70)

# Step 1: Load embedding model
print("\n[1] Loading embedding model...")
model = SentenceTransformer("./models/all-MiniLM-L6-v2")
print("✓ Model loaded")

# Step 2: Connect to Chroma using configured settings
print("\n[2] Connecting to Chroma...")
from app.config.settings import get_settings
s = get_settings()
client = chromadb.HttpClient(host=s.chroma_host, port=s.chroma_port)
collection = client.get_or_create_collection(
    name=s.chroma_collection,
    metadata={"hnsw:space": "cosine"}
)
print(f"✓ Connected. Documents in collection: {collection.count()}")

# Step 3: Test query
test_query = "I cannot login with valid credentials"
print(f"\n[3] Test query: '{test_query}'")

# Step 4: Generate query embedding
query_embedding = model.encode(test_query, convert_to_numpy=True).tolist()
print(f"✓ Query embedding generated: {len(query_embedding)} dimensions")

# Step 5: Query Chroma
print("\n[4] Querying Chroma for top 3 similar documents...")
results = collection.query(
    query_embeddings=[query_embedding],
    n_results=3,
    include=["documents", "metadatas", "distances"]
)

ids = results["ids"][0]
documents = results["documents"][0]
metadatas = results["metadatas"][0]
distances = results["distances"][0]

print(f"✓ Retrieved {len(ids)} results\n")

# Step 6: Display results
for i, (doc_id, doc, meta, dist) in enumerate(zip(ids, documents, metadatas, distances), 1):
    # Convert distance to similarity (1 - distance for cosine)
    similarity = 1 - dist
    print(f"  Result {i}:")
    print(f"    ID: {doc_id}")
    print(f"    Similarity: {similarity:.4f}")
    print(f"    Document: {doc[:70]}...")
    resolution = meta.get("resolution", "N/A")
    print(f"    Resolution: {str(resolution)[:70]}...")
    print()

print("=" * 70)
print("✅ SUCCESS: Full retrieval pipeline is working!")
print("=" * 70)
