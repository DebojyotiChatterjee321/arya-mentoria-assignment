"""Gemini embeddings + cosine search.

Embeddings are stored as a JSON list of floats on the `jobs.embedding` column.
For >1k jobs, swap that column to a pgvector `Vector(N)` and replace
`cosine_top_k` with `ORDER BY embedding <=> :q LIMIT k`. The orchestrator
does not need to change.
"""
import asyncio
from typing import Iterable

import numpy as np

from .llm_client import _client_or_raise
from ..config import get_settings
from ..schemas import ResumeProfile

settings = get_settings()

_RETRYABLE_STATUS = {429, 500, 503}
_BATCH_SIZE = 8


async def _embed_batch(texts: list[str]) -> list[list[float]]:
    client = _client_or_raise()
    result = await client.aio.models.embed_content(
        model=settings.embedding_model,
        contents=texts,
    )
    return [list(e.values) for e in result.embeddings]


async def embed_many(texts: list[str]) -> list[list[float]]:
    """Embed a list of strings in small batches. Order is preserved."""
    out: list[list[float]] = []
    for i in range(0, len(texts), _BATCH_SIZE):
        batch = texts[i : i + _BATCH_SIZE]
        out.extend(await _embed_batch(batch))
        if i + _BATCH_SIZE < len(texts):
            # Free-tier rate limit is generous but not infinite.
            await asyncio.sleep(0.2)
    return out


async def embed_one(text: str) -> list[float]:
    vectors = await _embed_batch([text])
    return vectors[0]


def job_to_text(job: dict | object) -> str:
    """Compact text used for the job's embedding.

    Keeping it short and structured tends to give a sharper signal than
    embedding the full description, which is mostly company boilerplate.
    """
    title = getattr(job, "title", None) or job["title"]
    company = getattr(job, "company", None) or job["company"]
    skills = getattr(job, "skills_required", None) or job.get("skills_required", []) or []
    description = getattr(job, "description", None) or job["description"]

    skill_str = ", ".join(skills) if skills else ""
    snippet = description[:600] if description else ""
    return f"{title} at {company}. Skills: {skill_str}. {snippet}"


def profile_to_text(profile: ResumeProfile) -> str:
    skills = ", ".join(profile.skills) if profile.skills else ""
    roles = ", ".join(profile.role_keywords) if profile.role_keywords else ""
    bullets = " ".join(profile.top_bullets[:4]) if profile.top_bullets else ""
    return (
        f"{profile.headline}. Looking for: {roles}. "
        f"Skills: {skills}. "
        f"Highlights: {bullets}"
    ).strip()


def cosine_top_k(
    query: list[float],
    candidates: Iterable[tuple[str, list[float]]],
    k: int,
) -> list[tuple[str, float]]:
    q = np.asarray(query, dtype=np.float32)
    q_norm = float(np.linalg.norm(q)) or 1.0

    scored: list[tuple[str, float]] = []
    for cid, vec in candidates:
        if not vec:
            continue
        v = np.asarray(vec, dtype=np.float32)
        denom = float(np.linalg.norm(v)) * q_norm
        if denom == 0:
            continue
        scored.append((cid, float(np.dot(q, v) / denom)))

    scored.sort(key=lambda x: x[1], reverse=True)
    return scored[:k]
