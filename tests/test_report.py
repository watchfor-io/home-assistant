"""Tests for structured heartbeat reports (watchfor.report/v1) and card fields."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
import json
from typing import Any
from unittest.mock import AsyncMock, MagicMock

from aiohttp import ClientSession
from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant
from homeassistant.helpers import (
    area_registry as ar,
    device_registry as dr,
    entity_registry as er,
)
import pytest
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed
from pytest_homeassistant.test_util.aiohttp import AiohttpClientMocker
from pytest_homeassistant.typing import WebSocketGenerator

from custom_components.watchfor.api import send_ping
from custom_components.watchfor.history import recent_incidents
from custom_components.watchfor.report import (
    MAX_REPORT_BYTES,
    ReportItem,
    area_name,
    build_report,
    card_items,
    entity_icon,
)
from custom_components.watchfor.watches import CustomEvaluator, WatchSpec

from .conftest import (
    NOW,
    PING_BASE,
    MockClient,
    entry_data,
    entry_options,
    make_config_entry,
    make_incident,
    setup_entry,
)

NO_PRESETS = {
    "alive": False,
    "backups": False,
    "device_health": False,
    "system_health": False,
}


@pytest.fixture(autouse=True)
async def frozen(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> FrozenDateTimeFactory:
    """Fixed time, UTC."""
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to(NOW)
    return freezer


def _report(**kw: Any) -> dict[str, Any]:
    body = build_report(source_name="Home", version="0.2.0", **kw)
    assert len(body.encode()) <= kw.get("limit", MAX_REPORT_BYTES)
    return dict(json.loads(body))


# -------------------------------------------------------------- shape


def test_shape_summary_first() -> None:
    """Summary first; problems before OK items; compact JSON."""
    since = datetime(2026, 12, 11, 18, 49, 30, 123, tzinfo=UTC)
    body = build_report(
        source_name="Home",
        version="0.2.0",
        ok=False,
        summary="Offline devices (1): Hall",
        items=[
            ReportItem(kind="low_battery", ok=True, name="Door", value=80, unit="%"),
            ReportItem(
                kind="device_offline",
                ok=False,
                name="Hall",
                id="binary_sensor.hall",
                state="unavailable",
                since=since,
                icon="mdi:motion-sensor",
                device_id="dev1",
            ),
        ],
    )
    assert body.startswith('{"summary":"Offline devices (1): Hall","schema":')
    assert " " not in body.replace("Offline devices (1): Hall", "")
    report = json.loads(body)
    assert report == {
        "summary": "Offline devices (1): Hall",
        "schema": "watchfor.report/v1",
        "status": "problem",
        "source": {"kind": "home-assistant", "name": "Home", "version": "0.2.0"},
        "counts": {"problem": 1, "ok": 1},
        "items": [
            {
                "id": "binary_sensor.hall",
                "name": "Hall",
                "kind": "device_offline",
                "ok": False,
                "state": "unavailable",
                "since": "2026-12-11T18:49:30Z",
                "icon": "mdi:motion-sensor",
            },
            {
                "name": "Door",
                "kind": "low_battery",
                "ok": True,
                "value": 80,
                "unit": "%",
            },
        ],
        "truncated": False,
    }


def test_problems_only_and_clipping() -> None:
    """Healthy items left out on request; strings clipped to 200 chars."""
    report = _report(
        ok=True,
        summary="All fine",
        items=[
            ReportItem(kind="state", ok=True, name="x" * 500),
            ReportItem(kind="state", ok=True, name="y"),
        ],
        include_ok=False,
    )
    assert report["status"] == "ok"
    assert report["items"] == []
    assert report["counts"] == {"problem": 0, "ok": 2}
    clipped = _report(
        ok=True, summary="s", items=[ReportItem(kind="state", ok=True, name="x" * 500)]
    )
    assert clipped["items"][0]["name"] == "x" * 200


def test_size_budget() -> None:
    """Big homes: problems first, cut at the limit, marked truncated."""
    items = [
        ReportItem(kind="state", ok=True, name=f"Healthy sensor {n:04}", state="ok")
        for n in range(400)
    ] + [
        ReportItem(kind="device_offline", ok=False, name=f"Gone {n:04}", state="x")
        for n in range(150)
    ]
    report = _report(ok=False, summary="Lots", items=items)
    assert report["truncated"] is True
    assert report["counts"] == {"problem": 150, "ok": 400}
    flags = [i["ok"] for i in report["items"]]
    # Problems come first; whatever fits.
    assert flags == sorted(flags)
    assert 100 < len(flags) < 550
    tiny = _report(ok=False, summary="Lots", items=items, limit=600)
    assert tiny["truncated"] is True
    assert all(not i["ok"] for i in tiny["items"])


# -------------------------------------------------------------- icons


async def test_entity_icons_and_areas(
    hass: HomeAssistant,
    entity_registry: er.EntityRegistry,
    device_registry: dr.DeviceRegistry,
    area_registry: ar.AreaRegistry,
) -> None:
    """Own icon first, then device-class and domain defaults; never URLs."""
    entry = MockConfigEntry(domain="mqtt")
    entry.add_to_hass(hass)
    kitchen = area_registry.async_create("Kitchen")
    hall = area_registry.async_create("Hall")
    device = device_registry.async_get_or_create(
        config_entry_id=entry.entry_id, identifiers={("mqtt", "d")}
    )
    device_registry.async_update_device(device.id, area_id=hall.id)
    leak = entity_registry.async_get_or_create(
        "binary_sensor",
        "mqtt",
        "leak",
        device_id=device.id,
        original_device_class="moisture",
    ).entity_id
    custom = entity_registry.async_get_or_create(
        "sensor", "mqtt", "custom", original_icon="mdi:flower"
    ).entity_id
    entity_registry.async_update_entity(custom, area_id=kitchen.id)
    user_icon = entity_registry.async_get_or_create("sensor", "mqtt", "u").entity_id
    entity_registry.async_update_entity(user_icon, icon="mdi:star")
    hass.states.async_set("light.lamp", "on", {"icon": "https://evil/icon.png"})
    hass.states.async_set("sensor.plain", "1")
    hass.states.async_set("weird.thing", "1")

    assert entity_icon(hass, leak) == ("mdi:water", "moisture")
    assert entity_icon(hass, leak, problem=True) == ("mdi:water-alert", "moisture")
    assert entity_icon(hass, custom) == ("mdi:flower", None)
    assert entity_icon(hass, user_icon)[0] == "mdi:star"
    assert entity_icon(hass, "light.lamp") == ("mdi:lightbulb", None)
    assert entity_icon(hass, "sensor.plain") == ("mdi:eye", None)
    assert entity_icon(hass, "weird.thing") == (None, None)
    assert area_name(hass, leak) == "Hall"
    assert area_name(hass, custom) == "Kitchen"
    assert area_name(hass, "sensor.plain") is None
    assert area_name(hass, None, device.id) == "Hall"


# ----------------------------------------------------- custom watch items


async def test_custom_watch_items_and_privacy(hass: HomeAssistant) -> None:
    """Thresholds carry value/unit/limit; people and places carry nothing."""
    hass.states.async_set(
        "sensor.freezer", "-5", {"unit_of_measurement": "°C", "friendly_name": "Fz"}
    )
    hass.states.async_set("sensor.ok", "-20", {"unit_of_measurement": "°C"})
    hass.states.async_set("sensor.word", "high", {"friendly_name": "Word"})
    hass.states.async_set("person.anna", "not_home", {"friendly_name": "Anna"})
    spec = WatchSpec.from_dict(
        {
            "id": "w",
            "name": "Cold",
            "target": {
                "entity_id": [
                    "sensor.freezer",
                    "sensor.ok",
                    "sensor.word",
                    "person.anna",
                ]
            },
            "condition": "above",
            "value": "-12",
        }
    )
    evaluator = CustomEvaluator(hass, spec)
    await evaluator.async_start(MagicMock())
    result = evaluator.evaluate(NOW)
    by_name = {item.name: item for item in result.items}
    assert by_name["Fz"].ok is False
    assert (by_name["Fz"].value, by_name["Fz"].unit, by_name["Fz"].threshold) == (
        -5.0,
        "°C",
        -12.0,
    )
    assert by_name["Fz"].since == NOW
    assert by_name["Fz"].icon == "mdi:eye"
    assert by_name["Word"].state == "high"
    anna = by_name["Anna"]
    assert anna.as_dict() == {"name": "Anna", "kind": "threshold", "ok": True}
    evaluator.stop()


async def test_custom_watch_stale_state_and_attribute(hass: HomeAssistant) -> None:
    """Stale items carry the last report; attribute values never leave."""
    hass.states.async_set("binary_sensor.door", "on", {"secret_attr": "s3cr3t"})
    stale = CustomEvaluator(
        hass,
        WatchSpec.from_dict(
            {
                "id": "s",
                "name": "Quiet",
                "target": {"entity_id": ["binary_sensor.door"]},
                "condition": "stale",
                "stale_hours": 1,
            }
        ),
    )
    await stale.async_start(MagicMock())
    later = NOW + timedelta(hours=2)
    item = stale.evaluate(later).items[0]
    assert (item.kind, item.ok, item.since) == ("stale", False, NOW)
    stale.stop()

    attribute = CustomEvaluator(
        hass,
        WatchSpec.from_dict(
            {
                "id": "a",
                "name": "Attr",
                "target": {"entity_id": ["binary_sensor.door"]},
                "condition": "attribute_is",
                "attribute": "secret_attr",
                "value": "s3cr3t",
            }
        ),
    )
    await attribute.async_start(MagicMock())
    item = attribute.evaluate(NOW).items[0]
    assert item.ok is False
    assert "s3cr3t" not in json.dumps(item.as_dict())
    attribute.stop()

    state_is = CustomEvaluator(
        hass,
        WatchSpec.from_dict(
            {
                "id": "d",
                "name": "Door open",
                "target": {"entity_id": ["binary_sensor.door"]},
                "condition": "state_is",
                "value": "on",
                "for_minutes": 10,
            }
        ),
    )
    await state_is.async_start(MagicMock())
    # Open, but not for 10 minutes yet: still listed as fine.
    item = state_is.evaluate(NOW).items[0]
    assert (item.kind, item.ok, item.state) == ("state", True, "on")
    state_is.stop()


# ---------------------------------------------------------------- pings


async def test_pings_carry_reports(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> None:
    """Fail and success pings send JSON reports; healthy rows optional."""
    hass.states.async_set("binary_sensor.leak", "off", {"friendly_name": "Leak"})
    hass.states.async_set("binary_sensor.leak2", "off", {"friendly_name": "Leak 2"})
    watch = {
        "id": "leak1",
        "name": "Leak",
        "target": {"entity_id": ["binary_sensor.leak", "binary_sensor.leak2"]},
        "condition": "state_is",
        "value": "on",
        "severity": "critical",
    }
    ref = {"monitor_id": "hb_leak", "ping_url": f"{PING_BASE}leak", "name": "Leak"}
    entry = await setup_entry(
        hass,
        make_config_entry(
            data=entry_data(heartbeats={"watch_leak1": ref}),
            options=entry_options(presets=NO_PRESETS, watches=[watch]),
        ),
    )
    call = mock_send_ping.await_args_list[-1]
    assert call.args[2] == "success"
    assert call.kwargs["content_type"] == "application/json"
    report = json.loads(call.args[3])
    assert report["status"] == "ok"
    assert report["source"]["name"] == hass.config.location_name
    assert report["counts"] == {"problem": 0, "ok": 2}

    mock_send_ping.reset_mock()
    hass.states.async_set("binary_sensor.leak", "on", {"friendly_name": "Leak"})
    freezer.tick(timedelta(seconds=15))
    async_fire_time_changed(hass)
    await hass.async_block_till_done(wait_background_tasks=True)
    call = mock_send_ping.await_args_list[-1]
    assert call.args[2] == "fail"
    report = json.loads(call.args[3])
    assert report["status"] == "problem"
    assert report["summary"] == "Leak: on"
    assert [i["ok"] for i in report["items"]] == [False, True]

    # Healthy sensors off: problems and counts only.
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, "report_ok_items": False}
    )
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    report = json.loads(mock_send_ping.await_args_list[-1].args[3])
    assert [i["name"] for i in report["items"]] == ["Leak"]
    assert report["counts"] == {"problem": 1, "ok": 1}


async def test_send_ping_content_type(aioclient_mock: AiohttpClientMocker) -> None:
    """The JSON content type reaches the ingest endpoint."""
    aioclient_mock.post("https://ingest.example/p/t/fail", status=200)
    async with ClientSession() as session:
        mock_session = aioclient_mock.create_session(
            session._loop  # type: ignore[attr-defined]
        )
        await send_ping(
            mock_session,
            "https://ingest.example/p/t",
            "fail",
            '{"summary":"x"}',
            server="https://example",
            content_type="application/json",
        )
        await mock_session.close()
    _, _, body, headers = aioclient_mock.mock_calls[0]
    assert headers["Content-Type"] == "application/json"
    assert body == b'{"summary":"x"}'


# ------------------------------------------------------------- card fields


def test_card_items() -> None:
    """Only problems, card kinds, entity links only for entities, capped."""
    items = [
        ReportItem(kind="state", ok=True, name="OK", id="sensor.a"),
        ReportItem(kind="repair", ok=False, name="ZHA", id="radio_issue"),
        ReportItem(kind="low_battery", ok=False, name="R", value=5, unit="%"),
        ReportItem(kind="threshold", ok=False, name="T", id="sensor.t"),
    ]
    assert card_items(items) == [
        {"kind": "repair", "ok": False, "name": "ZHA"},
        {"kind": "battery", "ok": False, "name": "R", "value": 5, "unit": "%"},
        {"kind": "entity", "ok": False, "name": "T", "entity_id": "sensor.t"},
    ]
    many = [ReportItem(kind="state", ok=False, name=str(n)) for n in range(150)]
    assert len(card_items(many)) == 100


async def test_recent_incidents(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> None:
    """Newest first, titled when WatchFor still knows the incident."""
    entry = await setup_entry(hass, make_config_entry())
    known = make_incident()
    rows = recent_incidents(
        entry,
        [
            {"id": 7, "started_at": "2026-12-01T00:00:00Z", "severity": "warning"},
            {
                "id": known.id,
                "started_at": "2026-12-10T00:00:00Z",
                "resolved_at": None,
                "severity": "critical",
                "downtime_ms": 60000,
            },
        ],
    )
    assert [r["id"] for r in rows] == [known.id, 7]
    assert rows[0]["title"] == "Status code"
    assert rows[1]["title"] is None


async def test_heartbeat_targets_blank_in_status(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """watchfor/status never carries a heartbeat's ping path."""
    from custom_components.watchfor.api import Monitor  # noqa: PLC0415

    from .conftest import monitor_payloads  # noqa: PLC0415

    async def list_monitors(**kwargs: Any) -> list[Monitor]:
        rows = [
            *monitor_payloads(),
            {"id": "cron", "name": "Cron", "type": "heartbeat", "target": "/p/tok"},
        ]
        return [Monitor.from_api(row) for row in rows]

    mock_client.list_monitors.side_effect = list_monitors
    await setup_entry(hass, make_config_entry())
    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": "watchfor/status"})
    monitors = (await client.receive_json())["result"]["entries"][0]["monitors"]
    heartbeat_targets = {m["target"] for m in monitors if m["type"] == "heartbeat"}
    assert heartbeat_targets == {""}
    assert "/p/" not in json.dumps(monitors)


async def test_device_health_items_skip_location_sensors(
    hass: HomeAssistant,
    entity_registry: er.EntityRegistry,
    device_registry: dr.DeviceRegistry,
) -> None:
    """A phone whose only entity is its location: counted, never described."""
    from homeassistant.config_entries import ConfigEntryState  # noqa: PLC0415

    from custom_components.watchfor.watches import (  # noqa: PLC0415
        DeviceHealthEvaluator,
    )

    entry = MockConfigEntry(domain="mobile_app")
    entry.add_to_hass(hass)
    entry.mock_state(hass, ConfigEntryState.LOADED)
    phone = device_registry.async_get_or_create(
        config_entry_id=entry.entry_id, identifiers={("mobile_app", "p")}, name="Phone"
    )
    plug = device_registry.async_get_or_create(
        config_entry_id=entry.entry_id, identifiers={("mobile_app", "q")}, name="Plug"
    )
    location = entity_registry.async_get_or_create(
        "sensor",
        "mobile_app",
        "phone_geocoded_location",
        device_id=phone.id,
        config_entry=entry,
    ).entity_id
    switch = entity_registry.async_get_or_create(
        "switch", "mobile_app", "plug", device_id=plug.id, config_entry=entry
    ).entity_id
    hass.states.async_set(location, "unavailable")
    hass.states.async_set(switch, "on")
    evaluator = DeviceHealthEvaluator(hass, "device_health", "Device health", {})
    await evaluator.async_start(MagicMock())
    result = evaluator.evaluate(NOW + timedelta(hours=1))
    assert result.ok is False
    assert "Phone" in result.reason
    assert [item.name for item in result.items] == ["Plug"]
    evaluator.stop()
    entry.mock_state(hass, ConfigEntryState.NOT_LOADED)
