"""0.7.1: every battery device in the card's payload (the Batteries view).

Local only: the card's payload, never WatchFor's report. One row per device,
lowest first, with its level (or low/ok for a binary sensor), its area, when
it last changed and its state: ok, low, critical, offline, ignored until
replaced, or not checked (left out of device health).
"""

from __future__ import annotations

from datetime import timedelta
from typing import Any
from unittest.mock import AsyncMock

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import (
    area_registry as ar,
    device_registry as dr,
    entity_registry as er,
)
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import MockConfigEntry

from .conftest import MockClient, entry_options, make_config_entry, setup_entry


def _battery(
    hass: HomeAssistant,
    zha: MockConfigEntry,
    key: str,
    name: str,
    *,
    binary: bool = False,
    area: str | None = None,
) -> tuple[str, str]:
    """A device with a battery entity (its level, or a "low" binary sensor)."""
    devices = dr.async_get(hass)
    device = devices.async_get_or_create(
        config_entry_id=zha.entry_id, identifiers={("zha", key)}, name=name
    )
    if area:
        area_id = ar.async_get(hass).async_get_or_create(area).id
        devices.async_update_device(device.id, area_id=area_id)
    entity_id = (
        er.async_get(hass)
        .async_get_or_create(
            "binary_sensor" if binary else "sensor",
            "zha",
            f"{key}-battery",
            device_id=device.id,
            config_entry=zha,
            original_device_class="battery",
            suggested_object_id=f"{key}_battery",
        )
        .entity_id
    )
    return device.id, entity_id


def _rows(entry: Any) -> list[dict[str, Any]]:
    manager = entry.runtime_data.heartbeats
    runner = manager.runners["device_health"]
    runner.result = runner.evaluator.evaluate(dt_util.utcnow() + timedelta(minutes=5))
    watch = next(w for w in manager.watches_payload() if w["id"] == "device_health")
    rows: list[dict[str, Any]] = watch["batteries"]
    return rows


async def test_every_battery_lowest_first(
    hass: HomeAssistant, mock_client: MockClient, mock_send_ping: AsyncMock
) -> None:
    """Levels, binary ones, offline (with the last known level), ignored, not checked."""
    zha = MockConfigEntry(domain="zha")
    zha.add_to_hass(hass)
    _, door = _battery(hass, zha, "door", "Front door sensor", area="Hallway")
    _, leak = _battery(hass, zha, "leak", "Bathroom leak sensor", area="Bathroom")
    _, smoke = _battery(hass, zha, "smoke", "Kitchen smoke alarm")
    _, remote = _battery(hass, zha, "remote", "Remote", binary=True)
    _, button = _battery(hass, zha, "button", "Button", binary=True)
    _, motion = _battery(hass, zha, "motion", "Hall motion")
    plug_device, plug = _battery(hass, zha, "plug", "Old plug")
    _, gone = _battery(hass, zha, "gone", "Garden sensor")
    hass.states.async_set(door, "64")
    hass.states.async_set(leak, "12")
    hass.states.async_set(smoke, "4")
    hass.states.async_set(remote, "on")
    hass.states.async_set(button, "off")
    hass.states.async_set(motion, "15")
    hass.states.async_set(plug, "50")
    hass.states.async_set(gone, "unavailable")
    entry = await setup_entry(
        hass,
        make_config_entry(
            options=entry_options(
                snoozed_batteries={motion: "until_replaced"},
                exclude_devices=[plug_device],
            )
        ),
    )
    rows = _rows(entry)
    by = {r["entity_id"]: r for r in rows}
    assert [r["name"] for r in rows] == [
        "Remote",  # low (binary: no number, it says so itself)
        "Kitchen smoke alarm",  # 4 %
        "Bathroom leak sensor",  # 12 %
        "Hall motion",  # 15 %, ignored until replaced
        "Old plug",  # 50 %, not checked
        "Front door sensor",  # 64 %
        "Button",  # ok (binary)
        "Garden sensor",  # no reading, nothing remembered
    ]
    assert (by[door]["level"], by[door]["status"], by[door]["area"]) == (
        64,
        "ok",
        "Hallway",
    )
    assert (by[leak]["status"], by[leak]["area"]) == ("low", "Bathroom")
    assert by[smoke]["status"] == "critical"
    assert (by[remote]["binary"], by[remote]["low"], by[remote]["status"]) == (
        True,
        True,
        "low",
    )
    assert (by[button]["low"], by[button]["status"]) == (False, "ok")
    assert by[motion]["status"] == "snoozed"
    assert by[plug]["status"] == "not_checked"
    assert (by[gone]["status"], by[gone]["level"]) == ("offline", None)
    assert all(r["last_changed"] for r in rows)
    assert by[door]["device_id"]
    # Nothing of it in WatchFor's report (local only).
    for call in mock_send_ping.await_args_list:
        assert "Front door sensor" not in str(call.args)


async def test_offline_keeps_its_last_known_level(
    hass: HomeAssistant, mock_client: MockClient, mock_send_ping: AsyncMock
) -> None:
    """A sleepy sensor with no reading now: offline, with the level it last had."""
    zha = MockConfigEntry(domain="zha")
    zha.add_to_hass(hass)
    _, door = _battery(hass, zha, "door", "Front door sensor")
    lock, both = _battery(hass, zha, "both", "Lock")
    # A second battery entity on the lock (a "low" binary one): its level wins.
    low_lock = (
        er.async_get(hass)
        .async_get_or_create(
            "binary_sensor",
            "zha",
            "both-battery-low",
            device_id=lock,
            config_entry=zha,
            original_device_class="battery",
        )
        .entity_id
    )
    hass.states.async_set(door, "37")
    hass.states.async_set(both, "81")
    hass.states.async_set(low_lock, "off")
    entry = await setup_entry(hass, make_config_entry(options=entry_options()))
    _rows(entry)
    # What device health remembers of a battery it read (its last level).
    evaluator = entry.runtime_data.heartbeats.runners["device_health"].evaluator
    evaluator.memory.data.setdefault("batteries", {})[door] = [
        37,
        dt_util.utcnow().isoformat(),
    ]
    hass.states.async_set(door, "unknown")
    hass.states.async_set(both, "not a number")
    rows = {r["entity_id"]: r for r in _rows(entry)}
    assert (rows[door]["status"], rows[door]["level"]) == ("offline", 37)
    # 0.7.1 QA: online, but not a number: no reading, never "offline".
    assert (rows[both]["status"], rows[both]["level"]) == ("no_reading", None)
    assert low_lock not in rows
    # A state gone altogether: offline, never "changed".
    hass.states.async_remove(door)
    rows = {r["entity_id"]: r for r in _rows(entry)}
    assert (rows[door]["status"], rows[door]["last_changed"]) == ("offline", None)


async def test_a_disabled_device_is_left_out(
    hass: HomeAssistant, mock_client: MockClient, mock_send_ping: AsyncMock
) -> None:
    """Turned off in Home Assistant (the device): not in the list."""
    zha = MockConfigEntry(domain="zha")
    zha.add_to_hass(hass)
    kept, door = _battery(hass, zha, "door", "Front door sensor")
    off, attic = _battery(hass, zha, "attic", "Attic sensor")
    hass.states.async_set(door, "64")
    hass.states.async_set(attic, "40")
    entry = await setup_entry(hass, make_config_entry(options=entry_options()))
    assert {r["entity_id"] for r in _rows(entry)} == {door, attic}
    dr.async_get(hass).async_update_device(off, disabled_by=dr.DeviceEntryDisabler.USER)
    evaluator = entry.runtime_data.heartbeats.runners["device_health"].evaluator
    assert [r["entity_id"] for r in evaluator.battery_rows()] == [door]
    assert kept


async def test_kept_until_something_changes(
    hass: HomeAssistant, mock_client: MockClient, mock_send_ping: AsyncMock
) -> None:
    """Review L3: a status push never rescans the registry; a battery's change shows."""
    from unittest.mock import patch  # noqa: PLC0415

    zha = MockConfigEntry(domain="zha")
    zha.add_to_hass(hass)
    dev, door = _battery(hass, zha, "door", "Front door sensor")
    hass.states.async_set(door, "64")
    entry = await setup_entry(hass, make_config_entry(options=entry_options()))
    manager = entry.runtime_data.heartbeats
    evaluator = manager.runners["device_health"].evaluator
    _rows(entry)

    def battery_rows() -> list[dict[str, Any]]:
        watch = next(w for w in manager.watches_payload() if w["id"] == "device_health")
        rows: list[dict[str, Any]] = watch["batteries"]
        return rows

    with patch.object(
        evaluator, "_scan_batteries", wraps=evaluator._scan_batteries
    ) as scan:
        battery_rows()
        battery_rows()
        assert scan.call_count == 0
        # Its state changes: the next payload has it (one scan).
        hass.states.async_set(door, "41")
        await hass.async_block_till_done()
        assert [r["level"] for r in battery_rows()] == [41]
        battery_rows()
        assert scan.call_count == 1
        # A registry change (renamed in Home Assistant): rescanned once.
        dr.async_get(hass).async_update_device(dev, name_by_user="Hallway door")
        await hass.async_block_till_done()
        assert [r["name"] for r in battery_rows()] == ["Hallway door"]
        assert scan.call_count == 2
        # An area renamed: rescanned too.
        area = ar.async_get(hass).async_create("Porch")
        dr.async_get(hass).async_update_device(dev, area_id=area.id)
        await hass.async_block_till_done()
        battery_rows()
        ar.async_get(hass).async_update(area.id, name="Front porch")
        await hass.async_block_till_done()
        assert [r["area"] for r in battery_rows()] == ["Front porch"]
    # Stopped: nothing left listening.
    evaluator.stop()
    assert evaluator._battery_rows_unsub is None


async def test_a_car_chargers_state_of_charge_is_no_battery(
    hass: HomeAssistant, mock_client: MockClient, mock_send_ping: AsyncMock
) -> None:
    """A Matter car charger's "State of charge" is the car's, never a low battery (0.7.3).

    Home Assistant gives it device class battery (Matter's ``evse_soc``); a
    car at 15 % read as a low battery. A Matter device's own battery counts.
    """
    from custom_components.watchfor.discovery import battery_count  # noqa: PLC0415
    from custom_components.watchfor.report import KIND_BATTERY  # noqa: PLC0415

    matter = MockConfigEntry(domain="matter")
    matter.add_to_hass(hass)
    matter.mock_state(hass, ConfigEntryState.LOADED)
    devices = dr.async_get(hass)
    entities = er.async_get(hass)
    ids: dict[str, str] = {}
    for key, name, translation_key in (
        ("evse", "Garage car charger", "evse_soc"),
        ("lock", "Front door lock", None),
    ):
        device = devices.async_get_or_create(
            config_entry_id=matter.entry_id, identifiers={("matter", key)}, name=name
        )
        ids[key] = entities.async_get_or_create(
            "sensor",
            "matter",
            f"{key}-battery",
            device_id=device.id,
            config_entry=matter,
            original_device_class="battery",
            translation_key=translation_key,
            suggested_object_id=f"{key}_battery",
        ).entity_id
        hass.states.async_set(ids[key], "15", {"device_class": "battery"})
    assert battery_count(hass) == 1
    entry = await setup_entry(hass, make_config_entry())
    rows = _rows(entry)
    assert [r["name"] for r in rows] == ["Front door lock"]
    result = entry.runtime_data.heartbeats.runners["device_health"].result
    assert result is not None
    low = [i.name for i in result.items if i.kind == KIND_BATTERY]
    assert low == ["Front door lock"]
    # Unloaded again before Home Assistant stops (it would load Matter's code).
    matter.mock_state(hass, ConfigEntryState.NOT_LOADED)
