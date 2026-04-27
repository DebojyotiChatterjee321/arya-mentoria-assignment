import sentry_sdk
from sentry_sdk.integrations.fastapi import FastApiIntegration
from sentry_sdk.integrations.starlette import StarletteIntegration
from sentry_sdk.integrations.sqlalchemy import SqlalchemyIntegration

from .config import get_settings

_initialized = False

# Local variable names that may carry resume text or LLM prompts.
# Anything matching these gets redacted before the event leaves the process.
_PII_LOCAL_NAMES = {
    "resume_text", "raw", "text", "user_prompt", "contents",
    "profile_dump", "profile", "buffered", "blob", "full_blob",
}


def _redact_locals(frames: list[dict]) -> None:
    for frame in frames or []:
        local_vars = frame.get("vars")
        if not isinstance(local_vars, dict):
            continue
        for name in list(local_vars.keys()):
            if name in _PII_LOCAL_NAMES:
                local_vars[name] = "[redacted]"


def _before_send(event: dict, hint: dict) -> dict:
    # Strip request bodies; we never want raw multipart hitting Sentry.
    request = event.get("request") or {}
    if "data" in request:
        request["data"] = "[redacted]"

    for entry in event.get("exception", {}).get("values", []) or []:
        _redact_locals(entry.get("stacktrace", {}).get("frames", []))
    for thread in event.get("threads", {}).get("values", []) or []:
        _redact_locals(thread.get("stacktrace", {}).get("frames", []))

    return event


def init_sentry() -> bool:
    global _initialized
    if _initialized:
        return True

    settings = get_settings()
    if not settings.sentry_dsn:
        return False

    sentry_sdk.init(
        dsn=settings.sentry_dsn,
        environment=settings.sentry_environment,
        traces_sample_rate=settings.sentry_traces_sample_rate,
        send_default_pii=False,
        max_request_body_size="never",
        before_send=_before_send,
        integrations=[
            FastApiIntegration(transaction_style="endpoint"),
            StarletteIntegration(transaction_style="endpoint"),
            SqlalchemyIntegration(),
        ],
    )
    _initialized = True
    return True


def is_enabled() -> bool:
    return _initialized
