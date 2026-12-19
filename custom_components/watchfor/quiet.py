"""A reload that keeps the entities' states (0.7.1).

Saving the options (or a watch from the dashboard) reloads the entry. Home
Assistant then writes "unavailable" for every entity on unload and the new
ones start "unknown" until their first value: two logbook lines each, and a
state change automations may react to. A quiet reload keeps each entity's
state as it is: the old entity leaves without writing anything, and the new
one writes its first value (no event when it is the same: its values are
there at once, the watches' verdicts and the host's reading carry over).

Only reloads this integration starts are quiet. Home Assistant's own start,
a restart, an entry removed or disabled: as Home Assistant does it.
"""

from __future__ import annotations

from datetime import timedelta
from typing import Any, Final, cast

from homeassistant.const import ATTR_RESTORED
from homeassistant.core import HassJob, HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity import Entity
from homeassistant.helpers.entity_platform import async_get_platforms
from homeassistant.helpers.event import async_call_later

from .const import DOMAIN

# Entry id → the entity ids that left quietly and haven't come back yet.
DATA_QUIET: Final = f"{DOMAIN}_quiet_reload"
# After the reload, when what didn't come back is settled.
QUIET_HOLD: Final = timedelta(minutes=2)
# The hass.data keys of what a quiet reload hands over (each: entry id → what
# the old run knew); dropped once the reload is over.
CARRIES: Final[set[str]] = set()


@callback
def mark_quiet(hass: HomeAssistant, entry_id: str) -> None:
    """The entry's next reload keeps its entities' states."""
    hass.data.setdefault(DATA_QUIET, {}).setdefault(entry_id, set())


def is_quiet(hass: HomeAssistant, entry_id: str) -> bool:
    """The entry is reloading quietly (what it knows goes on)."""
    return entry_id in hass.data.get(DATA_QUIET, {})


def carry_key(name: str) -> str:
    """The hass.data key of something a quiet reload hands over."""
    key = f"{DOMAIN}_{name}"
    CARRIES.add(key)
    return key


@callback
def take_carry(hass: HomeAssistant, key: str, entry_id: str) -> Any:
    """What a quiet reload handed over, taken once (None: start afresh).

    Only while the reload is still quiet: one left by a quiet reload whose
    setup failed is stale for any later start (a full reload, days on).
    """
    carried = hass.data.get(key, {}).pop(entry_id, None)
    return carried if is_quiet(hass, entry_id) else None


@callback
def drop_carries(hass: HomeAssistant, entry_id: str) -> None:
    """Forget what a quiet reload handed over and nothing took."""
    for key in CARRIES:
        hass.data.get(key, {}).pop(entry_id, None)


@callback
def async_quiet_reload(hass: HomeAssistant, entry_id: str) -> None:
    """Reload the entry, its entities' states kept."""
    mark_quiet(hass, entry_id)
    hass.config_entries.async_schedule_reload(entry_id)


@callback
def async_quiet_settle(hass: HomeAssistant, entry_id: str) -> None:
    """After the reload: what didn't come back says so, as Home Assistant would.

    A watch removed in the options: its entity left quietly and has no new
    one. Its state becomes "unavailable" (registered) or goes (not). What
    nothing took (the setup failed) goes too.
    """
    drop_carries(hass, entry_id)
    left = hass.data.get(DATA_QUIET, {}).pop(entry_id, None)
    if not left:
        return
    back = {
        entity_id
        for platform in async_get_platforms(hass, DOMAIN)
        if platform.config_entry is not None
        and platform.config_entry.entry_id == entry_id
        for entity_id in platform.entities
    }
    registry = er.async_get(hass)
    for entity_id in left - back:
        entry = registry.async_get(entity_id)
        if entry is not None and not entry.disabled:
            entry.write_unavailable_state(hass)
        else:
            hass.states.async_remove(entity_id)


@callback
def async_schedule_settle(hass: HomeAssistant, entry_id: str) -> None:
    """Settle the quiet reload once the new entities had time to come back."""
    if entry_id not in hass.data.get(DATA_QUIET, {}):
        return

    @callback
    def settle(_: Any) -> None:
        async_quiet_settle(hass, entry_id)

    async_call_later(
        hass,
        QUIET_HOLD.total_seconds(),
        HassJob(settle, "watchfor quiet reload settle", cancel_on_shutdown=True),
    )


class _KeepState:
    """The entity's registry entry, but leaving keeps the state (a quiet reload).

    Home Assistant writes "unavailable" (marked restored) through the entry
    when an entity leaves; this one writes the same state, only marked
    restored, so the new entity may take its place (no event to unavailable,
    no logbook line: the state itself doesn't change).
    """

    def __init__(self, entry: er.RegistryEntry, entity_id: str) -> None:
        self._entry = entry
        self._entity_id = entity_id

    @property
    def disabled(self) -> bool:
        return self._entry.disabled

    def write_unavailable_state(self, hass: HomeAssistant) -> None:
        """The same state, marked restored (the new entity may come in)."""
        state = hass.states.get(self._entity_id)
        if state is None:
            self._entry.write_unavailable_state(hass)
            return
        hass.states.async_set(
            self._entity_id,
            state.state,
            {**state.attributes, ATTR_RESTORED: True},
        )


class QuietReloadEntity(Entity):
    """An entity that keeps its state through the integration's own reloads."""

    async def async_will_remove_from_hass(self) -> None:
        """Leaving in a quiet reload: its state stays as it is."""
        await super().async_will_remove_from_hass()
        platform = getattr(self, "platform", None)
        config_entry = getattr(platform, "config_entry", None)
        left = self.hass.data.get(DATA_QUIET, {}).get(
            config_entry.entry_id if config_entry is not None else ""
        )
        entry = self.registry_entry
        if left is None or entry is None or entry.disabled:
            return
        left.add(self.entity_id)
        self.registry_entry = cast(
            "er.RegistryEntry", _KeepState(entry, self.entity_id)
        )
