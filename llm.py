"""Shared Groq chat model for all agents / chains."""

import os

from dotenv import load_dotenv
from langchain_groq import ChatGroq

load_dotenv()

# create_agent uses native tool-calling — gpt-oss works well here.
# (qwen sometimes emits malformed XML tool calls on Groq.)
DEFAULT_MODEL = "openai/gpt-oss-20b"


def get_llm(*, temperature: float = 0, max_tokens: int = 800) -> ChatGroq:
    """Groq free tier OTPM for this model is tight — keep max_tokens <= 800."""
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise ValueError("Set GROQ_API_KEY in .env")
    return ChatGroq(
        model=DEFAULT_MODEL,
        temperature=temperature,
        api_key=api_key,
        max_tokens=min(max_tokens, 800),
    )
