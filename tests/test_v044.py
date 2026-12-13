"""0.4.4: a monitor's Status follows WatchFor's open incident, with its cause."""

from __future__ import annotations

from datetime import timedelta
from typing import Any
from unittest.mock import AsyncMock

from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant
from pytest_homeassistant.common import async_fire_time_changed

from custom_components.watchfor.api import Incident, Monitor
from custom_components.watchfor.binary_sensor import one_line

from .conftest import (
    NOW,
    MockClient,
    incident_payload,
    iso,
    make_config_entry,
    make_summary,
    setup_entry,
)

API = "binary_sensor.api_status"


def _api(status: str, incident: dict[str, Any] | None, **extra: Any) -> Monitor:
    return Monitor.from_api(
        {
            "id": "mon_api",
            "name": "API",
            "type": "http",
            "status": status,
            "current_incident": incident,
            **extra,
        }
    )


OPEN = {
    "id": 101,
    "severity": "critical",
    "status": "firing",
    "started_at": iso(NOW - timedelta(hours=3)),
    "message": "HTTP 500",
}


async def _poll(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_client: MockClient,
    monitor: Monitor,
    incidents: list[Incident],
    *,
    down: int,
    unknown: int = 0,
) -> None:
    mock_client.list_monitors.side_effect = None
    mock_client.list_monitors.return_value = [monitor]
    mock_client.list_incidents.side_effect = None
    mock_client.list_incidents.side_effect = lambda **kw: (
        incidents if kw.get("status") == "firing" else []
    )
    mock_client.get_summary.return_value = make_summary(
        monitors={
            "total": 1,
            "up": 1 - down - unknown,
            "down": down,
            "unknown": unknown,
        },
        incidents={"firing": len(incidents)},
    )
    freezer.tick(timedelta(seconds=61))
    async_fire_time_changed(hass)
    await hass.async_block_till_done(wait_background_tasks=True)


async def test_status_follows_the_incident(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> None:
    """Unconfirmed failure → OK; open incident → Problem with its cause; resolved → OK."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(NOW)
    entry = await setup_entry(hass, make_config_entry())

    # One failed check nobody confirmed: no incident, so OK.
    await _poll(hass, freezer, mock_client, _api("down", None), [], down=1)
    api = hass.states.get(API)
    assert api is not None
    assert api.state == "off"
    assert api.attributes["status"] == "down"
    assert api.attributes["last_check_failed"] is True
    assert "reason" not in api.attributes

    # Confirmed: an open incident, with where and why.
    payload = incident_payload()
    payload["reported_reason"] = "Disk /var\n is 97% full"
    payload["trigger"] = {
        "location_name": "Vilnius, Lithuania",
        "confirmations": [
            {"location_name": "Frankfurt, Germany"},
            {"location_name": "Vilnius, Lithuania"},
            {"location_name": ""},
            {},
        ],
    }
    await _poll(
        hass,
        freezer,
        mock_client,
        _api("down", OPEN),
        [Incident.from_api(payload)],
        down=1,
    )
    api = hass.states.get(API)
    assert api is not None
    assert api.state == "on"
    attrs = api.attributes
    assert attrs["last_check_failed"] is False
    assert attrs["reason"] == "Disk /var is 97% full"
    assert attrs["incident_id"] == 101
    assert attrs["incident_url"].endswith("/incidents/101")
    assert attrs["since"] == (NOW - timedelta(hours=3)).isoformat()
    assert attrs["severity"] == "critical"
    assert attrs["locations"] == ["Vilnius, Lithuania", "Frankfurt, Germany"]

    # Resolved: OK, the incident's attributes go; the last one is kept.
    await _poll(hass, freezer, mock_client, _api("up", None), [], down=0)
    api = hass.states.get(API)
    assert api is not None
    assert api.state == "off"
    attrs = api.attributes
    assert attrs["last_check_failed"] is False
    for key in ("reason", "incident_id", "incident_url", "since", "severity"):
        assert key not in attrs
    assert "locations" not in attrs
    assert attrs["last_incident_id"] == 101
    assert attrs["last_incident_reason"] == "Disk /var is 97% full"
    assert attrs["last_incident_since"] == (NOW - timedelta(hours=3)).isoformat()
    assert attrs["last_incident_resolved_at"] is not None
    # Paused or unknown without an incident.
    await _poll(
        hass, freezer, mock_client, _api("unknown", None), [], down=0, unknown=1
    )
    assert hass.states.get(API).state == "unknown"  # type: ignore[union-attr]
    assert entry.runtime_data.coordinator.last_resolved["mon_api"].id == 101


async def test_incident_not_in_the_list(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> None:
    """The monitor's own open incident is enough (no reason list entry needed)."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(NOW)
    await setup_entry(hass, make_config_entry())
    opened = dict(OPEN, started_at=None, message=None, id=202)
    await _poll(hass, freezer, mock_client, _api("degraded", opened), [], down=1)
    api = hass.states.get(API)
    assert api is not None
    assert api.state == "on"
    assert api.attributes["incident_id"] == 202
    assert api.attributes["reason"] is None
    assert api.attributes["since"] is None
    assert "locations" not in api.attributes


async def test_older_server_follows_the_last_check(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> None:
    """No current_incident field at all: as before, down/degraded is a problem."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(NOW)
    await setup_entry(hass, make_config_entry())
    old = Monitor.from_api({"id": "mon_api", "name": "API", "status": "degraded"})
    assert old.incident_known is False
    await _poll(hass, freezer, mock_client, old, [], down=1)
    api = hass.states.get(API)
    assert api is not None
    assert api.state == "on"
    assert api.attributes["last_check_failed"] is False
    assert "incident_id" not in api.attributes


def test_one_line() -> None:
    """Reasons are one short line."""
    assert one_line(None) is None
    assert one_line("") is None
    assert one_line(" a\n b ") == "a b"
    long = one_line("x" * 300)
    assert long is not None
    assert len(long) == 255
    assert long.endswith("…")
