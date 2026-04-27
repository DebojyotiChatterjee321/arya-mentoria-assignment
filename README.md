# Arya Job Matcher

Resume to job matcher built for the Mentoria / Arya take-home assignment.

Drop a resume in. The backend parses it with Gemini, narrows the job pool with vector retrieval, scores the survivors with explicit heuristics, and streams reasoning for the top 5 back to the UI as the model thinks.

**Stack:** FastAPI, PostgreSQL or SQLite, Redis, Gemini 2.5 Flash + `gemini-embedding-001`, Sentry, React + Vite + Tailwind, Server-Sent Events.

## Demo flow

1. Upload a PDF, DOCX, or paste resume text.
2. Stage bar moves through `parsing_resume` → `shortlisting` → `matching`.
3. Five job cards appear with skeleton loaders, then fill in as Gemini streams the reasoning.
4. Each finished card shows a fit score, a 2 to 3 sentence rationale, the bullet to highlight in a cover letter, and matched / missing skills.

## Quick start

There are two run modes. Each has its own env template:

| Mode | Env file you copy | What runs |
|---|---|---|
| Local (uvicorn + Vite) | `backend/.env.example` → `backend/.env` | Backend on :8000, frontend on :5173, SQLite by default |
| Docker Compose | `./.env.example` → `./.env` (repo root) | Backend, frontend, Postgres + pgvector, Redis |

Get a Gemini key at https://aistudio.google.com/apikey before either path.

### Local

Backend:

```bash
cd backend
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                # then set GEMINI_API_KEY in .env
python -m app.seed                  # seeds 25 jobs and computes embeddings
uvicorn app.main:app --reload --port 8000
```

Frontend (in a second terminal):

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. Vite proxies `/api` to `localhost:8000`.

The default `DATABASE_URL` is SQLite, so no Postgres install is required. `REDIS_URL` and `SENTRY_DSN` are optional and degrade to no-ops when unset.

### Docker Compose

```bash
cp .env.example .env                # then set GEMINI_API_KEY and POSTGRES_PASSWORD
docker compose up --build
docker compose exec backend python -m app.seed
```

Open http://localhost:8080. Compose brings up Postgres (with the `pgvector` extension image), Redis, the FastAPI backend, and an nginx-fronted frontend. Compose refuses to start if `POSTGRES_PASSWORD` or `GEMINI_API_KEY` are missing.

## Architecture

```
                                    ┌──────────────────────────────────────┐
                                    │           Browser (Vite/Nginx)       │
                                    │  ┌────────────────────────────────┐  │
                                    │  │ App.tsx state machine          │  │
                                    │  │ ResumeDropzone, StageBar,      │  │
                                    │  │ ProfileSummary, JobCard×5      │  │
                                    │  └──────────────┬─────────────────┘  │
                                    │     lib/sse.ts: streamMatch()        │
                                    └─────────────────┬────────────────────┘
                                                      │ POST multipart  /  SSE back
                                                      ▼
                       ┌────────────────────────────────────────────────────┐
                       │                  FastAPI (uvicorn)                 │
                       │                                                    │
                       │  routers/match.py        services/resume_parser.py │
                       │           │                                        │
                       │           ▼                                        │
                       │  services/stream.py     ◀── orchestrator           │
                       │     │                                              │
                       │     ├── llm_client.extract_profile()        ──┐    │
                       │     ├── matcher.shortlist_candidates()       │    │
                       │     │      ├── embeddings.embed_one()        │    │
                       │     │      └── embeddings.cosine_top_k()     │    │
                       │     └── llm_client.stream_match_reasoning()  │    │
                       │                                              │    │
                       │  observability.py (Sentry txn)               │    │
                       │  services/cache.py (Redis)                   │    │
                       └─────────────┬────────────────────────────────┼────┘
                                     │                                │
                                     ▼                                ▼
                       ┌──────────────────────┐         ┌────────────────────────┐
                       │ Postgres + pgvector  │         │  Google Gemini API     │
                       │  (or SQLite for dev) │         │   2.5 Flash + embed    │
                       └──────────────────────┘         └────────────────────────┘
                                     │
                                     ▼
                            ┌─────────────────┐
                            │      Redis      │
                            │ reasoning cache │
                            └─────────────────┘
```

### Pipeline

1. **Resume ingest.** PDF, DOCX, or plain text. Extraction via `pypdf` and `python-docx`.
2. **Profile extraction.** `gemini-2.5-flash` parses the resume into a typed `ResumeProfile` (skills, years, role keywords, top bullets). JSON mode is enforced via `response_mime_type="application/json"`. Thinking is disabled for this step so the full token budget goes to the structured payload.
3. **Two-stage shortlisting.**
   - *Stage 1, vector retrieval.* `gemini-embedding-001` embeds the parsed profile. We cosine-rank it against the precomputed job embeddings and keep the top 12. Vectors are stored as JSON for portability across SQLite and Postgres; on Postgres at scale, swap the column type to `pgvector.Vector(N)` and the cosine call to `ORDER BY embedding <=> :q LIMIT k`.
   - *Stage 2, heuristic rerank.* Skill set overlap (60%), experience-range fit (25%), role-keyword presence (15%). Cheap, interpretable, and produces the matched / missing skill chips the UI shows.
4. **Reasoning.** For each of the top 5, `gemini-2.5-flash` produces a 2 to 3 sentence rationale, a 0 to 100 score, and the resume bullet to feature in a cover letter. The model emits prose first, then a `<<<META>>>` sentinel, then key-value lines for score and bullet. The server slices the stream around the sentinel so the prose reaches the UI without leaking JSON tokens.
5. **Caching.** The reasoning blob is cached in Redis under a `sha256` of `(profile signature, job_id, model)`. On a hit we replay the cached blob as fake deltas, so the UI's typing effect still works and the user gets instant matches when the same resume is re-submitted. Cache misses store the blob with a 24-hour TTL.
6. **Streaming.** FastAPI returns `text/event-stream`. Events: `status`, `profile`, `candidates`, `match_start`, `match_delta`, `match_complete`, `done`, `error`. The React client parses SSE manually because `EventSource` does not support POST with multipart.
7. **Observability.** A single Sentry transaction wraps `run_match_stream`. Inside, three spans: `llm.parse`, `match.shortlist`, and one `llm.reason` span per candidate (tagged `from_cache=true|false`). The transaction carries `session_id`, `profile_signature`, `cache_hits`, `cache_misses`, and `reasoning_model` as data fields.
8. **Persistence.** Each session writes a `match_sessions` row plus five `match_results` rows.

### Decisions and tradeoffs

| Decision | Why |
|---|---|
| Google Gemini 2.5 | Native JSON mode for structured extraction, free tier covers Flash for parse + reasoning + embeddings, async streaming via `client.aio.models.generate_content_stream()`. Pro is a one-line config swap when budget allows. |
| Vector retrieval, then heuristic rerank | The vector stage catches semantic relevance (e.g. an "AI Engineer" role even when the resume calls itself a "Backend Engineer building LLM agents"). The heuristic stage gives us interpretable matched / missing skill lists for free. Doing it the other way around throws away the vector signal during rerank. |
| Embeddings in JSON, not pgvector | The brief permits an in-memory alternative when justified. With 25 jobs and a NumPy cosine call, retrieval is sub-millisecond and the same code runs on SQLite or Postgres unchanged. The path to pgvector is a column-type swap and a one-line query change, documented above. |
| Reasoning cache only, not profile cache | The profile is cheap to extract (one Flash call, no streaming) and is a function of the input file. The reasoning is the slow part - five Pro-class calls in series. Caching that gives the largest user-visible win. |
| Redis as a no-op when `REDIS_URL` is unset | Local dev runs without infra. Compose wires Redis automatically. |
| Sentry off when `SENTRY_DSN` is unset | Same reason. The integration is fully wired but only initializes when configured. |
| SSE over WebSockets | One-way push is enough. SSE plays well with HTTP infra. Reconnect is built into the protocol. |
| Plain-text reasoning + meta sentinel | Streaming JSON leaks `{`, `"`, and key names into the UI. Asking the model for prose first, then a sentinel, then key-value lines, lets the typing effect render naturally. |
| No LangChain / LangGraph | Single-step orchestration. Two `generate_content` calls plus an embedding call. The framework would have been ceremony, not value. |
| SQLAlchemy 2.0 async + asyncpg | FastAPI is async, the LLM calls are async, the DB driver should be too. |
| SQLite as the default `DATABASE_URL` | Lets the project run on a fresh checkout without a database install. The Postgres URL is one line away in `.env`. |

### What I would do with another week

- True pgvector column on the production Postgres path. The matcher already separates the retrieval step from the rerank, so this is a column swap and a one-line query change.
- Streaming the resume parse step (token by token), so the profile card fills in progressively too.
- Cover letter generation as a follow-up endpoint, also streamed, with the highlighted bullet pre-seeded.
- Tests around the scoring blend and cache invalidation. Integration tests for the LLM steps with recorded fixtures rather than hand-mocked responses.
- Auth and a history page. The `match_sessions` table is already in place.
- Move from `Base.metadata.create_all` to Alembic migrations.

### Known limitations

- 5 MB resume size cap is hard-coded.
- If the model ignores the meta format on a given job, the score falls back to the heuristic pre-score. Reasoning still renders.
- Skill matching is case-insensitive set overlap. `node.js` and `node` do not unify; a small synonym map would help.
- Embeddings are recomputed on every `python -m app.seed` run. With 25 jobs that takes a few seconds; for a real catalog we would only re-embed rows whose text changed.
- No retry or backoff on Gemini calls beyond the SDK defaults.

## Project layout

```
arya-mentoria/
├── backend/
│   ├── app/
│   │   ├── data/jobs.json          seed source
│   │   ├── routers/
│   │   │   ├── jobs.py             GET /api/jobs
│   │   │   └── match.py            POST /api/match-jobs (SSE)
│   │   ├── services/
│   │   │   ├── cache.py            Redis async wrapper, no-op without REDIS_URL
│   │   │   ├── embeddings.py       Gemini embed + numpy cosine top-k
│   │   │   ├── llm_client.py       parse + reasoning stream + cache replay
│   │   │   ├── matcher.py          vector retrieval + heuristic scorer
│   │   │   ├── resume_parser.py    pdf, docx, txt extraction
│   │   │   └── stream.py           SSE event sequencer + Sentry transaction
│   │   ├── config.py
│   │   ├── db.py
│   │   ├── main.py
│   │   ├── models.py               Job (with embedding column), MatchSession, MatchResult
│   │   ├── observability.py        Sentry init
│   │   ├── schemas.py
│   │   └── seed.py
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── components/             Hero, ResumeDropzone, StageBar,
│   │   │                           ProfileSummary, JobCard, MatchResults
│   │   ├── lib/                    types.ts, sse.ts
│   │   ├── App.tsx
│   │   └── main.tsx
│   ├── Dockerfile
│   ├── nginx.conf
│   └── vite.config.ts
├── docker-compose.yml
└── README.md
```

## API

### `POST /api/match-jobs`

Multipart form. Either `resume` (file) or `resume_text` (string). Returns `text/event-stream`.

| Event | Data |
|---|---|
| `status` | `{ "stage": "parsing_resume" \| "shortlisting" }` |
| `profile` | full `ResumeProfile` JSON |
| `candidates` | `[{ job_id, title, company, matched_skills, missing_skills, pre_score }]` |
| `match_start` | `{ rank, job_id, job }` |
| `match_delta` | `{ rank, job_id, text }`, reasoning tokens |
| `match_complete` | `{ rank, score, reasoning, highlight_bullet, job, matched_skills, missing_skills }` |
| `done` | `{ session_id, count }` |
| `error` | `{ message }` |

### `GET /api/jobs`

Returns the full job table. Useful as a sanity check after seeding.

## Configuration

`Scope` indicates which env file the variable belongs in: `local` for `backend/.env`, `compose` for `./.env`, `both` if you'd commonly set it in either.

| Variable | Scope | Default | Notes |
|---|---|---|---|
| `GEMINI_API_KEY` | both | required | https://aistudio.google.com/apikey |
| `POSTGRES_USER` / `POSTGRES_PASSWORD` / `POSTGRES_DB` | compose | required | Used by the `db` service and to assemble `DATABASE_URL`. |
| `DATABASE_URL` | local | `sqlite+aiosqlite:///./arya.db` | Async SQLAlchemy URL. In Compose this is assembled from `POSTGRES_*`. |
| `REDIS_URL` | local | unset | Cache is a no-op when unset. Compose sets this to `redis://redis:6379/0` automatically. |
| `SENTRY_DSN` | both | unset | Observability hooks are no-ops when unset. |
| `SENTRY_ENVIRONMENT` | both | `dev` | Free-form environment tag. |
| `SENTRY_TRACES_SAMPLE_RATE` | both | `1.0` | Drop to `0.1` or lower in production. |
| `ALLOWED_ORIGINS` | both | `http://localhost:5173` | Comma-separated list. |
| `PARSE_MODEL` | both | `gemini-2.5-flash` | Structured extraction. |
| `REASONING_MODEL` | both | `gemini-2.5-flash` | User-facing reasoning. Swap to `gemini-2.5-pro` once billing is enabled. |
| `EMBEDDING_MODEL` | both | `gemini-embedding-001` | Vector retrieval. |
| `CACHE_TTL_SECONDS` | both | `86400` | Reasoning cache TTL. |

## Security posture

- All secrets live in `.env` files, which are in `.gitignore` (both at the repo root and per-service). Nothing sensitive is committed.
- Compose refuses to start without the required secrets (`POSTGRES_PASSWORD`, `GEMINI_API_KEY`) thanks to the `:?` directive on those env references.
- The frontend bundle has no `VITE_*` variables, so no key reaches the browser. All Gemini calls go through the backend.
- Postgres and Redis are not published to the host in Compose; only the backend can reach them on the internal network.
- Request bodies are bounded: 5 MB for file uploads, 60 000 characters for pasted text.
- CORS is restricted to the configured origin list, with explicit method and header allowlists.
- Default response headers: `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`.
- Errors returned to the client are generic. The full exception goes to Sentry with a `before_send` hook that redacts request bodies and any local variables that could carry resume content (`resume_text`, `raw`, `user_prompt`, `buffered`, etc.).
- Resume bytes are read once into memory, parsed, then the bytes are dropped. The parsed text and profile are persisted on `match_sessions` for replay; for production this row should either be encrypted at rest or expired with a short TTL.
- Out of scope for the take-home: API authentication, rate limiting, and TLS termination. In production these belong at the reverse proxy / API gateway.
