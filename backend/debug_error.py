#!/usr/bin/env python3
"""Check which component is failing."""

import sys

print("=" * 70)
print("DEBUGGING INTERNAL SERVER ERROR")
print("=" * 70)

try:
    print("\n[1] Loading config...")
    from app.config.settings import get_settings
    settings = get_settings()
    print(f"✓ Config loaded")
    print(f"  LLM URL: {settings.llm_base_url}")
    print(f"  LLM Model: {settings.llm_model}")
    
    print("\n[2] Testing LLM connection...")
    from openai import OpenAI
    client = OpenAI(
        base_url=settings.llm_base_url,
        api_key=settings.llm_api_key,
    )
    
    # Try a simple LLM call
    print("  Attempting LLM call...")
    response = client.chat.completions.create(
        model=settings.llm_model,
        messages=[{"role": "user", "content": "Hello"}],
        temperature=0.3,
    )
    print(f"✓ LLM responded!")
    
except Exception as e:
    print(f"\n❌ ERROR: {type(e).__name__}: {e}")
    print("\nThis is likely the cause of the 500 error!")
    print("\nSOLUTION:")
    print("1. Start MLflow/LLM service on localhost:5000")
    print("   OR")
    print("2. Set environment variables to use a different LLM:")
    print("   $env:LLM_BASE_URL='https://api.openai.com/v1'")
    print("   $env:LLM_API_KEY='your-key'")
    print("   $env:LLM_MODEL='gpt-3.5-turbo'")
    sys.exit(1)
