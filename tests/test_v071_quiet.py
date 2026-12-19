"""0.7.1: an options save that reloads keeps every entity's state."""

from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock

from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers import entity_registry as er

from custom_components.watchfor.const import DOMAIN
from custom_components.watchfor.quiet import (
    DATA_QUIET,
    async_quiet_settle,
    async_schedule_settle,
    mark_quiet,
)

from .conftest import MockClient, make_config_entry, setup_entry
from .test_home import home_ping  # noqa: F401
from .test_options_flow import _configure, _finish, _open, _schema


def _watchfor_ids(hass: HomeAssistant, entry_id: str) -> set[str]:
    return {
        e.entity_id
        for e in er.async_entries_for_config_entry(er.async_get(hass), entry_id)
    }


async def test_an_options_save_never_flaps_the_entities(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
) -> None:
    """A save that reloads: no entity goes unavailable or unknown.

    The same boot goes on, and nothing is sent to WatchFor when the checks
    didn't change.
    """
    entry = await setup_entry(hass, make_config_entry())
    # Saved once as the form has it (its defaults stored).
    result = await _open(hass, entry, "advanced")
    defaults = {
        name: key.default()
        for name, key in _schema(result).items()
        if callable(getattr(key, "default", None)) and key.default() is not None
    }
    await _finish(hass, await _configure(hass, result, defaults))
    # The entities that have a state (some are off by default).
    ids = {i for i in _watchfor_ids(hass, entry.entry_id) if hass.states.get(i)}
    assert len(ids) > 10
    before = {i: hass.states.get(i) for i in ids}
    boot = entry.runtime_data.heartbeats.home.boot
    heartbeats = entry.runtime_data.heartbeats
    mock_client.put_home_checks.reset_mock()
    mock_client.create_home.reset_mock()
    seen: list[tuple[str, str | None, str | None]] = []

    @callback
    def changed(event: Event[Any]) -> None:
        if event.data["entity_id"] in ids:
            old, new = event.data["old_state"], event.data["new_state"]
            seen.append(
                (
                    event.data["entity_id"],
                    old.state if old else None,
                    new.state if new else None,
                )
            )

    unsub = hass.bus.async_listen("state_changed", changed)
    result = await _open(hass, entry, "advanced")
    await _finish(
        hass, await _configure(hass, result, {**defaults, "restart_grace_minutes": 20})
    )
    unsub()
    # It reloaded (a new manager), quietly.
    assert entry.runtime_data.heartbeats is not heartbeats
    assert entry.runtime_data.heartbeats.home.boot == boot
    # Never to "unavailable" or "unknown" (or removed): a state already
    # unknown (a button never pressed) stays so, nothing else changes.
    assert not [
        s
        for s in seen
        if s[2] in (STATE_UNAVAILABLE, STATE_UNKNOWN, None) and s[1] != s[2]
    ], seen
    assert all(old == new for _, old, new in seen), seen
    # Every state value is as it was (only attributes may change).
    for entity_id, state in before.items():
        assert hass.states.get(entity_id).state == state.state, entity_id
    mock_client.put_home_checks.assert_not_awaited()
    mock_client.create_home.assert_not_awaited()
    # Settled: nothing left out, nothing pending.
    async_quiet_settle(hass, entry.entry_id)
    assert entry.entry_id not in hass.data.get(DATA_QUIET, {})


async def test_what_does_not_come_back_says_so(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> None:
    """A watch removed in a quiet reload: its entity is "unavailable" then.

    Registered: as Home Assistant would; never registered: gone.
    """
    entry = await setup_entry(hass, make_config_entry())
    mark_quiet(hass, entry.entry_id)
    left = hass.data[DATA_QUIET][entry.entry_id]
    registered = next(
        i for i in _watchfor_ids(hass, entry.entry_id) if hass.states.get(i)
    )
    left.update({"sensor.watchfor_never_registered", registered})
    hass.states.async_set("sensor.watchfor_never_registered", "1")
    # The registered one is still loaded: it came back, nothing written.
    state = hass.states.get(registered).state
    async_quiet_settle(hass, entry.entry_id)
    assert hass.states.get(registered).state == state
    assert hass.states.get("sensor.watchfor_never_registered") is None
    # Nothing marked: nothing to settle (and settling twice is fine).
    async_quiet_settle(hass, entry.entry_id)
    async_schedule_settle(hass, entry.entry_id)
    # A registered entity that didn't come back: unavailable.
    gone = er.async_get(hass).async_get_or_create(
        "sensor", DOMAIN, "gone-watch", config_entry=entry
    )
    hass.states.async_set(gone.entity_id, "5")
    mark_quiet(hass, entry.entry_id)
    hass.data[DATA_QUIET][entry.entry_id].add(gone.entity_id)
    async_quiet_settle(hass, entry.entry_id)
    assert hass.states.get(gone.entity_id).state == STATE_UNAVAILABLE


async def test_only_a_quiet_reload_carries_anything(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
) -> None:
    """Unloaded otherwise (disabled, removed, a plain reload): nothing carried.

    The entities then go unavailable as Home Assistant has them, and the
    next start begins from nothing (the start hold rules as ever).
    """
    from custom_components.watchfor.heartbeats import (  # noqa: PLC0415
        DATA_RESULTS_CARRY,
    )
    from custom_components.watchfor.host import DATA_HOST_CARRY  # noqa: PLC0415

    entry = await setup_entry(hass, make_config_entry())
    ids = {i for i in _watchfor_ids(hass, entry.entry_id) if hass.states.get(i)}
    await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.entry_id not in hass.data.get(DATA_RESULTS_CARRY, {})
    assert entry.entry_id not in hass.data.get(DATA_HOST_CARRY, {})
    assert {hass.states.get(i).state for i in ids} == {STATE_UNAVAILABLE}
