"""Local embeddings via fastembed (ONNX, no network calls after the first model download)."""
from __future__ import annotations

from functools import lru_cache
from typing import Protocol, Sequence

from .config import settings


class Embedder(Protocol):
    dim: int

    def embed(self, texts: Sequence[str]) -> list[list[float]]: ...


class FastEmbedder:
    def __init__(self, model: str | None = None, dim: int | None = None):
        from fastembed import TextEmbedding

        self.model_name = model or settings.embedding_model
        self.dim = dim or settings.embedding_dim
        self._model = TextEmbedding(model_name=self.model_name)

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        return [v.tolist() for v in self._model.embed(list(texts))]


class OpenAIEmbedder:
    """OpenAI embeddings; `dimensions` shortens the vector so it fits the index."""

    def __init__(self, model: str, dim: int, api_key: str):
        import openai

        self.model_name, self.dim = model, dim
        self._client = openai.OpenAI(api_key=api_key)

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        out: list[list[float]] = []
        items = [t[:30000] or " " for t in texts]
        for i in range(0, len(items), 96):
            res = self._client.embeddings.create(model=self.model_name, input=items[i:i + 96], dimensions=self.dim)
            out += [d.embedding for d in res.data]
        return out


class GeminiEmbedder:
    def __init__(self, model: str, dim: int, api_key: str):
        from google import genai

        self.model_name, self.dim = model, dim
        self._client = genai.Client(api_key=api_key)

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        from google.genai import types

        out: list[list[float]] = []
        items = [t[:30000] or " " for t in texts]
        for i in range(0, len(items), 50):
            res = self._client.models.embed_content(model=self.model_name, contents=items[i:i + 50], config=types.EmbedContentConfig(output_dimensionality=self.dim))
            out += [e.values for e in res.embeddings]
        return out


# The embedding model chosen in Settings (admin); None = the RA_EMBEDDING_* defaults. Applied when the embedder is first used (restart after changing it).
_config: dict | None = None
_key_for = None


def configure_embeddings(config: dict | None, key_for=None) -> None:
    global _config, _key_for
    _config, _key_for = config, key_for
    default_embedder.cache_clear()


def embedding_config() -> dict:
    return _config or {"provider": "local", "model": settings.embedding_model, "dim": settings.embedding_dim}


@lru_cache(maxsize=1)
def default_embedder() -> Embedder:
    cfg = embedding_config()
    if cfg["provider"] == "local":
        return FastEmbedder(cfg["model"], cfg["dim"])
    from .agent.llm import env_key

    key = (_key_for or env_key)(cfg["provider"])
    if not key:
        raise RuntimeError(f"No API key for the {cfg['provider']} embedding model; set it in Settings")
    return (OpenAIEmbedder if cfg["provider"] == "openai" else GeminiEmbedder)(cfg["model"], cfg["dim"], key)


class LazyEmbedder:
    """Embedder handle that loads the model on first use (so constructing services stays cheap)."""

    @property
    def dim(self) -> int:
        return embedding_config()["dim"]

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        return default_embedder().embed(texts)
