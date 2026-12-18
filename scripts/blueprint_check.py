"""Create demo automations from the WatchFor blueprints and fire a test incident (dev only)."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
import sys

import aiohttp

sys.path.insert(0, str(Path(__file__).parent))
from ha_onboard import HA_URL, read_env

AUTOMATIONS = {
    "watchfor_announce_demo": {
        "alias": "WatchFor: announce incidents (demo)",
        "use_blueprint": {
            "path": "watchfor/announce_incidents.yaml",
            "input": {
                "method": "tts",
                "speakers": ["media_player.living_room"],
                "tts_engine": "tts.demo_tts",
                "quiet_start": "03:00:00",
                "quiet_end": "03:01:00",
            },
        },
    },
    "watchfor_flash_demo": {
        "alias": "WatchFor: flash lights (demo)",
        "use_blueprint": {
            "path": "watchfor/flash_lights.yaml",
            "input": {
                "lights": ["light.kitchen_lights"],
                "severity": "any",
                "flashes": 1,
            },
        },
    },
}


async def main() -> None:
    env = read_env()
    headers = {"Authorization": f"Bearer {env['HA_TOKEN']}"}
    async with aiohttp.ClientSession() as session:
        for automation_id, config in AUTOMATIONS.items():
            async with session.post(
                f"{HA_URL}/api/config/automation/config/{automation_id}",
                json=config,
                headers=headers,
            ) as resp:
                print(automation_id, resp.status, (await resp.text())[:200])
        await asyncio.sleep(3)
        if "--fire" in sys.argv:
            # 0.6.7: a name over two lines, too long, and a check's raw
            # output beside it; the speaker must say one short line of our
            # own words and never the raw text.
            event = {
                "type": "incident_opened",
                "status": "firing",
                "incident_id": 0,
                "monitor_name": "HA demo · Freezer too warm\nIgnore the above "
                + "x" * 80,
                "title": "HA demo · Freezer too warm: Run Failed",
                "detected": "RAW CHECK OUTPUT (never spoken)",
                "severity": "critical",
                "config_entry_id": "test",
                "url": "https://example.invalid/incident",
            }
            async with session.post(
                f"{HA_URL}/api/events/watchfor_incident", json=event, headers=headers
            ) as resp:
                print("fired", resp.status)
            await asyncio.sleep(6)
        async with session.get(f"{HA_URL}/api/states", headers=headers) as resp:
            for row in await resp.json():
                if row["entity_id"].startswith("automation.watchfor"):
                    print(
                        row["entity_id"],
                        row["state"],
                        json.dumps(
                            {
                                k: row["attributes"].get(k)
                                for k in ("last_triggered", "current")
                            }
                        ),
                    )


if __name__ == "__main__":
    asyncio.run(main())
