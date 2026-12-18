"""0.6.5: failing integrations, who owns them and the user's decisions."""

from __future__ import annotations

from datetime import timedelta
from typing import Any
from unittest.mock import patch

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import MockConfigEntry

from custom_components.watchfor.const import (
    CONF_EXCLUDE_CONFIG_ENTRIES,
    CONF_EXCLUDE_DEVICES,
    CONF_MEDIA_COUNTED,
    CONF_SNOOZED_DEVICES,
    CONF_SNOOZED_ENTRIES,
    CONF_UNAVAILABLE_MINUTES,
    SNOOZE_UNTIL_LOADED,
    SNOOZE_UNTIL_ONLINE,
)
from custom_components.watchfor.home import _plain
from custom_components.watchfor.report import build_report, card_items
from custom_components.watchfor.watches import (
    ENTRY_REAUTH,
    ENTRY_RETRYING,
    ENTRY_SETUP_ERROR,
    ENTRY_UNREACHABLE,
    KIND_INTEGRATION,
    DeviceHealthEvaluator,
    SystemHealthEvaluator,
    entry_display_name,
)

REASON = "Could not connect to http://192.168.1.38:80/fsapi"


def _failing(
    hass: HomeAssistant,
    state: ConfigEntryState,
    *,
    domain: str = "frontier_silicon",
    title: str = "Philips TAM6805",
) -> MockConfigEntry:
    entry = MockConfigEntry(domain=domain, title=title)
    entry.add_to_hass(hass)
    entry.mock_state(hass, state, REASON)
    return entry


def _device(
    hass: HomeAssistant, entry: MockConfigEntry, name: str, *, radio: bool = False
) -> dr.DeviceEntry:
    """A device of ``entry``: a radio (a media player), else a sensor."""
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id, identifiers={(entry.domain, name)}, name=name
    )
    er.async_get(hass).async_get_or_create(
        "media_player" if radio else "sensor",
        entry.domain,
        f"{name}_e",
        device_id=device.id,
        config_entry=entry,
    )
    return device


def _system(hass: HomeAssistant, **options: Any) -> SystemHealthEvaluator:
    return SystemHealthEvaluator(hass, "system_health", "System", options)


def _integrations(evaluator: SystemHealthEvaluator, at: Any) -> list[Any]:
    """The failing integrations System health counts (after its grace)."""
    evaluator.evaluate(at)
    result = evaluator.evaluate(at + timedelta(minutes=20))
    return [i for i in result.items if i.kind == KIND_INTEGRATION]


async def test_an_unreachable_device_is_not_a_system_problem(
    hass: HomeAssistant,
) -> None:
    """A radio that's off (setup_retry) is Device health's, never System health's."""
    entry = _failing(hass, ConfigEntryState.SETUP_RETRY)
    _device(hass, entry, "Philips TAM6805", radio=True)
    now = dt_util.utcnow()
    assert _integrations(_system(hass), now) == []
    # Not loaded at all: the same.
    entry.mock_state(hass, ConfigEntryState.NOT_LOADED)
    assert _integrations(_system(hass), now) == []
    # Retrying without a device (a service): System health's, "retrying".
    service = _failing(hass, ConfigEntryState.SETUP_RETRY, domain="met", title="Home")
    found = _integrations(_system(hass), now)
    assert [(i.integration, i.entry_state) for i in found] == [("met", ENTRY_RETRYING)]
    service.mock_state(hass, ConfigEntryState.NOT_LOADED)


async def test_ignored_devices_take_their_integration_along(
    hass: HomeAssistant,
) -> None:
    """Only ignored devices: not counted; a mixed entry and none: counted."""
    now = dt_util.utcnow()
    only = _failing(hass, ConfigEntryState.SETUP_ERROR)
    sensor = _device(hass, only, "Hall sensor")
    assert len(_integrations(_system(hass), now)) == 1
    assert (
        _integrations(_system(hass, **{CONF_EXCLUDE_DEVICES: [sensor.id]}), now) == []
    )
    # Mixed: one ignored, one not.
    other = _device(hass, only, "Porch sensor")
    found = _integrations(_system(hass, **{CONF_EXCLUDE_DEVICES: [sensor.id]}), now)
    assert len(found) == 1
    assert set(found[0].device_ids) == {sensor.id, other.id}
    assert found[0].entry_state == ENTRY_SETUP_ERROR
    # Ignoring every device it has: not counted.
    assert (
        _integrations(
            _system(hass, **{CONF_EXCLUDE_DEVICES: [sensor.id, other.id]}), now
        )
        == []
    )
    only.mock_state(hass, ConfigEntryState.NOT_LOADED)
    # No devices at all: the integration itself, counted (only its own Ignore).
    bare = _failing(hass, ConfigEntryState.SETUP_ERROR, domain="nodevices")
    found = _integrations(_system(hass, **{CONF_EXCLUDE_DEVICES: [sensor.id]}), now)
    assert [i.integration for i in found] == ["nodevices"]
    bare.mock_state(hass, ConfigEntryState.NOT_LOADED)


async def test_a_tv_speaker_or_radio_not_counted(hass: HomeAssistant) -> None:
    """The switch for TVs, speakers and consoles covers its integration too."""
    now = dt_util.utcnow()
    entry = _failing(hass, ConfigEntryState.SETUP_ERROR)
    radio = _device(hass, entry, "Philips TAM6805", radio=True)
    assert _integrations(_system(hass), now) == []
    # Counted anyway, or the switch off: counted.
    assert (
        len(_integrations(_system(hass, **{CONF_MEDIA_COUNTED: [radio.id]}), now)) == 1
    )
    assert len(_integrations(_system(hass, ignore_media_devices=False), now)) == 1
    entry.mock_state(hass, ConfigEntryState.NOT_LOADED)


async def test_cloud_and_sign_in_are_system_health(hass: HomeAssistant) -> None:
    """A cloud service retrying, and an integration asking to sign in again."""
    now = dt_util.utcnow()
    cloud = _failing(hass, ConfigEntryState.SETUP_RETRY, domain="tuya", title="me")
    _device(hass, cloud, "Plug")
    with patch("custom_components.watchfor.watches._cloud", return_value=True):
        found = _integrations(_system(hass), now)
    assert [i.entry_state for i in found] == [ENTRY_RETRYING]
    cloud.mock_state(hass, ConfigEntryState.NOT_LOADED)
    auth = _failing(hass, ConfigEntryState.SETUP_ERROR, domain="ring", title="Ring")
    _device(hass, auth, "Doorbell")
    with patch("custom_components.watchfor.watches.needs_reauth", return_value=True):
        evaluator = _system(hass)
        found = _integrations(evaluator, now)
        reason = evaluator.evaluate(now + timedelta(minutes=21)).reason
    assert [i.entry_state for i in found] == [ENTRY_REAUTH]
    assert "needs re-authentication" in reason
    auth.mock_state(hass, ConfigEntryState.NOT_LOADED)


async def test_cloud_integration_lookup(hass: HomeAssistant) -> None:
    """An integration that isn't loaded is no cloud; a cloud one is."""
    from custom_components.watchfor.watches import _cloud  # noqa: PLC0415

    assert _cloud(hass, "not_there") is False

    class _Integration:
        iot_class = "cloud_polling"

    with patch(
        "custom_components.watchfor.watches.async_get_loaded_integration",
        return_value=_Integration(),
    ):
        assert _cloud(hass, "tuya") is True


async def test_the_title_and_ha_reason_stay_in_home_assistant(
    hass: HomeAssistant,
) -> None:
    """The card gets them; WatchFor never does (legacy or home report)."""
    now = dt_util.utcnow()
    entry = _failing(hass, ConfigEntryState.SETUP_ERROR, title="Philips TAM6805")
    device = _device(hass, entry, "Hall sensor")
    evaluator = _system(hass)
    evaluator.evaluate(now)
    result = evaluator.evaluate(now + timedelta(minutes=20))
    item = next(i for i in result.items if i.kind == KIND_INTEGRATION)
    row = card_items([item])[0]
    assert row["entry_id"] == entry.entry_id
    assert row["title"] == "Philips TAM6805"
    assert row["detail"] == REASON
    assert row["device_ids"] == [device.id]
    assert row["entry_state"] == ENTRY_SETUP_ERROR
    report = build_report(
        source_name="Home",
        version="0.6.5",
        ok=False,
        summary=result.reason,
        items=result.items,
    )
    plain = repr(_plain(item))
    for secret in ("192.168", "Philips", "TAM6805"):
        assert secret not in report
        assert secret not in plain
        assert secret not in result.reason
    assert entry_display_name(hass, entry.entry_id) == (
        "Philips TAM6805 (frontier_silicon)"
    )
    assert entry_display_name(hass, "gone") == "gone"
    entry.mock_state(hass, ConfigEntryState.NOT_LOADED)


async def test_an_integration_ignored_for_good_until_back_or_for_hours(
    hass: HomeAssistant,
) -> None:
    """Ignored: not counted; a snooze ends when it loads or its hours are over."""
    now = dt_util.utcnow()
    entry = _failing(hass, ConfigEntryState.SETUP_ERROR, domain="nodevices")
    assert (
        _integrations(
            _system(hass, **{CONF_EXCLUDE_CONFIG_ENTRIES: [entry.entry_id]}), now
        )
        == []
    )
    # Until it's back: not counted while it fails...
    evaluator = _system(
        hass, **{CONF_SNOOZED_ENTRIES: {entry.entry_id: SNOOZE_UNTIL_LOADED}}
    )
    assert _integrations(evaluator, now) == []
    assert evaluator.rearmed_entries == set()
    # ...and over once it loads: the next failure counts.
    entry.mock_state(hass, ConfigEntryState.LOADED)
    evaluator.evaluate(now + timedelta(minutes=30))
    assert evaluator.rearmed_entries == {entry.entry_id}
    assert evaluator.snoozed_entries == {}
    entry.mock_state(hass, ConfigEntryState.SETUP_ERROR, REASON)
    assert len(_integrations(evaluator, now + timedelta(minutes=40))) == 1
    # For 24 hours: over at its time even if it still fails.
    until = (now + timedelta(hours=24)).isoformat()
    evaluator = _system(hass, **{CONF_SNOOZED_ENTRIES: {entry.entry_id: until}})
    assert _integrations(evaluator, now) == []
    assert len(_integrations(evaluator, now + timedelta(hours=25))) == 1
    assert evaluator.rearmed_entries == {entry.entry_id}
    # A snooze of an integration that was removed, or a broken time: over.
    evaluator = _system(
        hass,
        **{CONF_SNOOZED_ENTRIES: {"gone": SNOOZE_UNTIL_LOADED, entry.entry_id: "x"}},
    )
    evaluator.evaluate(now)
    assert evaluator.rearmed_entries == {"gone", entry.entry_id}
    entry.mock_state(hass, ConfigEntryState.NOT_LOADED)


def _health(hass: HomeAssistant, **options: Any) -> DeviceHealthEvaluator:
    return DeviceHealthEvaluator(
        hass, "device_health", "x", {CONF_UNAVAILABLE_MINUTES: 5, **options}
    )


def _stuck(hass: HomeAssistant, entry: MockConfigEntry, **options: Any) -> Any:
    """Device health after an integration that ran yesterday kept failing."""
    evaluator = _health(hass, **options)
    now = dt_util.utcnow()
    evaluator.memory.data["loaded"] = {
        entry.entry_id: (now - timedelta(days=1)).isoformat()
    }
    evaluator.evaluate(now)
    result = evaluator.evaluate(now + timedelta(minutes=10))
    return evaluator, result


async def test_device_health_owns_an_unreachable_device(hass: HomeAssistant) -> None:
    """Its delay, its card facts, and the user's decisions about it."""
    entry = _failing(hass, ConfigEntryState.SETUP_RETRY, domain="shelly")
    plug = _device(hass, entry, "Plug")
    evaluator, result = _stuck(hass, entry)
    assert list(evaluator.stuck) != []
    row = next(i for i in result.items if i.kind == KIND_INTEGRATION)
    assert (row.entry_id, row.entry_state, row.detail) == (
        entry.entry_id,
        ENTRY_UNREACHABLE,
        REASON,
    )
    assert row.device_ids == (plug.id,)
    # Muted until back online, or the integration ignored or snoozed: no.
    for options in (
        {CONF_SNOOZED_DEVICES: {plug.id: SNOOZE_UNTIL_ONLINE}},
        {CONF_EXCLUDE_CONFIG_ENTRIES: [entry.entry_id]},
        {CONF_SNOOZED_ENTRIES: {entry.entry_id: SNOOZE_UNTIL_LOADED}},
    ):
        evaluator, result = _stuck(hass, entry, **options)
        assert evaluator.stuck == {}
        assert result.ok is True
    # A setup error is System health's: not "can't reach its device".
    entry.mock_state(hass, ConfigEntryState.SETUP_ERROR, REASON)
    evaluator, _ = _stuck(hass, entry)
    assert evaluator.stuck == {}
    entry.mock_state(hass, ConfigEntryState.NOT_LOADED)


async def test_a_radio_that_is_off_is_listed_not_counted(hass: HomeAssistant) -> None:
    """A TV, speaker or radio behind an unreachable integration: quietly."""
    entry = _failing(hass, ConfigEntryState.SETUP_RETRY)
    radio = _device(hass, entry, "Philips TAM6805", radio=True)
    evaluator, result = _stuck(hass, entry)
    assert evaluator.stuck == {}
    assert result.ok is True
    assert [d for d, _, _ in evaluator.media_left_out] == [radio.id]
    quiet = [i for i in result.items if i.quiet]
    assert [(i.device_id, i.hint) for i in quiet] == [(radio.id, "speaker")]
    # Counted anyway: counted.
    evaluator, result = _stuck(hass, entry, **{CONF_MEDIA_COUNTED: [radio.id]})
    assert list(evaluator.stuck) != []
    # The switch off: counted too.
    evaluator, _ = _stuck(hass, entry, ignore_media_devices=False)
    assert list(evaluator.stuck) != []
    entry.mock_state(hass, ConfigEntryState.NOT_LOADED)
