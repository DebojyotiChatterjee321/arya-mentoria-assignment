import json
import re
from typing import AsyncIterator

from google import genai
from google.genai import types

from ..config import get_settings
from ..schemas import ResumeProfile

settings = get_settings()
_client: genai.Client | None = None


def _client_or_raise() -> genai.Client:
    global _client
    if _client is not None:
        return _client
    key = (settings.gemini_api_key or "").strip()
    if not key:
        raise RuntimeError("GEMINI_API_KEY is not set. See backend/.env.example.")
    _client = genai.Client(api_key=key)
    return _client


PROFILE_SYSTEM = """You are a careful resume analyst. Extract a structured profile from the resume text.
Return ONLY a single JSON object, no prose, no code fences. Use this schema:
{
  "name": string,
  "headline": string,
  "summary": string,
  "skills": string[],
  "years_experience": number,
  "role_keywords": string[],
  "top_bullets": string[],
  "location_preference": string
}
Guidance:
- skills: concrete tools, languages, frameworks, platforms. Lowercase, deduplicated.
- role_keywords: roles the candidate is suited for or targeting (e.g. "backend engineer", "ai engineer").
- top_bullets: 4 to 6 of the strongest impact bullets, copied or lightly normalized from the resume.
- years_experience: integer or float years of professional work.
- location_preference: city or "remote" or "" if unstated.
"""


def _strip_fences(text: str) -> str:
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```[a-zA-Z]*\n", "", text)
        text = re.sub(r"\n```$", "", text)
    return text.strip()


async def extract_profile(resume_text: str) -> ResumeProfile:
    response = await _client_or_raise().aio.models.generate_content(
        model=settings.parse_model,
        contents=resume_text[:18000],
        config=types.GenerateContentConfig(
            system_instruction=PROFILE_SYSTEM,
            response_mime_type="application/json",
            temperature=0.2,
            max_output_tokens=8192,
            # Structured extraction does not benefit from thinking; route the budget to JSON.
            thinking_config=types.ThinkingConfig(thinking_budget=0),
        ),
    )
    raw = _strip_fences((response.text or "").strip())
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", raw, re.DOTALL)
        if not match:
            raise
        data = json.loads(match.group(0))
    return ResumeProfile(**data)


META_SEP = "<<<META>>>"

REASON_SYSTEM = f"""You are an expert technical recruiter writing for the candidate.
Given a candidate profile and a single job, produce a short fit analysis.

Output format, in this exact order, no code fences, no extra headings:
1. The reasoning paragraph: 2 to 3 short sentences, plain prose, no bullet points.
2. The literal separator on its own line: {META_SEP}
3. A line: SCORE: <integer 0 to 100>
4. A line: BULLET: <one specific resume bullet to feature in a cover letter for this role>

Rules:
- Be specific. Reference actual skills and experience, not generic praise.
- BULLET must be copied or tightly paraphrased from the candidate's top_bullets.
- Reasoning is candid. If a real gap exists, name it briefly.
- Do not output JSON. Do not output anything before the reasoning paragraph.
"""


async def stream_match_reasoning(
    profile: ResumeProfile,
    job: dict,
    cached_blob: str | None = None,
) -> AsyncIterator[tuple[str, str]]:
    """Stream reasoning text. If `cached_blob` is provided, replay it as fake
    deltas instead of calling the model. The caller is responsible for cache
    lookup and storage; this function only knows how to fake-stream."""
    if cached_blob is not None:
        async for ev in _replay_cached(cached_blob):
            yield ev
        return

    user_prompt = (
        "CANDIDATE PROFILE:\n"
        f"{profile.model_dump_json(indent=2)}\n\n"
        "JOB:\n"
        f"{json.dumps(job, indent=2)}"
    )

    config = types.GenerateContentConfig(
        system_instruction=REASON_SYSTEM,
        temperature=0.4,
        max_output_tokens=4096,
    )

    buffered = ""
    emitted = 0
    meta_reached = False

    stream = await _client_or_raise().aio.models.generate_content_stream(
        model=settings.reasoning_model,
        contents=user_prompt,
        config=config,
    )

    async for chunk in stream:
        text = chunk.text or ""
        if not text:
            continue
        buffered += text

        if meta_reached:
            continue

        sep = buffered.find(META_SEP)
        if sep != -1:
            if sep > emitted:
                yield "delta", buffered[emitted:sep].rstrip()
                emitted = sep
            meta_reached = True
            continue

        # Hold back len(META_SEP)-1 chars in case the sentinel straddles two chunks.
        safe = len(buffered) - (len(META_SEP) - 1)
        if safe > emitted:
            yield "delta", buffered[emitted:safe]
            emitted = safe

    yield "final", buffered


async def _replay_cached(blob: str) -> AsyncIterator[tuple[str, str]]:
    """Walk a cached reasoning blob out as if the model were streaming it.
    Uses the same sentinel logic so the UI behaves identically on a hit."""
    sep = blob.find(META_SEP)
    reasoning = blob[:sep].rstrip() if sep != -1 else blob

    chunk_size = 24
    for i in range(0, len(reasoning), chunk_size):
        yield "delta", reasoning[i : i + chunk_size]
    yield "final", blob


def parse_reason_blob(blob: str) -> tuple[str, float | None, str]:
    sep = blob.find(META_SEP)
    if sep == -1:
        return blob.strip(), None, ""

    reasoning = blob[:sep].strip()
    score: float | None = None
    bullet = ""

    for line in blob[sep + len(META_SEP):].splitlines():
        s = line.strip()
        if s.upper().startswith("SCORE:"):
            try:
                score = float(re.findall(r"-?\d+(?:\.\d+)?", s)[0])
            except (IndexError, ValueError):
                pass
        elif s.upper().startswith("BULLET:"):
            bullet = s.split(":", 1)[1].strip()

    return reasoning, score, bullet
