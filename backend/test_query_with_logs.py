#!/usr/bin/env python3
"""Test query with detailed logging."""

import logging
import sys

# Setup detailed logging
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)

def test_query():
    """Test the full query pipeline with logging."""
    
    logger.info("=" * 70)
    logger.info("TESTING QUERY: 'User cannot login with valid credentials'")
    logger.info("=" * 70)
    
    try:
        logger.info("[1] Importing services...")
        from app.core.dependencies import get_rag_service
        from app.models.schemas import ChatRequest
        
        logger.info("[2] Getting RAG service...")
        rag_service = get_rag_service()
        logger.info(f"✓ RAG service ready. Vector store count: {rag_service._vector_store.count()}")
        
        logger.info("[3] Creating test query...")
        query = "User cannot login with valid credentials"
        logger.info(f"✓ Query: '{query}'")
        
        logger.info("[4] Processing query through RAG...")
        response = rag_service.answer_query(query)
        
        logger.info("[5] RESPONSE RECEIVED:")
        logger.info(f"  Answered: {response.answered}")
        logger.info(f"  Message: {response.message}")
        logger.info(f"  Response: {response.response[:100] if response.response else 'N/A'}...")
        logger.info(f"  Matched Query: {response.matched_query[:50] if response.matched_query else 'N/A'}...")
        logger.info(f"  Confidence: {response.confidence}")
        
        logger.info("=" * 70)
        logger.info("✅ TEST COMPLETE")
        logger.info("=" * 70)
        
        return response
        
    except Exception as e:
        logger.error(f"❌ ERROR: {type(e).__name__}: {e}", exc_info=True)
        return None

if __name__ == "__main__":
    test_query()
