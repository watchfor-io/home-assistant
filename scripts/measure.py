"""Measure WatchFor resource use on the test HA (dev only): entities and recorder rows."""

from __future__ import annotations

import asyncio
from collections import Counter
import json
from pathlib import Path
import subprocess
import sys

import aiohttp

sys.path.insert(0, str(Path(__file__).parent))
from ha_onboard import read_env, ws_call

SQL = """
import sqlite3, json, time, sys
con = sqlite3.connect('file:/config/home-assistant_v2.db?mode=ro', uri=True)
since = time.time() - float(sys.argv[1])
rows = con.execute('''select sm.entity_id, count(*) from states s join states_meta sm
  on s.metadata_id = sm.metadata_id where s.last_updated_ts > ? group by sm.entity_id''', (since,)).fetchall()
stats = con.execute('''select count(*) from statistics_short_term st join statistics_meta m on st.metadata_id = m.id
  where m.statistic_id like ? and st.start_ts > ?''', ('%load_monitor%', since)).fetchone()[0]
print(json.dumps({'rows': rows, 'short_term_stats': stats}))
"""


async def main() -> None:
    window = float(sys.argv[1]) if len(sys.argv) > 1 else 600
    env = read_env()
    async with aiohttp.ClientSession() as session:
        entities, entries = await ws_call(
            session,
            env["HA_TOKEN"],
            {"type": "config/entity_registry/list"},
            {"type": "config_entries/get", "domain": "watchfor"},
        )
    by_entry = {e["entry_id"]: e["title"] for e in entries}
    owner: dict[str, str] = {}
    counts: Counter[tuple[str, str]] = Counter()
    for ent in entities:
        if ent.get("platform") != "watchfor":
            continue
        title = by_entry.get(ent.get("config_entry_id"), "?")
        owner[ent["entity_id"]] = title
        enabled = "enabled" if ent.get("disabled_by") is None else "disabled"
        counts[(title, enabled)] += 1
    print("entities:", {f"{t} {e}": n for (t, e), n in sorted(counts.items())})
    out = subprocess.run(
        ["podman", "exec", "-i", "watchfor-ha", "python3", "-", str(window)],
        input=SQL,
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    data = json.loads(out)
    per_entry: Counter[str] = Counter()
    for entity_id, n in data["rows"]:
        if entity_id in owner:
            per_entry[owner[entity_id]] += n
    hours = window / 3600
    print(
        f"recorder state rows in the last {window / 60:.0f} min:",
        dict(per_entry),
        "=> per hour:",
        {k: round(v / hours) for k, v in per_entry.items()},
    )
    print("short-term statistics rows for load monitors:", data["short_term_stats"])


if __name__ == "__main__":
    asyncio.run(main())
