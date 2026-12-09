"""Factory for the local Ollama chat model used by every agent."""

from langchain_ollama import ChatOllama

from .config import OLLAMA_BASE_URL, OLLAMA_MODEL


def get_llm(temperature: float = 0.4) -> ChatOllama:
    return ChatOllama(
        model=OLLAMA_MODEL,
        base_url=OLLAMA_BASE_URL,
        temperature=temperature,
    )
