"""Safety preset keys and contract v3.1 final (review round 3) for homes."""

from __future__ import annotations

import json
from typing import Any
from unittest.mock import AsyncMock

from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import CoreState, HomeAssistant
from homeassistant.helpers import entity_registry as er
import pytest

from custom_components.watchfor.api import (
    WatchForConflictError,
    WatchForError,
)
from custom_components.watchfor.const import (
    CONF_HEARTBEATS,
    CONF_HOME,
    CONF_PRESETS,
    CONF_PRIVATE_MODE,
    CONF_WATCHES,
)
from custom_components.watchfor.home import (
    assign_check_keys,
    check_defs,
    key_map,
    legacy_claim,
)
from custom_components.watchfor.home_report import (
    PRIVATE_DEVICE_CLASSES,
    PRIVATE_ITEM_KINDS,
    PRIVATE_ITEM_STATES,
    Check,
    Item,
    Source,
    build_home_report,
    private_state,
)

from .conftest import (
    MockClient,
    entry_data,
    entry_options,
    make_config_entry,
    setup_entry,
)
from .home_contract import CONTRACT, sender_issues
from .test_home import (  # noqa: F401
    LEAK,
    LEAK_WATCH,
    home_entry_data,
    home_ping,
    last_report,
    make_home,
    passes,
    sent,
    settle,
)


def _sensor(hass: HomeAssistant, uid: str, cls: str) -> str:
    return (
        er.async_get(hass)
        .async_get_or_create(
            "binary_sensor",
            "shelly",
            uid,
            original_device_class=cls,
            suggested_object_id=uid,
        )
        .entity_id
    )


def _watch(wid: str, entity_id: str, name: str) -> dict[str, Any]:
    return {
        "id": wid,
        "name": name,
        "target": {"entity_id": [entity_id]},
        "condition": "state_is",
        "value": "on",
        "severity": "critical",
        "group": "safety",
    }


def test_first_safety_watch_of_a_kind_takes_the_preset_key(
    hass: HomeAssistant,
) -> None:
    """Leak, smoke and door kinds; the second of a kind and others stay watches."""
    leak = _sensor(hass, "leak_a", "moisture")
    leak2 = _sensor(hass, "leak_b", "moisture")
    smoke = _sensor(hass, "smoke_a", "smoke")
    door = _sensor(hass, "door_a", "door")
    garage = _sensor(hass, "garage_a", "garage_door")
    watches = [
        _watch("aaaaaaaaaaa1", leak, "Kitchen leak"),
        _watch("aaaaaaaaaaa2", leak2, "Bath leak"),
        _watch("aaaaaaaaaaa3", smoke, "Smoke"),
        _watch("aaaaaaaaaaa4", door, "Front door"),
        _watch("aaaaaaaaaaa5", garage, "Garage"),
        {**_watch("aaaaaaaaaaa6", leak, "Plain"), "group": "watches"},
    ]
    assert assign_check_keys(hass, watches, set()) is True
    assert [w["check_key"] for w in watches] == [
        "leak",
        "watch_aaaaaaaaaaa2",
        "smoke_gas_co",
        "door_window",
        "watch_aaaaaaaaaaa5",
        "watch_aaaaaaaaaaa6",
    ]
    # Given once: never again.
    assert assign_check_keys(hass, watches, set()) is False
    # In private mode the preset ones keep their kind's name.
    options = entry_options(**{CONF_WATCHES: watches, CONF_PRIVATE_MODE: True})
    defs = {d.key: d for d in check_defs(hass, options)}
    assert defs["leak"].name == "Water leak"
    assert defs["leak"].origin == "preset"
    assert defs["watch_aaaaaaaaaaa2"].name == "Watch 2"
    # A watch WatchFor already knows keeps its key; unknown = all known.
    known = [_watch("aaaaaaaaaaa1", leak, "Kitchen leak")]
    assign_check_keys(hass, known, {"watch_aaaaaaaaaaa1"})
    assert known[0]["check_key"] == "watch_aaaaaaaaaaa1"
    unknown = [_watch("aaaaaaaaaaa1", leak, "Kitchen leak")]
    assign_check_keys(hass, unknown, None)
    assert unknown[0]["check_key"] == "watch_aaaaaaaaaaa1"


def test_the_claim_links_a_legacy_monitor_to_its_preset_key(
    hass: HomeAssistant,
) -> None:
    """0.5 → 0.6: the leak watch's own monitor becomes the ``leak`` check."""
    leak = _sensor(hass, "leak_a", "moisture")
    watches = [_watch("aaaaaaaaaaa1", leak, "Kitchen leak")]
    assign_check_keys(hass, watches, set())
    options = entry_options(**{CONF_WATCHES: watches})
    checks = [d.registration() for d in check_defs(hass, options)]
    data = {CONF_HEARTBEATS: {"watch_aaaaaaaaaaa1": {"monitor_id": "hb_leak"}}}
    claim = legacy_claim(data, checks, keys=key_map(options))
    assert claim == {"legacy_monitor_ids": {"leak": "hb_leak"}}


async def test_an_upgrade_claims_with_preset_keys(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """A 0.5 entry with a leak watch: POST /homes claims it as ``leak``."""
    _sensor(hass, "kitchen_leak", "moisture")
    hass.states.async_set(LEAK, "off")
    options = entry_options(
        **{CONF_PRESETS: {"alive": True}, CONF_WATCHES: [LEAK_WATCH]}
    )
    data = entry_data()
    data[CONF_HEARTBEATS] = {
        **data[CONF_HEARTBEATS],
        "watch_aaaaaaaaaaaa": {"monitor_id": "hb_leak", "ping_url": "https://x/p/leak"},
    }
    mock_client.create_home.side_effect = None
    mock_client.create_home.return_value = make_home(claim="linked")
    entry = await setup_entry(hass, make_config_entry(data=data, options=options))
    await settle(hass, freezer, 1)
    body = mock_client.create_home.await_args.args[0]
    assert body["claim"]["legacy_monitor_ids"] == {"leak": "hb_leak"}
    leak = next(c for c in body["checks"] if c["key"] == "leak")
    assert leak["origin"] == "preset"
    assert entry.options[CONF_WATCHES][0]["check_key"] == "leak"
    assert entry.data[CONF_HOME]["registered"] == sorted(
        c["key"] for c in body["checks"]
    )


async def test_a_new_watch_in_a_known_home_takes_a_free_preset_key(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """Registered keys are known: a new leak watch becomes ``leak``."""
    _sensor(hass, "kitchen_leak", "moisture")
    hass.states.async_set(LEAK, "off")
    options = entry_options(
        **{CONF_PRESETS: {"alive": True}, CONF_WATCHES: [LEAK_WATCH]}
    )
    await setup_entry(
        hass,
        make_config_entry(
            data=home_entry_data(registered=["backups"]), options=options
        ),
    )
    await settle(hass, freezer, 3)
    keys = [c["key"] for c in mock_client.put_home_checks.await_args.args[1]]
    assert "leak" in keys
    doc = last_report(home_ping)
    assert any(c["key"] == "leak" for c in doc["checks"])


async def test_switching_private_on_and_off(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """On: the private list, then POST private; off: POST, then the names."""
    calls: list[str] = []
    mock_client.put_home_checks.side_effect = lambda *a, **k: calls.append("put")
    mock_client.create_home.side_effect = lambda body, **k: calls.append(
        f"post private={body.get('private')}"
    )
    options = entry_options(**{CONF_PRESETS: {"alive": True}, CONF_WATCHES: []})
    entry = await setup_entry(
        hass,
        make_config_entry(
            data=home_entry_data(), options={**options, CONF_PRIVATE_MODE: True}
        ),
    )
    await settle(hass, freezer, 3)
    assert calls == ["put", "post private=True"]
    assert entry.data[CONF_HOME]["private_sent"] is True
    calls.clear()
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, CONF_PRIVATE_MODE: False}
    )
    await hass.config_entries.async_reload(entry.entry_id)
    await settle(hass, freezer, 3)
    assert calls == ["post private=False", "put"]
    assert entry.data[CONF_HOME]["private_sent"] is False


async def test_private_refused_sends_the_list_first(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """409 checks_not_private: PUT /checks first, then POST again at once."""
    calls: list[str] = []
    answers = iter(
        [WatchForConflictError("x", status=409, reason="checks_not_private")]
    )

    def post(body: dict[str, Any], **_: Any) -> Any:
        calls.append("post")
        if (error := next(answers, None)) is not None:
            raise error
        return make_home()

    mock_client.create_home.side_effect = post
    mock_client.put_home_checks.side_effect = lambda *a, **k: calls.append("put")
    options = entry_options(**{CONF_PRESETS: {"alive": True}, CONF_WATCHES: []})
    entry = await setup_entry(
        hass,
        make_config_entry(
            data=home_entry_data(), options={**options, CONF_PRIVATE_MODE: True}
        ),
    )
    await settle(hass, freezer, 3)
    assert calls == ["put", "post", "put", "post"]
    assert entry.data[CONF_HOME]["private_sent"] is True


async def test_private_refused_twice_waits(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """Refused again after the list: tried again from the minute tick."""
    mock_client.create_home.side_effect = WatchForConflictError(
        "x", status=409, reason="checks_not_private"
    )
    options = entry_options(**{CONF_PRESETS: {"alive": True}, CONF_WATCHES: []})
    entry = await setup_entry(
        hass,
        make_config_entry(
            data=home_entry_data(), options={**options, CONF_PRIVATE_MODE: True}
        ),
    )
    await settle(hass, freezer, 3)
    assert mock_client.create_home.await_count == 2
    assert not entry.data[CONF_HOME].get("private_sent")
    assert entry.runtime_data.heartbeats.home._checks_retry_at is not None


async def test_private_off_waits_for_the_post(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """Off, POST failing: the names are not sent yet (WatchFor would refuse)."""
    mock_client.create_home.side_effect = WatchForError("down", status=503)
    options = entry_options(**{CONF_PRESETS: {"alive": True}, CONF_WATCHES: []})
    await setup_entry(
        hass,
        make_config_entry(data=home_entry_data(private_sent=True), options=options),
    )
    await settle(hass, freezer, 3)
    mock_client.put_home_checks.assert_not_awaited()


async def test_a_read_only_key_registers_nothing(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """No write scope: no PUT, no POST (the report still goes)."""
    options = entry_options(**{CONF_PRESETS: {"alive": True}, CONF_WATCHES: []})
    entry = make_config_entry(
        data=home_entry_data(), options={**options, CONF_PRIVATE_MODE: True}
    )
    await setup_entry(hass, entry)
    await settle(hass, freezer, 3)
    mock_client.put_home_checks.reset_mock()
    mock_client.create_home.reset_mock()
    manager = entry.runtime_data.heartbeats
    manager.can_write = False
    manager.home._set_data(private_sent=False, checks_sig="")
    await manager.home.async_sync_checks()
    mock_client.put_home_checks.assert_not_awaited()
    mock_client.create_home.assert_not_awaited()
    assert sent(home_ping)


async def test_a_report_within_60_s_of_every_start(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """Home Assistant still starting (no verdicts yet): unknown, within 60 s."""
    hass.set_state(CoreState.starting)
    options = entry_options(**{CONF_PRESETS: {"alive": True, "backups": True}})
    await setup_entry(hass, make_config_entry(data=home_entry_data(), options=options))
    await settle(hass, freezer, 5)
    doc = last_report(home_ping)
    assert doc["mode"] == "refresh"
    # Not judged before "started": unknown (its rules keep their state).
    assert next(c for c in doc["checks"] if c["key"] == "backups")["status"] == (
        "unknown"
    )
    hass.set_state(CoreState.running)


async def test_a_paused_home_reports_at_start_too(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """Paused in WatchFor: the start report still goes (a refresh)."""
    options = entry_options(**{CONF_PRESETS: {"alive": True}})
    await setup_entry(
        hass,
        make_config_entry(data=home_entry_data(state="paused"), options=options),
    )
    await settle(hass, freezer, 5)
    assert last_report(home_ping)["mode"] == "refresh"


async def test_a_413_is_dropped_not_resent(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """Too large: that body is gone; the next report comes as usual."""
    refused = iter([WatchForError("too_large", status=413)])
    answer = home_ping.return_value

    def ping(_session: Any, _url: str, body: str | None, **_: Any) -> Any:
        if body and (error := next(refused, None)) is not None:
            raise error
        return answer

    home_ping.side_effect = ping
    options = entry_options(**{CONF_PRESETS: {"alive": True}})
    entry = await setup_entry(
        hass, make_config_entry(data=home_entry_data(), options=options)
    )
    await settle(hass, freezer, 5)
    home = entry.runtime_data.heartbeats.home
    assert home.last_error == "too_large"
    bodies = len(sent(home_ping))
    await settle(hass, freezer, 10)
    assert len(sent(home_ping)) == bodies


def test_the_private_vocabularies_are_the_contracts() -> None:
    """States, kinds and device classes as defaults.json pins them."""
    pinned = json.loads((CONTRACT / "defaults.json").read_text())["private_mode"]
    assert list(PRIVATE_ITEM_STATES) == pinned["item_states"]
    assert list(PRIVATE_ITEM_KINDS) == pinned["item_kinds"]
    assert list(PRIVATE_DEVICE_CLASSES) == pinned["device_classes"]


@pytest.mark.parametrize(
    ("state", "word"),
    [("wet", "Wet"), ("Offline 30 min", "Offline"), ("Mum's room", ""), ("", "")],
)
def test_private_states(state: str, word: str) -> None:
    assert private_state(state) == word


def test_a_private_item_keeps_only_vocabulary() -> None:
    """No since or icon; a free kind or class left out; fix links lose queries."""
    from datetime import UTC, datetime  # noqa: PLC0415

    body = build_home_report(
        summary="Home",
        mode="refresh",
        sent_at_ms=1_765_000_000_000,
        seq=1,
        boot="b" * 22,
        source=Source(name="Home", version="0.6.0", instance="a" * 64, private=True),
        checks=[
            Check(
                key="watch_1",
                group="watches",
                name="Watch 1",
                status="problem",
                fix_url="https://my.home-assistant.io/redirect/entities/?search=mum",
                items=(
                    Item(
                        ok=False,
                        name="Mum",
                        kind="state",
                        state="open",
                        since=datetime(2026, 12, 14, tzinfo=UTC),
                        icon="mdi:door",
                        device_class="door",
                    ),
                    Item(ok=True, kind="mums_kind", device_class="mums_class"),
                ),
            )
        ],
    )
    doc = json.loads(body)
    assert sender_issues(body) == []
    check = doc["checks"][0]
    assert check["fix_url"] == "https://my.home-assistant.io/redirect/entities/"
    assert check["items"] == [
        {"kind": "state", "ok": False, "state": "Open", "device_class": "door"},
        {"ok": True},
    ]


async def test_private_refused_on_a_claim_sends_the_list(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """A re-POST (deferred claim) refused as checks_not_private: PUT, then soon."""
    data = home_entry_data(mode="legacy", claim="deferred")
    mock_client.create_home.side_effect = WatchForConflictError(
        "x", status=409, reason="checks_not_private"
    )
    options = entry_options(**{CONF_PRIVATE_MODE: True})
    entry = await setup_entry(hass, make_config_entry(data=data, options=options))
    await settle(hass, freezer, 1)
    mock_client.put_home_checks.assert_awaited()
    home = entry.runtime_data.heartbeats.home
    assert home._register_after is not None


def test_a_preset_key_is_never_handed_out_twice(hass: HomeAssistant) -> None:
    """Once registered, ``leak`` stays that check's: a new leak watch is a watch."""
    leak = _sensor(hass, "leak_a", "moisture")
    watches = [_watch("aaaaaaaaaaa1", leak, "New leak")]
    assign_check_keys(hass, watches, {"leak", "backups"})
    assert watches[0]["check_key"] == "watch_aaaaaaaaaaa1"


def test_a_preset_watch_edited_to_another_kind_gets_its_own_key(
    hass: HomeAssistant,
) -> None:
    """Leak → door: back to ``watch_<id>``; sensors gone: the key stays."""
    from custom_components.watchfor.home import (  # noqa: PLC0415
        release_stale_presets,
    )

    door = _sensor(hass, "door_a", "door")
    leak = _sensor(hass, "leak_a", "moisture")
    edited = {**_watch("aaaaaaaaaaa1", door, "Was a leak"), "check_key": "leak"}
    kept = {**_watch("aaaaaaaaaaa2", leak, "Leak"), "check_key": "leak"}
    gone = {
        **_watch("aaaaaaaaaaa3", "binary_sensor.removed", "Gone"),
        "check_key": "smoke_gas_co",
    }
    plain = {**_watch("aaaaaaaaaaa4", leak, "Plain"), "check_key": "watch_aaaaaaaaaaa4"}
    watches = [edited, kept, gone, plain]
    assert release_stale_presets(hass, watches) is True
    assert [w["check_key"] for w in watches] == [
        "watch_aaaaaaaaaaa1",
        "leak",
        "smoke_gas_co",
        "watch_aaaaaaaaaaa4",
    ]
    assert release_stale_presets(hass, watches) is False


async def test_a_413_change_is_carried_by_the_next_report(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """A change refused as too large: the rebuilt report is still a change."""
    _sensor(hass, "kitchen_leak", "moisture")
    hass.states.async_set(LEAK, "off")
    options = entry_options(
        **{CONF_PRESETS: {"alive": True}, CONF_WATCHES: [LEAK_WATCH]}
    )
    await setup_entry(hass, make_config_entry(data=home_entry_data(), options=options))
    await settle(hass, freezer, 3)
    await settle(hass, freezer, 10)
    refused = iter([WatchForError("too_large", status=413)])
    answer = home_ping.return_value

    def ping(_session: Any, _url: str, body: str | None, **_: Any) -> Any:
        if body and (error := next(refused, None)) is not None:
            raise error
        return answer

    home_ping.side_effect = ping
    before = len(sent(home_ping))
    hass.states.async_set(LEAK, "on")
    await passes(hass, freezer, 6)
    await settle(hass, freezer, 31)
    await settle(hass, freezer, 1)
    # The refused body, then a rebuilt one (a new seq), still a change.
    bodies = [json.loads(b) for b, _ in sent(home_ping)[before:]]
    assert [b["mode"] for b in bodies] == ["change", "change"]
    assert bodies[1]["seq"] > bodies[0]["seq"]
