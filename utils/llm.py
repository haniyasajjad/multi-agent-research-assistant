"""
utils/llm.py — Single place to swap LLM provider.
All agents import get_llm() from here.
"""

import os
from langchain_groq import ChatGroq


def get_llm(temperature: float = 0.0) -> ChatGroq:
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise ValueError("GROQ_API_KEY not set in .env")

    return ChatGroq(
        groq_api_key=api_key,
        model_name="llama-3.3-70b-versatile",   # best free model on Groq
        temperature=temperature,
    )
