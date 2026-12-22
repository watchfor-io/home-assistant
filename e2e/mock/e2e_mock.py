"""The WatchFor server for the end-to-end suite: offline, shaped by recorded answers.

Runs in the e2e pod (python3 of the Home Assistant image), next to Home
Assistant:

  podman run -d --pod wf-e2e --name wf-e2e-mock \
    -v ./scripts:/scripts:ro -v ./e2e/mock:/e2e:ro --entrypoint python3 \
    docker.io/homeassistant/home-assistant:2026.12.2 /e2e/e2e_mock.py

It is scripts/mock_watchfor.py (the load-test mock, imported, unchanged) with
what the panel needs on top:

- a small organization: 6 monitors, 2 servers, one open incident;
- the fields the real server sends that the load-test mock leaves out, taken
  from answers recorded from a WatchFor test organization
  (e2e/mock/recorded/*.json, scrubbed: e2e/mock/record_rest.py): monitors,
  hosts, a monitor's detail (its latest check), the home's features and host
  block;
- GET /api/v1/hosts/{id}/metrics (the server charts) and
  GET /api/v1/monitors/{id}/uptime (history), with data;
- a request log for the tests' backend assertions:
  GET /e2e/requests[?since=N] (method, path, query, JSON body of every
  /api/v1 call) and POST /e2e/clear;
- 0.7.5: the home's checks open and close incidents as WatchFor's rules do
  (a check reported as a problem opens one at its group's severity: devices
  offline "warning", low batteries "info" for the digest; reported OK
  resolves it; one resolved by hand opens again at the next report of the
  problem), shaped by the recorded ones (e2e/mock/recorded/incidents.json).
"""

from __future__ import annotations

import copy
from datetime import UTC, datetime, timedelta
import json
import math
import os
from pathlib import Path
import sys
import time
from typing import Any

# The load-test mock reads these when it is imported: a small organization.
for _key, _value in {
    "MOCK_MONITORS": "6",
    "MOCK_HOSTS": "2",
    "MOCK_TAGGED": "6",
    "MOCK_CHURN": "100000",
    "MOCK_ALIVE": "60",
}.items():
    os.environ.setdefault(_key, _value)
sys.path.insert(0, os.environ.get("MOCK_SCRIPTS", "/scripts"))

from aiohttp import web  # noqa: E402
import mock_watchfor as base  # noqa: E402

RECORDED = Path(__file__).resolve().parent / "recorded"
REQUESTS: list[dict[str, Any]] = []
MAX_REQUESTS = 5000


def recorded(name: str) -> Any:
    """One recorded answer (None when it wasn't recorded)."""
    path = RECORDED / f"{name}.json"
    return json.loads(path.read_text()) if path.exists() else None


def iso(at: datetime) -> str:
    """An ISO time as WatchFor writes it (UTC, Z)."""
    return at.astimezone(UTC).isoformat().replace("+00:00", "Z")


# --------------------------------------------------------------------------
# The organization: the load-test mock's rows with the real fields.

MONITOR_NAMES = [
    ("Shop", "http", "https://shop.example.com"),
    ("Shop certificate", "ssl", "shop.example.com"),
    ("Mail server", "tcp", "mail.example.com:25"),
    ("DNS", "dns", "example.com"),
    ("Router", "icmp", "192.0.2.1"),
    ("Nightly backup", "heartbeat", "/p/backup"),
]


def _shape_monitors() -> None:
    template = (recorded("monitors") or {}).get("data") or [{}]
    real = {k: v for k, v in template[0].items() if k not in ("id", "name", "type")}
    for i, mid in enumerate(sorted(base.monitors)):
        m = base.monitors[mid]
        name, kind, target = MONITOR_NAMES[i % len(MONITOR_NAMES)]
        for key, value in real.items():
            m.setdefault(key, copy.deepcopy(value))
        m.update(name=name, type=kind, target=target, tags=["home-assistant"])
        m["status_since"] = iso(datetime.now(UTC) - timedelta(hours=5))
        if kind == "ssl" and m.get("ssl_days_left") is None:
            # A checked certificate has its expiry (the recording is of a brand-new one).
            m.update(
                ssl_days_left=64,
                ssl_expires_at=iso(datetime.now(UTC) + timedelta(days=64, hours=3)),
            )
    # One down, with its incident open (the panel's incident rows, Acknowledge).
    down = base.monitors[sorted(base.monitors)[2]]
    down.update(status="down", status_reason="connection_refused")
    incident_id = 4242
    down["current_incident"] = {"id": incident_id, "status": "firing"}
    template_inc = ((recorded("incidents") or {}).get("data") or [{}])[0]
    incident = {k: copy.deepcopy(v) for k, v in template_inc.items()}
    if isinstance(incident.get("rule"), dict):
        incident["rule"] = {**incident["rule"], "name": "Down", "metric": "success"}
    started = datetime.now(UTC) - timedelta(minutes=37)
    incident.update(
        id=incident_id,
        status="firing",
        severity="critical",
        title="Mail server: Down",
        message="Connection refused from 3 locations",
        started_at=iso(started),
        resolved_at=None,
        acknowledged_at=None,
        excluded_from_uptime=False,
        excluded_at=None,
        excluded_by=None,
        exclusion_reason=None,
        monitor={"id": down["id"], "name": down["name"]},
        url=f"http://127.0.0.1:{base.PORT}/dashboard/organization/incidents/{incident_id}",
    )
    base.incidents[incident_id] = incident


def _shape_hosts() -> None:
    template = ((recorded("hosts") or {}).get("data") or [{}])[0]
    for i, hid in enumerate(sorted(base.hosts)):
        h = base.hosts[hid]
        for key, value in template.items():
            h.setdefault(key, copy.deepcopy(value))
        h.update(
            name=["edge-1", "nas"][i % 2],
            status="online",
            agent_version="0.9.2",
            os="Debian 12",
            arch="x86_64",
            cpu_cores=4,
            memory_bytes=8 * 1024**3,
            metrics={"cpu_pct": 23.5 + 40 * i, "memory_pct": 41.0, "disk_pct": 57.0},
        )


_shape_monitors()
_shape_hosts()

# The home: the real server's fields (features: alert route, host resources…).
_home_real = recorded("home") or {}
_original_home_object = base._home_object


def _home_object(home: dict[str, Any], *, with_url: bool) -> dict[str, Any]:
    data = _original_home_object(home, with_url=with_url)
    for key in ("features", "private", "host_unavailable"):
        if key in _home_real:
            data.setdefault(key, copy.deepcopy(_home_real[key]))
    return data


base._home_object = _home_object


# --------------------------------------------------------------------------
# What the load-test mock doesn't serve.


def _wave(i: int, n: int, low: float, high: float, phase: float = 0.0) -> float:
    return round(
        low + (high - low) * (0.5 + 0.5 * math.sin(2 * math.pi * i / n + phase)), 2
    )


RANGES = {
    "1h": (3600, 60),
    "6h": (6 * 3600, 300),
    "24h": (86400, 300),
    "7d": (7 * 86400, 3600),
    "30d": (30 * 86400, 4 * 3600),
}


async def host_metrics(request: web.Request) -> web.Response:
    """GET /api/v1/hosts/{id}/metrics: the real answer's shape (www's route)."""
    hid = request.match_info["hid"]
    if hid not in base.hosts:
        return web.json_response({"error": {"code": "not_found"}}, status=404)
    key = request.query.get("range", "24h")
    if key not in RANGES:
        return web.json_response({"error": {"code": "invalid_request"}}, status=400)
    span, step = RANGES[key]
    end = int(time.time()) // step * step
    n = span // step
    stamps = [end - (n - 1 - i) * step for i in range(n)]
    wanted = request.query.get("metrics", "").split(",")
    shapes = {
        "cpu.usage_pct": (8, 64),
        "cpu.iowait_pct": (0, 6),
        "load.1": (0.2, 2.4),
        "mem.used_pct": (38, 52),
        "swap.used_bytes": (0, 64 * 1024**2),
        "net.rx_bytes_per_s": (2_000, 180_000),
        "net.tx_bytes_per_s": (1_000, 90_000),
    }
    series: list[dict[str, Any]] = []
    for metric in wanted:
        if metric in shapes:
            low, high = shapes[metric]
            points = [[t, _wave(i, 96, low, high)] for i, t in enumerate(stamps)]
            series.append(
                {
                    "metric": metric,
                    "labels": {},
                    "points": points,
                    "max_points": [[t, v * 1.2] for t, v in points],
                }
            )
        elif metric == "disk.used_pct":
            for mount, (low, high) in (("/", (56, 58)), ("/data", (71, 74))):
                points = [[t, _wave(i, 400, low, high)] for i, t in enumerate(stamps)]
                series.append(
                    {
                        "metric": metric,
                        "labels": {"mount": mount},
                        "points": points,
                        "max_points": None,
                    }
                )
    real = recorded("host_metrics_24h") or {}
    body = {
        **{k: v for k, v in real.items() if k != "series"},
        "object": "host_metrics",
        "host_id": hid,
        "range": key,
        "step_seconds": step,
        "from": iso(datetime.fromtimestamp(stamps[0], UTC)),
        "to": iso(datetime.fromtimestamp(end, UTC)),
        "series": series,
    }
    return web.json_response(body)


async def monitor_uptime(request: web.Request) -> web.Response:
    """GET /api/v1/monitors/{id}/uptime?period=…&series=true (what history.py reads)."""
    m = base.monitors.get(request.match_info["mid"])
    if m is None:
        return web.json_response({"error": {"code": "not_found"}}, status=404)
    period = request.query.get("period", "24h")
    if period not in RANGES:
        return web.json_response(
            {"error": {"code": "invalid_request", "message": "Unknown period"}},
            status=400,
        )
    span, _ = RANGES[period]
    bucket = 3600 if span <= 86400 else 86400
    end = int(time.time()) // bucket * bucket
    n = span // bucket
    rows = [
        {
            "at": iso(datetime.fromtimestamp(end - (n - 1 - i) * bucket, UTC)),
            "avg_ms": int(_wave(i, 24, 80, 240)),
            "max_ms": int(_wave(i, 24, 160, 520)),
            "checks": 60,
            "failed": 1 if i == n - 3 else 0,
        }
        for i in range(n)
    ]
    incidents = [
        {k: inc.get(k) for k in ("id", "started_at", "resolved_at", "severity")}
        | {"title": inc.get("title"), "downtime_ms": None}
        for inc in base.incidents.values()
        if (inc.get("monitor") or {}).get("id") == m["id"]
    ]
    body: dict[str, Any] = {
        "object": "monitor_uptime",
        "monitor_id": m["id"],
        "period": period,
        "uptime_percent": 99.95 if m["status"] == "up" else 98.2,
        "avg_response_time_ms": 142,
        "incident_count": len(incidents),
        "incidents": incidents,
    }
    if request.query.get("series") == "true":
        body["series_bucket_seconds"] = bucket
        body["response_time_series"] = rows
    return web.json_response(body)


_detail = recorded("monitor") or {}
# A 1x1 white PNG: what matters is that the app step reads and shows an image.
QR_PNG = bytes.fromhex(
    "89504e470d0a1a0a0000000d4948445200000001000000010806000000"
    "1f15c4890000000d49444154789c63f8ffff3f0005fe02fea7d6a4930000000049454e44ae426082"
)


@web.middleware
async def e2e_mw(request: web.Request, handler: Any) -> web.StreamResponse:
    """The request log, and a monitor's detail with its latest check."""
    if request.path.startswith("/api/v1/"):
        body: Any = None
        if request.can_read_body:
            try:
                body = await request.json()
            except ValueError:
                body = None
        REQUESTS.append(
            {
                "n": len(REQUESTS),
                "at": time.time(),
                "method": request.method,
                "path": request.path,
                "query": dict(request.query),
                "body": body,
            }
        )
        del REQUESTS[:-MAX_REQUESTS]
    if request.path.endswith("/alert-route/app-qr.png"):
        # Offline: a small PNG of our own (the load-test mock redirects to a QR service).
        return web.Response(body=QR_PNG, content_type="image/png")
    parts = request.path.split("/")
    if (
        request.method == "GET"
        and len(parts) == 5
        and parts[3] == "monitors"
        and parts[4] in base.monitors
    ):
        m = base.monitors[parts[4]]
        detail = {**copy.deepcopy(_detail), **m}
        now = iso(datetime.now(UTC))
        if isinstance(detail.get("last_check"), dict):
            detail["last_check"] = {
                **detail["last_check"],
                "at": now,
                "success": m["status"] == "up",
            }
        if isinstance(detail.get("latest"), dict):
            detail["latest"] = {
                **detail["latest"],
                "checked_at": now,
                "kind": m["type"],
            }
        return web.json_response(detail)
    response: web.StreamResponse = await handler(request)
    return response


async def incident_item(request: web.Request) -> web.Response:
    """GET /api/v1/incidents/{id}; POST …/acknowledge and …/resolve (the panel's buttons)."""
    inc = base.incidents.get(int(request.match_info["iid"]))
    if inc is None:
        return web.json_response({"error": {"code": "not_found"}}, status=404)
    action = request.match_info.get("action")
    owners = [
        m
        for m in base.monitors.values()
        if (m.get("current_incident") or {}).get("id") == inc["id"]
    ]
    if action == "acknowledge":
        inc.update(status="acknowledged", acknowledged_at=iso(datetime.now(UTC)))
        for m in owners:
            m["current_incident"] = {**m["current_incident"], "status": "acknowledged"}
    elif action == "resolve":
        inc.update(status="resolved", resolved_at=iso(datetime.now(UTC)))
        for m in owners:
            m.update(current_incident=None, status="up", status_reason="ok")
    return web.json_response(inc)


# WatchFor's default severity of a home check's group (the integration's
# DEFAULT_GROUP_SEVERITY); a watch's group takes the report's hint.
HOME_GROUP_SEVERITY = {
    "safety": "critical",
    "devices_offline": "warning",
    "batteries_low": "info",
    "batteries_critical": "warning",
    "system": "warning",
}
# (home id, check key) → the id of the incident its problem opened.
HOME_INCIDENTS: dict[tuple[str, str], int] = {}


def _home_check_incidents(home: dict[str, Any], report: dict[str, Any]) -> None:
    """Open, keep or resolve the home's check incidents from a report."""
    now = iso(datetime.now(UTC))
    for check in report.get("checks") or []:
        key = str(check.get("key") or "")
        if not key or key == "alive":
            continue
        open_id = HOME_INCIDENTS.get((home["id"], key))
        inc = base.incidents.get(open_id) if open_id is not None else None
        if inc is not None and inc["status"] == "resolved":
            inc = None
        status = check.get("status")
        if status == "problem" and inc is None:
            base.next_incident[0] += 1
            iid = base.next_incident[0]
            name = str(check.get("name") or key)
            summary = str(check.get("summary") or "")
            # As WatchFor's rules (the recorded incidents: low batteries are
            # "info", for the digest, whatever the report's hint says); a
            # watch's own severity is the one it was registered with.
            group = str(check.get("group") or "")
            severity = HOME_GROUP_SEVERITY.get(group)
            if severity is None:
                hint = check.get("severity")
                severity = (
                    hint if hint in ("critical", "warning", "info") else "warning"
                )
            metric = f"metrics['home.check.{key}.problem']"
            base.incidents[iid] = {
                "id": iid,
                "object": "incident",
                "status": "firing",
                "severity": severity,
                "message": f"{name} · {summary}" if summary else name,
                "monitor": {"id": home["monitor_id"], "name": home["name"]},
                "rule": {
                    "name": name,
                    "metric": metric,
                    "operator": ">=",
                    "value": "1",
                },
                "root_cause": {"detected": summary or None, "summary": summary or None},
                "reported_reason": None,
                "started_at": now,
                "acknowledged_at": None,
                "resolved_at": None,
            }
            HOME_INCIDENTS[(home["id"], key)] = iid
        elif status == "ok" and inc is not None:
            inc.update(status="resolved", resolved_at=now)


_base_ping = base.ping


async def home_ping(request: web.Request) -> web.Response:
    """The load-test mock's ping, then the report's check incidents."""
    before = len(base.home_reports)
    response = await _base_ping(request)
    home = base.homes.get(base.home_tokens.get(request.match_info["token"]) or "")
    if home is not None and len(base.home_reports) > before:
        _home_check_incidents(home, base.home_reports[-1])
    return response


base.ping = home_ping


async def requests_log(request: web.Request) -> web.Response:
    """GET /e2e/requests[?since=N]: the /api/v1 calls received (for the tests)."""
    since = int(request.query.get("since", "0") or 0)
    return web.json_response(
        {"next": len(REQUESTS), "requests": [r for r in REQUESTS if r["n"] >= since]}
    )


async def requests_clear(_: web.Request) -> web.Response:
    """POST /e2e/clear: forget the calls received."""
    REQUESTS.clear()
    return web.json_response({"cleared": True})


_run_app = web.run_app


def _run_with_e2e(app: web.Application, **kwargs: Any) -> None:
    app.middlewares.insert(0, e2e_mw)
    app.router.add_get("/api/v1/hosts/{hid}/metrics", host_metrics)
    app.router.add_get("/api/v1/monitors/{mid}/uptime", monitor_uptime)
    app.router.add_get("/api/v1/incidents/{iid:\\d+}", incident_item)
    app.router.add_post(
        "/api/v1/incidents/{iid:\\d+}/{action:acknowledge|resolve}", incident_item
    )
    app.router.add_get("/e2e/requests", requests_log)
    app.router.add_post("/e2e/clear", requests_clear)
    # All the pod's addresses: the tests reach the request log through the pod's published port
    # (bound to the host's 127.0.0.1 only by e2e/run.sh); the load-test mock binds 127.0.0.1.
    kwargs["host"] = os.environ.get("MOCK_HOST", "0.0.0.0")  # noqa: S104
    _run_app(app, **kwargs)


web.run_app = _run_with_e2e  # type: ignore[assignment]

if __name__ == "__main__":
    base.main()
