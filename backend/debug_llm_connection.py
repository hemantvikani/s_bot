#!/usr/bin/env python3
"""Debug LLM connectivity and request path."""
import traceback
import os

from openai import OpenAI

print("== LLM Debug Test ==")
print(f"PWD: {os.getcwd()}")
print(f"ENV LLM_BASE_URL: {os.getenv('LLM_BASE_URL')}")
print(f"ENV LLM_API_KEY: {os.getenv('LLM_API_KEY')}")
print(f"ENV LLM_MODEL: {os.getenv('LLM_MODEL')}")

try:
    base_url = os.getenv('LLM_BASE_URL', 'http://10.161.28.123:5000/gateway/mlflow/v1')
    api_key = os.getenv('LLM_API_KEY', '1232')
    model = os.getenv('LLM_MODEL', 'ollama-deepseekr1-14b')
    client = OpenAI(base_url=base_url, api_key=api_key)
    print(f"Client created with base_url={base_url}, model={model}")
    print("Making a test request...")
    response = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": "Hello"}],
        temperature=0.3,
    )
    print("Response type:", type(response))
    if hasattr(response, 'choices') and response.choices:
        choice = response.choices[0]
        print("Choice type:", type(choice))
        print("Choice content:", getattr(choice.message, 'content', None))
        print("Choice raw:", choice)
    else:
        print("No choices returned")
except Exception:
    print("ERROR:")
    traceback.print_exc()
