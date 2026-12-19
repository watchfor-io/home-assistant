#!/usr/bin/env python3
"""Record the WatchFor REST answers the e2e mock serves (QA 0.7.1).

  WATCHFOR_API_KEY=… python3 -I e2e/mock/record_rest.py https://your-watchfor.example HOME_ID [HOST_ID]

GETs what the integration reads (me, plan, summary, monitors, a monitor's page
and uptime, incidents, maintenance windows, hosts, a host's metrics, homes, the
home and its alert route) and writes them, scrubbed, into e2e/mock/recorded/.
The key is read from the environment and never printed. Scrubbed: the server's
origin (→ https://watchfor.io), ping tokens, API keys, e-mail addresses other
than @resend.dev, and every UUID (→ a stable fake one, the same everywhere).
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import re
import sys
import time
from typing import Any
import urllib.error
import urllib.parse
import urllib.request

OUT = Path(__file__).resolve().parent / "recorded"
METRICS = (
    "cpu.usage_pct,cpu.iowait_pct,load.1,mem.used_pct,swap.used_bytes,"
    "disk.used_pct,net.rx_bytes_per_s,net.tx_bytes_per_s"
)
UUID = re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b")
EMAIL = re.compile(r"[A-Za-z0-9._%+*-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PING = re.compile(r"/p/[A-Za-z0-9_-]{8,}")
KEY = re.compile(r"\bwf_(?:live|test|ha)_[A-Za-z0-9_]{8,}")
TOKEN_KEYS = {"token", "ping_url", "api_key", "secret"}


def private_patterns() -> list[re.Pattern[str]]:
    """Names never to publish that this public repository mustn't name either.

    One regular expression per line, from WATCHFOR_PRIVATE_PATTERNS and the
    git-ignored e2e/mock/private-patterns.txt (as the fixture scrubber reads them).
    """
    local = Path(__file__).resolve().parent / "private-patterns.txt"
    lines = os.environ.get("WATCHFOR_PRIVATE_PATTERNS", "").splitlines()
    if local.exists():
        lines += local.read_text().splitlines()
    return [
        re.compile(line.strip(), re.I)
        for line in lines
        if line.strip() and not line.strip().startswith("#")
    ]


def main() -> None:
    """Record the answers and write them, scrubbed, under e2e/mock/recorded."""
    server, home_id = sys.argv[1].rstrip("/"), sys.argv[2]
    host_id = sys.argv[3] if len(sys.argv) > 3 else None
    key = os.environ["WATCHFOR_API_KEY"]
    if not server.startswith(("https://", "http://")):
        sys.exit("the server is an https:// (or http://) address")
    origin = re.compile(re.escape(server), re.I)
    private = private_patterns()
    fakes: dict[str, str] = {}

    def fake(match: re.Match[str]) -> str:
        real = match.group(0).lower()
        fakes.setdefault(real, f"00000000-0000-4000-9000-{len(fakes) + 1:012d}")
        return fakes[real]

    def scrub(text: str) -> str:
        text = origin.sub("https://watchfor.io", text)
        text = PING.sub("/p/ping-token-redacted", text)
        text = KEY.sub("wf_live_redacted", text)
        text = EMAIL.sub(
            lambda m: (
                m.group(0)
                if m.group(0).endswith("@resend.dev")
                else "someone@example.com"
            ),
            text,
        )
        for pattern in private:
            text = pattern.sub("redacted", text)
        return UUID.sub(fake, text)

    def blank(value: object) -> object:
        if isinstance(value, dict):
            return {
                k: ("redacted" if k in TOKEN_KEYS and isinstance(v, str) else blank(v))
                for k, v in value.items()
            }
        if isinstance(value, list):
            return [blank(v) for v in value]
        return value

    def get(path: str, params: dict[str, str] | None = None) -> Any:
        url = f"{server}/api/v1{path}" + (
            f"?{urllib.parse.urlencode(params)}" if params else ""
        )
        for _ in range(3):
            req = urllib.request.Request(  # noqa: S310 (http(s) only, checked in main)
                url,
                headers={
                    "Authorization": f"Bearer {key}",
                    "User-Agent": "watchfor-ha-qa/0.7.1",
                },
            )
            try:
                with urllib.request.urlopen(req, timeout=30) as resp:  # noqa: S310
                    return json.loads(resp.read() or b"null")
            except urllib.error.HTTPError as err:
                if err.code != 429:
                    return {
                        "_status": err.code,
                        "_body": json.loads(err.read() or b"null"),
                    }
                time.sleep(65)
        raise SystemExit(f"{path}: still rate limited")

    calls: dict[str, tuple[str, dict[str, str] | None]] = {
        "me": ("/me", None),
        "plan": ("/plan", None),
        "summary": ("/summary", None),
        "monitors": ("/monitors", {"limit": "100"}),
        "incidents": ("/incidents", {"limit": "50"}),
        "maintenance_windows": ("/maintenance-windows", {"limit": "50"}),
        "hosts": ("/hosts", {"limit": "100"}),
        "homes": ("/homes", None),
        "home": (f"/homes/{home_id}", None),
        "home_alert_route": (f"/homes/{home_id}/alert-route", None),
    }
    OUT.mkdir(exist_ok=True)
    answers = {name: get(path, params) for name, (path, params) in calls.items()}
    monitors = (answers["monitors"] or {}).get("data") or []
    plain = next((m for m in monitors if m.get("type") == "http"), None)
    if plain:
        answers["monitor"] = get(f"/monitors/{plain['id']}")
        answers["monitor_uptime_24h"] = get(
            f"/monitors/{plain['id']}/uptime", {"period": "24h", "series": "true"}
        )
    if host_id:
        answers["host_metrics_24h"] = get(
            f"/hosts/{host_id}/metrics",
            {"range": "24h", "metrics": METRICS, "per_core": "false"},
        )
    for name, body in answers.items():
        text = scrub(json.dumps(blank(body), indent=1, sort_keys=True))
        if key in text or any(p.search(text) for p in private):
            raise SystemExit(f"{name}: still holds the key or a private name")
        (OUT / f"{name}.json").write_text(text + "\n")
    print(f"recorded {len(answers)} answers into {OUT}")


if __name__ == "__main__":
    main()
