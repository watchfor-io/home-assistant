"""Repair flows.

An integration that looks abandoned, or that ran lately and keeps failing
to start; sensors gone from Home Assistant (0.5.0): replace, remove or
wait, one watch at a time or a whole move from one integration to another
at once; a waiting watch's sensor that showed up again; the home removed in
WatchFor (add it again).
"""

from __future__ import annotations

import logging
from typing import Any, cast

from homeassistant.components.repairs import RepairsFlow, RepairsFlowResult
from homeassistant.const import CONF_API_KEY
from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.selector import (
    EntitySelector,
    EntitySelectorConfig,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)
import probatio

from .abandoned import STUCK_ISSUE_PREFIX, keep_watching, stop_watching
from .api import WatchForAuthenticationError, WatchForClient, WatchForError
from .const import (
    AUTH_OAUTH,
    CONF_AUTH_TYPE,
    CONF_EXCLUDE_DEVICES,
    CONF_HOME,
    CONF_SERVER,
    CONF_WATCHES,
    DEFAULT_SERVER,
    DOMAIN,
    SIGNAL_STATUS_UPDATED,
    USER_AGENT,
    markdown_text,
)
from .discovery import watch_name
from .fixes import REMOVE, REPLACE, WAIT, Fix, apply_fixes, async_save
from .gone import (
    MOVED_ISSUE_PREFIX,
    NEW_SENSOR_ISSUE_PREFIX,
    WAITING_ISSUE_PREFIX,
    GoneSensors,
)
from .home import ISSUE_HOME_BLOCKED, ISSUE_UNMERGED, REFUSAL_KEYS
from .safety import (
    ISSUE_PREFIX as SAFETY_ISSUE_PREFIX,
    add_to_watch,
    issue_data,
    sensor_name,
)
from .sensors import display_name
from .watches import CustomEvaluator, WatchSpec
from .z2m import (
    ISSUE_PREFIX as Z2M_ISSUE_PREFIX,
    STATE_RESTART,
    Z2mAvailability,
    Z2mError,
)

LOGGER = logging.getLogger(__name__)


def _opening(user_input: dict[str, Any] | None) -> bool:
    """The fix flow just opened: show its form (never act on the first call).

    Home Assistant (2026.x) opens a fix flow's first step with
    ``{"issue_id": …}`` as its input, older versions with nothing; a submit
    of an empty form is ``{}``.
    """
    return user_input is None or "issue_id" in user_input


class AbandonedIntegrationFlow(RepairsFlow):
    """'Looks like you stopped using <integration>': stop or keep watching it.

    Only WatchFor's own options change; the other integration is never deleted
    or disabled (Home Assistant's own Delete/Disable also clears this).
    """

    def __init__(self, entry_id: str, domain: str, name: str) -> None:
        """Remember the integration."""
        self.entry_id = entry_id
        self.domain = domain
        self.name = name

    async def async_step_init(
        self, user_input: dict[str, str] | None = None
    ) -> RepairsFlowResult:
        """Ask what to do."""
        return self.async_show_menu(
            step_id="init",
            menu_options=["stop_watching", "keep_watching"],
            description_placeholders={"name": self.name, "domain": self.domain},
        )

    def _entry(self) -> Any:
        entry = self.hass.config_entries.async_get_entry(self.entry_id)
        return entry if entry is not None and entry.domain == DOMAIN else None

    async def async_step_stop_watching(
        self, user_input: dict[str, str] | None = None
    ) -> RepairsFlowResult:
        """Leave the integration out of device health, then reload."""
        if (entry := self._entry()) is None:
            return self.async_abort(
                reason="failed", description_placeholders={"error": "not found"}
            )
        self.hass.config_entries.async_update_entry(
            entry, options=stop_watching(entry.options, self.domain)
        )
        LOGGER.info(
            "Options changed from Repairs: device health no longer watches %s",
            self.domain,
        )
        self.hass.config_entries.async_schedule_reload(entry.entry_id)
        return self.async_create_entry(data={})

    async def async_step_keep_watching(
        self, user_input: dict[str, str] | None = None
    ) -> RepairsFlowResult:
        """Remember the answer; no reload needed."""
        if (entry := self._entry()) is None:
            return self.async_abort(
                reason="failed", description_placeholders={"error": "not found"}
            )
        self.hass.config_entries.async_update_entry(
            entry, options=keep_watching(entry.options, self.domain)
        )
        LOGGER.info(
            "Options changed from Repairs: keep watching %s (not suggested again)",
            self.domain,
        )
        async_dispatcher_send(self.hass, SIGNAL_STATUS_UPDATED)
        return self.async_create_entry(data={})


class IntegrationDownFlow(AbandonedIntegrationFlow):
    """'<integration> isn't running': stop watching its devices.

    Disabling or deleting the integration in Home Assistant closes it too
    (the issue says how); stopping is undone under Configure.
    """

    async def async_step_init(
        self, user_input: dict[str, str] | None = None
    ) -> RepairsFlowResult:
        """One answer: leave its devices (and batteries) out of device health."""
        return self.async_show_menu(
            step_id="init",
            menu_options=["stop_watching"],
            description_placeholders={"name": self.name, "domain": self.domain},
        )


class EntryDownFlow(IntegrationDownFlow):
    """One entry of an integration with one per device: stop watching it.

    Only that entry's devices go to "Ignore these devices" (undone under
    Configure); the integration's other devices stay watched.
    """

    def __init__(
        self, entry_id: str, domain: str, name: str, devices: list[str]
    ) -> None:
        """Remember the entry's devices."""
        super().__init__(entry_id, domain, name)
        self.devices = devices

    async def async_step_stop_watching(
        self, user_input: dict[str, str] | None = None
    ) -> RepairsFlowResult:
        """Leave its devices out of device health, then reload."""
        if (entry := self._entry()) is None:
            return self.async_abort(
                reason="failed", description_placeholders={"error": "not found"}
            )
        excluded = sorted(
            {*(entry.options.get(CONF_EXCLUDE_DEVICES) or []), *self.devices}
        )
        self.hass.config_entries.async_update_entry(
            entry, options={**entry.options, CONF_EXCLUDE_DEVICES: excluded}
        )
        LOGGER.info(
            "Options changed from Repairs: device health no longer watches "
            "%d device(s) of one %s entry",
            len(self.devices),
            self.domain,
        )
        self.hass.config_entries.async_schedule_reload(entry.entry_id)
        return self.async_create_entry(data={})


class SensorSteps:
    """Fix gone sensors one at a time: the suggestion, another, remove or wait.

    A mixin for Repairs and the options flow; ``_async_done`` finishes.
    """

    hass: HomeAssistant
    entry_id: str
    queue: list[tuple[str, str]]
    fixes: list[Fix]

    def _manager_gone(self) -> GoneSensors | None:
        entry = self.hass.config_entries.async_get_entry(self.entry_id)
        runtime = getattr(entry, "runtime_data", None) if entry else None
        heartbeats = getattr(runtime, "heartbeats", None)
        return heartbeats.gone if heartbeats is not None else None

    def _watch_name(self, key: str) -> str:
        entry = self.hass.config_entries.async_get_entry(self.entry_id)
        for raw in (entry.options.get(CONF_WATCHES) or []) if entry else []:
            if WatchSpec.from_dict(raw).key == key:
                return watch_name(self.hass, str(raw.get("name") or key))
        return key

    def _name(self, entity_id: str) -> str:
        gone = self._manager_gone()
        snap = gone.memory.snapshots.get(entity_id) if gone else None
        return display_name(self.hass, entity_id, snap)

    async def _async_done(self) -> Any:
        """Override: store the fixes."""
        raise NotImplementedError

    async def _async_next(self) -> Any:
        self.queue.pop(0)
        if self.queue:
            return await self.async_step_sensor()
        return await self._async_done()

    async def async_step_sensor(self, user_input: dict[str, Any] | None = None) -> Any:
        """One gone sensor: what to do with it."""
        if not self.queue:
            return await self._async_done()
        key, entity_id = self.queue[0]
        gone = self._manager_gone()
        best = gone.suggestion(key, entity_id) if gone else None
        menu = (["use_suggestion"] if best else []) + ["replace", "remove", "wait"]
        return cast(Any, self).async_show_menu(
            step_id="sensor",
            menu_options=menu,
            description_placeholders={
                "name": self._name(entity_id),
                "entity_id": entity_id,
                "watch": self._watch_name(key),
                "suggestion": best.name if best else "",
                "suggestion_id": best.entity_id if best else "",
            },
        )

    async def async_step_use_suggestion(
        self, user_input: dict[str, Any] | None = None
    ) -> Any:
        """Take the suggested sensor."""
        key, entity_id = self.queue[0]
        gone = self._manager_gone()
        best = gone.suggestion(key, entity_id) if gone else None
        if best is None:
            return await self.async_step_replace()
        self.fixes.append(Fix(key, entity_id, REPLACE, best.entity_id))
        return await self._async_next()

    async def async_step_replace(self, user_input: dict[str, Any] | None = None) -> Any:
        """Pick the sensor that takes its place."""
        key, entity_id = self.queue[0]
        gone = self._manager_gone()
        if user_input is not None and user_input.get("replacement"):
            self.fixes.append(
                Fix(key, entity_id, REPLACE, str(user_input["replacement"]))
            )
            return await self._async_next()
        snap = (gone.memory.snapshots.get(entity_id) if gone else None) or {}
        found = gone.candidates(key, entity_id) if gone else []
        config: EntitySelectorConfig = {
            "domain": str(snap.get("domain") or entity_id.partition(".")[0])
        }
        if snap.get("device_class"):
            config["device_class"] = str(snap["device_class"])
        suggested = found[0].entity_id if found and found[0].score > 0 else None
        return cast(Any, self).async_show_form(
            step_id="replace",
            data_schema=probatio.Schema(
                {
                    probatio.Required(
                        "replacement", description={"suggested_value": suggested}
                    ): EntitySelector(config)
                }
            ),
            description_placeholders={
                "name": self._name(entity_id),
                "watch": self._watch_name(key),
            },
        )

    async def async_step_remove(self, user_input: dict[str, Any] | None = None) -> Any:
        """Drop it from the watch."""
        key, entity_id = self.queue[0]
        self.fixes.append(Fix(key, entity_id, REMOVE))
        return await self._async_next()

    async def async_step_wait(self, user_input: dict[str, Any] | None = None) -> Any:
        """Keep the watch; it waits for a sensor to take this one's place."""
        key, entity_id = self.queue[0]
        gone = self._manager_gone()
        snap = gone.memory.snapshots.get(entity_id) if gone else None
        self.fixes.append(Fix(key, entity_id, WAIT, snapshot=snap))
        return await self._async_next()


class SensorsGoneFlow(SensorSteps, RepairsFlow):
    """A watch names sensors that left Home Assistant."""

    def __init__(self, entry_id: str, key: str) -> None:
        """Remember the watch."""
        self.entry_id = entry_id
        self.key = key
        self.queue = []
        self.fixes = []

    async def async_step_init(
        self, user_input: dict[str, str] | None = None
    ) -> RepairsFlowResult:
        """Go through the watch's gone sensors."""
        gone = self._manager_gone()
        runner = gone.manager.runners.get(self.key) if gone else None
        evaluator = runner.evaluator if runner else None
        if not isinstance(evaluator, CustomEvaluator) or not evaluator.missing:
            return self.async_abort(reason="nothing_gone")
        self.queue = [(self.key, e) for e in evaluator.missing]
        result: RepairsFlowResult = await self.async_step_sensor()
        return result

    async def _async_done(self) -> RepairsFlowResult:
        return _finish(self, self.fixes, "Repairs")


class SensorsMovedFlow(SensorSteps, RepairsFlow):
    """Many sensors of one integration gone at once: fix them in one go."""

    def __init__(self, entry_id: str, platform: str) -> None:
        """Remember the integration they left."""
        self.entry_id = entry_id
        self.platform = platform
        self.queue = []
        self.fixes = []
        self.rows: list[tuple[str, str]] = []

    async def async_step_init(
        self, user_input: dict[str, str] | None = None
    ) -> RepairsFlowResult:
        """Show the matches; use them all, go one by one, or wait."""
        gone = self._manager_gone()
        self.rows = (gone.moves() if gone else {}).get(self.platform, [])
        if gone is None or not self.rows:
            return self.async_abort(reason="nothing_gone")
        lines: list[str] = []
        matched = 0
        for key, entity_id in self.rows:
            best = gone.suggestion(key, entity_id)
            name = self._name(entity_id)
            if best is not None and best.strong:
                matched += 1
                lines.append(f"- {name} → **{best.name}** (`{best.entity_id}`)")
            else:
                lines.append(f"- {name} → —")
        menu = (["use_matches"] if matched else []) + ["one_by_one", "wait_all"]
        return RepairsFlow.async_show_menu(
            self,
            step_id="init",
            menu_options=menu,
            description_placeholders={
                "count": str(len(self.rows)),
                "matched": str(matched),
                "rows": "\n".join(lines),
            },
        )

    async def async_step_use_matches(
        self, user_input: dict[str, str] | None = None
    ) -> RepairsFlowResult:
        """Every sensor with a match takes it; the others wait."""
        gone = self._manager_gone()
        for key, entity_id in self.rows:
            best = gone.suggestion(key, entity_id) if gone else None
            if best is not None and best.strong:
                self.fixes.append(Fix(key, entity_id, REPLACE, best.entity_id))
            else:
                snap = gone.memory.snapshots.get(entity_id) if gone else None
                self.fixes.append(Fix(key, entity_id, WAIT, snapshot=snap))
        return await self._async_done()

    async def async_step_one_by_one(
        self, user_input: dict[str, str] | None = None
    ) -> RepairsFlowResult:
        """Each sensor in turn."""
        self.queue = list(self.rows)
        result: RepairsFlowResult = await self.async_step_sensor()
        return result

    async def async_step_wait_all(
        self, user_input: dict[str, str] | None = None
    ) -> RepairsFlowResult:
        """Every watch waits for its sensors."""
        gone = self._manager_gone()
        for key, entity_id in self.rows:
            snap = gone.memory.snapshots.get(entity_id) if gone else None
            self.fixes.append(Fix(key, entity_id, WAIT, snapshot=snap))
        return await self._async_done()

    async def _async_done(self) -> RepairsFlowResult:
        return _finish(self, self.fixes, f"Repairs, sensors moved from {self.platform}")


class NewSensorFlow(RepairsFlow):
    """A waiting watch: the same device is back (under a new id, or the very sensor). Use it?"""

    def __init__(self, entry_id: str, key: str, old: str, new: str) -> None:
        """Remember the offer."""
        self.entry_id = entry_id
        self.key = key
        self.old = old
        self.new = new

    async def async_step_init(
        self, user_input: dict[str, str] | None = None
    ) -> RepairsFlowResult:
        """Confirm."""
        if _opening(user_input):
            return self.async_show_form(
                step_id="init",
                data_schema=probatio.Schema({}),
                description_placeholders={
                    "entity_id": self.new,
                    # "Check {old} again?" when the very sensor is back.
                    "old": display_name(self.hass, self.old, None),
                },
            )
        entry = self.hass.config_entries.async_get_entry(self.entry_id)
        still = any(
            WatchSpec.from_dict(w).key == self.key
            and self.old
            in {str(x["entity_id"]) for x in WatchSpec.from_dict(w).waiting_for}
            for w in (entry.options.get(CONF_WATCHES) or [] if entry else [])
        )
        if self.hass.states.get(self.new) is None or not still:
            # The sensor went again, or the watch has a sensor by now.
            return self.async_abort(reason="nothing_gone")
        return _finish(self, [Fix(self.key, self.old, REPLACE, self.new)], "Repairs")


class WaitingWatchFlow(RepairsFlow):
    """A watch Home Assistant made wait (every sensor gone): pick, remove, or keep waiting."""

    def __init__(self, entry_id: str, key: str) -> None:
        """Remember the watch."""
        self.entry_id = entry_id
        self.key = key

    def _watch(self) -> tuple[Any, dict[str, Any]] | None:
        entry = self.hass.config_entries.async_get_entry(self.entry_id)
        for raw in (entry.options.get(CONF_WATCHES) or []) if entry else []:
            if WatchSpec.from_dict(raw).key == self.key:
                return entry, dict(raw)
        return None

    async def async_step_init(
        self, user_input: dict[str, str] | None = None
    ) -> RepairsFlowResult:
        """What to do with the waiting watch."""
        found = self._watch()
        if found is None or not WatchSpec.from_dict(found[1]).waiting:
            return self.async_abort(reason="nothing_gone")
        return self.async_show_menu(
            step_id="init",
            menu_options=["pick", "keep_waiting", "remove"],
            description_placeholders={
                "watch": watch_name(self.hass, str(found[1].get("name")))
            },
        )

    async def async_step_pick(
        self, user_input: dict[str, Any] | None = None
    ) -> RepairsFlowResult:
        """The sensor the watch checks from now on."""
        found = self._watch()
        if found is None:
            return self.async_abort(reason="nothing_gone")
        spec = WatchSpec.from_dict(found[1])
        old = str(spec.waiting_for[0]["entity_id"]) if spec.waiting_for else ""
        if user_input is not None and user_input.get("replacement"):
            return _finish(
                self,
                [Fix(self.key, old, REPLACE, str(user_input["replacement"]))],
                "Repairs",
            )
        snap = dict(spec.waiting_for[0]) if spec.waiting_for else {}
        config: EntitySelectorConfig = {
            "domain": str(
                snap.get("domain") or old.partition(".")[0] or "binary_sensor"
            )
        }
        if snap.get("device_class"):
            config["device_class"] = str(snap["device_class"])
        return self.async_show_form(
            step_id="pick",
            data_schema=probatio.Schema(
                {probatio.Required("replacement"): EntitySelector(config)}
            ),
            description_placeholders={"watch": watch_name(self.hass, spec.name)},
        )

    async def async_step_keep_waiting(
        self, user_input: dict[str, str] | None = None
    ) -> RepairsFlowResult:
        """Keep it waiting, quietly: no more reminders for it."""
        found = self._watch()
        if found is None:
            return self.async_abort(reason="nothing_gone")
        entry, watch = found
        watch["waiting_auto"] = False
        options = {
            **entry.options,
            CONF_WATCHES: [
                watch if WatchSpec.from_dict(w).key == self.key else w
                for w in entry.options.get(CONF_WATCHES) or []
            ],
        }
        async_save(self.hass, entry, options, ["keeps waiting"], who="Repairs")
        return self.async_create_entry(data={})

    async def async_step_remove(
        self, user_input: dict[str, str] | None = None
    ) -> RepairsFlowResult:
        """Remove the watch: its check leaves the home (WatchFor keeps history)."""
        found = self._watch()
        if found is None:
            return self.async_abort(reason="nothing_gone")
        entry, _ = found
        options = {
            **entry.options,
            CONF_WATCHES: [
                w
                for w in entry.options.get(CONF_WATCHES) or []
                if WatchSpec.from_dict(w).key != self.key
            ],
        }
        async_save(self.hass, entry, options, ["watch removed"], who="Repairs")
        return self.async_create_entry(data={})


class Z2mAvailabilityFlow(RepairsFlow):
    """Turn on Zigbee2MQTT's Availability (only on "Turn on"), then restart it."""

    def __init__(self, entry_id: str) -> None:
        """Remember the entry whose tip this is."""
        self.entry_id = entry_id

    def _tip(self) -> Z2mAvailability | None:
        entry = self.hass.config_entries.async_get_entry(self.entry_id)
        heartbeats = getattr(getattr(entry, "runtime_data", None), "heartbeats", None)
        return heartbeats.z2m if heartbeats is not None else None

    def _who(self) -> str:
        user_id = self.context.get("user_id")
        return f"user {user_id} (Repairs)" if user_id else "Repairs"

    async def async_step_init(
        self, user_input: dict[str, str] | None = None
    ) -> RepairsFlowResult:
        """Off: turn on, do it in Zigbee2MQTT, or not now. On: restart pending."""
        tip = self._tip()
        if tip is None or tip.state is None:
            return self.async_abort(reason="z2m_unknown")
        if tip.state == STATE_RESTART:
            return await self.async_step_restart()
        return self.async_show_menu(
            step_id="init",
            menu_options=["turn_on", "in_z2m", "not_now"],
            description_placeholders=self._placeholders(tip),
        )

    def _placeholders(self, tip: Z2mAvailability) -> dict[str, str]:
        facts = tip.facts() or {}
        return {
            "hours": str(facts.get("hours", 25)),
            "count": str(facts.get("sensors", 0)),
            # Only a link that works: Zigbee2MQTT's own, or the add-on's
            # page when that add-on is installed (0.6.5); else none.
            "url": str(facts.get("url") or ""),
        }

    async def async_step_turn_on(
        self, user_input: dict[str, str] | None = None
    ) -> RepairsFlowResult:
        """Say what changes, then turn it on."""
        tip = self._tip()
        if tip is None:
            return self.async_abort(reason="z2m_unknown")
        if user_input is None:
            return self.async_show_form(
                step_id="turn_on",
                data_schema=probatio.Schema({}),
                description_placeholders=self._placeholders(tip),
            )
        try:
            restart = await tip.async_enable(self._who())
        except Z2mError as err:
            return self.async_abort(
                reason="z2m_failed",
                description_placeholders={"error": markdown_text(err, 200)},
            )
        if restart:
            return await self.async_step_restart()
        return self.async_create_entry(data={})

    async def async_step_restart(
        self, user_input: dict[str, str] | None = None
    ) -> RepairsFlowResult:
        """It takes effect after a restart: now or later."""
        return self.async_show_menu(
            step_id="restart", menu_options=["restart_now", "later"]
        )

    async def async_step_restart_now(
        self, user_input: dict[str, str] | None = None
    ) -> RepairsFlowResult:
        """Restart Zigbee2MQTT (a planned outage)."""
        tip = self._tip()
        if tip is None:
            return self.async_abort(reason="z2m_unknown")
        try:
            await tip.async_restart(self._who())
        except Z2mError as err:
            return self.async_abort(
                reason="z2m_failed",
                description_placeholders={"error": markdown_text(err, 200)},
            )
        return self.async_create_entry(data={})

    async def async_step_later(
        self, user_input: dict[str, str] | None = None
    ) -> RepairsFlowResult:
        """Keep the issue: it says a restart is still needed."""
        return self.async_abort(reason="z2m_restart_later")

    async def async_step_in_z2m(
        self, user_input: dict[str, str] | None = None
    ) -> RepairsFlowResult:
        """Where to do it in Zigbee2MQTT (the issue stays until it's on)."""
        tip = self._tip()
        if tip is None:
            return self.async_abort(reason="z2m_unknown")
        placeholders = self._placeholders(tip)
        return self.async_abort(
            reason="z2m_in_z2m" if placeholders["url"] else "z2m_in_z2m_no_link",
            description_placeholders=placeholders,
        )

    async def async_step_not_now(
        self, user_input: dict[str, str] | None = None
    ) -> RepairsFlowResult:
        """Not now: the tip and the issue stay hidden."""
        tip = self._tip()
        if tip is not None:
            tip.dismiss()
        return self.async_abort(reason="z2m_not_now")


class NewSafetySensorFlow(RepairsFlow):
    """A new leak, smoke or door sensor: add it to its Safety watch?"""

    def __init__(self, entry_id: str, key: str, entity_id: str, watch: str) -> None:
        """Remember the offer."""
        self.entry_id = entry_id
        self.key = key
        self.entity_id = entity_id
        self.watch = watch

    async def async_step_init(
        self, user_input: dict[str, str] | None = None
    ) -> RepairsFlowResult:
        """Confirm; the watch takes the sensor."""
        if _opening(user_input):
            return self.async_show_form(
                step_id="init",
                data_schema=probatio.Schema({}),
                description_placeholders={
                    "sensor": sensor_name(self.hass, self.entity_id),
                    "watch": self.watch,
                    "entity_id": self.entity_id,
                },
            )
        entry = self.hass.config_entries.async_get_entry(self.entry_id)
        if (
            entry is None
            or entry.domain != DOMAIN
            or not add_to_watch(self.hass, entry, self.key, self.entity_id)
        ):
            return self.async_abort(reason="nothing_new")
        return self.async_create_entry(data={})


class RegroupHomeFlow(RepairsFlow):
    """The home was removed in WatchFor: add it again?"""

    def __init__(self, entry_id: str) -> None:
        """Remember the entry."""
        self.entry_id = entry_id

    async def async_step_init(
        self, user_input: dict[str, str] | None = None
    ) -> RepairsFlowResult:
        """Confirm; the entry reloads and registers its home again."""
        entry = self.hass.config_entries.async_get_entry(self.entry_id)
        if _opening(user_input):
            return self.async_show_form(
                step_id="init",
                data_schema=probatio.Schema({}),
                description_placeholders={
                    "organization": markdown_text(entry.title) if entry else "WatchFor"
                },
            )
        if entry is None or entry.domain != DOMAIN:
            return self.async_abort(
                reason="failed", description_placeholders={"error": "not found"}
            )
        data = dict(entry.data)
        data.pop(CONF_HOME, None)
        self.hass.config_entries.async_update_entry(entry, data=data)
        self.hass.config_entries.async_schedule_reload(entry.entry_id)
        return self.async_create_entry(data={})


class ReconnectFlow(RepairsFlow):
    """WatchFor refused to add the home (403): another key, or Reconfigure.

    Never Home Assistant's re-authentication (it adds its own "Authentication
    expired" note): a key is pasted right here and checked; a sign-in is
    changed with the entry's Reconfigure, which this flow points to.
    """

    def __init__(self, entry_id: str) -> None:
        """Remember the entry."""
        self.entry_id = entry_id

    async def async_step_init(
        self, user_input: dict[str, str] | None = None
    ) -> RepairsFlowResult:
        """An API key: paste a new one. A sign-in: where Reconfigure is."""
        entry = self.hass.config_entries.async_get_entry(self.entry_id)
        if entry is None or entry.domain != DOMAIN:
            return self.async_abort(
                reason="failed", description_placeholders={"error": "not found"}
            )
        if entry.data.get(CONF_AUTH_TYPE) == AUTH_OAUTH:
            return self.async_abort(
                reason="reconnect_reconfigure",
                description_placeholders={
                    "url": f"/config/integrations/integration/{DOMAIN}"
                },
            )
        errors: dict[str, str] = {}
        if not _opening(user_input) and user_input is not None:
            key = str(user_input.get(CONF_API_KEY) or "").strip()
            errors["base"] = await self._check_key(entry, key)
            if not errors["base"]:
                home = {
                    k: v
                    for k, v in (entry.data.get(CONF_HOME) or {}).items()
                    if k not in REFUSAL_KEYS
                }
                self.hass.config_entries.async_update_entry(
                    entry, data={**entry.data, CONF_API_KEY: key, CONF_HOME: home}
                )
                ir.async_delete_issue(
                    self.hass, DOMAIN, f"{ISSUE_HOME_BLOCKED}_{entry.entry_id}"
                )
                # The home is asked for again at once (the reload).
                self.hass.config_entries.async_schedule_reload(entry.entry_id)
                return self.async_create_entry(data={})
        known = entry.data.get(CONF_HOME)
        reason = known.get("blocked_reason") if isinstance(known, dict) else None
        return self.async_show_form(
            step_id="init",
            data_schema=probatio.Schema(
                {
                    probatio.Required(probatio.Secret(CONF_API_KEY)): TextSelector(
                        TextSelectorConfig(type=TextSelectorType.PASSWORD)
                    )
                }
            ),
            errors={k: v for k, v in errors.items() if v},
            description_placeholders={
                "organization": markdown_text(entry.title),
                "reason": markdown_text(str(reason or "HTTP 403"), 300),
            },
        )

    async def _check_key(self, entry: Any, key: str) -> str:
        """Check the key: "" when it may add this home, else the error key."""
        client = WatchForClient(
            async_get_clientsession(self.hass),
            key,
            server=str(entry.data.get(CONF_SERVER) or DEFAULT_SERVER),
            user_agent=USER_AGENT,
        )
        try:
            identity = await client.get_me()
        except WatchForAuthenticationError:
            return "invalid_auth"
        except WatchForError:
            return "cannot_connect"
        if identity.organization.id != entry.unique_id:
            return "wrong_organization"
        if not (identity.can_write or identity.home_only):
            return "read_only"
        return ""


def _finish(flow: RepairsFlow, fixes: list[Fix], who: str) -> RepairsFlowResult:
    entry = flow.hass.config_entries.async_get_entry(getattr(flow, "entry_id", ""))
    if entry is None or entry.domain != DOMAIN:
        return flow.async_abort(
            reason="failed", description_placeholders={"error": "not found"}
        )
    options, done = apply_fixes(entry.options, fixes, hass=flow.hass)
    async_save(flow.hass, entry, options, done, who=who, fixes=fixes)
    return flow.async_create_entry(data={})


async def async_create_fix_flow(
    hass: HomeAssistant, issue_id: str, data: dict[str, Any] | None
) -> RepairsFlow:
    """Create the fix flow for one of WatchFor's fixable issues."""
    data = data or {}
    entry_id = str(data.get("entry_id"))
    if issue_id.startswith(f"{MOVED_ISSUE_PREFIX}_"):
        return SensorsMovedFlow(entry_id, str(data.get("platform")))
    if issue_id.startswith(f"{NEW_SENSOR_ISSUE_PREFIX}_"):
        return NewSensorFlow(
            entry_id, str(data.get("key")), str(data.get("old")), str(data.get("new"))
        )
    if issue_id.startswith("watch_missing_"):
        return SensorsGoneFlow(entry_id, str(data.get("key")))
    if issue_id.startswith(f"{WAITING_ISSUE_PREFIX}_"):
        return WaitingWatchFlow(entry_id, str(data.get("key")))
    if issue_id.startswith(f"{Z2M_ISSUE_PREFIX}_"):
        return Z2mAvailabilityFlow(entry_id)
    if issue_id.startswith(f"{ISSUE_UNMERGED}_"):
        return RegroupHomeFlow(entry_id)
    if issue_id.startswith(f"{ISSUE_HOME_BLOCKED}_"):
        return ReconnectFlow(entry_id)
    if issue_id.startswith(f"{SAFETY_ISSUE_PREFIX}_"):
        return NewSafetySensorFlow(*issue_data(data))
    if issue_id.startswith(f"{STUCK_ISSUE_PREFIX}_"):
        if isinstance(devices := data.get("devices"), list):
            return EntryDownFlow(
                str(data.get("entry_id")),
                str(data.get("domain")),
                str(data.get("name")),
                [str(d) for d in devices],
            )
        return IntegrationDownFlow(
            str(data.get("entry_id")), str(data.get("domain")), str(data.get("name"))
        )
    # The abandoned-integration suggestions (ISSUE_PREFIX).
    return AbandonedIntegrationFlow(
        str(data.get("entry_id")), str(data.get("domain")), str(data.get("name"))
    )


__all__ = ["DOMAIN", "async_create_fix_flow"]
