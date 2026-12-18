"""A tiny stand-in for aiohttp.ClientSession used by the API client tests.

It mimics the small part of the aioresponses interface the tests use, so
the client is tested against plain request/response objects without
depending on aiohttp internals.
"""

from __future__ import annotations

from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass, field
import json as jsonlib
import re
from typing import Any
from urllib.parse import urlencode

from multidict import CIMultiDict


@dataclass
class CallbackResult:
    status: int = 200
    payload: Any = None
    body: str | None = None
    headers: dict[str, str] = field(default_factory=dict)
    raw: bytes | None = None


@dataclass
class _Mock:
    method: str
    url: str | re.Pattern[str]
    result: CallbackResult
    exception: BaseException | None
    callback: Callable[..., CallbackResult] | None
    repeat: bool


class FakeContent:
    """The body as aiohttp streams it (``iter_chunked``), counting what was read."""

    def __init__(self, data: bytes) -> None:
        self._data = data
        self.read_bytes = 0

    async def iter_chunked(self, n: int) -> AsyncIterator[bytes]:
        for start in range(0, len(self._data), n):
            chunk = self._data[start : start + n]
            self.read_bytes += len(chunk)
            yield chunk


class FakeResponse:
    def __init__(self, result: CallbackResult) -> None:
        self.status = result.status
        self.headers = CIMultiDict(result.headers)
        if result.raw is not None:
            data = result.raw
        elif result.body is not None:
            data = result.body.encode()
        elif result.payload is not None:
            data = jsonlib.dumps(result.payload).encode()
        else:
            data = b""
        self._text = data.decode(errors="replace")
        self.content = FakeContent(data)
        content_type = self.headers.get("Content-Type", "").lower()
        self.charset = (
            content_type.split("charset=")[1].split(";")[0].strip()
            if "charset=" in content_type
            else None
        )

    async def text(self) -> str:
        return self._text

    async def __aenter__(self) -> FakeResponse:
        return self

    async def __aexit__(self, *args: Any) -> None:
        return None


class FakeSession:
    def __init__(self) -> None:
        self._mocks: list[_Mock] = []
        self.calls: list[tuple[str, str, dict[str, Any]]] = []
        self.responses: list[FakeResponse] = []

    def _add(self, method: str, url: Any, **kw: Any) -> None:
        self._mocks.append(
            _Mock(
                method=method,
                url=url,
                result=CallbackResult(
                    status=kw.get("status", 200),
                    payload=kw.get("payload"),
                    body=kw.get("body"),
                    headers=kw.get("headers") or {},
                    raw=kw.get("raw"),
                ),
                exception=kw.get("exception"),
                callback=kw.get("callback"),
                repeat=kw.get("repeat", False),
            )
        )

    def get(self, url: Any, **kw: Any) -> None:
        self._add("GET", url, **kw)

    def post(self, url: Any, **kw: Any) -> Any:
        # Doubles as the session's own post() when called with data/headers.
        if "data" in kw or "timeout" in kw:
            return self.request("POST", url, **kw)
        self._add("POST", url, **kw)
        return None

    def patch(self, url: Any, **kw: Any) -> None:
        self._add("PATCH", url, **kw)

    def delete(self, url: Any, **kw: Any) -> None:
        self._add("DELETE", url, **kw)

    def put(self, url: Any, **kw: Any) -> None:
        self._add("PUT", url, **kw)

    def request(self, method: str, url: str, **kwargs: Any) -> FakeResponse:
        params = kwargs.get("params")
        full = f"{url}?{urlencode(params)}" if params else url
        self.calls.append((method, full, kwargs))
        for mock in self._mocks:
            if mock.method != method:
                continue
            if isinstance(mock.url, re.Pattern):
                if not mock.url.match(full):
                    continue
            elif mock.url != url:
                continue
            if not mock.repeat:
                self._mocks.remove(mock)
            if mock.exception is not None:
                raise mock.exception
            result = mock.result
            if mock.callback is not None:
                result = mock.callback(full, **kwargs)
            response = FakeResponse(result)
            self.responses.append(response)
            return response
        raise AssertionError(f"No mock for {method} {full}")
