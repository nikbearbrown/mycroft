"""Shared test isolation."""

import pytest


@pytest.fixture(autouse=True)
def _in_memory_chroma(monkeypatch):
    """Never let tests read or write the real persistent ChromaDB store."""
    from ecis.config.settings import settings
    from ecis.embedding import embedder

    monkeypatch.setattr(settings, "chroma_persist_dir", ":memory:")
    monkeypatch.setattr(embedder, "_chroma_client", None)
    yield
    embedder._chroma_client = None
