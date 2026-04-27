import hashlib
import json
from typing import AsyncIterator

import sentry_sdk
from sqlalchemy.ext.asyncio import AsyncSession

from ..config import get_settings
from ..models import MatchResult, MatchSession
from . import cache
from .llm_client import extract_profile, parse_reason_blob, stream_match_reasoning
from .matcher import shortlist_candidates


def _sse(event: str, data: dict | list | str) -> str:
    payload = data if isinstance(data, str) else json.dumps(data)
    return f"event: {event}\ndata: {payload}\n\n"


def _profile_signature(profile_dump: dict) -> str:
    """A stable digest of the parts of the profile that determine fit.
    Surface fields like the candidate's name are excluded."""
    relevant = {
        "skills": sorted(profile_dump.get("skills", [])),
        "years": profile_dump.get("years_experience"),
        "roles": sorted(profile_dump.get("role_keywords", [])),
        "bullets": profile_dump.get("top_bullets", []),
    }
    raw = json.dumps(relevant, sort_keys=True).encode()
    return hashlib.sha256(raw).hexdigest()[:24]


async def run_match_stream(
    session: AsyncSession,
    resume_text: str,
    filename: str,
) -> AsyncIterator[str]:
    settings = get_settings()
    txn = sentry_sdk.start_transaction(op="match", name="run_match_stream")
    txn.set_tag("filename", filename)
    txn.set_data("reasoning_model", settings.reasoning_model)

    cache_hits = 0
    cache_misses = 0

    try:
        yield _sse("status", {"stage": "parsing_resume"})

        try:
            with sentry_sdk.start_span(op="llm.parse", description="extract_profile"):
                profile = await extract_profile(resume_text)
        except Exception as exc:
            sentry_sdk.capture_exception(exc)
            txn.set_status("internal_error")
            yield _sse("error", {"message": "Could not parse the resume. Please try a different file."})
            return

        profile_dump = profile.model_dump()
        yield _sse("profile", profile_dump)

        match_session = MatchSession(
            resume_filename=filename,
            resume_text=resume_text,
            profile_json=profile_dump,
        )
        session.add(match_session)
        await session.flush()

        signature = _profile_signature(profile_dump)
        txn.set_tag("session_id", str(match_session.id))
        txn.set_data("profile_signature", signature)

        yield _sse("status", {"stage": "shortlisting"})
        with sentry_sdk.start_span(op="match.shortlist", description="vector + heuristic"):
            candidates = await shortlist_candidates(session, profile, limit=5)

        if not candidates:
            txn.set_status("not_found")
            yield _sse("error", {"message": "No jobs in database. Run the seed script first."})
            return

        yield _sse(
            "candidates",
            [
                {
                    "job_id": c.job.id,
                    "title": c.job.title,
                    "company": c.job.company,
                    "matched_skills": c.matched_skills,
                    "missing_skills": c.missing_skills,
                    "pre_score": c.pre_score,
                }
                for c in candidates
            ],
        )

        for rank, candidate in enumerate(candidates, start=1):
            job_payload = candidate.job.model_dump()
            yield _sse("match_start", {"rank": rank, "job_id": candidate.job.id, "job": job_payload})

            cache_key = cache.reasoning_key(signature, candidate.job.id, settings.reasoning_model)
            cached_blob = await cache.get(cache_key)
            from_cache = cached_blob is not None
            if from_cache:
                cache_hits += 1
            else:
                cache_misses += 1

            full_blob = ""
            reason_failed = False

            try:
                with sentry_sdk.start_span(op="llm.reason", description=candidate.job.id) as span:
                    span.set_tag("from_cache", from_cache)

                    async for kind, payload in stream_match_reasoning(
                        profile, job_payload, cached_blob=cached_blob
                    ):
                        if kind == "delta":
                            yield _sse("match_delta", {"rank": rank, "job_id": candidate.job.id, "text": payload})
                        else:
                            full_blob = payload
            except Exception as exc:
                # A single candidate failing should not take the whole stream down.
                # We surface a graceful card with the heuristic score and a short note.
                sentry_sdk.capture_exception(exc)
                reason_failed = True
                full_blob = (
                    "Could not generate reasoning for this match (model temporarily unavailable). "
                    "Score below is from the heuristic shortlister."
                )

            if not from_cache and full_blob and not reason_failed:
                await cache.set(cache_key, full_blob)

            if reason_failed:
                reasoning = full_blob
                score = candidate.pre_score
                bullet = ""
            else:
                reasoning, model_score, bullet = parse_reason_blob(full_blob)
                score = float(model_score if model_score is not None else candidate.pre_score)

            session.add(MatchResult(
                session_id=match_session.id,
                job_id=candidate.job.id,
                rank=rank,
                score=score,
                reasoning=reasoning,
                highlight_bullet=bullet,
            ))

            yield _sse("match_complete", {
                "rank": rank,
                "job_id": candidate.job.id,
                "score": score,
                "reasoning": reasoning,
                "highlight_bullet": bullet,
                "matched_skills": candidate.matched_skills,
                "missing_skills": candidate.missing_skills,
                "job": job_payload,
            })

        await session.commit()

        txn.set_data("cache_hits", cache_hits)
        txn.set_data("cache_misses", cache_misses)
        txn.set_data("candidates", len(candidates))
        txn.set_status("ok")

        yield _sse("done", {"session_id": match_session.id, "count": len(candidates)})
    finally:
        txn.finish()
