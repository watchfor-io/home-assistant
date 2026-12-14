"""Private mode (0.6.0): verdicts and counts only leave the home."""

from __future__ import annotations

from datetime import timedelta
import json
from typing import Any
from unittest.mock import AsyncMock

from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util

from custom_components.watchfor.const import (
    CONF_HOME,
    CONF_PRESETS,
    CONF_PRIVATE_MODE,
    CONF_WATCHES,
)
from custom_components.watchfor.home import check_defs, private_watch_name
from custom_components.watchfor.home_report import Check, LastProblem
from custom_components.watchfor.watches import WatchSpec

from .conftest import (
    WATCH_KEY,
    MockClient,
    entry_data,
    entry_options,
    make_config_entry,
    setup_entry,
)
from .home_contract import sender_issues
from .test_home import (  # noqa: F401
    LEAK,
    LEAK_WATCH,
    _battery_home,
    _battery_options,
    check,
    home_entry_data,
    home_ping,
    last_report,
    passes,
    settle,
)

FREEZER_WATCH: dict[str, Any] = {
    "id": "bbbbbbbbbbbb",
    "name": "Garage freezer (Mum's)",
    "target": {"entity_id": ["sensor.garage_freezer"]},
    "condition": "above",
    "value": "-12",
    "severity": "warning",
}


async def test_a_private_report_names_nothing(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """No ids, names, areas, integrations or %; watches are "Watch <n>"."""
    leaks = _battery_home(hass)
    # A binary "battery low" sensor: level only in both modes.
    er.async_get(hass).async_get_or_create(
        "binary_sensor",
        "shelly",
        "door_battery",
        original_device_class="battery",
        suggested_object_id="front_door_battery",
    )
    hass.states.async_set("binary_sensor.front_door_battery", "on")
    hass.states.async_set("sensor.garage_freezer", "-20")
    options = _battery_options(leaks, **{CONF_PRIVATE_MODE: True})
    options[CONF_WATCHES] = [*options[CONF_WATCHES], FREEZER_WATCH]
    await setup_entry(hass, make_config_entry(data=home_entry_data(), options=options))
    await settle(hass, freezer, 3)
    hass.states.async_set(sorted(leaks.values())[0], "on")
    await passes(hass, freezer, 6)
    doc = last_report(home_ping)
    body = json.dumps(doc)
    assert sender_issues(json.dumps(doc, ensure_ascii=False)) == []
    assert doc["source"]["private"] is True
    for name in ("Kitchen leak", "Bath leak", "remote", "Mum", "shelly", "binary_"):
        assert name not in body
    leak = check(doc, "watch_aaaaaaaaaaaa")
    assert leak["name"] == "Watch 1"
    assert "summary" not in leak
    assert leak["status"] == "problem"
    assert leak["counts"] == {"problem": 1, "ok": 1}
    assert all(
        set(i) <= {"kind", "ok", "state", "since", "icon", "device_class"}
        for i in leak["items"]
    )
    assert check(doc, "watch_bbbbbbbbbbbb")["name"] == "Watch 2"
    # Presets keep their own names; batteries are level only.
    critical = check(doc, "batteries_critical")
    assert critical["name"] == "Critical batteries"
    assert all("pct" not in i["battery"] for i in critical["items"])
    # No place in a private report: "Home", never the location's name.
    assert doc["summary"] == "Home · 3 checks report a problem"
    assert doc["source"]["name"] == "Home"


async def test_the_switch_renames_without_new_checks(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """Private on: PUT /checks with the same keys, generic names."""
    hass.states.async_set("sensor.garage_freezer", "-20")
    options = entry_options(
        **{
            CONF_PRESETS: {"alive": True, "backups": True},
            CONF_WATCHES: [FREEZER_WATCH],
        }
    )
    entry = await setup_entry(
        hass, make_config_entry(data=home_entry_data(), options=options)
    )
    await settle(hass, freezer, 3)
    before = mock_client.put_home_checks.await_args.args[1]
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, CONF_PRIVATE_MODE: True}
    )
    await hass.config_entries.async_reload(entry.entry_id)
    await settle(hass, freezer, 3)
    after = mock_client.put_home_checks.await_args.args[1]
    assert [c["key"] for c in after] == [c["key"] for c in before]
    names = {c["key"]: c["name"] for c in after}
    assert names["watch_bbbbbbbbbbbb"] == "Watch 1"
    assert names["backups"] == next(c["name"] for c in before if c["key"] == "backups")


def test_check_defs_private(hass: HomeAssistant) -> None:
    """Registration names: presets as they are, watches numbered."""
    options = entry_options(
        **{CONF_WATCHES: [FREEZER_WATCH, LEAK_WATCH], CONF_PRIVATE_MODE: True}
    )
    names = {d.key: d.name for d in check_defs(hass, options)}
    assert names["watch_bbbbbbbbbbbb"] == "Watch 1"
    assert names["watch_aaaaaaaaaaaa"] == "Watch 2"


async def test_an_old_episode_loses_its_summary(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """A problem from before private mode named a sensor: not any more."""
    options = entry_options(
        **{
            CONF_PRESETS: {"alive": True},
            CONF_WATCHES: [LEAK_WATCH],
            CONF_PRIVATE_MODE: True,
        }
    )
    entry = await setup_entry(
        hass, make_config_entry(data=home_entry_data(), options=options)
    )
    home = entry.runtime_data.heartbeats.home
    now = dt_util.utcnow()
    home._latest["watch_aaaaaaaaaaaa"] = Check(
        key="watch_aaaaaaaaaaaa",
        group="safety",
        name="Watch 1",
        status="ok",
        last_problem=LastProblem(
            at=now - timedelta(minutes=2),
            cleared_at=now - timedelta(minutes=1),
            summary="Kitchen leak: wet",
        ),
    )
    lp = next(
        c for c in home.current_checks(now) if c.key == "watch_aaaaaaaaaaaa"
    ).last_problem
    assert lp is not None
    assert lp.summary == ""


async def test_private_legacy_monitors_and_reports(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Without a home (a monitor per watch): generic names and summaries too."""
    er.async_get(hass).async_get_or_create(
        "binary_sensor",
        "shelly",
        "leak",
        original_device_class="moisture",
        suggested_object_id="kitchen_leak",
    )
    hass.states.async_set(LEAK, "on")
    hass.states.async_set("sensor.freezer_temperature", "-20")
    options = entry_options(
        **{CONF_WATCHES: [LEAK_WATCH, dict(FREEZER_WATCH)], CONF_PRIVATE_MODE: True}
    )
    data = entry_data()
    entry = await setup_entry(hass, make_config_entry(data=data, options=options))
    await settle(hass, freezer, 5)
    # Monitors made now get generic names (the leak watch is named by its kind).
    names = [str(c) for c in mock_client.create_heartbeat.await_args_list]
    assert any("Water leak" in str(n) for n in names)
    assert any("Watch 2" in str(n) for n in names)
    assert all("Mum" not in str(n) for n in names)
    bodies = [c.args[3] for c in mock_send_ping.await_args_list if c.args[3]]
    assert bodies
    assert all("Kitchen" not in b and "kitchen_leak" not in b for b in bodies)
    assert entry.options[CONF_PRIVATE_MODE] is True


def test_private_watch_names(hass: HomeAssistant) -> None:
    """A Safety watch of one kind keeps its kind's name; others are numbered."""
    er.async_get(hass).async_get_or_create(
        "binary_sensor",
        "shelly",
        "leak",
        original_device_class="moisture",
        suggested_object_id="kitchen_leak",
    )
    leak = WatchSpec.from_dict(LEAK_WATCH)
    other = WatchSpec.from_dict(FREEZER_WATCH)
    assert private_watch_name(hass, leak, 1) == "Water leak"
    assert private_watch_name(hass, other, 2) == "Watch 2"


async def test_setup_asks_and_keeps_the_answer(
    hass: HomeAssistant, mock_client: MockClient
) -> None:
    """The privacy question: "Private" registers the home as private."""
    from .test_config_flow import _api_key_to_package  # noqa: PLC0415
    from .test_home import make_home  # noqa: PLC0415
    from .test_onboarding import PACKAGE  # noqa: PLC0415

    mock_client.create_home.side_effect = None
    mock_client.create_home.return_value = make_home(state="waiting_first_report")
    result = await _api_key_to_package(hass)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], PACKAGE)
    assert result["type"] is FlowResultType.MENU
    assert result["step_id"] == "privacy"
    assert result["menu_options"] == ["share_names", "private_names"]
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "private_names"}
    )
    assert result["step_id"] == "watched"
    body = mock_client.create_home.await_args.args[0]
    assert body["private"] is True
    assert WATCH_KEY not in {c["key"] for c in body["checks"]} or all(
        c["name"].startswith("Watch ") for c in body["checks"] if c["origin"] == "watch"
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "finish"}
    )
    assert result["options"][CONF_PRIVATE_MODE] is True
    assert result["data"][CONF_HOME]["mode"] == "home"


def test_a_battery_item_needs_a_level() -> None:
    """No level, no battery row (it would break the battery check's rules)."""
    from custom_components.watchfor.home import _battery  # noqa: PLC0415
    from custom_components.watchfor.report import ReportItem  # noqa: PLC0415

    assert _battery(ReportItem(kind="battery", ok=True, name="x")) is None
    item = _battery(ReportItem(kind="battery", ok=False, name="x", level="low"))
    assert item is not None
    assert item.battery is not None
    assert item.battery.pct is None


def test_private_summaries_of_a_monitor_per_watch() -> None:
    """By kind, by group, or plain counts; gone sensors said as such."""
    from custom_components.watchfor.home import private_check  # noqa: PLC0415

    def line(family: str, **fields: Any) -> str:
        base = {"key": "watch", "group": "watches", "name": "", "status": "problem"}
        return private_check(Check(**{**base, **fields}), "en", family).summary

    assert line("leak", counts=(1, 2)) == "Water reported: 1 of 3 leak sensors"
    assert line("", group="devices_offline", counts=(2, 8)) == (
        "Offline: 2 of 10 devices"
    )
    assert line("", status="ok", counts=(0, 4)) == "OK: 4"
    assert line("", cause="sensors_gone", counts=(2, 0)) == (
        "Sensors removed from Home Assistant: 2"
    )


async def test_unusual_registry_data_in_a_home(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """A numeric unique id and an odd identifier on a Safety sensor (0.5.2)."""
    from .test_v052_unique_ids import odd  # noqa: PLC0415

    leak = odd(hass, "binary_sensor", 4242, ("legacy_thing",))
    other = odd(hass, "sensor", 77, ("legacy_thing", "abc"))
    hass.states.async_set(leak, "off")
    hass.states.async_set(other, "4", {"device_class": "battery"})
    watch = {**LEAK_WATCH, "target": {"entity_id": [leak]}}
    options = entry_options(
        **{CONF_PRESETS: {"alive": True, "device_health": True}, CONF_WATCHES: [watch]}
    )
    for private in (False, True):
        entry = await setup_entry(
            hass,
            make_config_entry(
                data=home_entry_data(), options={**options, CONF_PRIVATE_MODE: private}
            ),
        )
        await settle(hass, freezer, 3)
        hass.states.async_set(leak, "on" if not private else "off")
        await passes(hass, freezer, 6)
        doc = last_report(home_ping)
        assert check(doc, "watch_aaaaaaaaaaaa")["status"] == (
            "problem" if not private else "ok"
        )
        assert check(doc, "devices_offline")["status"] == "ok"
        await hass.config_entries.async_unload(entry.entry_id)
        await hass.config_entries.async_remove(entry.entry_id)
