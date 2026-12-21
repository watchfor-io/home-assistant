"""Mock WatchFor API for load tests: 500 monitors + 50 hosts (dev only).

Runs inside the test pod (python3 from the Home Assistant image):
  podman run -d --pod watchfor-ha-dev --name watchfor-mock \
    -v ./scripts:/scripts:ro --entrypoint python3 \
    docker.io/homeassistant/home-assistant:2026.12.2 /scripts/mock_watchfor.py

Serves the /api/v1 endpoints the integration uses plus heartbeat pings, flips
two monitors between up and down every 2 minutes (incidents open/resolve),
and reports request counts at GET /stats.

Homes (0.6.0, WatchFor Homes P2): POST/GET/DELETE /api/v1/homes, PUT …/checks,
test alert and alert route, and the home token's answers (alive period and
home state headers, 202 coalesced, 410 for retired monitors). MOCK_HOMES=0:
/homes answers 404 (an organization before P2). MOCK_CLAIM=deferred|blocked
changes the claim's answer. GET /homes-debug shows the last report received.
"""

from __future__ import annotations

import asyncio
from collections import Counter
from datetime import UTC, datetime
import json
import os
import random
import time
from typing import Any
import uuid

from aiohttp import web

MONITORS = int(os.environ.get("MOCK_MONITORS", "500"))
HOSTS = int(os.environ.get("MOCK_HOSTS", "50"))
TAGGED = int(os.environ.get("MOCK_TAGGED", "20"))
PORT = int(os.environ.get("MOCK_PORT", "18080"))
CHURN_SECONDS = int(os.environ.get("MOCK_CHURN", "120"))
HOMES_ON = os.environ.get("MOCK_HOMES", "1") != "0"
CLAIM = os.environ.get("MOCK_CLAIM", "linked")
ALIVE_SECONDS = int(os.environ.get("MOCK_ALIVE", "60"))
# The organization's name (the README's screenshots use a demo name).
ORG_NAME = os.environ.get("MOCK_ORG_NAME", "Load test")
# Reports above this many in a minute are "coalesced" (202).
REPORTS_PER_MINUTE = int(os.environ.get("MOCK_REPORTS_PER_MINUTE", "24"))
TYPES = ["http", "http", "ssl", "dns", "icmp", "tcp", "heartbeat"]

random.seed(7)
START = time.time()
counts: Counter[str] = Counter()
pings: Counter[str] = Counter()
monitors: dict[str, dict[str, Any]] = {}
hosts: dict[str, dict[str, Any]] = {}
incidents: dict[int, dict[str, Any]] = {}
windows: dict[str, dict[str, Any]] = {}
next_incident = [1000]
homes: dict[str, dict[str, Any]] = {}
home_tokens: dict[str, str] = {}  # token -> home id
retired_tokens: set[str] = set()
home_reports: list[dict[str, Any]] = []
report_times: list[float] = []


def now() -> str:
    return datetime.now(UTC).isoformat().replace("+00:00", "Z")


for i in range(MONITORS):
    mid = str(uuid.UUID(int=i + 1))
    kind = TYPES[i % len(TYPES)]
    monitors[mid] = {
        "id": mid,
        "object": "monitor",
        "name": f"Load monitor {i:03d}",
        "type": kind,
        "target": f"https://site{i}.example.com" if kind != "heartbeat" else "/p/x",
        "status": "up",
        "status_reason": "ok",
        "active": True,
        "maintenance": False,
        "interval_seconds": 60,
        "tags": ["home-assistant"] if i < TAGGED else ["load"],
        "current_incident": None,
    }
for i in range(HOSTS):
    hid = str(uuid.UUID(int=10_000 + i))
    hosts[hid] = {
        "id": hid,
        "object": "host",
        "name": f"server-{i:02d}",
        "status": "online",
        "last_seen_at": now(),
        "metrics": {"cpu_pct": 12.5, "memory_pct": 40.0, "disk_pct": 55.0},
        "tags": [],
    }


def summary() -> dict[str, Any]:
    st = Counter(m["status"] for m in monitors.values())
    firing = [i for i in incidents.values() if i["status"] == "firing"]
    return {
        "object": "summary",
        "monitors": {
            "total": len(monitors),
            "up": st["up"],
            "down": st["down"],
            "degraded": st["degraded"],
            "paused": st["paused"],
            "unknown": st["unknown"],
            "active": len(monitors),
            "health_score": round(100 * st["up"] / max(len(monitors), 1)),
        },
        "incidents": {
            "firing": len(firing),
            "firing_critical": len(firing),
            "firing_warning": 0,
            "acknowledged": sum(
                1 for i in incidents.values() if i["status"] == "acknowledged"
            ),
            "started_24h": len(incidents),
        },
        "open_maintenance_windows": sum(
            1 for w in windows.values() if w["state"] == "active"
        ),
        "hosts": {
            "total": len(hosts),
            "online": len(hosts),
            "stale": 0,
            "offline": 0,
            "never": 0,
        },
        "fleet": {"health_score": round(100 * st["up"] / max(len(monitors), 1))},
        "expiring": {"soonest": []},
    }


def page(rows: list[dict[str, Any]], request: web.Request) -> dict[str, Any]:
    limit = int(request.query.get("limit", "50"))
    offset = int(request.query.get("cursor", "0") or 0)
    chunk = rows[offset : offset + limit]
    more = offset + limit < len(rows)
    return {
        "object": "list",
        "data": chunk,
        "has_more": more,
        "next_cursor": str(offset + limit) if more else None,
    }


@web.middleware
async def count_mw(request: web.Request, handler: Any) -> web.StreamResponse:
    key = request.path
    if key.startswith("/api/v1/monitors/") and key.count("/") >= 4:
        key = "/api/v1/monitors/{id}" + key.split("/", 5)[-1].replace(
            key.split("/")[4], ""
        )
    if key.startswith("/p/"):
        key = "/p/{token}" + ("/fail" if key.endswith("/fail") else "")
    counts[f"{request.method} {key}"] += 1
    return await handler(request)


async def me(_: web.Request) -> web.Response:
    return web.json_response(
        {
            "object": "api_key_identity",
            "organization": {
                "id": "00000000-0000-0000-0000-00000000beef",
                "name": ORG_NAME,
                "slug": "load",
            },
            "scope": "write",
        }
    )


async def plan(_: web.Request) -> web.Response:
    return web.json_response(
        {
            "object": "plan",
            "name": "Business",
            "limits": {
                "max_monitors": 2000,
                "api_requests_per_minute": 60,
                "allow_prometheus_metrics": True,
                "max_maintenance_windows": 50,
                "max_hosts": 100,
            },
            "usage": {
                "monitors": len(monitors),
                "hosts": len(hosts),
                "maintenance_windows": 0,
            },
        }
    )


async def list_monitors(request: web.Request) -> web.Response:
    rows = list(monitors.values())
    if tag := request.query.get("tag"):
        rows = [m for m in rows if tag in m["tags"]]
    if status := request.query.get("status"):
        rows = [m for m in rows if m["status"] == status]
    return web.json_response(page(rows, request))


async def create_monitor(request: web.Request) -> web.Response:
    body = await request.json()
    mid = str(uuid.uuid4())
    token = uuid.uuid4().hex
    monitor = {
        "id": mid,
        "object": "monitor",
        "name": body.get("name"),
        "type": body.get("type"),
        "target": f"/p/{token}",
        "status": "unknown",
        "status_reason": "no_data",
        "active": True,
        "tags": body.get("tags", []),
        "ping_url": f"http://127.0.0.1:{PORT}/p/{token}",
        "current_incident": None,
    }
    monitors[mid] = monitor
    return web.json_response(monitor, status=201)


async def monitor_item(request: web.Request) -> web.Response:
    mid = request.match_info["mid"]
    if request.method == "DELETE":
        monitors.pop(mid, None)
        return web.json_response({"object": "deleted", "id": mid, "deleted": True})
    return web.json_response(monitors.get(mid, {}))


async def alert_rules(request: web.Request) -> web.Response:
    return web.json_response(
        {
            "data": [
                {
                    "id": "r1",
                    "name": "Missed Schedule",
                    "metric": "metrics['heartbeat.missed']",
                    "enabled": True,
                },
                {
                    "id": "r2",
                    "name": "Run Failed",
                    "metric": "metrics['heartbeat.run_failed']",
                    "enabled": True,
                },
            ]
        }
    )


async def list_hosts(request: web.Request) -> web.Response:
    return web.json_response(page(list(hosts.values()), request))


async def list_incidents(request: web.Request) -> web.Response:
    rows = sorted(incidents.values(), key=lambda i: -i["id"])
    if status := request.query.get("status"):
        rows = [i for i in rows if i["status"] == status]
    return web.json_response(page(rows, request))


async def list_windows(request: web.Request) -> web.Response:
    return web.json_response(page(list(windows.values()), request))


async def create_window(request: web.Request) -> web.Response:
    body = await request.json()
    wid = str(uuid.uuid4())
    windows[wid] = {
        "id": wid,
        "name": body.get("name"),
        "state": "active",
        "starts_at": body.get("startsAt"),
        "duration_minutes": body.get("durationMinutes"),
        "monitor_ids": body.get("monitorIds") or [],
        "recurrence": "once",
    }
    return web.json_response(windows[wid], status=201)


async def window_item(request: web.Request) -> web.Response:
    windows.pop(request.match_info["wid"], None)
    return web.json_response({}, status=200)


async def metrics(_: web.Request) -> web.Response:
    lines = []
    for m in monitors.values():
        mid = m["id"]
        lines.append(
            f'watchfor_monitor_last_check_timestamp_seconds{{monitor_id="{mid}"}} {time.time() - 30:.0f}'
        )
        lines.append(
            f'watchfor_monitor_last_check_duration_seconds{{monitor_id="{mid}"}} {random.uniform(0.05, 0.4):.3f}'
        )
        lines.append(
            f'watchfor_monitor_uptime_ratio{{monitor_id="{mid}",window="30d"}} 0.9995'
        )
        if expires := m.get("ssl_expires_at"):
            at = datetime.fromisoformat(str(expires).replace("Z", "+00:00"))
            lines.append(
                f'watchfor_ssl_certificate_expiry_timestamp_seconds{{monitor_id="{mid}"}} {at.timestamp():.0f}'
            )
    return web.Response(text="\n".join(lines) + "\n", content_type="text/plain")


async def ping(request: web.Request) -> web.Response:
    pings[request.path] += 1
    token = request.match_info["token"]
    if token in retired_tokens:
        return web.Response(status=410, text="moved to home")
    home_id = home_tokens.get(token)
    home = homes.get(home_id or "")
    if home is None:
        return web.Response(text="OK")
    body = await request.text()
    headers = {
        "X-WatchFor-Alive-Seconds": str(home["alive_seconds"]),
        "X-WatchFor-Home-State": home["state"],
    }
    if home["state"] == "waiting_first_report":
        home["state"] = "active"
    if not body.strip():
        return web.Response(text="OK", headers=headers)
    report = json.loads(body)
    report["_priority_header"] = request.headers.get("X-WatchFor-Priority")
    home_reports.append(report)
    home["last_report_at"] = now()
    home["problems_count"] = sum(
        1 for c in report.get("checks", []) if c.get("status") == "problem"
    )
    minute = time.time() - 60
    report_times[:] = [t for t in report_times if t > minute] + [time.time()]
    if len(report_times) > REPORTS_PER_MINUTE:
        headers.update({"X-WatchFor-Coalesced": "1", "Retry-After": "20"})
        return web.Response(status=202, text="coalesced", headers=headers)
    return web.Response(text="OK", headers=headers)


def _token_of(monitor: dict[str, Any]) -> str:
    return str(monitor.get("ping_url") or "").rsplit("/p/", 1)[-1]


def _home_object(home: dict[str, Any], *, with_url: bool) -> dict[str, Any]:
    data = {k: v for k, v in home.items() if not k.startswith("_")}
    if not with_url:
        data.pop("ping_url", None)
        data.pop("claim_result", None)
    return data


async def create_home(request: web.Request) -> web.Response:
    if not HOMES_ON:
        return web.json_response({"error": {"code": "not_found"}}, status=404)
    body = await request.json()
    claim = body.get("claim")
    if claim and CLAIM == "blocked":
        return web.json_response(
            {
                "error": {"code": "conflict", "reason": "claim_blocked"},
                "claim_result": {
                    "status": "blocked",
                    "linked": [],
                    "resolved_quietly": 0,
                    "not_carried": [],
                    "blocked": [],
                },
            },
            status=409,
        )
    existing = next(
        (h for h in homes.values() if h["_instance"] == body["instance_id"]), None
    )
    status = 200 if existing else 201
    home = existing or {
        "object": "home",
        "id": str(uuid.uuid4()),
        "monitor_id": str(uuid.uuid4()),
        "platform": "home_assistant",
        "instance_short": body["instance_id"][:8],
        "name": body["name"],
        "platform_version": body["platform_version"],
        "integration_version": body["integration_version"],
        "state": "waiting_first_report",
        "alive_seconds": ALIVE_SECONDS,
        "silence_seconds": 300,
        "time_zone": body["time_zone"],
        "quiet_start": None,
        "quiet_end": None,
        "digest_time": "08:00",
        "gone_severity": "warning",
        "status": "unknown",
        "last_report_at": None,
        "checks_count": len(body["checks"]),
        "problems_count": 0,
        "dashboard_url": "",
        "created_at": now(),
        "ping_url": "",
        "claim_result": None,
        "_instance": body["instance_id"],
        "_checks": body["checks"],
    }
    home["dashboard_url"] = (
        f"http://127.0.0.1:{PORT}/dashboard/organization/homes/{home['id']}"
    )
    if not existing:
        token = uuid.uuid4().hex
        alive = monitors.get(str((claim or {}).get("alive_monitor_id") or ""))
        if alive and CLAIM == "linked":
            token = _token_of(alive) or token
            home["monitor_id"] = alive["id"]
            home["state"] = "active"
        home["ping_url"] = f"http://127.0.0.1:{PORT}/p/{token}"
        home_tokens[token] = home["id"]
        homes[home["id"]] = home
    if claim:
        linked = []
        if CLAIM == "linked":
            for key, mid in (claim.get("legacy_monitor_ids") or {}).items():
                if mid in monitors:
                    retired_tokens.add(_token_of(monitors[mid]))
                linked.append({"key": key, "legacy_monitor_id": mid})
        else:
            home["state"] = "waiting_for_slot"
        home["claim_result"] = {
            "status": CLAIM,
            "linked": linked,
            "resolved_quietly": 0,
            "not_carried": [],
            "blocked": [],
        }
    return web.json_response(_home_object(home, with_url=True), status=status)


async def home_item(request: web.Request) -> web.Response:
    home = homes.get(request.match_info["hid"])
    if home is None or not HOMES_ON:
        return web.json_response({"error": {"code": "not_found"}}, status=404)
    if request.method == "DELETE":
        homes.pop(home["id"], None)
        return web.Response(status=204)
    return web.json_response(_home_object(home, with_url=False))


async def home_checks(request: web.Request) -> web.Response:
    home = homes.get(request.match_info["hid"])
    if home is None:
        return web.json_response({"error": {"code": "not_found"}}, status=404)
    home["_checks"] = (await request.json())["checks"]
    home["checks_count"] = len(home["_checks"])
    return web.json_response({"checks": home["_checks"]})


async def home_app_qr(request: web.Request) -> web.Response:
    raise web.HTTPFound(
        "https://api.qrserver.com/v1/create-qr-code/?size=160x160"
        "&data=https%3A%2F%2Fplay.google.com%2Fstore%2Fapps%2Fdetails%3Fid%3Dio.watchfor.android"
    )


async def home_pause(request: web.Request) -> web.Response:
    home = homes.get(request.match_info["hid"])
    if home is None:
        return web.json_response({"error": {"code": "not_found"}}, status=404)
    home["state"] = "paused"
    return web.json_response(_home_object(home, with_url=False))


async def home_resume(request: web.Request) -> web.Response:
    home = homes.get(request.match_info["hid"])
    if home is None:
        return web.json_response({"error": {"code": "not_found"}}, status=404)
    home["state"] = "waiting_first_report"
    return web.json_response(_home_object(home, with_url=False))


async def home_list(_: web.Request) -> web.Response:
    if not HOMES_ON:
        return web.json_response({"error": {"code": "not_found"}}, status=404)
    return web.json_response(
        {
            "object": "list",
            "data": [_home_object(h, with_url=False) for h in homes.values()],
        }
    )


async def home_test_alert(request: web.Request) -> web.Response:
    row = (await request.json()).get("row")
    return web.json_response(
        {
            "results": [
                {
                    "channel_type": "email",
                    "channel_name": "Email (o***@example.com)",
                    "ok": True,
                    "error": None,
                    "fault": None,
                    "row": row,
                }
            ]
        }
    )


async def home_alert_route(request: web.Request) -> web.Response:
    home = homes.get(request.match_info["hid"])
    if home is None:
        return web.json_response({"error": {"code": "not_found"}}, status=404)
    recipients = [{"kind": "email", "label": "o***@example.com"}]
    if request.method == "POST":
        kind = (await request.json()).get("kind")
        if kind == "telegram":
            home["_telegram_at"] = time.time() + 10
            return web.json_response(
                {
                    "kind": "telegram",
                    "status": "pending",
                    "link": "https://t.me/WatchForAlertsBot?start=mock123",
                    "expires_at": now(),
                }
            )
        if kind == "app":
            return web.json_response(
                {
                    "kind": "app",
                    "status": "pending",
                    "play_url": "https://play.google.com/store/apps/details?id=io.watchfor.android",
                    # Served from the WatchFor origin (Home Assistant shows
                    # it only from there; an http mock shows no QR).
                    "qr_url": f"{request.scheme}://{request.host}/api/v1/homes/"
                    f"{home['id']}/alert-route/app-qr.png",
                }
            )
        return web.json_response(
            {"kind": "email", "status": "ready", "to": "o***@example.com"}
        )
    if home.get("_telegram_at") and time.time() >= home["_telegram_at"]:
        recipients.append({"kind": "telegram", "label": "@mock"})
    return web.json_response({"recipients": recipients, "nobody_told": False})


async def homes_debug(_: web.Request) -> web.Response:
    return web.json_response(
        {
            "homes": [_home_object(h, with_url=False) for h in homes.values()],
            "reports": len(home_reports),
            "last_report": home_reports[-1] if home_reports else None,
            "retired_tokens": len(retired_tokens),
        }
    )


async def stats(_: web.Request) -> web.Response:
    minutes = max((time.time() - START) / 60, 1 / 60)
    api = {k: v for k, v in counts.items() if "/api/v1/" in k}
    return web.json_response(
        {
            "minutes": round(minutes, 1),
            "api_requests_total": sum(api.values()),
            "api_requests_per_minute": round(sum(api.values()) / minutes, 2),
            "pings_total": sum(pings.values()),
            "pings_per_minute": round(sum(pings.values()) / minutes, 2),
            "by_endpoint": dict(sorted(counts.items(), key=lambda kv: -kv[1])),
        }
    )


async def reset(_: web.Request) -> web.Response:
    global START  # noqa: PLW0603
    counts.clear()
    pings.clear()
    START = time.time()
    return web.json_response({"reset": True})


async def churn() -> None:
    ids = list(monitors)
    while True:
        await asyncio.sleep(CHURN_SECONDS)
        for mid in random.sample(ids[:MONITORS], 2):
            m = monitors[mid]
            if m["status"] == "up":
                next_incident[0] += 1
                iid = next_incident[0]
                incidents[iid] = {
                    "id": iid,
                    "object": "incident",
                    "status": "firing",
                    "severity": "critical",
                    "message": "HTTP 503",
                    "monitor": {"id": mid, "name": m["name"]},
                    "rule": {"name": "Status code"},
                    "started_at": now(),
                }
                m.update(
                    status="down",
                    status_reason="critical_incident",
                    current_incident={
                        "id": iid,
                        "severity": "critical",
                        "status": "firing",
                        "started_at": now(),
                        "message": "HTTP 503",
                    },
                )
            else:
                if m["current_incident"]:
                    incidents.pop(m["current_incident"]["id"], None)
                m.update(status="up", status_reason="ok", current_incident=None)


async def on_startup(app: web.Application) -> None:
    app["churn"] = asyncio.create_task(churn())


def main() -> None:
    app = web.Application(middlewares=[count_mw])
    r = app.router
    r.add_get("/api/v1/me", me)
    r.add_get("/api/v1/plan", plan)
    r.add_get("/api/v1/summary", lambda _: web.json_response(summary()))
    r.add_get("/api/v1/monitors", list_monitors)
    r.add_post("/api/v1/monitors", create_monitor)
    r.add_get("/api/v1/monitors/{mid}", monitor_item)
    r.add_delete("/api/v1/monitors/{mid}", monitor_item)
    r.add_get("/api/v1/monitors/{mid}/alert-rules", alert_rules)
    r.add_patch(
        "/api/v1/monitors/{mid}/alert-rules/{rid}",
        lambda _: web.json_response({"id": "r1", "enabled": False}),
    )
    r.add_get("/api/v1/hosts", list_hosts)
    r.add_get("/api/v1/incidents", list_incidents)
    r.add_get("/api/v1/maintenance-windows", list_windows)
    r.add_post("/api/v1/maintenance-windows", create_window)
    r.add_delete("/api/v1/maintenance-windows/{wid}", window_item)
    r.add_get("/api/v1/metrics", metrics)
    r.add_get(
        "/api/v1/locations",
        lambda _: web.json_response({"data": [], "whole_regions_only": False}),
    )
    r.add_get(
        "/api/v1/organizations",
        lambda _: web.json_response({"data": [], "has_more": False}),
    )
    r.add_post("/api/v1/homes", create_home)
    r.add_get("/api/v1/homes/{hid}", home_item)
    r.add_delete("/api/v1/homes/{hid}", home_item)
    r.add_put("/api/v1/homes/{hid}/checks", home_checks)
    r.add_post("/api/v1/homes/{hid}/test-alert", home_test_alert)
    r.add_post("/api/v1/homes/{hid}/pause", home_pause)
    r.add_post("/api/v1/homes/{hid}/resume", home_resume)
    r.add_get("/api/v1/homes", home_list)
    r.add_get("/api/v1/homes/{hid}/alert-route/app-qr.png", home_app_qr)
    r.add_get("/api/v1/homes/{hid}/alert-route", home_alert_route)
    r.add_post("/api/v1/homes/{hid}/alert-route", home_alert_route)
    r.add_get("/homes-debug", homes_debug)
    r.add_route("*", "/p/{token}", ping)
    r.add_route("*", "/p/{token}/fail", ping)
    r.add_get("/stats", stats)
    r.add_post("/reset", reset)
    app.on_startup.append(on_startup)
    web.run_app(app, host="127.0.0.1", port=PORT, print=None)


if __name__ == "__main__":
    print(json.dumps({"monitors": MONITORS, "hosts": HOSTS, "port": PORT}))
    main()
