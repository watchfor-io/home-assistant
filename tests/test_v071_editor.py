"""0.7.1: a watch of your own edited from the dashboard (one set of checks)."""

from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock

from homeassistant.auth.models import User
from homeassistant.core import HomeAssistant
import pytest
from pytest_homeassistant.typing import WebSocketGenerator

from custom_components.watchfor.const import CONF_WATCHES
from custom_components.watchfor.watch_edit import (
    attribute_error,
    check_watch,
    editable,
    name_error,
    stored_watch,
    target_error,
)

from .conftest import (
    HOME_DASHBOARD,
    WATCH_ID,
    WATCH_KEY,
    MockClient,
    entry_options,
    make_config_entry,
    setup_entry,
)
from .test_home import home_ping  # noqa: F401


async def _ws(client: Any, msg: dict[str, Any]) -> dict[str, Any]:
    await client.send_json_auto_id(msg)
    return await client.receive_json()


BASE = {
    "name": "Freezer",
    "target": {"entity_id": ["sensor.freezer_temperature"]},
    "condition": "above",
    "value": "-12",
    "for_minutes": 20,
    "severity": "critical",
}


@pytest.mark.parametrize(
    ("change", "errors"),
    [
        ({"name": "   "}, {"name": "name_required"}),
        ({"condition": "nope"}, {"condition": "condition_invalid"}),
        ({"target": {}}, {"target": "target_required"}),
        ({"target": "junk"}, {"target": "target_required"}),
        ({"value": ""}, {"value": "value_required"}),
        ({"value": "warm"}, {"value": "value_number"}),
        ({"value": "inf"}, {"value": "value_number"}),
        ({"condition": "state_is", "value": " "}, {"value": "value_required"}),
        (
            {"condition": "attribute_is", "attribute": "latitude", "value": "1"},
            {"attribute": "attribute_private"},
        ),
        ({"condition": "attribute_is", "value": "1"}, {"attribute": "value_required"}),
        ({"for_minutes": 2000}, {"for_minutes": "for_minutes_range"}),
        ({"for_minutes": None}, {"for_minutes": "for_minutes_range"}),
        (
            {"condition": "stale", "stale_hours": 0.1},
            {"stale_hours": "stale_hours_range"},
        ),
        (
            {"condition": "happens_by", "deadline": "25:00", "target": {}},
            {"deadline": "deadline_invalid"},
        ),
        (
            {"condition": "happens_by", "trigger": "event", "target": {}},
            {"event_type": "event_type_required"},
        ),
        ({"severity": "loud"}, {"severity": "severity_invalid"}),
        ({"gone_action": "shout"}, {"gone_action": "gone_action_invalid"}),
        # Over-long input (review 0.7.1): a field error, never kept.
        ({"value": "9" * 256}, {"value": "too_long"}),
        ({"condition": "state_is", "value": "x" * 256}, {"value": "too_long"}),
        (
            {"condition": "attribute_is", "attribute": "a" * 256, "value": "1"},
            {"attribute": "too_long"},
        ),
        (
            {
                "condition": "happens_by",
                "trigger": "event",
                "event_type": "e" * 65,
                "target": {},
            },
            {"event_type": "too_long"},
        ),
        ({"integration": "z" * 65}, {"integration": "too_long"}),
        (
            {"target": {"entity_id": [f"sensor.s{i}" for i in range(501)]}},
            {"target": "too_many"},
        ),
        ({"target": {"area_id": "a" * 256}}, {"target": "too_long"}),
        # QA 0.7.1: a name over 80 was cut and saved; refused like the others.
        ({"name": "n" * 300}, {"name": "too_long"}),
        ({"name": "n" * 81}, {"name": "too_long"}),
        ({"name": "n" * 80}, {}),
        # Spaces don't count twice.
        ({"name": "  " + "n " * 40}, {}),
    ],
)
def test_one_set_of_checks(change: dict[str, Any], errors: dict[str, str]) -> None:
    """What the options flow and the editor both refuse, by field."""
    assert check_watch({**BASE, **change})[1] == errors


def test_kept_as_the_options_flow_keeps_it() -> None:
    """Cleaned once; an edit keeps the watch's id, key and group."""
    cleaned, errors = check_watch(
        {
            **BASE,
            "name": "  Freezer   too  warm ",
            "value": " -10,5 ",
            "target": {"entity_id": ["sensor.a", "sensor.a", 7], "area_id": "kitchen"},
            "gone_action": "default",
            "stale_basis": "weird",
            "trigger": "weird",
        }
    )
    assert errors == {}
    assert cleaned["name"] == "Freezer too warm"
    assert cleaned["value"] == "-10,5"
    assert cleaned["target"] == {"entity_id": ["sensor.a"], "area_id": ["kitchen"]}
    assert cleaned["gone_action"] == ""
    assert cleaned["stale_basis"] == "last_reported"
    assert cleaned["trigger"] == "state"
    # "Must happen by": by an automation, nothing to reach; by an event, its
    # type; never a target needed.
    by = check_watch(
        {**BASE, "condition": "happens_by", "trigger": "automation", "target": {}}
    )[0]
    assert (by["value"], by["event_type"]) == ("", "")
    by = check_watch(
        {
            **BASE,
            "condition": "happens_by",
            "trigger": "event",
            "event_type": " backup_done ",
            "target": {},
        }
    )[0]
    assert (by["value"], by["event_type"]) == ("", "backup_done")
    previous = {
        "id": WATCH_ID,
        "check_key": WATCH_KEY,
        "group": "watches",
        "waiting": True,
        "waiting_since": "x",
    }
    kept = stored_watch(cleaned, previous=previous)
    assert (kept["id"], kept["check_key"], kept["group"]) == (
        WATCH_ID,
        WATCH_KEY,
        "watches",
    )
    assert kept["waiting"] is False
    assert "waiting_since" not in kept
    assert "nonsense" not in stored_watch({"nonsense": 1, "id": "x"})
    shown = editable({**previous, **cleaned})
    assert shown["gone_action"] == "default"
    assert target_error({}, "zha", "above") == ""
    # Room to the limits; a long value dropped with its trigger is no error.
    assert (
        check_watch(
            {
                **BASE,
                "value": "1" * 255,
                "target": {"entity_id": [f"sensor.s{i}" for i in range(500)]},
                "integration": "z" * 64,
            }
        )[1]
        == {}
    )
    assert (
        check_watch(
            {
                **BASE,
                "condition": "happens_by",
                "trigger": "automation",
                "value": "x" * 300,
                "target": {"entity_id": ["automation.backup"]},
            }
        )[1]
        == {}
    )
    assert attribute_error(None) == ""


async def test_the_editor_reads_and_saves_a_watch(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    hass_ws_client: WebSocketGenerator,
) -> None:
    """Get, a refused save (field errors), a rename, a real change."""
    entry = await setup_entry(hass, make_config_entry())
    client = await hass_ws_client(hass)
    got = await _ws(client, {"type": "watchfor/watches/get", "watch_id": WATCH_ID})
    result = got["result"]
    assert result["watch"]["name"] == "Freezer"
    assert result["watch"]["condition"] == "above"
    assert result["can_edit"] is True
    assert result["reason"] is None
    assert "happens_by" in result["choices"]["conditions"]
    assert [e["entity_id"] for e in result["entities"]] == [
        "sensor.freezer_temperature"
    ]
    # QA 0.7.1: how urgent is WatchFor's, per group; an administrator gets the
    # home's Alerting tab.
    assert result["urgency"] == {
        "group": "watches",
        "url": f"{HOME_DASHBOARD}?tab=alerting",
    }
    missing = await _ws(client, {"type": "watchfor/watches/get", "watch_id": "nope"})
    assert missing["error"]["code"] == "not_found"
    # Field errors: nothing saved.
    bad = await _ws(
        client,
        {
            "type": "watchfor/watches/update",
            "watch_id": WATCH_ID,
            "watch": {"value": "warm", "unknown_field": 1},
        },
    )
    assert bad["result"] == {"saved": False, "errors": {"value": "value_number"}}
    # Unchanged: nothing to do (no reload, nothing sent). The card sends
    # every field back as it got them (the target's empty lists too).
    mock_client.put_home_checks.reset_mock()
    heartbeats = entry.runtime_data.heartbeats
    echoed = {
        **result["watch"],
        "target": {**result["watch"]["target"], "device_id": [], "area_id": []},
    }
    same = await _ws(
        client,
        {"type": "watchfor/watches/update", "watch_id": WATCH_ID, "watch": echoed},
    )
    assert same["result"]["saved"] is True
    await hass.async_block_till_done(wait_background_tasks=True)
    assert entry.runtime_data.heartbeats is heartbeats
    mock_client.put_home_checks.assert_not_awaited()
    # A rename: the same check (its key), its verdict kept, the new name sent.
    heartbeats = entry.runtime_data.heartbeats
    runner = heartbeats.runners[WATCH_KEY]
    verdict = runner.result
    assert verdict is not None
    mock_client.put_home_checks.reset_mock()
    renamed = await _ws(
        client,
        {
            "type": "watchfor/watches/update",
            "watch_id": WATCH_ID,
            "watch": {"name": "Garage freezer"},
        },
    )
    assert renamed["result"]["saved"] is True
    await hass.async_block_till_done(wait_background_tasks=True)
    stored = entry.options[CONF_WATCHES][0]
    assert stored["name"] == "Garage freezer"
    assert stored["check_key"] == WATCH_KEY
    new = entry.runtime_data.heartbeats.runners[WATCH_KEY]
    assert new is not runner
    assert new.result is not None
    assert new.result.ok == verdict.ok
    sent = mock_client.put_home_checks.await_args.args[1]
    assert {c["key"]: c["name"] for c in sent}[WATCH_KEY] == "Garage freezer"
    # A real change: saved, reloaded, sent.
    mock_client.put_home_checks.reset_mock()
    changed = await _ws(
        client,
        {
            "type": "watchfor/watches/update",
            "watch_id": WATCH_ID,
            "watch": {"value": "-8", "for_minutes": 5},
        },
    )
    assert changed["result"]["watch"]["value"] == "-8"
    await hass.async_block_till_done(wait_background_tasks=True)
    assert entry.options[CONF_WATCHES][0]["for_minutes"] == 5
    # A read-only connection can't save.
    entry.runtime_data.can_write = False
    entry.runtime_data.home_only = False
    refused = await _ws(
        client,
        {"type": "watchfor/watches/update", "watch_id": WATCH_ID, "watch": {}},
    )
    assert refused["error"]["code"] == "read_only"
    got = await _ws(client, {"type": "watchfor/watches/get", "watch_id": WATCH_ID})
    assert (got["result"]["can_edit"], got["result"]["reason"]) == (
        False,
        "read_only",
    )
    gone = await _ws(
        client, {"type": "watchfor/watches/update", "watch_id": "nope", "watch": {}}
    )
    assert gone["error"]["code"] == "not_found"


async def test_only_administrators_save(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    hass_ws_client: WebSocketGenerator,
    hass_admin_user: User,
) -> None:
    """Anyone reads (with the reason); only an administrator saves."""
    await setup_entry(hass, make_config_entry())
    hass_admin_user.groups = []
    client = await hass_ws_client(hass)
    got = await _ws(client, {"type": "watchfor/watches/get", "watch_id": WATCH_ID})
    assert (got["result"]["can_edit"], got["result"]["reason"]) == (
        False,
        "admin_only",
    )
    refused = await _ws(
        client,
        {"type": "watchfor/watches/update", "watch_id": WATCH_ID, "watch": {}},
    )
    assert refused["error"]["code"] == "unauthorized"
    # The read-only editor still shows the watch's own sensors' states.
    assert "options" in got["result"]["states"]
    # How urgent, in words; the link to WatchFor's Alerting is for administrators.
    assert got["result"]["urgency"] == {"group": "watches", "url": None}
    # Asking what other sensors can be: administrators only.
    states = await _ws(
        client,
        {
            "type": "watchfor/watches/states",
            "target": {"entity_id": ["sensor.freezer_temperature"]},
        },
    )
    assert states["error"]["code"] == "unauthorized"


async def test_a_kept_state_without_a_state(hass: HomeAssistant) -> None:
    """Leaving quietly with no state at all: as Home Assistant would."""
    from homeassistant.helpers import entity_registry as er  # noqa: PLC0415

    from custom_components.watchfor.quiet import _KeepState  # noqa: PLC0415

    entry = er.async_get(hass).async_get_or_create("sensor", "watchfor", "x")
    _KeepState(entry, entry.entity_id).write_unavailable_state(hass)
    assert hass.states.get(entry.entity_id).state == "unavailable"


async def test_configure_says_the_same_as_the_editor(
    hass: HomeAssistant, init_integration: Any
) -> None:
    """Configure › Add a watch refuses a word for "above" (the shared check)."""
    from .test_options_flow import _configure, _open  # noqa: PLC0415

    result = await _open(hass, init_integration, "add_watch")
    result = await _configure(
        hass,
        result,
        {
            "name": "Freezer",
            "target": {"entity_id": ["sensor.freezer_temperature"]},
            "condition": "above",
        },
    )
    assert result["step_id"] == "watch_details"
    result = await _configure(
        hass,
        result,
        {"above_value": "warm", "for_minutes": 0},
    )
    assert result["errors"] == {"above_value": "value_number"}
    result = await _configure(
        hass,
        result,
        {"above_value": "-12", "for_minutes": 0},
    )
    assert result["step_id"] == "watch_confirm"


async def test_a_removed_sensor_keeps_its_name(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """QA 0.7.1: a sensor gone from Home Assistant by the name it had, not its id."""
    entry = await setup_entry(
        hass,
        make_config_entry(
            options=entry_options(
                watches=[
                    {
                        "id": "two",
                        "name": "Freezers",
                        "target": {
                            "entity_id": [
                                "sensor.freezer_temperature",
                                "sensor.garage_freezer_temperature",
                            ]
                        },
                        "condition": "above",
                        "value": "-12",
                        "for_minutes": 0,
                    }
                ]
            )
        ),
    )
    hass.states.async_remove("sensor.freezer_temperature")
    memory = entry.runtime_data.heartbeats.gone.memory
    memory.snapshots["sensor.freezer_temperature"] = {"name": "Chest freezer"}
    client = await hass_ws_client(hass)
    got = await _ws(client, {"type": "watchfor/watches/get", "watch_id": "two"})
    assert got["result"]["entities"] == [
        # Remembered by the watch.
        {"entity_id": "sensor.freezer_temperature", "name": "Chest freezer"},
        # Never seen: from its id.
        {
            "entity_id": "sensor.garage_freezer_temperature",
            "name": "Garage freezer temperature",
        },
    ]
    states = await _ws(
        client,
        {
            "type": "watchfor/watches/states",
            "target": {"entity_id": ["sensor.freezer_temperature"]},
        },
    )
    assert states["result"]["entities"] == [
        {"entity_id": "sensor.freezer_temperature", "name": "Chest freezer"}
    ]


async def test_a_long_name_is_refused_on_both_paths(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    hass_ws_client: WebSocketGenerator,
) -> None:
    """QA 0.7.1: 300 characters were cut to 80 and saved; now refused."""
    from .test_options_flow import _configure, _open  # noqa: PLC0415

    entry = await setup_entry(hass, make_config_entry())
    client = await hass_ws_client(hass)
    refused = await _ws(
        client,
        {
            "type": "watchfor/watches/update",
            "watch_id": WATCH_ID,
            "watch": {"name": "F" * 300},
        },
    )
    assert refused["result"] == {"saved": False, "errors": {"name": "too_long"}}
    assert entry.options[CONF_WATCHES][0]["name"] == "Freezer"
    result = await _open(hass, entry, "add_watch")
    result = await _configure(
        hass,
        result,
        {
            "name": "F" * 81,
            "target": {"entity_id": ["sensor.freezer_temperature"]},
            "condition": "above",
        },
    )
    assert (result["step_id"], result["errors"]) == ("add_watch", {"name": "too_long"})
    result = await _configure(
        hass,
        result,
        {
            "name": "F" * 80,
            "target": {"entity_id": ["sensor.freezer_temperature"]},
            "condition": "above",
        },
    )
    assert result["step_id"] == "watch_details"


# A name stored before 0.7.1 refused names over 80 (Configure kept any length).
LONG_NAME = "Freezer in the garage, the big chest one by the bikes, too warm for over 20 minutes"


def test_a_stored_long_name_is_kept() -> None:
    """0.7.1 review: only a new or edited name over 80 is refused."""
    assert len(LONG_NAME) > 80
    fields = {**BASE, "name": LONG_NAME}
    assert check_watch(fields)[1] == {"name": "too_long"}
    # Kept as stored (spaces as counted): its other settings save.
    cleaned, errors = check_watch({**fields, "value": "-10"}, stored_name=LONG_NAME)
    assert errors == {}
    assert cleaned["name"] == LONG_NAME
    assert (
        check_watch({**fields, "name": f"  {LONG_NAME} "}, stored_name=LONG_NAME)[1]
        == {}
    )
    # Edited and still over 80: refused; shortened: fine.
    assert check_watch({**fields, "name": f"{LONG_NAME}!"}, stored_name=LONG_NAME)[
        1
    ] == {"name": "too_long"}
    assert check_watch({**fields, "name": "Freezer"}, stored_name=LONG_NAME)[1] == {}
    assert name_error(LONG_NAME, LONG_NAME) == ""
    assert name_error(LONG_NAME, "Freezer") == "too_long"


async def test_a_stored_long_name_never_blocks_a_save(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    hass_ws_client: WebSocketGenerator,
) -> None:
    """The dashboard and Configure save its other settings; a long edit is refused."""
    from .test_options_flow import _configure, _open  # noqa: PLC0415

    options = entry_options()
    options[CONF_WATCHES] = [{**options[CONF_WATCHES][0], "name": LONG_NAME}]
    entry = await setup_entry(hass, make_config_entry(options=options))
    client = await hass_ws_client(hass)
    saved = await _ws(
        client,
        {
            "type": "watchfor/watches/update",
            "watch_id": WATCH_ID,
            "watch": {"name": LONG_NAME, "value": "-10"},
        },
    )
    assert saved["result"]["saved"] is True
    await hass.async_block_till_done()
    stored = entry.options[CONF_WATCHES][0]
    assert (stored["name"], stored["value"]) == (LONG_NAME, "-10")
    refused = await _ws(
        client,
        {
            "type": "watchfor/watches/update",
            "watch_id": WATCH_ID,
            "watch": {"name": f"{LONG_NAME} (garage)"},
        },
    )
    assert refused["result"] == {"saved": False, "errors": {"name": "too_long"}}

    # Configure › Manage watches › Edit: the stored name passes; a longer one not.
    result = await _open(hass, entry, "manage_watches")
    result = await _configure(hass, result, {"watch": WATCH_ID, "action": "edit"})
    target = {"entity_id": ["sensor.freezer_temperature"]}
    result = await _configure(
        hass,
        result,
        {"name": f"{LONG_NAME}!", "target": target, "condition": "above"},
    )
    assert (result["step_id"], result["errors"]) == ("add_watch", {"name": "too_long"})
    result = await _configure(
        hass, result, {"name": LONG_NAME, "target": target, "condition": "above"}
    )
    assert result["step_id"] == "watch_details"
    # Adding a watch: a long name is new, refused as before.
    result = await _open(hass, entry, "add_watch")
    result = await _configure(
        hass, result, {"name": LONG_NAME, "target": target, "condition": "above"}
    )
    assert (result["step_id"], result["errors"]) == ("add_watch", {"name": "too_long"})


async def test_configure_says_where_urgency_is_set(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> None:
    """QA 0.7.1: no "How urgent" field; a line on where WatchFor sets it."""
    from .test_options_flow import _configure, _open  # noqa: PLC0415

    entry = await setup_entry(hass, make_config_entry())
    result = await _open(hass, entry, "add_watch")
    result = await _configure(
        hass,
        result,
        {
            "name": "Freezer",
            "target": {"entity_id": ["sensor.freezer_temperature"]},
            "condition": "above",
        },
    )
    assert "severity" not in {str(k) for k in result["data_schema"].schema}
    assert result["description_placeholders"]["urgency"] == (
        "**How urgent:** set in WatchFor › Home › Alerting ([open it]"
        f"({HOME_DASHBOARD}?tab=alerting)). Your own watches send warnings"
        " unless you change that there."
    )
    # "Must happen by" says it on its own step.
    result = await _open(hass, entry, "add_watch")
    result = await _configure(
        hass,
        result,
        {
            "name": "Daily backup",
            "condition": "happens_by",
        },
    )
    assert result["step_id"] == "watch_schedule"
    assert "severity" not in {str(k) for k in result["data_schema"].schema}
    assert (
        "Your own watches send warnings"
        in (result["description_placeholders"]["urgency"])
    )


async def test_safety_urgency_without_a_home(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> None:
    """A Safety watch says critical; no home in WatchFor: no link."""
    from custom_components.watchfor.const import CONF_HOME  # noqa: PLC0415

    from .test_options_flow import _configure, _open  # noqa: PLC0415

    entry = await setup_entry(
        hass,
        make_config_entry(
            options=entry_options(
                watches=[
                    {
                        "id": "leakw",
                        "name": "Leak",
                        "target": {"entity_id": ["binary_sensor.leak"]},
                        "condition": "state_is",
                        "value": "on",
                        "for_minutes": 0,
                        "severity": "critical",
                        "group": "safety",
                    }
                ]
            ),
        ),
    )
    # A home not (yet) in WatchFor.
    hass.config_entries.async_update_entry(entry, data={**entry.data, CONF_HOME: None})
    result = await _open(hass, entry, "manage_watches")
    result = await _configure(hass, result, {"watch": "leakw", "action": "edit"})
    result = await _configure(
        hass,
        result,
        {
            "name": "Leak",
            "target": {"entity_id": ["binary_sensor.leak"]},
            "condition": "state_is",
        },
    )
    assert result["step_id"] == "watch_details"
    assert result["description_placeholders"]["urgency"] == (
        "**How urgent:** set in WatchFor › Home › Alerting. Safety alerts are"
        " critical unless you change that there."
    )
    result = await _configure(hass, result, {"state": "on", "for_minutes": 0})
    await _configure(hass, result, {})
    await hass.async_block_till_done(wait_background_tasks=True)
    # The watch keeps the choice it had (sent along as a hint).
    assert entry.options[CONF_WATCHES][0]["severity"] == "critical"


def _sensors(hass: HomeAssistant) -> None:
    # Loaded as they would be with such entities (their words come along).
    for component in ("climate", "lock", "person"):
        hass.config.components.add(component)
    hass.states.async_set(
        "binary_sensor.leak",
        "off",
        {"device_class": "moisture", "friendly_name": "Leak"},
    )
    hass.states.async_set(
        "binary_sensor.door", "off", {"device_class": "door", "friendly_name": "Door"}
    )
    hass.states.async_set(
        "sensor.washer",
        "idle",
        {"device_class": "enum", "options": ["idle", "washing", "done"]},
    )
    hass.states.async_set(
        "sensor.temp",
        "4.5",
        {"unit_of_measurement": "°C", "device_class": "temperature"},
    )
    hass.states.async_set("sensor.count", "12")
    hass.states.async_set("sensor.words", "hello")
    hass.states.async_set("lock.front", "locked")
    hass.states.async_set("person.anna", "home")
    hass.states.async_set("zone.work", "0", {"friendly_name": "Work"})
    hass.states.async_set("zone.home", "0", {"friendly_name": "Home"})
    hass.states.async_set(
        "climate.hall", "heat", {"hvac_modes": ["off", "heat", "auto"]}
    )


async def test_the_states_to_pick_from(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """Home Assistant's own words for the sensors' states, raw underneath."""
    await setup_entry(hass, make_config_entry())
    _sensors(hass)
    client = await hass_ws_client(hass)

    async def states(*ids: str) -> dict[str, Any]:
        answer = await _ws(
            client,
            {"type": "watchfor/watches/states", "target": {"entity_id": list(ids)}},
        )
        return answer["result"]

    leak = await states("binary_sensor.leak")
    assert leak["options"] == [
        {"value": "on", "label": "Wet"},
        {"value": "off", "label": "Dry"},
    ]
    assert (leak["none_shared"], leak["numeric"], leak["unit"]) == (False, False, None)
    assert leak["entities"] == [{"entity_id": "binary_sensor.leak", "name": "Leak"}]
    # QA 0.7.1: the sensors compared, so the dashboard words them in its user's
    # language (the labels are the server's, its fallback).
    assert leak["entity_ids"] == ["binary_sensor.leak"]
    # A leak sensor and a door: the states they share, both words.
    mix = await states("binary_sensor.leak", "binary_sensor.door")
    assert mix["options"] == [
        {"value": "on", "label": "Open / Wet"},
        {"value": "off", "label": "Closed / Dry"},
    ]
    # An enum sensor and a thermostat list their own.
    washer = await states("sensor.washer")
    assert [o["value"] for o in washer["options"]] == ["idle", "washing", "done"]
    hall = await states("climate.hall")
    assert [o["label"] for o in hall["options"]] == ["Off", "Heat", "Auto"]
    lock = await states("lock.front")
    assert {"value": "locked", "label": "Locked"} in lock["options"]
    # A person can be at home, away or in a zone (by its name).
    anna = await states("person.anna")
    assert [o["value"] for o in anna["options"]] == ["home", "not_home", "Work"]
    # Nothing shared: said so; unknown states: typed.
    none = await states("binary_sensor.leak", "sensor.washer")
    assert (none["options"], none["none_shared"]) == ([], True)
    words = await states("sensor.words", "binary_sensor.leak")
    assert (words["options"], words["none_shared"], words["numeric"]) == (
        [],
        False,
        False,
    )
    # Numbers: the unit when they share one.
    temp = await states("sensor.temp")
    assert (temp["options"], temp["numeric"], temp["unit"]) == ([], True, "°C")
    both = await states("sensor.temp", "sensor.count")
    assert (both["numeric"], both["unit"]) == (True, "°C")
    assert (await states())["numeric"] is False
    # Known to Home Assistant but without a state yet: not a number now.
    from homeassistant.helpers import entity_registry as er  # noqa: PLC0415

    no_state = er.async_get(hass).async_get_or_create("sensor", "demo", "no_state")
    assert (await states(no_state.entity_id))["numeric"] is False
    # Only entities Home Assistant has: a made-up one isn't looked at.
    made_up = await states("binary_sensor.leak", "binary_sensor.made_up")
    assert made_up["options"] == leak["options"]
    assert made_up["entity_ids"] == ["binary_sensor.leak"]
    assert (await states("lock.made_up"))["options"] == []
    # Not loaded: not found.
    gone = await _ws(
        client,
        {
            "type": "watchfor/watches/states",
            "entry_id": "nope",
            "target": {"entity_id": ["binary_sensor.leak"]},
        },
    )
    assert gone["error"]["code"] == "not_found"


async def test_states_in_home_assistants_language(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """Lithuanian Home Assistant: "Šlapias", the raw "on" saved."""
    hass.config.language = "lt"
    entry = await setup_entry(
        hass,
        make_config_entry(
            options=entry_options(
                watches=[
                    {
                        "id": "leakw",
                        "name": "Leak",
                        "target": {"entity_id": ["binary_sensor.leak"]},
                        "condition": "state_is",
                        # An older watch kept the word.
                        "value": "wet",
                        "for_minutes": 0,
                        "severity": "critical",
                        # Made from the leak suggestion.
                        "group": "safety",
                    }
                ]
            )
        ),
    )
    _sensors(hass)
    client = await hass_ws_client(hass)
    got = (await _ws(client, {"type": "watchfor/watches/get", "watch_id": "leakw"}))[
        "result"
    ]
    assert got["watch"]["value"] == "on"
    assert got["states"]["options"] == [
        {"value": "on", "label": "Šlapias"},
        {"value": "off", "label": "Sausas"},
    ]
    # A Safety watch: critical in WatchFor, whatever its own choice says.
    assert got["urgency"]["group"] == "safety"
    saved = await _ws(
        client,
        {
            "type": "watchfor/watches/update",
            "watch_id": "leakw",
            "watch": {"value": "off"},
        },
    )
    assert saved["result"]["saved"] is True
    await hass.async_block_till_done(wait_background_tasks=True)
    assert entry.options[CONF_WATCHES][0]["value"] == "off"
    # More than one kind of entity: shown as kept.
    from custom_components.watchfor.watch_edit import shown_value  # noqa: PLC0415

    assert (
        shown_value(hass, "state_is", ["binary_sensor.a", "lock.b"], "open") == "open"
    )
    assert shown_value(hass, "above", ["binary_sensor.a"], "open") == "open"


async def test_the_card_finds_a_watch_by_its_status_id(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    hass_ws_client: WebSocketGenerator,
) -> None:
    """QA 0.7.1: the card opens a watch by the id the status gives it.

    The status says "watch_<id>", the options keep "<id>": both find it, the
    editor answers with the status form (a round trip stays the same) and an
    unknown id is not found.
    """
    entry = await setup_entry(hass, make_config_entry())
    client = await hass_ws_client(hass)
    status = (await _ws(client, {"type": "watchfor/status"}))["result"]
    custom = [
        w for e in status["entries"] for w in e["watches"] if w.get("kind") == "custom"
    ]
    assert [w["id"] for w in custom] == [WATCH_KEY]
    card_id = custom[0]["id"]
    got = await _ws(client, {"type": "watchfor/watches/get", "watch_id": card_id})
    assert got["result"]["watch"]["id"] == card_id
    assert got["result"]["watch"]["name"] == "Freezer"
    saved = await _ws(
        client,
        {
            "type": "watchfor/watches/update",
            "watch_id": got["result"]["watch"]["id"],
            "watch": {"for_minutes": 30},
        },
    )
    assert saved["result"]["saved"] is True
    assert saved["result"]["watch"]["id"] == card_id
    await hass.async_block_till_done(wait_background_tasks=True)
    kept = entry.options[CONF_WATCHES][0]
    assert (kept["id"], kept["for_minutes"]) == (WATCH_ID, 30)
    # The options' own id works too; the same watch.
    raw = await _ws(client, {"type": "watchfor/watches/get", "watch_id": WATCH_ID})
    assert raw["result"]["watch"]["id"] == card_id
    # Unknown, a preset's key or a doubled prefix: not found.
    for unknown in ("nope", "watch_nope", "device_health", f"watch_{card_id}"):
        for command in ("get", "update"):
            answer = await _ws(
                client,
                {
                    "type": f"watchfor/watches/{command}",
                    "watch_id": unknown,
                    **({"watch": {}} if command == "update" else {}),
                },
            )
            assert answer["error"]["code"] == "not_found", (unknown, command)
