"""The two shipped blueprints validate and do what they say."""

from __future__ import annotations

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

from .conftest import ORG_ID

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
    # Every WatchFor expiry sensor counts when none is picked.
    assert sorted(calls[0].data["text"].split("\n")) == [
        "API Certificate expires in: 11 d",
        "Website Certificate expires in: 9 d",
    ]
    assert int(calls[0].data["count"]) == 2

    # Nothing close: no reminder.
    api = entity(hass, "sensor", f"{ORG_ID}_monitor_mon_api_ssl_days_left")
    for entity_id in (web, api):
        hass.states.async_set(
            entity_id, "60", {"unit_of_measurement": "d", "friendly_name": "x"}
        )
    async_fire_time_changed(hass, nine + timedelta(days=1))
    await hass.async_block_till_done()
    assert len(calls) == 1
    await hass.services.async_call(
        "automation", "turn_off", {"entity_id": "all"}, blocking=True
    )


async def test_monitor_down_actions(
    hass: HomeAssistant, init_integration: MockConfigEntry, calls: list[ServiceCall]
) -> None:
    """Down (after the wait) and recovered run their own actions."""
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
                            {"action": "test.automation", "data": {"what": "down"}}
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
    hass.states.async_set(status, "down")
    await hass.async_block_till_done()
    assert calls == []
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(minutes=3))
    await hass.async_block_till_done()
    hass.states.async_set(status, "up")
    await hass.async_block_till_done()
    assert [c.data["what"] for c in calls] == ["down", "up"]
