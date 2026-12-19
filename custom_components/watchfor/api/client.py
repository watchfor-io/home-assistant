"""Asynchronous client for the WatchFor REST API (``/api/v1``).

Pure asyncio + aiohttp. The caller owns the :class:`aiohttp.ClientSession`
and injects it; the client never creates or closes sessions. No Home
Assistant imports, so the package can be published as a stand-alone
library later without changes.
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Awaitable, Callable, Mapping, Sequence
from dataclasses import replace
from datetime import UTC, datetime
import json
import logging
import math
import random
import re
import socket
from typing import Any, Final
from urllib.parse import quote, urlsplit

import aiohttp

from .exceptions import (
    WatchForAuthenticationError,
    WatchForConflictError,
    WatchForConnectionError,
    WatchForError,
    WatchForForbiddenError,
    WatchForNotFoundError,
    WatchForRateLimitError,
    WatchForServerError,
    WatchForValidationError,
)
from .models import (
    HOST_METRIC_RE,
    ExpiryInfo,
    Home,
    HomeAlerting,
    HomeAlertRoute,
    HomeTestResult,
    Host,
    HostMetrics,
    Incident,
    JsonDict,
    KeyIdentity,
    MaintenanceWindow,
    Monitor,
    MonitorMetrics,
    Plan,
    Summary,
)
from .prometheus import parse_monitor_metrics

_LOGGER = logging.getLogger(__name__)

DEFAULT_SERVER: Final = "https://watchfor.io"
API_PATH: Final = "/api/v1"
DEFAULT_TIMEOUT: Final = 20.0
MAX_PAGE_SIZE: Final = 100
RETRY_STATUSES: Final = frozenset({429, 502, 503, 504})
# Statuses where the server guarantees nothing was done, so even a
# non-idempotent request may be retried.
SAFE_RETRY_STATUSES: Final = frozenset({429, 503})
IDEMPOTENT_METHODS: Final = frozenset({"GET", "HEAD", "PUT", "DELETE"})
# The most of one answer that is read (after decompression); more is an error.
MAX_RESPONSE_BYTES: Final = 5 * 1024 * 1024
# The Prometheus export grows with every monitor (~12 lines each) and is
# parsed line by line: a larger cap, still a cap.
MAX_METRICS_BYTES: Final = 16 * 1024 * 1024
# A host's metric series (``GET /hosts/{id}/metrics``): per-core and
# per-interface rows of a large machine for 7 days stay well under this.
MAX_HOST_METRICS_BYTES: Final = 4 * 1024 * 1024
# The ranges WatchFor buckets a host's series for, and the most metric names
# one request may ask for (the server refuses more).
HOST_METRICS_RANGES: Final = ("1h", "6h", "24h", "7d", "30d")
HOST_METRICS_MAX_NAMES: Final = 28
# Machine-wide CPU series only (newer servers); an older one refuses it.
PER_CORE_PARAM: Final = "per_core"
# An error answer is only ever shown cut to 300 characters.
MAX_ERROR_BODY_BYTES: Final = 64 * 1024
READ_CHUNK: Final = 64 * 1024
# The app's QR code (a few hundred bytes in practice).
QR_MAX_BYTES: Final = 64 * 1024
# Where browser-check screenshots are stored: WatchFor's Cloudflare R2
# account (path-style presigned URLs, ``<account>.r2.cloudflarestorage.com``,
# ``.eu.`` for an EU bucket).
STORAGE_HOST_RE: Final = re.compile(
    r"[a-z0-9-]{1,63}(?:\.eu)?\.r2\.cloudflarestorage\.com", re.ASCII
)
DEFAULT_PORTS: Final = {"https": 443, "http": 80}
# The error code of a screenshot link outside that storage (never fetched).
STORAGE_URL_REFUSED: Final = "storage_url_refused"
IMAGE_SIGNATURES: Final = (
    (b"\x89PNG\r\n\x1a\n", "image/png"),
    (b"\xff\xd8\xff", "image/jpeg"),
)

type TokenProvider = Callable[[], Awaitable[str]]


def normalize_server(server: str | None) -> str:
    """Return the server origin without a trailing slash or API path."""
    value = (server or DEFAULT_SERVER).strip().rstrip("/")
    value = value.removesuffix(API_PATH)
    if not value.startswith(("https://", "http://")):
        value = f"https://{value}"
    return value


def url_origin(url: str) -> tuple[str, str, int] | None:
    """(scheme, host, port) of an http(s) URL; None for anything else.

    None too for a URL with a user name or password in it, which never
    comes from WatchFor.
    """
    try:
        parts = urlsplit(url.strip())
        port = parts.port
    except ValueError:
        return None
    scheme = parts.scheme.lower()
    host = (parts.hostname or "").lower()
    if scheme not in DEFAULT_PORTS or not host or parts.username or parts.password:
        return None
    return scheme, host, port or DEFAULT_PORTS[scheme]


def same_origin(url: str, server: str) -> bool:
    """``url`` is on the WatchFor server this install talks to."""
    origin = url_origin(url)
    return origin is not None and origin == url_origin(normalize_server(server))


def storage_url_allowed(url: str, server: str) -> bool:
    """A screenshot comes from WatchFor's storage (or WatchFor itself), https only."""
    origin = url_origin(url)
    if origin is None or origin[0] != "https":
        return False
    if same_origin(url, server):
        return True
    return origin[2] == DEFAULT_PORTS["https"] and bool(
        STORAGE_HOST_RE.fullmatch(origin[1])
    )


def image_type(data: bytes) -> str | None:
    """PNG, JPEG or WebP by the file's first bytes (never by its headers)."""
    for signature, kind in IMAGE_SIGNATURES:
        if data.startswith(signature):
            return kind
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


async def read_body(
    resp: aiohttp.ClientResponse, limit: int, *, cut: bool = False
) -> bytes:
    """The body in chunks, as decompressed, up to ``limit`` bytes.

    More than ``limit``: a WatchForError, or (``cut``) the first ``limit``
    bytes. Nothing larger is ever held in memory.
    """
    chunks: list[bytes] = []
    size = 0
    async for chunk in resp.content.iter_chunked(READ_CHUNK):
        size += len(chunk)
        if size > limit:
            if cut:
                chunks.append(chunk[: len(chunk) - (size - limit)])
                break
            raise WatchForError(
                f"The answer is larger than {max(limit // (1024 * 1024), 1)} MB",
                status=resp.status,
            )
        chunks.append(chunk)
    return b"".join(chunks)


def decode_body(resp: aiohttp.ClientResponse, data: bytes) -> str:
    """Bytes as text in the answer's charset (UTF-8 when unknown or invalid)."""
    try:
        return data.decode(resp.charset or "utf-8", errors="replace")
    except LookupError:
        return data.decode("utf-8", errors="replace")


def _no_constant(name: str) -> Any:
    raise ValueError(f"{name} is not JSON")


def _finite_float(text: str) -> float:
    value = float(text)
    if not math.isfinite(value):
        raise ValueError("number out of range")
    return value


def parse_json(text: str, status: int | None = None) -> Any:
    """JSON of an answer; anything else is a WatchForError (never a crash).

    Strict JSON: no NaN or Infinity, and no number too large for a float
    (``1e999``), which would otherwise come back as infinity.
    """
    if not text:
        return None
    try:
        return json.loads(text, parse_constant=_no_constant, parse_float=_finite_float)
    except (ValueError, RecursionError) as err:
        raise WatchForError(
            "WatchFor sent an answer that is not valid JSON", status=status
        ) from err


class WatchForClient:
    """Client for one WatchFor organization.

    ``auth`` is either a static API key (``wf_live_…``) or an async callable
    returning a fresh OAuth access token. OAuth tokens act for a user, so
    ``organization_id`` selects the organization they act on.
    """

    def __init__(
        self,
        session: aiohttp.ClientSession,
        auth: str | TokenProvider,
        *,
        server: str | None = None,
        organization_id: str | None = None,
        user_agent: str = "watchfor-python",
        timeout: float = DEFAULT_TIMEOUT,
        max_retries: int = 3,
        max_retry_wait: float = 30.0,
    ) -> None:
        """Create the client; nothing is sent until a method is called."""
        self._session = session
        self._auth = auth
        self.server = normalize_server(server)
        self.organization_id = organization_id
        self._user_agent = user_agent
        self._timeout = aiohttp.ClientTimeout(total=timeout)
        self._max_retries = max_retries
        self._max_retry_wait = max_retry_wait
        self.request_count = 0
        self.rate_limit_remaining: int | None = None
        self.rate_limit_limit: int | None = None
        # GET /hosts/{id}/metrics takes per_core (www #604); False once this
        # server refused it as unknown (an older WatchFor), for good.
        self.host_metrics_per_core_param = True

    @property
    def base_url(self) -> str:
        """Return the API base URL."""
        return f"{self.server}{API_PATH}"

    def dashboard_url(self, path: str = "") -> str:
        """Return a link into the WatchFor dashboard."""
        return f"{self.server}/dashboard/organization{path}"

    async def _authorization(self) -> str:
        if isinstance(self._auth, str):
            return f"Bearer {self._auth}"
        return f"Bearer {await self._auth()}"

    async def request(
        self,
        method: str,
        path: str,
        *,
        params: Mapping[str, str | int] | None = None,
        json_body: Any = None,
        expect_json: bool = True,
        headers: Mapping[str, str] | None = None,
        with_status: bool = False,
        max_bytes: int = MAX_RESPONSE_BYTES,
        retries: int | None = None,
    ) -> Any:
        """Send a request with retries and map errors to exceptions.

        A POST carrying an ``Idempotency-Key`` header is retried like a GET:
        WatchFor answers a repeat with the first answer. ``with_status``:
        ``(status, body)`` instead of the body. Redirects are never followed
        (the key goes only to this server); an answer over ``max_bytes`` or
        a body that is not JSON is a WatchForError. ``retries``: this call's
        own (0: one attempt, no waiting); None: the client's.
        """
        max_retries = self._max_retries if retries is None else retries
        method = method.upper()
        url = f"{self.base_url}{path}"
        attempt = 0
        idempotent = method in IDEMPOTENT_METHODS or bool(
            headers and "Idempotency-Key" in headers
        )
        while True:
            attempt += 1
            sent = {
                "Authorization": await self._authorization(),
                "Accept": "application/json" if expect_json else "text/plain",
                "User-Agent": self._user_agent,
                **(headers or {}),
            }
            if self.organization_id and not isinstance(self._auth, str):
                sent["X-WatchFor-Organization"] = self.organization_id
            try:
                self.request_count += 1
                async with self._session.request(
                    method,
                    url,
                    params=params,
                    json=json_body,
                    headers=sent,
                    timeout=self._timeout,
                    allow_redirects=False,
                ) as resp:
                    self._track_rate_limit(resp)
                    if 300 <= resp.status < 400:
                        raise WatchForError(
                            f"WatchFor answered with a redirect (HTTP {resp.status})",
                            status=resp.status,
                        )
                    if resp.status < 400:
                        if resp.status == 204:
                            data: Any = None
                        else:
                            text = decode_body(resp, await read_body(resp, max_bytes))
                            data = (
                                parse_json(text, resp.status) if expect_json else text
                            )
                        return (resp.status, data) if with_status else data
                    body = decode_body(
                        resp, await read_body(resp, MAX_ERROR_BODY_BYTES, cut=True)
                    )
                    retry_after = _retry_after(resp)
                    status = resp.status
            except (TimeoutError, aiohttp.ClientError, socket.gaierror) as err:
                if attempt <= max_retries and idempotent:
                    await asyncio.sleep(self._backoff(attempt, None))
                    continue
                raise WatchForConnectionError(
                    f"Could not reach WatchFor at {self.server} ({type(err).__name__})"
                ) from err

            may_retry = status in SAFE_RETRY_STATUSES or (
                status in RETRY_STATUSES and idempotent
            )
            if may_retry and attempt <= max_retries:
                wait = self._backoff(attempt, retry_after)
                if wait <= self._max_retry_wait:
                    _LOGGER.debug(
                        "WatchFor answered %s for %s %s, retrying in %.1fs",
                        status,
                        method,
                        path,
                        wait,
                    )
                    await asyncio.sleep(wait)
                    continue
            raise _error_from_response(status, body, retry_after)

    def _backoff(self, attempt: int, retry_after: float | None) -> float:
        if retry_after is not None:
            return retry_after
        return float(min(2 ** (attempt - 1), 16)) + random.uniform(0, 0.5)  # noqa: S311

    def _track_rate_limit(self, resp: aiohttp.ClientResponse) -> None:
        remaining = resp.headers.get("RateLimit-Remaining") or resp.headers.get(
            "X-RateLimit-Remaining"
        )
        limit = resp.headers.get("RateLimit-Limit") or resp.headers.get(
            "X-RateLimit-Limit"
        )
        if remaining is not None and remaining.isdigit():
            self.rate_limit_remaining = int(remaining)
        if limit is not None and limit.isdigit():
            self.rate_limit_limit = int(limit)

    async def _paginate(
        self,
        path: str,
        params: dict[str, str | int],
        *,
        max_items: int,
    ) -> AsyncIterator[JsonDict]:
        cursor: str | None = None
        seen = 0
        while True:
            page_params = dict(params)
            page_params.setdefault("limit", MAX_PAGE_SIZE)
            if cursor:
                page_params["cursor"] = cursor
            data = await self.request("GET", path, params=page_params)
            rows = data.get("data") if isinstance(data, dict) else None
            if not isinstance(rows, list):
                return
            for row in rows:
                if isinstance(row, dict):
                    yield row
                    seen += 1
                    if seen >= max_items:
                        return
            cursor = data.get("next_cursor")
            if not data.get("has_more") or not isinstance(cursor, str):
                return

    # ----------------------------------------------------------------- account

    async def get_me(self) -> KeyIdentity:
        """Identify the credential (``GET /me``)."""
        return KeyIdentity.from_api(await self.request("GET", "/me"))

    async def list_organizations(self) -> list[JsonDict]:
        """Organizations this credential can act on (``GET /organizations``)."""
        data = await self.request("GET", "/organizations")
        rows = data.get("data") if isinstance(data, dict) else None
        return [row for row in rows or [] if isinstance(row, dict)]

    async def get_plan(self) -> Plan:
        """Current plan, limits and usage (``GET /plan``)."""
        return Plan.from_api(await self.request("GET", "/plan"))

    async def get_summary(self) -> Summary:
        """Cheap organization snapshot (``GET /summary``)."""
        return Summary.from_api(await self.request("GET", "/summary"))

    async def list_locations(self) -> JsonDict:
        """Probe locations (``GET /locations``), raw payload."""
        data = await self.request("GET", "/locations")
        return data if isinstance(data, dict) else {}

    # ---------------------------------------------------------------- monitors

    async def list_monitors(
        self,
        *,
        tag: str | None = None,
        status: str | None = None,
        monitor_type: str | None = None,
        ids: list[str] | None = None,
        max_items: int = 1000,
    ) -> list[Monitor]:
        """List monitors, following pagination up to ``max_items``."""
        params: dict[str, str | int] = {}
        if tag:
            params["tag"] = tag
        if status:
            params["status"] = status
        if monitor_type:
            params["type"] = monitor_type
        if ids:
            params["ids"] = ",".join(ids[:MAX_PAGE_SIZE])
        return [
            Monitor.from_api(row)
            async for row in self._paginate("/monitors", params, max_items=max_items)
        ]

    async def get_monitor(self, monitor_id: str) -> Monitor:
        """Get one monitor."""
        return Monitor.from_api(
            await self.request("GET", f"/monitors/{quote(monitor_id, safe='')}")
        )

    async def get_monitor_detail(self, monitor_id: str) -> dict[str, Any]:
        """The monitor's full page (with its ``latest`` and ``last_check`` blocks)."""
        body = await self.request("GET", f"/monitors/{quote(monitor_id, safe='')}")
        return body if isinstance(body, dict) else {}

    async def get_monitor_expiry(self, monitor_id: str) -> ExpiryInfo:
        """Certificate/domain expiry from the monitor's latest check."""
        return ExpiryInfo.from_api(
            await self.request("GET", f"/monitors/{quote(monitor_id, safe='')}")
        )

    async def create_monitor(self, body: Mapping[str, Any]) -> Monitor:
        """Create a monitor (``POST /monitors``)."""
        return Monitor.from_api(await self.request("POST", "/monitors", json_body=body))

    async def update_monitor(self, monitor_id: str, body: Mapping[str, Any]) -> Monitor:
        """Partially update a monitor (``PATCH /monitors/{id}``)."""
        return Monitor.from_api(
            await self.request(
                "PATCH", f"/monitors/{quote(monitor_id, safe='')}", json_body=dict(body)
            )
        )

    async def delete_monitor(self, monitor_id: str) -> None:
        """Delete a monitor and everything it owns."""
        await self.request("DELETE", f"/monitors/{quote(monitor_id, safe='')}")

    async def pause_monitor(self, monitor_id: str) -> Monitor:
        """Pause checks (idempotent)."""
        return Monitor.from_api(
            await self.request("POST", f"/monitors/{quote(monitor_id, safe='')}/pause")
        )

    async def resume_monitor(self, monitor_id: str) -> Monitor:
        """Resume checks (idempotent)."""
        return Monitor.from_api(
            await self.request("POST", f"/monitors/{quote(monitor_id, safe='')}/resume")
        )

    async def check_now(self, monitor_id: str) -> str:
        """Dispatch one immediate check; returns the server's message."""
        data = await self.request(
            "POST", f"/monitors/{quote(monitor_id, safe='')}/check-now"
        )
        if isinstance(data, dict) and isinstance(data.get("message"), str):
            return str(data["message"])
        return "dispatched"

    async def get_monitor_uptime(
        self, monitor_id: str, params: Mapping[str, str | int] | None = None
    ) -> JsonDict:
        """Uptime + response-time stats of one monitor (raw payload)."""
        data = await self.request(
            "GET", f"/monitors/{quote(monitor_id, safe='')}/uptime", params=params
        )
        return data if isinstance(data, dict) else {}

    async def get_monitor_checks(
        self, monitor_id: str, params: Mapping[str, str | int] | None = None
    ) -> JsonDict:
        """Raw check history page of one monitor (raw payload)."""
        data = await self.request(
            "GET", f"/monitors/{quote(monitor_id, safe='')}/checks", params=params
        )
        return data if isinstance(data, dict) else {}

    async def get_latest_browser_run(self, monitor_id: str) -> JsonDict | None:
        """Newest browser-check run with presigned screenshot URLs (15 min)."""
        data = await self.request(
            "GET", f"/monitors/{quote(monitor_id, safe='')}/runs", params={"limit": 1}
        )
        rows = data.get("data") if isinstance(data, dict) else None
        if not rows or not isinstance(rows[0], dict) or not rows[0].get("run_id"):
            return None
        run_id = str(rows[0]["run_id"])
        run = await self.request(
            "GET",
            f"/monitors/{quote(monitor_id, safe='')}/runs/{quote(run_id, safe='')}",
        )
        if not isinstance(run, dict):
            return None
        run.setdefault("timestamp", rows[0].get("timestamp"))
        return run

    async def download(
        self, url: str, *, max_bytes: int = MAX_RESPONSE_BYTES
    ) -> tuple[bytes, str]:
        """Download a presigned screenshot: (bytes, its image type).

        Https only, from WatchFor's storage (or WatchFor itself) only, no
        redirects, no credentials. Only a PNG, JPEG or WebP, told by its
        first bytes (the Content-Type header is not believed).
        """
        if not url.startswith("https://"):
            raise WatchForError("Refusing a non-https download")
        if not storage_url_allowed(url, self.server):
            raise WatchForError(
                "Refusing a download from outside WatchFor's storage",
                code=STORAGE_URL_REFUSED,
            )
        try:
            async with self._session.get(
                url,
                timeout=self._timeout,
                headers={"User-Agent": self._user_agent},
                allow_redirects=False,
            ) as resp:
                if resp.status >= 300:
                    raise WatchForError(
                        f"Download failed with HTTP {resp.status}", status=resp.status
                    )
                try:
                    data = await read_body(resp, max_bytes)
                except WatchForError as err:
                    raise WatchForError("Download too large") from err
                kind = image_type(data)
                if kind is None:
                    raise WatchForError("Download is not a PNG, JPEG or WebP image")
                return data, kind
        except (TimeoutError, aiohttp.ClientError) as err:
            raise WatchForConnectionError(
                f"Could not download ({type(err).__name__})"
            ) from err

    async def get_monitor_metrics(
        self, *, tags: list[str] | None = None, include_hosts: bool = False
    ) -> dict[str, MonitorMetrics]:
        """Per-monitor numbers from the Prometheus export (Pro plan and above)."""
        params: dict[str, str | int] = {
            "include_hosts": "true" if include_hosts else "false"
        }
        if tags:
            params["tag"] = ",".join(tags)
        text = await self.request(
            "GET",
            "/metrics",
            params=params,
            expect_json=False,
            max_bytes=MAX_METRICS_BYTES,
        )
        return parse_monitor_metrics(text if isinstance(text, str) else "")

    # ------------------------------------------------------------------- hosts

    async def list_hosts(self, *, max_items: int = 500) -> list[Host]:
        """List hosts with their latest CPU/memory/disk sample."""
        return [
            Host.from_api(row)
            async for row in self._paginate("/hosts", {}, max_items=max_items)
        ]

    @staticmethod
    def host_path(host_id: str, *rest: str) -> str:
        """``/hosts/{id}`` (and what follows it), the id escaped."""
        return "/".join(("/hosts", quote(host_id, safe=""), *rest))

    async def get_host_metrics(
        self,
        host_id: str,
        range_key: str,
        metrics: Sequence[str],
        *,
        per_core: bool = True,
    ) -> HostMetrics:
        """Bucketed series of one host (``GET /hosts/{id}/metrics``).

        ``range_key`` is one of 1h, 6h, 24h, 7d, 30d; ``metrics`` the agent's
        metric names (1–28). Anything else is refused before it is sent.
        ``per_core=False`` asks for the machine-wide CPU series only
        (``per_core=false``). A server from before that parameter refuses it
        (400 naming it): asked again once without it, and never sent to this
        server again; the per-core rows then come back and the caller keeps
        the machine-wide ones.
        """
        if range_key not in HOST_METRICS_RANGES:
            raise WatchForValidationError(f"Unknown range {range_key[:20]!r}")
        names = list(dict.fromkeys(metrics))
        if not names or len(names) > HOST_METRICS_MAX_NAMES:
            raise WatchForValidationError("Between 1 and 28 metric names")
        if not all(HOST_METRIC_RE.fullmatch(name) for name in names):
            raise WatchForValidationError("Not a metric name")
        path = self.host_path(host_id, "metrics")
        params: dict[str, str | int] = {"metrics": ",".join(names), "range": range_key}
        if not per_core and self.host_metrics_per_core_param:
            try:
                return HostMetrics.from_api(
                    await self.request(
                        "GET",
                        path,
                        params={**params, "per_core": "false"},
                        max_bytes=MAX_HOST_METRICS_BYTES,
                    )
                )
            except WatchForValidationError as err:
                if err.status != 400 or PER_CORE_PARAM not in err.message:
                    raise
                _LOGGER.debug("WatchFor doesn't know per_core yet; not sending it")
                self.host_metrics_per_core_param = False
        return HostMetrics.from_api(
            await self.request(
                "GET", path, params=params, max_bytes=MAX_HOST_METRICS_BYTES
            )
        )

    # --------------------------------------------------------------- incidents

    async def list_incidents(
        self,
        *,
        status: str | None = None,
        monitor_id: str | None = None,
        since: datetime | None = None,
        max_items: int = 100,
    ) -> list[Incident]:
        """List incidents, newest first."""
        params: dict[str, str | int] = {}
        if status:
            params["status"] = status
        if monitor_id:
            params["monitor_id"] = monitor_id
        if since:
            params["since"] = since.astimezone(UTC).isoformat().replace("+00:00", "Z")
        return [
            Incident.from_api(row)
            async for row in self._paginate("/incidents", params, max_items=max_items)
        ]

    async def get_incident(self, incident_id: int) -> Incident:
        """Get one incident."""
        return Incident.from_api(await self.request("GET", f"/incidents/{incident_id}"))

    async def acknowledge_incident(self, incident_id: int) -> Incident:
        """Acknowledge an incident (idempotent; resolved → conflict)."""
        return Incident.from_api(
            await self.request("POST", f"/incidents/{incident_id}/acknowledge")
        )

    async def resolve_incident(self, incident_id: int) -> Incident:
        """Resolve an incident (asynchronous on the server)."""
        return Incident.from_api(
            await self.request("POST", f"/incidents/{incident_id}/resolve")
        )

    # ------------------------------------------------------------- maintenance

    async def list_maintenance_windows(
        self, *, state: str | None = None, max_items: int = 200
    ) -> list[MaintenanceWindow]:
        """List maintenance windows (newest start first)."""
        params: dict[str, str | int] = {}
        if state:
            params["state"] = state
        return [
            MaintenanceWindow.from_api(row)
            async for row in self._paginate(
                "/maintenance-windows", params, max_items=max_items
            )
        ]

    async def create_maintenance_window(
        self,
        name: str,
        *,
        duration_minutes: int,
        starts_at: datetime | None = None,
        monitor_ids: list[str] | None = None,
        monitor_tags: list[str] | None = None,
        description: str | None = None,
        exclude_from_sla: bool = True,
    ) -> MaintenanceWindow:
        """Schedule a one-off window that silences alerts."""
        start = (starts_at or datetime.now(UTC)).astimezone(UTC)
        body: dict[str, Any] = {
            "name": name[:120],
            "startsAt": start.isoformat(timespec="seconds").replace("+00:00", "Z"),
            "durationMinutes": max(5, min(int(duration_minutes), 30 * 24 * 60)),
            "recurrence": "once",
            "suppressAlerts": True,
            "markMaintenance": True,
            "excludeFromSla": exclude_from_sla,
        }
        if monitor_ids:
            body["monitorIds"] = monitor_ids
        if monitor_tags:
            body["monitorTags"] = monitor_tags
        if description:
            body["description"] = description
        return MaintenanceWindow.from_api(
            await self.request("POST", "/maintenance-windows", json_body=body)
        )

    async def complete_maintenance_window(self, window_id: str) -> None:
        """End a running window now."""
        await self.request(
            "POST", f"/maintenance-windows/{quote(window_id, safe='')}/complete"
        )

    async def delete_maintenance_window(self, window_id: str) -> None:
        """Delete a window (lifts active silences)."""
        await self.request(
            "DELETE", f"/maintenance-windows/{quote(window_id, safe='')}"
        )

    # ------------------------------------------------------------- diagnostics

    async def list_diagnostics(self) -> JsonDict:
        """Catalog of live checks with this organization's remaining allowance."""
        data = await self.request("GET", "/diagnostics")
        return data if isinstance(data, dict) else {}

    async def run_diagnostic(self, slug: str, body: Mapping[str, Any]) -> JsonDict:
        """Run one live check against a public target."""
        data = await self.request(
            "POST", f"/diagnostics/{quote(slug, safe='')}", json_body=dict(body)
        )
        return data if isinstance(data, dict) else {}

    # ------------------------------------------------------------------ homes

    async def create_home(
        self, body: Mapping[str, Any], *, idempotency_key: str
    ) -> Home:
        """Register (or find) this install's home (``POST /homes``).

        A 404 (or 403) means WatchFor has no homes for this organization yet.
        """
        status, data = await self.request(
            "POST",
            "/homes",
            json_body=dict(body),
            headers={"Idempotency-Key": idempotency_key},
            with_status=True,
        )
        # 201: this POST made the home; 200: this install's home existed.
        return replace(Home.from_api(data), created=status == 201)

    async def list_homes(self, *, max_items: int = 200) -> list[Home]:
        """The organization's homes (``GET /homes``), newest first."""
        return [
            Home.from_api(row)
            async for row in self._paginate("/homes", {}, max_items=max_items)
        ]

    async def get_home(self, home_id: str) -> Home:
        """Read one home (``GET /homes/{id}``)."""
        return Home.from_api(
            await self.request("GET", f"/homes/{quote(home_id, safe='')}")
        )

    async def rename_home(self, home_id: str, name: str) -> Home:
        """Change a home's name (``PATCH /homes/{id}``)."""
        return Home.from_api(
            await self.request(
                "PATCH", f"/homes/{quote(home_id, safe='')}", json_body={"name": name}
            )
        )

    async def resume_home(self, home_id: str) -> Home:
        """Resume a paused home (``POST /homes/{id}/resume``)."""
        # No reason: the contract allows one, but a server that refuses
        # unknown fields must still resume the home.
        return Home.from_api(
            await self.request(
                "POST", f"/homes/{quote(home_id, safe='')}/resume", json_body={}
            )
        )

    async def pause_home(self, home_id: str) -> Home:
        """Pause a home: no alerts, history and slot kept (``POST …/pause``)."""
        return Home.from_api(
            await self.request(
                "POST",
                f"/homes/{quote(home_id, safe='')}/pause",
                json_body={"reason": "integration_removed"},
            )
        )

    async def delete_home(self, home_id: str) -> None:
        """Delete a home (``DELETE /homes/{id}``)."""
        await self.request(
            "DELETE", f"/homes/{quote(home_id, safe='')}", expect_json=False
        )

    async def put_home_checks(
        self,
        home_id: str,
        checks: list[dict[str, Any]],
        *,
        retries: int | None = None,
    ) -> None:
        """Tell WatchFor the complete list of checks (``PUT /homes/{id}/checks``).

        ``retries``: as ``request`` (0: one attempt, the caller tries again
        with the list as it is then).
        """
        await self.request(
            "PUT",
            f"/homes/{quote(home_id, safe='')}/checks",
            json_body={"checks": checks},
            retries=retries,
        )

    async def home_test_alert(
        self, home_id: str, row: str = "safety"
    ) -> tuple[HomeTestResult, ...]:
        """Send a test alert through a row's channels (``POST …/test-alert``)."""
        data = await self.request(
            "POST",
            f"/homes/{quote(home_id, safe='')}/test-alert",
            json_body={"row": row},
        )
        return HomeTestResult.many(data)

    async def get_home_alert_route(self, home_id: str) -> HomeAlertRoute:
        """Who would be told of a Safety problem (``GET …/alert-route``)."""
        return HomeAlertRoute.from_api(
            await self.request("GET", f"/homes/{quote(home_id, safe='')}/alert-route")
        )

    async def get_home_alerting(
        self, home_id: str, *, retry: bool = True
    ) -> HomeAlerting:
        """The urgency WatchFor alerts with, per check (``GET …/alerting``).

        ``retry=False``: one attempt (a caller that reads it again later
        anyway, and must not wait through the retries).
        """
        return HomeAlerting.from_api(
            await self.request(
                "GET",
                f"/homes/{quote(home_id, safe='')}/alerting",
                retries=None if retry else 0,
            )
        )

    async def start_home_alert_route(self, home_id: str, kind: str) -> JsonDict:
        """Route alerts to email, Telegram or the app (``POST …/alert-route``)."""
        data = await self.request(
            "POST",
            f"/homes/{quote(home_id, safe='')}/alert-route",
            json_body={"kind": kind},
        )
        return data if isinstance(data, dict) else {}

    async def get_home_app_qr(self, home_id: str) -> bytes:
        """The app's QR code for a home (``GET …/alert-route/app-qr.png``).

        It needs this connection's credentials, so Home Assistant reads it
        and shows it inline. At most 64 KB, and only a PNG (told by its first
        bytes).
        """
        url = f"{self.base_url}/homes/{quote(home_id, safe='')}/alert-route/app-qr.png"
        sent = {
            "Authorization": await self._authorization(),
            "Accept": "image/png",
            "User-Agent": self._user_agent,
        }
        if self.organization_id and not isinstance(self._auth, str):
            sent["X-WatchFor-Organization"] = self.organization_id
        try:
            self.request_count += 1
            async with self._session.request(
                "GET", url, headers=sent, timeout=self._timeout, allow_redirects=False
            ) as resp:
                self._track_rate_limit(resp)
                if resp.status != 200:
                    raise WatchForError(
                        f"QR code not read (HTTP {resp.status})", status=resp.status
                    )
                data = await read_body(resp, QR_MAX_BYTES)
        except (TimeoutError, aiohttp.ClientError) as err:
            raise WatchForConnectionError(
                f"Could not read the QR code ({type(err).__name__})"
            ) from err
        if image_type(data) != "image/png":
            raise WatchForError("The QR code is not a PNG")
        return data


def _retry_after(resp: aiohttp.ClientResponse) -> float | None:
    value = resp.headers.get("Retry-After")
    if value is None:
        return None
    try:
        return max(float(value), 0.0)
    except ValueError:
        return None


def _error_from_response(
    status: int, body: str, retry_after: float | None
) -> WatchForError:
    code: str | None = None
    reason: str | None = None
    message = body[:300] if body else f"HTTP {status}"
    # Its own words only from the API's error (a refusal is shown to people).
    said: str | None = None
    try:
        payload = json.loads(body) if body else None
    except ValueError, RecursionError:
        # Not JSON (an HTML error page, or nested beyond reason): the text.
        payload = None
    if isinstance(payload, dict) and isinstance(payload.get("error"), dict):
        err = payload["error"]
        code = err.get("code") if isinstance(err.get("code"), str) else None
        reason = err.get("reason") if isinstance(err.get("reason"), str) else None
        if isinstance(err.get("message"), str):
            message = said = err["message"]
    if status == 401:
        return WatchForAuthenticationError(message, status=status, code=code)
    if status == 403:
        # Never an HTML page or a proxy's text: WatchFor's message, or none.
        return WatchForForbiddenError(
            said or f"HTTP {status}", status=status, code=code
        )
    if status == 404:
        return WatchForNotFoundError(message, status=status, code=code)
    if status == 409:
        return WatchForConflictError(
            message,
            status=status,
            code=code,
            reason=reason,
            details=payload if isinstance(payload, dict) else None,
        )
    if status in (400, 413, 422):
        return WatchForValidationError(message, status=status, code=code)
    if status == 429:
        return WatchForRateLimitError(message, retry_after=retry_after)
    if status >= 500:
        return WatchForServerError(message, status=status, code=code)
    return WatchForError(message, status=status, code=code)
