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


async def test_missing_entities_are_never_ok(hass: HomeAssistant) -> None:
    """After the grace: some missing → a problem next to the rest; all missing → a problem."""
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
    assert result.ok is False
    assert result.reason == "No longer in Home Assistant (1): binary_sensor.gone"
    assert evaluator.missing == ["binary_sensor.gone"]
    assert [(i.name, i.state, i.ok) for i in result.items if not i.ok] == [
        ("binary_sensor.gone", "missing", False)
    ]
    # And a real problem as well.
    hass.states.async_set(present, "on")
    result = evaluator.evaluate(later)
    assert result.problems == 2
    assert result.reason.startswith("Problems (1): ")
    assert result.reason.endswith(
        ". No longer in Home Assistant (1): binary_sensor.gone"
    )
    evaluator.stop()

    everything_gone = CustomEvaluator(hass, _spec("binary_sensor.a", "binary_sensor.b"))
    await everything_gone.async_start(lambda: None)
    result = everything_gone.evaluate(dt_util.utcnow() + MISSING_GRACE)
    assert result.ok is False
    assert result.problems == 2
    everything_gone.stop()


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
    freezer.tick(MISSING_GRACE + timedelta(seconds=1))
    await manager._evaluate_and_ping(runner, force=True)
    assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is not None
    hass.states.async_set("binary_sensor.gone_leak", "off")
    await manager._evaluate_and_ping(runner, force=True)
    assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is None

    # A removed watch's issue goes at start; all go with the entry.
    hass.states.async_remove("binary_sensor.gone_leak")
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
