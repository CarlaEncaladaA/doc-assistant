"""
Simple session manager to keep per-user FAISS state without changing
frontend request bodies. It relies on:
- header `X-Session-Id`
- or cookie `session_id`
- or a process-level default generated on first request

This keeps the frontend contract intact while allowing isolation when
clients opt-in by sending a session id.
"""
from __future__ import annotations

import uuid
from fastapi import Request, Response

from .config import settings


class SessionManager:
    def __init__(self) -> None:
        self._default_session_id: str | None = settings.DEFAULT_SESSION_ID

    # --------------------------------------------------------------
    def resolve(self, request: Request, response: Response | None = None) -> str:
        sid = (
            request.headers.get("x-session-id")
            or request.headers.get("X-Session-Id")
            or request.cookies.get(settings.SESSION_COOKIE_NAME)
        )

        if not sid:
            # Fallback to a process-level default to keep behavior stable
            if not self._default_session_id:
                self._default_session_id = uuid.uuid4().hex
            sid = self._default_session_id

        sid = sid.strip()

        # Optionally set a cookie for the client (non-breaking for current UI)
        if response is not None:
            response.set_cookie(
                key=settings.SESSION_COOKIE_NAME,
                value=sid,
                max_age=settings.SESSION_MAX_AGE_HOURS * 3600,
                httponly=False,
                samesite="lax",
            )

        return sid


session_manager = SessionManager()
