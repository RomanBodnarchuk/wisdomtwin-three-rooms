"""Explicit loopback-only fixture mode and production configuration checks."""

from __future__ import annotations

import os
from datetime import date
from urllib.parse import urlsplit


DEFAULT_OPENAI_REASONING_EFFORT = "low"
OPENAI_REASONING_EFFORTS = ("low", "medium", "high", "xhigh", "max")
OUTPUT_BUDGET_ERROR = "OPENAI_RESPONSES_MAX_OUTPUT_TOKENS must be an integer between 32 and 32768"


def flag(name: str, default: str = "false") -> bool:
    return os.environ.get(name, default).strip().lower() in {"1", "true", "yes", "on"}


def responses_output_budget(answer_target: int) -> int:
    """Total Responses output budget. It covers reasoning plus visible text, so it is
    separate from query_twin's max_tokens, the visible answer target. Without an
    explicit setting the caller's target is the cap: spending never rises by itself."""
    raw = os.environ.get("OPENAI_RESPONSES_MAX_OUTPUT_TOKENS")
    if raw is None:
        return answer_target
    try:
        value = int(raw)
    except ValueError:
        raise RuntimeError(OUTPUT_BUDGET_ERROR) from None
    if not 32 <= value <= 32768:
        raise RuntimeError(OUTPUT_BUDGET_ERROR)
    return value


def openai_reasoning_effort() -> str:
    raw = os.environ.get("OPENAI_REASONING_EFFORT", "").strip().lower()
    if not raw:
        return DEFAULT_OPENAI_REASONING_EFFORT
    if raw not in OPENAI_REASONING_EFFORTS:
        raise RuntimeError("OPENAI_REASONING_EFFORT must be one of " + ", ".join(OPENAI_REASONING_EFFORTS))
    return raw


def legal_effective_date() -> date | None:
    """The date the operator adopted the hosted policies. Unset means they are not in effect."""
    raw = os.environ.get("LEGAL_PAGES_EFFECTIVE_DATE", "").strip()
    if not raw:
        return None
    try:
        return date.fromisoformat(raw)
    except ValueError:
        raise RuntimeError("LEGAL_PAGES_EFFECTIVE_DATE must be a date such as 2027-01-15") from None


def local_test_mode() -> bool:
    if os.environ.get("WISDOMTWIN_ENV") not in {"local", "test"}:
        return False
    if os.environ.get("HOST", "127.0.0.1") not in {"127.0.0.1", "localhost", "::1"}:
        return False
    for name in ("PUBLIC_BASE_URL", "RAILWAY_PUBLIC_URL"):
        value = os.environ.get(name, "").strip()
        if value:
            url = urlsplit(value)
            if url.scheme != "http" or url.hostname not in {"127.0.0.1", "localhost", "::1"} or url.username:
                return False
    return True


def validate_runtime() -> None:
    if (flag("WISDOMTWIN_USE_FIXTURES") or flag("WISDOMTWIN_AUTH_DISABLED")) and not local_test_mode():
        raise RuntimeError("Fixture and auth-disabled modes require WISDOMTWIN_ENV=local/test and a loopback host/origin")
    openai_reasoning_effort()
    responses_output_budget(512)
    legal_effective_date()
    if flag("WISDOMTWIN_ALLOW_PAID_MODEL_APIS") and os.environ.get("WISDOMTWIN_GENERATION_MODE") == "responses" \
            and os.environ.get("OPENAI_RESPONSES_MAX_OUTPUT_TOKENS") is None:
        # The caller's answer target alone is spent on reasoning, so every billed call would fail.
        raise RuntimeError("Responses generation requires an explicit OPENAI_RESPONSES_MAX_OUTPUT_TOKENS")
    # Lazy: auth_provider imports this module. A malformed allowlist then fails
    # deploy.sh --check and admin.py, not only the web service at startup.
    from auth_provider import metadata_document_client_ids

    metadata_document_client_ids()
    if not local_test_mode():
        from oauth_connectors import public_base_url

        if not public_base_url().startswith("https://"):
            raise RuntimeError("Production requires a configured HTTPS PUBLIC_BASE_URL")
        for name in ("DATABASE_URL", "REDIS_URL", "CONNECTOR_TOKEN_KEY"):
            if not os.environ.get(name, "").strip():
                raise RuntimeError(f"Production requires {name}")
        static_client = [bool(os.environ.get(name, "").strip()) for name in ("OAUTH_CLIENT_ID", "OAUTH_REDIRECT_URIS")]
        if any(static_client) != all(static_client):
            raise RuntimeError("Set OAUTH_CLIENT_ID and OAUTH_REDIRECT_URIS together")
        if not any(static_client) and not metadata_document_client_ids():
            raise RuntimeError("Production requires OAUTH_CIMD_CLIENT_IDS, or OAUTH_CLIENT_ID with OAUTH_REDIRECT_URIS")
