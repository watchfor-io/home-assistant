"""0.4.3: sensors keep their class and name; a watch never says OK about nothing."""

from __future__ import annotations

from datetime import timedelta
from typing import Any
from unittest.mock import AsyncMock

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import CoreState, HomeAssistant
from homeassistant.helpers import (
    device_registry as dr,
    entity_registry as er,
    issue_registry as ir,
)
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import MockConfigEntry

from custom_components.watchfor.const import DOMAIN
from custom_components.watchfor.values import build_item
from custom_components.watchfor.watches import (
    MISSING_GRACE,
    CustomEvaluator,
    WatchSpec,
)

from .conftest import (
    WATCH_KEY,
    MockClient,
    entry_options,
    make_config_entry,
    setup_entry,
)

SALT = "0123456789abcdef0123456789abcdef"


def _leak_sensor(hass: HomeAssistant, **entity: Any) -> tuple[MockConfigEntry, str]:
    z2m = MockConfigEntry(domain="mqtt")
    z2m.add_to_hass(hass)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=z2m.entry_id,
        identifiers={("mqtt", "leak1")},
        name="Water leak detector 1",
    )
    entity_id = (
        er.async_get(hass)
        .async_get_or_create(
            "binary_sensor",
            "mqtt",
            "leak1_moisture",
            device_id=device.id,
            suggested_object_id="water_leak_detector_1_moisture",
            **entity,
        )
        .entity_id
    )
    return z2m, entity_id


async def test_unavailable_leak_sensor_keeps_its_class(hass: HomeAssistant) -> None:
    """Unavailable: class from the registry, values scope, the person's name."""
    _, entity_id = _leak_sensor(hass, original_device_class="moisture")
    hass.states.async_set(entity_id, "unavailable", {})
    item = build_item(hass, entity_id, SALT)
    assert item is not None
    assert (item.device_class, item.scope, item.available) == (
        "moisture",
        "full",
        False,
    )
    assert item.safety
    # No state and no names in the registry: the device's name.
    assert item.name == "Water leak detector 1"


async def test_restored_state_keeps_its_class(hass: HomeAssistant) -> None:
    """A restored placeholder (integration not started): class and name stay."""
    _, entity_id = _leak_sensor(hass)
    hass.states.async_set(
        entity_id,
        "unavailable",
        {
            "restored": True,
            "device_class": "moisture",
            "friendly_name": "Bathroom leak",
        },
    )
    item = build_item(hass, entity_id, SALT)
    assert item is not None
    assert (item.device_class, item.name, item.scope) == (
        "moisture",
        "Bathroom leak",
        "full",
    )


async def test_entity_gone_from_home_assistant(hass: HomeAssistant) -> None:
    """No registry entry, no state: what a removed entry's settings kept, else as before."""
    gone = build_item(hass, "binary_sensor.water_leak_old", SALT)
    assert gone is not None
    assert (gone.device_class, gone.name, gone.scope) == (
        None,
        "binary_sensor.water_leak_old",
        "availability",
    )
    assert gone.key_from_entity_id
    registry = er.async_get(hass)
    _, entity_id = _leak_sensor(hass)
    registry.async_update_entity(
        entity_id, device_class="moisture", name="Kitchen leak"
    )
    registry.async_remove(entity_id)
    removed = build_item(hass, entity_id, SALT)
    assert removed is not None
    assert (removed.device_class, removed.name, removed.scope) == (
        "moisture",
        "Kitchen leak",
        "full",
    )


def _spec(*entity_ids: str) -> WatchSpec:
    return WatchSpec.from_dict(
        {
            "id": "leak01",
            "name": "Water leak",
            "target": {"entity_id": list(entity_ids)},
            "condition": "state_is",
            "value": "on",
            "severity": "critical",
        }
    )


async def test_some_missing_is_a_note_all_missing_a_problem(
    hass: HomeAssistant,
) -> None:
    """Some gone: judged on the rest, with a note. All gone: the watch fails."""
    _, present = _leak_sensor(hass, original_device_class="moisture")
    hass.states.async_set(present, "off")
    evaluator = CustomEvaluator(hass, _spec(present, "binary_sensor.gone"))
    await evaluator.async_start(lambda: None)
    now = dt_util.utcnow()
    # Entities may still be coming: OK, nothing missing yet.
    early = evaluator.evaluate(now)
    assert early.ok is True
    assert evaluator.missing == []
    later = now + MISSING_GRACE
    result = evaluator.evaluate(later)
    assert result.ok is True
    assert result.reason == (
        "1 watched, all OK. No longer in Home Assistant (1): binary_sensor.gone"
    )
    assert evaluator.missing == ["binary_sensor.gone"]
    assert all(i.ok for i in result.items)
    # A real problem of the rest fails it, the note goes along.
    hass.states.async_set(present, "on")
    result = evaluator.evaluate(later)
    assert result.ok is False
    assert result.problems == 1
    assert result.reason.startswith("Problems (1): ")
    assert result.reason.endswith(
        ". No longer in Home Assistant (1): binary_sensor.gone"
    )
    evaluator.stop()

    blind = CustomEvaluator(hass, _spec("binary_sensor.a", "binary_sensor.b"))
    await blind.async_start(lambda: None)
    start = dt_util.utcnow() + MISSING_GRACE
    assert blind.evaluate(start).ok is True
    result = blind.evaluate(start + MISSING_GRACE)
    assert result.ok is False
    assert result.problems == 2
    assert result.reason == (
        "No longer in Home Assistant (2): binary_sensor.a, binary_sensor.b"
    )
    assert [(i.name, i.state, i.ok) for i in result.items] == [
        ("binary_sensor.a", "missing", False),
        ("binary_sensor.b", "missing", False),
    ]
    blind.stop()


async def test_missing_counts_only_when_gone_on_end(hass: HomeAssistant) -> None:
    """A re-paired device or reloaded entity is back in moments: no fail."""
    hass.states.async_set("binary_sensor.leak", "off")
    evaluator = CustomEvaluator(hass, _spec("binary_sensor.leak"))
    await evaluator.async_start(lambda: None)
    t = dt_util.utcnow() + MISSING_GRACE + timedelta(minutes=1)
    assert evaluator.evaluate(t).ok is True
    # Gone for 40 s after the start grace, then back.
    hass.states.async_remove("binary_sensor.leak")
    assert evaluator.evaluate(t).ok is True
    assert evaluator.evaluate(t + timedelta(seconds=40)).ok is True
    hass.states.async_set("binary_sensor.leak", "off")
    assert evaluator.evaluate(t + timedelta(seconds=41)).ok is True
    assert evaluator.missing == []
    # Gone again: the clock starts over; 16 minutes on end counts.
    hass.states.async_remove("binary_sensor.leak")
    gone_at = t + timedelta(minutes=1)
    assert evaluator.evaluate(gone_at).ok is True
    assert evaluator.evaluate(gone_at + timedelta(minutes=14)).ok is True
    assert evaluator.evaluate(gone_at + timedelta(minutes=16)).ok is False
    assert evaluator.missing == ["binary_sensor.leak"]
    evaluator.stop()

    # The watch's own "for" is longer: that's the wait.
    slow = CustomEvaluator(
        hass,
        WatchSpec.from_dict(
            {
                "id": "leak02",
                "name": "Leak",
                "target": {"entity_id": ["binary_sensor.leak"]},
                "condition": "state_is",
                "value": "on",
                "for_minutes": 30,
            }
        ),
    )
    await slow.async_start(lambda: None)
    assert slow.evaluate(gone_at).ok is True
    assert slow.evaluate(gone_at + timedelta(minutes=16)).ok is True
    assert slow.evaluate(gone_at + timedelta(minutes=31)).ok is False
    # While Home Assistant isn't running, nothing counts as missing.
    hass.set_state(CoreState.stopping)
    try:
        assert slow.evaluate(gone_at + timedelta(minutes=32)).ok is True
    finally:
        hass.set_state(CoreState.running)
    slow.stop()


async def test_repairs_issue_and_card(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: Any,
) -> None:
    """A Repairs issue while missing, gone once fixed; the card gets the list."""
    watch = {
        "id": WATCH_KEY.removeprefix("watch_"),
        "name": "Water leak",
        "target": {"entity_id": ["binary_sensor.gone_leak"]},
        "condition": "state_is",
        "value": "on",
        "severity": "critical",
    }
    entry = await setup_entry(
        hass, make_config_entry(options=entry_options(watches=[watch]))
    )
    manager = entry.runtime_data.heartbeats
    runner = manager.runners[WATCH_KEY]
    issue_id = f"watch_missing_{entry.entry_id}_{WATCH_KEY}"
    freezer.tick(MISSING_GRACE + timedelta(seconds=1))
    await manager._evaluate_and_ping(runner, force=True)
    issue = ir.async_get(hass).async_get_issue(DOMAIN, issue_id)
    assert issue is not None
    assert issue.translation_placeholders == {
        "watch": "Water leak",
        "count": "1",
        "entities": "binary_sensor.gone_leak",
    }
    payload = next(w for w in manager.watches_payload() if w["id"] == WATCH_KEY)
    assert payload["missing"] == ["binary_sensor.gone_leak"]
    assert payload["state"] == "failing"
    # Unchanged: not raised again.
    await manager._evaluate_and_ping(runner, force=True)

    # The entity is back: the issue goes at the next start.
    hass.states.async_set("binary_sensor.gone_leak", "off")
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is None

    # Back to missing, raised again; and cleared when it reappears while running.
    hass.states.async_remove("binary_sensor.gone_leak")
    manager = entry.runtime_data.heartbeats
    runner = manager.runners[WATCH_KEY]
    await manager._evaluate_and_ping(runner, force=True)
    freezer.tick(MISSING_GRACE + timedelta(seconds=1))
    await manager._evaluate_and_ping(runner, force=True)
    assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is not None
    hass.states.async_set("binary_sensor.gone_leak", "off")
    await manager._evaluate_and_ping(runner, force=True)
    assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is None

    # A removed watch's issue goes at start; all go with the entry.
    hass.states.async_remove("binary_sensor.gone_leak")
    await manager._evaluate_and_ping(runner, force=True)
    freezer.tick(MISSING_GRACE + timedelta(seconds=1))
    await manager._evaluate_and_ping(runner, force=True)
    stale = f"watch_missing_{entry.entry_id}_watch_old"
    ir.async_create_issue(
        hass,
        DOMAIN,
        stale,
        is_fixable=False,
        severity=ir.IssueSeverity.WARNING,
        translation_key="watch_entities_missing",
        translation_placeholders={"watch": "x", "count": "1", "entities": "y"},
    )
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert ir.async_get(hass).async_get_issue(DOMAIN, stale) is None
    assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is not None
    assert await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is None


async def test_missing_waits_longer_while_starting(
    hass: HomeAssistant, mock_client: MockClient, mock_send_ping: AsyncMock
) -> None:
    """Set up while Home Assistant starts: the restart grace comes on top."""
    hass.set_state(CoreState.starting)
    try:
        entry = await setup_entry(hass, make_config_entry(options=entry_options()))
    finally:
        hass.set_state(CoreState.running)
    evaluator = entry.runtime_data.heartbeats.runners[WATCH_KEY].evaluator
    assert isinstance(evaluator, CustomEvaluator)
    assert evaluator.missing_after - dt_util.utcnow() > MISSING_GRACE + timedelta(
        minutes=14
    )
    assert entry.state is ConfigEntryState.LOADED
