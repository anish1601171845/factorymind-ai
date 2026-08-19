"""
LLM client abstraction. Selecting a provider is purely config-driven
(spec: "Support OpenAI and Anthropic through environment configuration").

Nodes that need an LLM call accept a client via dependency injection
(see graph.py's build_graph(llm=...)) so tests can substitute a fake/stub
client and exercise the full graph topology without a real API key.
"""
from __future__ import annotations

from typing import Protocol

from app.core.config import get_settings


class ChatClient(Protocol):
    def invoke(self, messages: list[dict]) -> str: ...


def get_default_llm() -> ChatClient:
    settings = get_settings()
    if settings.llm_provider == "openai":
        from langchain_openai import ChatOpenAI

        if not settings.openai_api_key:
            raise RuntimeError("LLM_PROVIDER=openai but OPENAI_API_KEY is not set")
        return ChatOpenAI(model=settings.llm_model_openai, api_key=settings.openai_api_key, temperature=0)

    from langchain_anthropic import ChatAnthropic

    if not settings.anthropic_api_key:
        raise RuntimeError("LLM_PROVIDER=anthropic but ANTHROPIC_API_KEY is not set")
    return ChatAnthropic(model=settings.llm_model_anthropic, api_key=settings.anthropic_api_key, temperature=0)
