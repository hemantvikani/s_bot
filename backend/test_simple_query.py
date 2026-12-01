#!/usr/bin/env python3
"""Simple query test - see what the backend returns for your query."""

from app.core.dependencies import get_rag_service

print("\n" + "=" * 70)
print("TESTING: 'User cannot login with valid credentials'")
print("=" * 70 + "\n")

rag_service = get_rag_service()
print(f"Vector store records: {rag_service._vector_store.count()}")

response = rag_service.answer_query("User cannot login with valid credentials")

print(f"\n✓ Answered: {response.answered}")
print(f"✓ Message: {response.message}")
print(f"✓ Confidence: {response.confidence}")
print(f"✓ Matched Query: {response.matched_query}")
print(f"✓ Response:\n{response.response}\n")
print("=" * 70)
