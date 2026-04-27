"""Two-stage shortlister.

Stage 1 (vector): cosine similarity between the resume profile embedding and
job embeddings. Narrows the pool to the most semantically relevant jobs.
Skipped automatically if jobs were seeded without embeddings.

Stage 2 (heuristic): explicit skill overlap, experience-range fit, and role
keyword presence. Cheap, interpretable, and gives us the matched / missing
skill chips the UI shows.

The brief recommends pgvector. We store embeddings as JSON for portability
across SQLite and Postgres. On Postgres at scale, swap the column type to
`pgvector.Vector(N)` and the cosine call to a SQL `ORDER BY embedding <=>`.
"""
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from . import embeddings as emb
from ..models import Job
from ..schemas import CandidateScore, JobOut, ResumeProfile


def _normalize(values: list[str]) -> set[str]:
    return {v.strip().lower() for v in values if v and v.strip()}


def _skill_overlap_score(resume_skills: set[str], job_skills: set[str]) -> float:
    if not job_skills:
        return 0.0
    return len(resume_skills & job_skills) / len(job_skills)


def _experience_fit(years: float, lo: int, hi: int) -> float:
    if lo <= years <= hi:
        return 1.0
    if years < lo:
        return max(0.0, 1.0 - (lo - years) / 4.0)
    return max(0.4, 1.0 - (years - hi) / 6.0)


def _role_keyword_hit(role_keywords: set[str], title: str, description: str) -> float:
    if not role_keywords:
        return 0.0
    haystack = f"{title} {description}".lower()
    hits = sum(1 for k in role_keywords if k in haystack)
    return min(1.0, hits / max(1, len(role_keywords)))


def _score_jobs(profile: ResumeProfile, jobs: list[Job]) -> list[CandidateScore]:
    resume_skills = _normalize(profile.skills)
    role_keywords = _normalize(profile.role_keywords)

    out: list[CandidateScore] = []
    for job in jobs:
        job_skills = _normalize(job.skills_required or [])
        skill_score = _skill_overlap_score(resume_skills, job_skills)
        exp_score = _experience_fit(
            profile.years_experience, job.experience_min_years, job.experience_max_years
        )
        role_score = _role_keyword_hit(role_keywords, job.title, job.description)

        pre_score = (0.6 * skill_score) + (0.25 * exp_score) + (0.15 * role_score)

        out.append(
            CandidateScore(
                job=JobOut.model_validate(job),
                pre_score=round(pre_score * 100, 2),
                matched_skills=sorted(resume_skills & job_skills),
                missing_skills=sorted(job_skills - resume_skills),
            )
        )
    return out


async def _vector_shortlist(
    session: AsyncSession,
    profile: ResumeProfile,
    pool: int,
) -> list[Job] | None:
    has_any = await session.scalar(
        select(Job).where(Job.embedding.is_not(None)).limit(1)
    )
    if has_any is None:
        return None

    query_vec = await emb.embed_one(emb.profile_to_text(profile))

    rows = (await session.execute(select(Job))).scalars().all()
    embedded = [(r.id, r.embedding) for r in rows if r.embedding]
    if not embedded:
        return None

    top = emb.cosine_top_k(query_vec, embedded, k=pool)
    keep_ids = {jid for jid, _ in top}
    by_id = {r.id: r for r in rows}
    return [by_id[jid] for jid, _ in top if jid in by_id]


async def shortlist_candidates(
    session: AsyncSession,
    profile: ResumeProfile,
    limit: int = 5,
    vector_pool: int = 12,
) -> list[CandidateScore]:
    """Return the top `limit` candidates after vector retrieval + heuristic rerank."""
    jobs = await _vector_shortlist(session, profile, pool=vector_pool)
    if jobs is None:
        jobs = (await session.execute(select(Job))).scalars().all()

    scored = _score_jobs(profile, jobs)
    scored.sort(key=lambda c: c.pre_score, reverse=True)
    return scored[:limit]
