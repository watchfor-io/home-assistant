"""A watch that can't check (0.7): no sensor it checks can report right now.

For the first 15 minutes Home Assistant keeps what WatchFor was told last (a
sensor that drops out for a minute is no news); after that the watch reports
a problem ("can't report"). In between the dashboard must not say "All good":
these facts let it say "3 watches can't check" once that has lasted a few
minutes, never while Home Assistant starts or during a planned outage (then
nothing is listed).

Its Ignore (the same menu as a failing integration's): the sensors are not
checked while they can't report — until they report again, for 24 hours, or
for good (Ignored & paused lists them, each with its way back, and Undo).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from datetime import datetime, timedelta
from functools import partial
from typing import TYPE_CHECKING, Any, Final

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import config_validation as cv
from homeassistant.util import dt as dt_util
import probatio

from .const import SNOOZE_UNTIL_ONLINE
from .home import watch_group
from .home_report import GROUP_SAFETY
from .sensors import why_cant_report
from .watches import PENDING_UNAVAILABLE, CustomEvaluator

if TYPE_CHECKING:
    from .heartbeats import HeartbeatManager, Runner

# Options: {entity_id: "until_online" | ISO end}, and [entity_id] for good.
CONF_SNOOZED_SENSORS: Final = "snoozed_sensors"
CONF_IGNORED_SENSORS: Final = "ignored_sensors"

# The settings commands (admins): one sensor or several, each with its way back.
SENSOR_CHANGES: Final = {
    probatio.Optional("snooze_sensor"): cv.entity_ids,
    probatio.Optional("unsnooze_sensor"): cv.entity_ids,
    probatio.Optional("ignore_sensor"): cv.entity_ids,
    probatio.Optional("unignore_sensor"): cv.entity_ids,
}


def apply_sensor_changes(
    options: dict[str, Any], changes: Mapping[str, Any], now: datetime
) -> None:
    """Ignore or count again (in place): until back, for some hours, for good."""
    snoozed = dict(options.get(CONF_SNOOZED_SENSORS) or {})
    ignored = list(options.get(CONF_IGNORED_SENSORS) or [])
    if "snooze_sensor" in changes:
        until = changes.get("snooze_until") or (
            (now + timedelta(hours=changes["snooze_hours"])).isoformat()
            if "snooze_hours" in changes
            else SNOOZE_UNTIL_ONLINE
        )
        snoozed.update(dict.fromkeys(changes["snooze_sensor"], until))
    for entity_id in changes.get("unsnooze_sensor") or []:
        snoozed.pop(entity_id, None)
    ignored += [e for e in changes.get("ignore_sensor") or [] if e not in ignored]
    ignored = [e for e in ignored if e not in (changes.get("unignore_sensor") or [])]
    for key, value in (
        (CONF_SNOOZED_SENSORS, snoozed),
        (CONF_IGNORED_SENSORS, ignored),
    ):
        if value:
            options[key] = sorted(value) if isinstance(value, list) else value
        else:
            options.pop(key, None)


def sensor_undo(
    before: Mapping[str, Any], changes: Mapping[str, Any]
) -> dict[str, Any]:
    """The way back from what this change did to ignored sensors (a delta)."""
    snoozed = before.get(CONF_SNOOZED_SENSORS) or {}
    ignored = before.get(CONF_IGNORED_SENSORS) or []
    undo: dict[str, Any] = {}
    if new := [e for e in changes.get("snooze_sensor") or [] if e not in snoozed]:
        undo["unsnooze_sensor"] = new
    if back := [e for e in changes.get("unsnooze_sensor") or [] if e in snoozed]:
        undo["snooze_sensor"] = back
        undo["snooze_until"] = snoozed[back[0]]
    if new := [e for e in changes.get("ignore_sensor") or [] if e not in ignored]:
        undo["unignore_sensor"] = new
    if back := [e for e in changes.get("unignore_sensor") or [] if e in ignored]:
        undo["ignore_sensor"] = back
    return undo


def configure_ignored(
    evaluator: CustomEvaluator, options: Mapping[str, Any], manager: HeartbeatManager
) -> None:
    """Give a custom watch the sensors ignored while they can't report."""
    evaluator.ignored_sensors = set(options.get(CONF_IGNORED_SENSORS) or [])
    snoozed: dict[str, datetime | None] = {}
    for entity_id, until in (options.get(CONF_SNOOZED_SENSORS) or {}).items():
        if until == SNOOZE_UNTIL_ONLINE:
            snoozed[entity_id] = None
        elif (end := dt_util.parse_datetime(str(until))) is not None:
            snoozed[entity_id] = end
    evaluator.snoozed_sensors = snoozed
    evaluator.on_released = partial(release_sensors, manager)


@callback
def release_sensors(manager: HeartbeatManager, entity_ids: list[str]) -> None:
    """A snooze ended (the sensor reports again, or its time is up): it counts."""
    options = dict(manager.entry.options)
    apply_sensor_changes(options, {"unsnooze_sensor": entity_ids}, dt_util.utcnow())
    if options != dict(manager.entry.options):
        manager.update_options_quietly(options)


def sensor_uses(runners: Iterable[Runner]) -> dict[str, int]:
    """How many custom watches check each sensor (Ignore covers them all)."""
    uses: dict[str, int] = {}
    for runner in runners:
        if isinstance(runner.evaluator, CustomEvaluator):
            for entity_id in runner.evaluator.entity_ids:
                uses[entity_id] = uses.get(entity_id, 0) + 1
    return uses


def cant_check_facts(
    hass: HomeAssistant,
    runner: Runner,
    now: datetime | None = None,
    uses: Mapping[str, int] | None = None,
) -> dict[str, Any]:
    """``safety`` and ``cant_check`` (each sensor and since when) of a custom watch.

    ``cant_check`` is empty unless every sensor the watch checks can't report
    (the watch holds its last verdict) outside a start or planned outage.
    Each sensor says how many watches check it (``uses``): ignoring it is for
    all of them, and the card's menu says so.

    ``alarm_offline`` (0.7, only when there are some): sensors whose last
    reading was the alarm and that can't report now. The watch stays failing
    (its alarm stands); the card says "sensor offline since …" beside it,
    never "can't check" and never an Ignore menu on an alarm. 0.7.1 QA: one
    online without a number ("nan") has ``no_reading`` ("no reading since …").
    """
    evaluator = runner.evaluator
    if not isinstance(evaluator, CustomEvaluator):
        return {}
    now = now or dt_util.utcnow()
    result = runner.result
    # Every sensor it checks can't report: held for a moment, or (past the
    # grace, or unavailable since before this start) it can't check (0.7).
    cant = (
        result is not None
        and result.ok is not True
        and result.pending == PENDING_UNAVAILABLE
    )
    since = evaluator.unavailable_since
    sensors = [
        *evaluator.cant_report,
        *(evaluator.quiet if evaluator.counting(now) else ()),
    ]
    held = [
        {
            "entity_id": entity_id,
            "name": evaluator.name_of(entity_id),
            "since": since[entity_id].isoformat(),
            # Its reading when last seen ("wet"): the card says "Wet when last
            # seen · offline since …", never just "offline".
            "last": evaluator.last_word(entity_id) or None,
            # 0.7.1 QA: the reading itself, so a card in another language
            # than Home Assistant's words it in its own ("uždaryta").
            "reading": evaluator.last_reading(entity_id) or None,
            # 0.7.1 QA: online without a number ("nan", "inf"): "no reading
            # since …", never "offline".
            **({"no_reading": True} if entity_id in evaluator.no_reading else {}),
        }
        for entity_id in evaluator.held
        if entity_id in since
    ]
    return {
        **({"alarm_offline": held} if held else {}),
        # Leak, smoke, door: the card nudges about these first.
        "safety": watch_group(hass, evaluator.spec) == GROUP_SAFETY,
        "cant_check": [
            {
                "entity_id": entity_id,
                "name": evaluator.name_of(entity_id),
                "since": since[entity_id].isoformat(),
                "watches": (uses or {}).get(entity_id, 1),
                # 0.7.2 QA: its integration keeps it from reporting (Zigbee2MQTT
                # not running): named, and no "Replace…" (the sensor is fine).
                **(
                    {"cause": why[0]}
                    if (why := why_cant_report(hass, entity_id))
                    else {}
                ),
            }
            for entity_id in sensors
            if entity_id in since
        ]
        if cant
        else [],
    }
