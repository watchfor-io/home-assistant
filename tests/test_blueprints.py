"""The two shipped blueprints validate and do what they say."""

from __future__ import annotations

import asyncio
from datetime import timedelta
from pathlib import Path
import shutil

from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant.common import (
    MockConfigEntry,
    async_fire_time_changed,
    async_mock_service,
)

from custom_components.watchfor.const import DOMAIN

from .conftest import NOW, ORG_ID

SOURCE = Path(__file__).resolve().parents[1] / "blueprints" / "automation" / "watchfor"


@pytest.fixture
def calls(hass: HomeAssistant) -> list[ServiceCall]:
    return async_mock_service(hass, "test", "automation")


@pytest.fixture(autouse=True)
def install_blueprints(hass: HomeAssistant) -> None:
    target = Path(hass.config.path("blueprints", "automation", "watchfor"))
    target.mkdir(parents=True, exist_ok=True)
    for path in SOURCE.glob("*.yaml"):
        shutil.copy(path, target / path.name)


def entity(hass: HomeAssistant, platform: str, unique_id: str) -> str:
    found = er.async_get(hass).async_get_entity_id(platform, DOMAIN, unique_id)
    assert found is not None
    return found


@pytest.mark.freeze_time(NOW)
async def test_expiring_soon(
    hass: HomeAssistant, init_integration: MockConfigEntry, calls: list[ServiceCall]
) -> None:
    """A daily reminder lists what has the given days or fewer left."""
    assert await async_setup_component(
        hass,
        "automation",
        {
            "automation": {
                "use_blueprint": {
                    "path": "watchfor/certificate_or_domain_expiring.yaml",
                    "input": {
                        "days": 14,
                        "at_time": "09:00:00",
                        "reminder_actions": [
                            {
                                "action": "test.automation",
                                "data": {
                                    "text": "{{ expiring_text }}",
                                    "count": "{{ expiring_count }}",
                                },
                            }
                        ],
                    },
                }
            }
        },
    )
    await hass.async_block_till_done()
    web = entity(hass, "sensor", f"{ORG_ID}_monitor_mon_web_ssl_days_left")
    ssl = entity(hass, "sensor", f"{ORG_ID}_monitor_mon_ssl_ssl_days_left")
    hass.states.async_set(
        web,
        "9",
        {"unit_of_measurement": "d", "friendly_name": "Website Certificate expires in"},
    )
    hass.states.async_set(
        ssl,
        "40",
        {
            "unit_of_measurement": "d",
            "friendly_name": "Certificate Certificate expires in",
        },
    )

    now = dt_util.now()
    nine = now.replace(hour=9, minute=0, second=0, microsecond=0)
    if nine <= now:
        nine += timedelta(days=1)
    async_fire_time_changed(hass, nine)
    await hass.async_block_till_done()
    assert len(calls) == 1
    # Every WatchFor expiry sensor counts when none is picked. (The API's days
    # count down from a fixed check time: read them, don't hard-code them.)
    api_days = hass.states.get(
        entity(hass, "sensor", f"{ORG_ID}_monitor_mon_api_ssl_days_left")
    )
    assert api_days is not None
    assert sorted(calls[0].data["text"].split("\n")) == [
        f"API Certificate expires in: {api_days.state} d",
        "Website Certificate expires in: 9 d",
    ]
    assert int(calls[0].data["count"]) == 2

    # Already expired counts too; unknown does not.
    api = entity(hass, "sensor", f"{ORG_ID}_monitor_mon_api_ssl_days_left")
    hass.states.async_set(
        web, "-3", {"unit_of_measurement": "d", "friendly_name": "Website"}
    )
    hass.states.async_set(
        api, "unknown", {"unit_of_measurement": "d", "friendly_name": "API"}
    )
    async_fire_time_changed(hass, nine + timedelta(days=1))
    await hass.async_block_till_done()
    assert len(calls) == 2
    assert calls[1].data["text"] == "Website: expired 3 d ago"
    assert int(calls[1].data["count"]) == 1

    # Nothing close: no reminder.
    for entity_id in (web, api):
        hass.states.async_set(
            entity_id, "60", {"unit_of_measurement": "d", "friendly_name": "x"}
        )
    async_fire_time_changed(hass, nine + timedelta(days=2))
    await hass.async_block_till_done()
    assert len(calls) == 2
    await hass.services.async_call(
        "automation", "turn_off", {"entity_id": "all"}, blocking=True
    )


async def test_monitor_down_actions(
    hass: HomeAssistant, init_integration: MockConfigEntry, calls: list[ServiceCall]
) -> None:
    """Recovered actions run only after the down actions ran, once per outage."""
    devices = dr.async_get(hass).async_get_devices(
        identifiers={(DOMAIN, "monitor_mon_web")}
    )
    assert len(devices) == 1
    assert await async_setup_component(
        hass,
        "automation",
        {
            "automation": {
                "use_blueprint": {
                    "path": "watchfor/monitor_down_actions.yaml",
                    "input": {
                        "monitor": devices[0].id,
                        "down_for": 2,
                        "down_actions": [
                            {"action": "test.automation", "data": {"what": "down"}},
                            {"delay": {"seconds": 10}},
                        ],
                        "recovered_actions": [
                            {"action": "test.automation", "data": {"what": "up"}}
                        ],
                    },
                }
            }
        },
    )
    await hass.async_block_till_done()
    status = entity(hass, "sensor", f"{ORG_ID}_monitor_mon_web_status")
    now = dt_util.utcnow()

    async def settle() -> None:
        # Not block_till_done: a run waiting for the recovery is a pending task.
        for _ in range(20):
            await asyncio.sleep(0)

    async def at(seconds: int, state: str | None = None) -> list[str]:
        if state is not None:
            hass.states.async_set(status, state)
            await settle()
        async_fire_time_changed(hass, now + timedelta(seconds=seconds))
        await settle()
        return [c.data["what"] for c in calls]

    # A blip shorter than "down for": neither.
    await at(30, "down")
    assert await at(60, "up") == []
    assert await at(400) == []

    # An outage: down after the wait, up when it recovers.
    await at(500, "down")
    assert await at(630) == ["down"]
    await at(650)
    assert await at(700, "up") == ["down", "up"]

    # Back up while the down actions still run: the recovery still counts.
    calls.clear()
    await at(800, "down")
    assert await at(930) == ["down"]
    await at(932, "up")
    assert await at(950) == ["down", "up"]

    # Degraded and briefly down again, then up: still this outage's recovery.
    calls.clear()
    await at(1000, "down")
    assert await at(1001) == ["down"]
    await at(1002)
    for state in ("degraded", "down", "up"):
        hass.states.async_set(status, state)
        await settle()
    assert [c.data["what"] for c in calls] == ["down", "up"]

    # Degraded, then down again: a new outage, the first one has no recovery.
    calls.clear()
    await at(1100, "down")
    assert await at(1130) == ["down"]
    await at(1150, "degraded")
    await at(1160, "down")
    assert await at(1300) == ["down", "down"]
    await at(1320)
    assert await at(1400, "up") == ["down", "down", "up"]
    await hass.services.async_call(
        "automation", "turn_off", {"entity_id": "all"}, blocking=True
    )


async def test_monitor_down_queued_run_after_recovery(
    hass: HomeAssistant, init_integration: MockConfigEntry, calls: list[ServiceCall]
) -> None:
    """A run queued behind a long one does nothing once the monitor is back."""
    devices = dr.async_get(hass).async_get_devices(
        identifiers={(DOMAIN, "monitor_mon_web")}
    )
    gate = "sensor.test_gate"
    hass.states.async_set(gate, "closed")
    assert await async_setup_component(
        hass,
        "automation",
        {
            "automation": {
                "use_blueprint": {
                    "path": "watchfor/monitor_down_actions.yaml",
                    "input": {
                        "monitor": devices[0].id,
                        "down_for": 2,
                        "down_actions": [
                            {"action": "test.automation", "data": {"what": "down"}},
                            # Long down actions, e.g. a power cycle.
                            {"wait_template": f"{{{{ is_state('{gate}', 'open') }}}}"},
                        ],
                        "recovered_actions": [
                            {"action": "test.automation", "data": {"what": "up"}}
                        ],
                    },
                }
            }
        },
    )
    await hass.async_block_till_done()
    status = entity(hass, "sensor", f"{ORG_ID}_monitor_mon_web_status")
    now = dt_util.utcnow()

    async def settle() -> None:
        for _ in range(20):
            await asyncio.sleep(0)

    async def at(seconds: int, state: str | None = None) -> list[str]:
        if state is not None:
            hass.states.async_set(status, state)
            await settle()
        async_fire_time_changed(hass, now + timedelta(seconds=seconds))
        await settle()
        return [c.data["what"] for c in calls]

    await at(10, "down")
    assert await at(130) == ["down"]
    # Down again for 2 minutes while the first run is still busy: queued.
    await at(140, "degraded")
    await at(150, "down")
    await at(300)
    await at(310, "up")
    hass.states.async_set(gate, "open")
    await settle()
    await settle()
    # The first run sees the recovery; the queued one finds the monitor up.
    assert [c.data["what"] for c in calls] == ["down", "up"]
    await hass.services.async_call(
        "automation", "turn_off", {"entity_id": "all"}, blocking=True
    )
