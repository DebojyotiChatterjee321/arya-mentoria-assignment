"""Load jobs.json into the database. Run with: python -m app.seed

If GEMINI_API_KEY is set, this also computes job embeddings used for the
vector first-stage of shortlisting. Without an API key the rows are
inserted without embeddings; the matcher then falls back to its
heuristic-only path.
"""
import asyncio
import json
from pathlib import Path

from sqlalchemy import delete, select

from .config import get_settings
from .db import Base, SessionLocal, engine
from .models import Job
from .services import embeddings as emb

DATA_FILE = Path(__file__).parent / "data" / "jobs.json"


def _salary_label(record: dict) -> str:
    if "salary_range_inr_lpa" in record:
        return f"INR {record['salary_range_inr_lpa']} LPA"
    if "salary_range_usd" in record:
        return f"USD {record['salary_range_usd']}"
    return ""


async def _build_embeddings_if_possible(rows: list[Job]) -> int:
    if not get_settings().gemini_api_key:
        return 0

    texts = [emb.job_to_text(r) for r in rows]
    vectors = await emb.embed_many(texts)
    for row, vec in zip(rows, vectors):
        row.embedding = vec
    return len(vectors)


async def seed() -> tuple[int, int]:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    payload = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    records = payload.get("jobs", [])

    async with SessionLocal() as session:
        await session.execute(delete(Job))

        rows = [
            Job(
                id=r["id"],
                title=r["title"],
                company=r["company"],
                location=r.get("location", ""),
                remote=r.get("remote", "onsite"),
                experience_min_years=int(r.get("experience_min_years", 0)),
                experience_max_years=int(r.get("experience_max_years", 99)),
                salary=_salary_label(r),
                posted_date=r.get("posted_date", ""),
                skills_required=r.get("skills_required", []),
                description=r.get("description", ""),
                apply_url=r.get("apply_url", ""),
            )
            for r in records
        ]
        session.add_all(rows)
        await session.flush()

        embedded = await _build_embeddings_if_possible(rows)
        await session.commit()

    return len(records), embedded


if __name__ == "__main__":
    inserted, embedded = asyncio.run(seed())
    if embedded:
        print(f"Seeded {inserted} jobs ({embedded} with embeddings).")
    else:
        print(f"Seeded {inserted} jobs (no embeddings; set GEMINI_API_KEY and re-run to enable vector retrieval).")
