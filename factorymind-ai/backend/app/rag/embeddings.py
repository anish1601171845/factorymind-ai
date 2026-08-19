"""
Embedding provider abstraction.

Three interchangeable backends, selected via EMBEDDING_PROVIDER:

  - "local"  : dependency-free feature-hashing embedding (this module).
               No network calls, no model download -- works anywhere,
               including network-restricted CI/sandbox environments. This
               is what ships as the default so the project runs out of the
               box with zero external dependencies for the RAG path.
  - "st"     : sentence-transformers (all-MiniLM-L6-v2). Higher retrieval
               quality, requires downloading the model from huggingface.co
               on first run.
  - "openai" : OpenAI text-embedding-3-small via API. Requires OPENAI_API_KEY.

All three return L2-normalized float vectors of app.core.config's
embedding_dim, so they're drop-in compatible with the same pgvector column.
Swap providers by changing EMBEDDING_PROVIDER in .env -- no schema change
needed as long as embedding_dim stays consistent for a given deployment.
"""
from __future__ import annotations

import hashlib
import re
from functools import lru_cache

import numpy as np

from app.core.config import get_settings

_TOKEN_RE = re.compile(r"[a-z0-9]+")


def _tokenize(text: str) -> list[str]:
    return _TOKEN_RE.findall(text.lower())


def _hash_token(token: str, dim: int) -> tuple[int, float]:
    """Deterministic signed hashing trick (Weinberger et al.) -- index + sign per token."""
    h = hashlib.md5(token.encode("utf-8")).hexdigest()
    idx = int(h[:8], 16) % dim
    sign = 1.0 if int(h[8], 16) % 2 == 0 else -1.0
    return idx, sign


def local_hashing_embedding(text: str, dim: int) -> list[float]:
    """
    Bag-of-words feature hashing with unigrams + bigrams. Not as semantically
    rich as a trained transformer, but genuinely captures lexical overlap
    (shared technical terms like "bearing", "vibration", "coolant") which is
    exactly what manual-lookup retrieval leans on, and it's fully offline.
    """
    tokens = _tokenize(text)
    bigrams = [f"{a}_{b}" for a, b in zip(tokens, tokens[1:])]
    vec = np.zeros(dim, dtype=np.float32)
    for tok in tokens + bigrams:
        idx, sign = _hash_token(tok, dim)
        vec[idx] += sign
    norm = np.linalg.norm(vec)
    if norm > 0:
        vec = vec / norm
    return vec.tolist()


@lru_cache(maxsize=1)
def _st_model():
    from sentence_transformers import SentenceTransformer

    settings = get_settings()
    return SentenceTransformer(settings.embedding_model)


def sentence_transformer_embedding(text: str, dim: int) -> list[float]:
    model = _st_model()
    vec = model.encode(text, normalize_embeddings=True)
    return vec.tolist()[:dim]


def openai_embedding(text: str, dim: int) -> list[float]:
    from openai import OpenAI

    settings = get_settings()
    client = OpenAI(api_key=settings.openai_api_key)
    resp = client.embeddings.create(model="text-embedding-3-small", input=text, dimensions=dim)
    return resp.data[0].embedding


def embed_text(text: str) -> list[float]:
    settings = get_settings()
    dim = settings.embedding_dim
    if settings.embedding_provider == "openai":
        return openai_embedding(text, dim)
    if settings.embedding_provider == "st":
        return sentence_transformer_embedding(text, dim)
    return local_hashing_embedding(text, dim)
