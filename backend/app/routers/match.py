from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from ..db import get_session
from ..services.resume_parser import UnsupportedFormat, extract_text
from ..services.stream import run_match_stream

router = APIRouter(prefix="/api", tags=["match"])

MAX_FILE_BYTES = 5 * 1024 * 1024
MAX_TEXT_CHARS = 60_000


@router.post("/match-jobs")
async def match_jobs(
    resume: UploadFile | None = File(default=None),
    resume_text: str | None = Form(default=None),
    session: AsyncSession = Depends(get_session),
):
    filename = "pasted.txt"
    text = ""

    if resume is not None:
        raw = await resume.read()
        if len(raw) > MAX_FILE_BYTES:
            raise HTTPException(status_code=413, detail="Resume too large (max 5 MB)")
        try:
            text = extract_text(resume.filename or "", raw)
        except UnsupportedFormat:
            raise HTTPException(status_code=415, detail="Unsupported file type. Use PDF, DOCX, or TXT.")
        filename = resume.filename or filename
    elif resume_text:
        if len(resume_text) > MAX_TEXT_CHARS:
            raise HTTPException(status_code=413, detail=f"Pasted resume too long (max {MAX_TEXT_CHARS} chars)")
        text = resume_text

    if not text.strip():
        raise HTTPException(status_code=400, detail="Empty resume")

    async def event_source():
        async for chunk in run_match_stream(session, text, filename):
            yield chunk

    return StreamingResponse(
        event_source(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        },
    )
