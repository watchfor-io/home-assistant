"""Exceptions raised by the WatchFor API client."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any


class WatchForError(Exception):
    """Base error for everything the client raises."""

    def __init__(
        self,
        message: str,
        *,
        status: int | None = None,
        code: str | None = None,
        reason: str | None = None,
        details: Mapping[str, Any] | None = None,
    ) -> None:
        """Store the HTTP status and the API error code next to the message.

        ``reason`` is the error's own reason (409 ``claim_blocked``) and
        ``details`` the rest of the answer (its ``claim_result``).
        """
        super().__init__(message)
        self.message = message
        self.status = status
        self.code = code
        self.reason = reason
        self.details: Mapping[str, Any] = details or {}


class WatchForConnectionError(WatchForError):
    """The server could not be reached (DNS, TLS, timeout, connection reset)."""


class WatchForAuthenticationError(WatchForError):
    """The API key is missing, wrong or revoked (HTTP 401)."""


class WatchForForbiddenError(WatchForError):
    """The key may not do this: read-only key, member role or plan limit (403)."""

    @property
    def is_scope_error(self) -> bool:
        """Return True when the refusal is about the key's scope (read vs write)."""
        text = self.message.lower()
        return "scope" in text or "read-only" in text or "write" in text

    @property
    def is_plan_limit(self) -> bool:
        """Return True when the refusal is a plan limit."""
        text = self.message.lower()
        return "plan" in text or "limit" in text or "upgrade" in text


class WatchForNotFoundError(WatchForError):
    """The object does not exist in this organization (404)."""


class WatchForConflictError(WatchForError):
    """The request conflicts with the object's current state (409)."""


class WatchForValidationError(WatchForError):
    """The request was rejected as invalid (400)."""


class WatchForRateLimitError(WatchForError):
    """Too many requests (429) even after the client's own retries."""

    def __init__(
        self,
        message: str,
        *,
        status: int | None = 429,
        code: str | None = "rate_limited",
        retry_after: float | None = None,
    ) -> None:
        """Remember how long the server asked us to wait."""
        super().__init__(message, status=status, code=code)
        self.retry_after = retry_after


class WatchForServerError(WatchForError):
    """The server failed (5xx) even after the client's own retries."""
