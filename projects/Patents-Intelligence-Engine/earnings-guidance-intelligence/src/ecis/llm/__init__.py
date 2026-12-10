"""Backend-agnostic LLM chat client (Ollama or any OpenAI-compatible API)."""

from ecis.llm.client import ChatResult, chat

__all__ = ["ChatResult", "chat"]
