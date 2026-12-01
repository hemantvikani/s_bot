#!/usr/bin/env python3
"""Test script to verify Chroma vector DB retrieval works end-to-end."""

from app.core.dependencies import get_vector_store, get_embedding_provider

def test_retrieval():
    print("=" * 60)
    print("Testing Chroma Vector DB Retrieval")
    print("=" * 60)
    
    # Test 1: Check if data was ingested
    print("\n[Test 1] Checking vector store count...")
    vs = get_vector_store()
    count = vs.count()
    print(f"✓ Ingested records: {count}")
    
    if count == 0:
        print("❌ ERROR: No data ingested! Run: python scripts/ingest_data.py csv ./data/queries.csv")
        return False
    
    # Test 2: Check last ingest time
    print("\n[Test 2] Checking last ingest timestamp...")
    last_ingest = vs.get_last_ingest_time()
    print(f"✓ Last ingest time: {last_ingest}")
    
    # Test 3: Test embedding generation
    print("\n[Test 3] Testing embedding generation...")
    embedding_provider = get_embedding_provider()
    test_query = "how to reset password"
    query_emb = embedding_provider.embed_query(test_query)
    print(f"✓ Query embedding generated: {len(query_emb)} dimensions")
    
    # Test 4: Query Chroma
    print("\n[Test 4] Querying Chroma for similar documents...")
    results = vs.query(query_emb, top_k=3)
    print(f"✓ Retrieved {len(results)} results")
    
    if not results:
        print("❌ ERROR: No results returned from query!")
        return False
    
    print("\n[Test 5] Analyzing results...")
    for i, r in enumerate(results, 1):
        print(f"\n  Result {i}:")
        print(f"    Document: {r.document[:80]}...")
        print(f"    Distance (similarity): {r.distance:.4f}")
        print(f"    Metadata: {r.metadata}")
        
        # Check if resolution exists
        if "resolution" in r.metadata:
            res = r.metadata["resolution"]
            print(f"    ✓ Resolution found ({len(str(res))} chars)")
        else:
            print(f"    ❌ WARNING: No 'resolution' in metadata!")
    
    print("\n" + "=" * 60)
    print("✅ SUCCESS: Chroma retrieval pipeline is working!")
    print("=" * 60)
    return True

if __name__ == "__main__":
    try:
        success = test_retrieval()
        exit(0 if success else 1)
    except Exception as e:
        print(f"\n❌ ERROR: {type(e).__name__}: {e}")
        import traceback
        traceback.print_exc()
        exit(1)
