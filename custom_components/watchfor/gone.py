"""What the watches do when sensors leave Home Assistant (0.5.0).

The heartbeat manager owns one ``GoneSensors``. It keeps the sensor memory
(snapshots and "gone since" clocks across reloads and restarts), follows
renamed entities, raises one Repairs issue per watch with gone sensors (or
one for a whole move from one integration to another), and drops deleted
devices and entities from the ignore lists.

Every sensor of a watch gone works as a to-do: the home's report says
"sensors gone" for that check (WatchFor's rules decide how loud) until the
person replaces, removes or waits; with "notification only" the watch waits
for a sensor at once, with one notification and one Repairs issue. A
waiting watch's check is paused in the home, its history kept. A watch over
an area, floor, device, label or integration whose sensors were all deleted
works the same (never "nothing to check"), and stops waiting by itself once
its area or device has a sensor again.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime, timedelta
import time
from typing import TYPE_CHECKING, Any, Final

from homeassistant.components import persistent_notification
from homeassistant.core import CALLBACK_TYPE, Event, HomeAssistant, callback
from homeassistant.helpers import (
    device_registry as dr,
    entity_registry as er,
    issue_registry as ir,
)
from homeassistant.helpers.event import async_call_later

from . import describe
from .const import (
    CONF_EXCLUDE_DEVICES,
    CONF_EXCLUDE_ENTITIES,
    CONF_GONE_ALL,
    CONF_GONE_NEW_SENSOR,
    CONF_GONE_SOME,
    CONF_MEDIA_COUNTED,
    CONF_SNOOZED_BATTERIES,
    CONF_SNOOZED_DEVICES,
    CONF_WATCHES,
    DEFAULT_GONE_ALL,
    DEFAULT_GONE_NEW_SENSOR,
    DEFAULT_GONE_SOME,
    DOMAIN,
    GONE_ALL_MODES,
    GONE_NOTIFY,
    GONE_SOME_MODES,
    LOGGER,
    NEW_SENSOR_AUTO,
    REPAIRS_PATH,
)
from .fixes import (
    REPLACE,
    RESUME,
    WAIT,
    Fix,
    apply_fixes,
    async_save,
    follow_renames,
)
from .sensors import (
    GONE as STATUS_GONE,
    PRESENT as STATUS_PRESENT,
    Candidate,
    candidates,
    display_name,
    renamed_to,
    safety_kind,
    sensor_status,
    shared_memory,
    snapshot_from_registry,
    why_cant_report,
)
from .watches import (
    GROUP_KEYS,
    CustomEvaluator,
    WatchResult,
    WatchSpec,
    covers_more,
    explicit_entities,
    integration_name,
    resolve_entities,
)

if TYPE_CHECKING:
    from .heartbeats import HeartbeatManager, Runner

# Repairs issue ids (entry id and watch key or platform follow).
MISSING_ISSUE_PREFIX: Final = "watch_missing"
MOVED_ISSUE_PREFIX: Final = "sensors_moved"
NEW_SENSOR_ISSUE_PREFIX: Final = "new_sensor"
WAITING_ISSUE_PREFIX: Final = "watch_waiting"
NOTIFICATION_PREFIX: Final = "watchfor_sensors_gone"
# A move: this many sensors of one integration, each gone within this long of
# the one before (a slow migration still groups).
MOVE_MIN_SENSORS: Final = 3
MOVE_WINDOW: Final = timedelta(hours=2)
# Candidates are looked up at most this often per sensor (the card asks a lot).
SUGGEST_TTL_SECONDS: Final = 60.0
# A new entity: look for waiting watches this long after the last one.
OFFER_DEBOUNCE_SECONDS: Final = 5.0
# Renames arrive one entity at a time (a renamed device): one save for all.
RENAME_DEBOUNCE_SECONDS: Final = 2.0


class GoneSensors:
    """Gone sensors of one entry's watches."""

    def __init__(self, manager: HeartbeatManager) -> None:
        """Nothing runs until ``async_start``."""
        self.manager = manager
        self.hass: HomeAssistant = manager.hass
        self.entry = manager.entry
        self.memory = shared_memory(self.hass, self.entry.entry_id)
        self._issues_seen: dict[str, tuple[str, ...]] = {}
        self._moved_seen: dict[str, tuple[str, ...]] = {}
        self._waiting_seen: dict[str, tuple[str, ...]] = {}
        self._notified_seen: tuple[str, ...] | None = None
        self._offers_seen: dict[str, str] = {}
        self._suggested: dict[str, tuple[float, Candidate | None]] = {}
        self._renaming: set[str] = set()
        self._pending_renames: dict[str, str] = {}
        self._auto_waiting: set[str] = set()
        # Watches to make wait, saved together at the end of the round.
        self._pending_waits: list[tuple[str, list[Fix]]] = []
        self._unsubs: list[CALLBACK_TYPE] = []
        self._offer_timer: CALLBACK_TYPE | None = None
        self._rename_timer: CALLBACK_TYPE | None = None
        # The manager evaluates every watch of a round first, then syncs.
        self.batching = False

    # ------------------------------------------------------------ lifecycle

    async def async_load(self) -> None:
        """Read the memory (before any evaluator is made)."""
        await self.memory.async_load()

    @callback
    def async_start(self) -> None:
        """Listen for renames, removals and new sensors; tidy the ignore lists."""
        self._drop_deleted_from_lists()
        keys = set(self.manager.runners)
        kept: set[str] = set()
        for runner in self.manager.runners.values():
            if isinstance(runner.evaluator, CustomEvaluator):
                kept |= runner.evaluator.watched()
                kept |= {w["entity_id"] for w in runner.evaluator.spec.waiting_for}
                kept |= set(self.memory.covered.get(runner.key, []))
        self.memory.forget(kept, keys)
        self._unsubs += [
            self.hass.bus.async_listen(
                er.EVENT_ENTITY_REGISTRY_UPDATED, self._entity_registry_changed
            ),
            self.hass.bus.async_listen(
                dr.EVENT_DEVICE_REGISTRY_UPDATED, self._device_registry_changed
            ),
        ]
        self._schedule_offers()

    @callback
    def async_stop(self) -> None:
        """Stop listening (entry unload)."""
        while self._unsubs:
            self._unsubs.pop()()
        for name in ("_offer_timer", "_rename_timer"):
            if (cancel := getattr(self, name)) is not None:
                cancel()
                setattr(self, name, None)

    # --------------------------------------------------------------- set-up

    def modes(self, spec: WatchSpec) -> tuple[str, str]:
        """(all gone, some gone) for a watch: its own choice, else the options."""
        options = self.entry.options
        every = spec.gone_action
        if every not in GONE_ALL_MODES:
            every = str(options.get(CONF_GONE_ALL) or DEFAULT_GONE_ALL)
        if every not in GONE_ALL_MODES:
            every = DEFAULT_GONE_ALL
        some = str(options.get(CONF_GONE_SOME) or DEFAULT_GONE_SOME)
        if some not in GONE_SOME_MODES:
            some = DEFAULT_GONE_SOME
        return every, some

    @callback
    def configure(self, evaluator: CustomEvaluator) -> None:
        """Give a custom watch its modes, the snapshots and its gone clock.

        A sensor removed before 0.5.0 kept a snapshot has one rebuilt from
        what Home Assistant's registry still keeps about it (platform, unique
        id with the Zigbee address, names set by hand).
        """
        evaluator.gone_all_mode, evaluator.gone_some_mode = self.modes(evaluator.spec)
        snapshots = self.memory.snapshots
        for item in evaluator.spec.waiting_for:
            entity_id = str(item["entity_id"])
            if entity_id not in snapshots:
                snapshots[entity_id] = {
                    k: v for k, v in item.items() if k != "entity_id"
                }
        rebuilt = False
        for entity_id in explicit_entities(evaluator.spec.target):
            if (
                entity_id in snapshots
                or sensor_status(self.hass, entity_id) != STATUS_GONE
            ):
                continue
            try:
                snap = snapshot_from_registry(self.hass, entity_id)
            except Exception:  # noqa: BLE001 - a remembered name is optional
                LOGGER.debug(
                    "Could not rebuild what the registry remembers about %s",
                    entity_id,
                    exc_info=True,
                )
                continue
            if snap is not None:
                snapshots[entity_id] = snap
                rebuilt = True
        if rebuilt:
            self.memory.save()
        evaluator.snapshots = snapshots
        key = evaluator.spec.key
        evaluator.gone_since = self.memory.gone_clock(key)
        evaluator.covered = set(self.memory.covered.get(key, []))
        # "Can't report" goes on from where it was, after a reload and (0.7)
        # after a restart too: a sensor offline for an hour before it is
        # still offline for an hour, never hidden by the start's grace.
        evaluator.unavailable_since = self.memory.clock(self.memory.unavailable, key)
        # 0.7.2: hidden by a Zigbee coordinator that can't speak since when (a
        # held verdict's week counts from then, never from a reload or start).
        evaluator.hidden_since = self.memory.clock(self.memory.hidden, key)
        # 0.7.2 QA: a sensor's own grace after its coordinator came back goes
        # on from then: a reload or a restart never starts it again.
        evaluator.fresh_after = self.memory.clock(self.memory.fresh, key)
        # 0.7: a sensor whose last reading was the alarm, then went silent: the
        # alarm stands after a restart too (never "sensors gone").
        evaluator.alarm = self.memory.alarm_facts(key)

    # ----------------------------------------------------- after evaluation

    @callback
    def after_evaluate(self, runner: Runner, evaluator: CustomEvaluator) -> None:
        """Keep the memory and follow renames; Repairs once the round is done."""
        self.memory.set_gone_clock(runner.key, evaluator.gone_since)
        self.memory.set_watch_facts(
            runner.key,
            evaluator.covered,
            evaluator.unavailable_since,
            evaluator.hidden_since,
            evaluator.fresh_after,
        )
        self.memory.set_alarm(runner.key, evaluator.alarm)
        self.memory.remember(
            self.hass,
            (e for e in evaluator.watched() if e not in evaluator.gone_since),
        )
        self._follow_renames(evaluator)
        if not self.batching:
            self.sync_round()

    @callback
    def sync_round(self) -> None:
        """Repairs and the notification, after every watch of a round is evaluated.

        Moves first, so a sensor that is part of one never flashes up in its
        watch's own issue.
        """
        self._sync_moved()
        for runner in self.manager.runners.values():
            if isinstance(runner.evaluator, CustomEvaluator):
                self._sync_issue(runner, runner.evaluator)
        self._sync_waiting()
        self._flush_waits()

    # ---------------------------------------------------------------- renames

    @callback
    def _follow_renames(self, evaluator: CustomEvaluator) -> None:
        """A gone entity the registry knows under a new id: the watch follows it."""
        renames: dict[str, str] = {}
        for entity_id in evaluator.gone_since:
            new = renamed_to(self.hass, self.memory.snapshots.get(entity_id))
            if new and new != entity_id and new not in self._renaming:
                renames[entity_id] = new
        if renames:
            self._apply_renames(renames)

    @callback
    def _apply_renames(self, renames: Mapping[str, str]) -> None:
        """Collect renames; one save (and one reload) for a whole device."""
        self._pending_renames.update(renames)
        if self._rename_timer is not None:
            return

        @callback
        def fire(_: datetime) -> None:
            self._rename_timer = None
            self._flush_renames()

        self._rename_timer = async_call_later(self.hass, RENAME_DEBOUNCE_SECONDS, fire)

    @callback
    def _flush_renames(self) -> None:
        renames, self._pending_renames = self._pending_renames, {}
        options, done = follow_renames(self.entry.options, renames)
        if not done:
            return
        self._renaming |= set(renames.values())
        for old, new in renames.items():
            if old in self.memory.snapshots:
                self.memory.snapshots[new] = self.memory.snapshots[old]
            # 0.7: a held alarm follows its sensor (an integration re-adding
            # it under a new id never closes a leak).
            for held in self.memory.alarm.values():
                if old in held:
                    held[new] = held.pop(old)
        self.memory.save()
        async_save(
            self.hass, self.entry, options, done, who="renamed in Home Assistant"
        )

    # ---------------------------------------------------------------- Repairs

    def gone_watches(self) -> list[tuple[Runner, CustomEvaluator]]:
        """Watches with gone sensors (counted), in the manager's order."""
        found: list[tuple[Runner, CustomEvaluator]] = []
        for runner in self.manager.runners.values():
            evaluator = runner.evaluator
            if isinstance(evaluator, CustomEvaluator) and evaluator.missing:
                found.append((runner, evaluator))
        return found

    def moves(self) -> dict[str, list[tuple[str, str]]]:
        """Platform → [(watch key, entity id)] for sensors that moved away together.

        At least three sensors of one integration, each gone within two hours
        of the one before: someone moved them (ZHA → Zigbee2MQTT). A slow
        migration still groups, and a late sensor joins the move instead of
        splitting it.
        """
        rows: dict[str, list[tuple[datetime | None, str, str]]] = {}
        for runner, evaluator in self.gone_watches():
            for entity_id in evaluator.missing:
                platform = (self.memory.snapshots.get(entity_id) or {}).get("platform")
                if platform:
                    rows.setdefault(str(platform), []).append(
                        (evaluator.gone_since.get(entity_id), runner.key, entity_id)
                    )
        found: dict[str, list[tuple[str, str]]] = {}
        for platform, items in rows.items():
            items.sort(key=lambda x: (x[0] is None, x[0] or datetime.min, x[2]))
            chains: list[list[tuple[datetime | None, str, str]]] = []
            for item in items:
                last = chains[-1][-1][0] if chains else None
                if chains and (
                    item[0] is None or last is None or item[0] - last <= MOVE_WINDOW
                ):
                    chains[-1].append(item)
                else:
                    chains.append([item])
            best = max(chains, key=lambda c: len({e for _, _, e in c}))
            if len({e for _, _, e in best}) >= MOVE_MIN_SENSORS:
                found[platform] = [(k, e) for _, k, e in best]
        return found

    def _moved_entities(self) -> set[tuple[str, str]]:
        return {pair for pairs in self.moves().values() for pair in pairs}

    def _settling(self) -> bool:
        """Sensors are still being counted again after a start."""
        return any(
            isinstance(r.evaluator, CustomEvaluator) and r.evaluator.pending
            for r in self.manager.runners.values()
        )

    @callback
    def _sync_moved(self) -> None:
        """One issue per integration the sensors moved away from."""
        prefix = f"{MOVED_ISSUE_PREFIX}_{self.entry.entry_id}_"
        moves = self.moves()
        if not self._settling():
            for domain, issue_id in list(ir.async_get(self.hass).issues):
                platform = issue_id.removeprefix(prefix)
                if (
                    domain == DOMAIN
                    and issue_id.startswith(prefix)
                    and platform not in moves
                ):
                    self._moved_seen.pop(platform, None)
                    ir.async_delete_issue(self.hass, DOMAIN, issue_id)
        for platform, pairs in moves.items():
            signature = tuple(sorted(f"{k}|{e}" for k, e in pairs))
            if self._moved_seen.get(platform) == signature:
                continue
            self._moved_seen[platform] = signature
            matched = 0
            targets: dict[str, int] = {}
            for key, entity_id in pairs:
                best = self.suggestion(key, entity_id)
                if best is not None and best.strong:
                    matched += 1
                    targets[best.integration] = targets.get(best.integration, 0) + 1
            lang = describe.language(self.hass)
            to = max(targets, key=lambda p: targets[p]) if targets else ""
            ir.async_create_issue(
                self.hass,
                DOMAIN,
                prefix + platform,
                is_fixable=True,
                severity=ir.IssueSeverity.WARNING,
                translation_key="sensors_moved",
                translation_placeholders={
                    "count": str(len({e for _, e in pairs})),
                    "from": integration_name(self.hass, platform),
                    "to": self._integration_label(to)
                    if to
                    else describe.text(lang, "another_integration"),
                    "matched": str(matched),
                },
                data={"entry_id": self.entry.entry_id, "platform": platform},
            )

    def _integration_label(self, platform: str) -> str:
        """Zigbee2MQTT for MQTT entities of a Zigbee2MQTT install, else the name."""
        if platform == "mqtt":
            for device in dr.async_get(self.hass).devices:
                if device.manufacturer == "Zigbee2MQTT":
                    return "Zigbee2MQTT"
        return integration_name(self.hass, platform)

    @callback
    def _sync_issue(self, runner: Runner, evaluator: CustomEvaluator) -> None:
        """A Repairs issue (with Fix) while a watch names gone sensors."""
        moved = self._moved_entities()
        shown = tuple(e for e in evaluator.missing if (runner.key, e) not in moved)
        if runner.key in self._issues_seen and self._issues_seen[runner.key] == shown:
            return
        issue_id = f"{MISSING_ISSUE_PREFIX}_{self.entry.entry_id}_{runner.key}"
        if not shown:
            if evaluator.pending and not moved:
                # Still gone, only not counted again yet (just started): the
                # issue stays as it is (and so does an "Ignore" on it).
                return
            self._issues_seen[runner.key] = shown
            ir.async_delete_issue(self.hass, DOMAIN, issue_id)
            return
        self._issues_seen[runner.key] = shown
        lang = describe.language(self.hass)
        names = [evaluator.name_of(e) for e in shown]
        hint = ""
        if len(shown) == 1 and (best := self.suggestion(runner.key, shown[0])):
            hint = describe.text(
                lang,
                "suggest_same" if best.strong else "suggest_maybe",
                name=names[0],
                candidate=best.name,
                entity_id=best.entity_id,
            )
        if places := evaluator.places_left_empty():
            empty = describe.text(
                lang, "target_empty", places=describe.join_items(lang, places)
            )
            hint = f"{empty} {hint}".strip()
        every = not (evaluator.watched() - set(evaluator.missing))
        ir.async_create_issue(
            self.hass,
            DOMAIN,
            issue_id,
            is_fixable=True,
            # Nothing protected at all is more than a note.
            severity=ir.IssueSeverity.ERROR if every else ir.IssueSeverity.WARNING,
            translation_key="watch_sensors_gone"
            if len(shown) == 1
            else "watch_sensors_gone_many",
            translation_placeholders={
                "watch": runner.name,
                "count": str(len(shown)),
                "entities": describe.join_items(lang, names[:5])
                + (
                    f" {describe.text(lang, 'and_more', count=len(names) - 5)}"
                    if len(names) > 5
                    else ""
                ),
                "hint": hint,
            },
            data={"entry_id": self.entry.entry_id, "key": runner.key},
        )

    @callback
    def _sync_waiting(self) -> None:
        """A watch Home Assistant made wait: one Repairs issue and one notification."""
        lang = describe.language(self.hass)
        prefix = f"{WAITING_ISSUE_PREFIX}_{self.entry.entry_id}_"
        lines: list[str] = []
        pairs: set[str] = set()
        current: set[str] = set()
        for runner in self.manager.runners.values():
            evaluator = runner.evaluator
            if not isinstance(evaluator, CustomEvaluator):
                continue
            spec = evaluator.spec
            if not (spec.waiting and spec.waiting_auto):
                continue
            current.add(runner.key)
            ids = [str(w["entity_id"]) for w in spec.waiting_for]
            names = [
                display_name(self.hass, e, self.memory.snapshots.get(e)) for e in ids
            ]
            signature = tuple(ids)
            if self._waiting_seen.get(runner.key) != signature:
                self._waiting_seen[runner.key] = signature
                ir.async_create_issue(
                    self.hass,
                    DOMAIN,
                    prefix + runner.key,
                    is_fixable=True,
                    severity=ir.IssueSeverity.WARNING,
                    translation_key="watch_waiting",
                    translation_placeholders={
                        "watch": runner.name,
                        "entities": describe.join_items(lang, names) or "—",
                    },
                    data={"entry_id": self.entry.entry_id, "key": runner.key},
                )
            pairs |= {f"{runner.key}|{e}" for e in ids}
            kinds = {
                k
                for e in ids
                if (k := safety_kind(self.memory.snapshots.get(e), e)) is not None
            }
            head = (
                describe.text(lang, "gone_one", name=names[0])
                if len(names) == 1
                else describe.text(
                    lang,
                    "gone_many",
                    count=len(names),
                    items=describe.join_items(lang, names),
                )
            )
            parts = [
                head,
                *(describe.text(lang, f"unprotected_{k}") for k in sorted(kinds)),
            ]
            parts.append(describe.text(lang, "waiting_notice"))
            lines.append(f"**{runner.name}**: {' '.join(parts)}")
        for domain, issue_id in list(ir.async_get(self.hass).issues):
            if (
                domain == DOMAIN
                and issue_id.startswith(prefix)
                and issue_id.removeprefix(prefix) not in current
            ):
                ir.async_delete_issue(self.hass, DOMAIN, issue_id)
        self._notify(lang, lines, pairs)

    @callback
    def _notify(self, lang: str, lines: list[str], pairs: set[str]) -> None:
        """One notification for every watch made to wait (never twice for the same)."""
        signature = tuple(sorted(pairs))
        if signature == self._notified_seen:
            return
        self._notified_seen = signature
        notification_id = f"{NOTIFICATION_PREFIX}_{self.entry.entry_id}"
        if not pairs:
            persistent_notification.async_dismiss(self.hass, notification_id)
            if self.memory.notified:
                self.memory.notified = set()
                self.memory.save()
            return
        if pairs <= self.memory.notified:
            # Told already (maybe dismissed): not again for the same sensors.
            return
        self.memory.notified |= pairs
        self.memory.save()
        persistent_notification.async_create(
            self.hass,
            "\n\n".join(
                [
                    *lines,
                    describe.text(
                        lang,
                        "fix_in_repairs",
                        url=(
                            f"[{describe.text(lang, 'repairs_link_label')}]"
                            f"({REPAIRS_PATH})"
                        ),
                    ),
                ]
            ),
            title=describe.text(lang, "gone_notification_title"),
            notification_id=notification_id,
        )

    @callback
    def drop_stale_issues(self) -> None:
        """At start: issues of watches removed since, or whose sensors are back."""
        keys = self.manager.enabled_specs()
        for prefix in (MISSING_ISSUE_PREFIX, NEW_SENSOR_ISSUE_PREFIX):
            start = f"{prefix}_{self.entry.entry_id}_"
            for domain, issue_id in list(ir.async_get(self.hass).issues):
                if domain != DOMAIN or not issue_id.startswith(start):
                    continue
                spec = keys.get(issue_id.removeprefix(start))
                if spec is None or (
                    prefix == MISSING_ISSUE_PREFIX
                    and not self.memory.gone.get(spec.key)
                ):
                    ir.async_delete_issue(self.hass, DOMAIN, issue_id)

    # ----------------------------------------------------------- suggestions

    def suggestion(self, key: str, entity_id: str) -> Candidate | None:
        """The one-click replacement for a gone sensor (cached for a minute).

        Only with a real signal (the same device, or names clearly alike);
        a sensor that is merely new is offered in Replace…, not here.
        """
        cache_key = f"{key}|{entity_id}"
        now = time.monotonic()
        cached = self._suggested.get(cache_key)
        if cached is not None and now - cached[0] < SUGGEST_TTL_SECONDS:
            return cached[1]
        found = self.candidates(key, entity_id, limit=1)
        best = found[0] if found and found[0].suggestable else None
        self._suggested[cache_key] = (now, best)
        return best

    def candidates(
        self, key: str, entity_id: str, *, limit: int = 6
    ) -> list[Candidate]:
        """Replacements for a gone sensor, best first (not what the watch has)."""
        runner = self.manager.runners.get(key)
        evaluator = runner.evaluator if runner else None
        exclude = (
            evaluator.watched() if isinstance(evaluator, CustomEvaluator) else set()
        )
        return candidates(
            self.hass,
            self.memory.snapshots.get(entity_id),
            entity_id,
            exclude=exclude,
            limit=limit,
        )

    # ---------------------------------------------------------- after a report

    @callback
    def home_result(
        self, runner: Runner, evaluator: CustomEvaluator, result: WatchResult
    ) -> None:
        """What a verdict does besides going in the home's report.

        The home report says "paused" for a waiting watch and "sensors gone"
        for gone sensors itself; WatchFor's rules decide the severity. Only
        "notification only" makes the watch wait for a sensor at once.
        """
        if (
            result.silent
            and result.gone == "all"
            and evaluator.gone_all_mode == GONE_NOTIFY
        ):
            self._auto_wait(runner, evaluator)

    # ---------------------------------------------------------------- waiting

    @callback
    def _auto_wait(self, runner: Runner, evaluator: CustomEvaluator) -> None:
        """Make a watch wait for a sensor (its gone ones are remembered).

        Home Assistant decided it (notification only), so a Repairs issue and
        a notification tell the person.
        """
        if runner.key in self._auto_waiting or not evaluator.missing:
            return
        self._auto_waiting.add(runner.key)
        fixes = [
            Fix(runner.key, e, WAIT, snapshot=self.memory.snapshots.get(e))
            for e in evaluator.missing
        ]
        self._pending_waits.append((runner.key, fixes))
        if not self.batching:
            self._flush_waits()

    @callback
    def _flush_waits(self) -> None:
        """Save every watch made to wait this round at once (one reload)."""
        if not self._pending_waits:
            return
        pending, self._pending_waits = self._pending_waits, []
        all_fixes = [fix for _, fixes in pending for fix in fixes]
        options, done = apply_fixes(self.entry.options, all_fixes, hass=self.hass)
        told = {key for key, _ in pending}
        for watch in options[CONF_WATCHES]:
            if f"watch_{watch.get('id')}" in told and watch.get("waiting"):
                watch["waiting_auto"] = True
        async_save(
            self.hass,
            self.entry,
            options,
            done,
            who="every sensor gone",
            fixes=all_fixes,
        )

    # -------------------------------------------------- waiting: a new sensor

    @callback
    def _schedule_offers(self) -> None:
        if self._offer_timer is not None:
            self._offer_timer()

        @callback
        def fire(_: datetime) -> None:
            self._offer_timer = None
            self.offer_new_sensors()

        self._offer_timer = async_call_later(self.hass, OFFER_DEBOUNCE_SECONDS, fire)

    @callback
    def offer_new_sensors(self) -> None:
        """The same device is back for a sensor a watch waits for: ask or take it.

        Also for one sensor of a watch that keeps checking others ("Wait"
        on just that one), and for the very sensor back under its old id. A
        waiting watch over an area, device, label or integration that covers
        a sensor again simply checks it again (that is what it watches).
        """
        auto = (
            self.entry.options.get(CONF_GONE_NEW_SENSOR, DEFAULT_GONE_NEW_SENSOR)
            == NEW_SENSOR_AUTO
        )
        fixes: list[Fix] = []
        lang = describe.language(self.hass)
        for runner in self.manager.runners.values():
            evaluator = runner.evaluator
            if not isinstance(evaluator, CustomEvaluator):
                continue
            spec = evaluator.spec
            issue_id = f"{NEW_SENSOR_ISSUE_PREFIX}_{self.entry.entry_id}_{runner.key}"
            offer: tuple[str, Candidate] | None = None
            if spec.waiting and self._covers_again(spec):
                fixes.append(Fix(runner.key, "", RESUME))
            else:
                for item in spec.waiting_for:
                    old = str(item["entity_id"])
                    found = self.candidates(runner.key, old, limit=1)
                    if found and found[0].strong:
                        offer = (old, found[0])
                        break
            if offer is None:
                # Nothing to offer (any more, also after a reload): no issue.
                self._offers_seen.pop(runner.key, None)
                ir.async_delete_issue(self.hass, DOMAIN, issue_id)
                continue
            old, best = offer
            if auto:
                fixes.append(Fix(runner.key, old, REPLACE, best.entity_id))
                continue
            if self._offers_seen.get(runner.key) == best.entity_id:
                continue
            self._offers_seen[runner.key] = best.entity_id
            ir.async_create_issue(
                self.hass,
                DOMAIN,
                issue_id,
                is_fixable=True,
                severity=ir.IssueSeverity.WARNING,
                # The very sensor back reads differently from a new one.
                translation_key="sensor_back"
                if best.entity_id == old
                else "new_sensor",
                translation_placeholders={
                    "watch": runner.name,
                    "old": display_name(self.hass, old, self.memory.snapshots.get(old)),
                    "new": best.name,
                    "entity_id": best.entity_id,
                },
                data={
                    "entry_id": self.entry.entry_id,
                    "key": runner.key,
                    "old": old,
                    "new": best.entity_id,
                },
            )
        if fixes:
            options, done = apply_fixes(self.entry.options, fixes, hass=self.hass)
            if async_save(
                self.hass,
                self.entry,
                options,
                done,
                who="matching sensor found",
                fixes=fixes,
            ):
                persistent_notification.async_create(
                    self.hass,
                    describe.text(lang, "new_sensor_taken", items="; ".join(done)),
                    title=describe.text(lang, "gone_notification_title"),
                    notification_id=f"{NOTIFICATION_PREFIX}_{self.entry.entry_id}_new",
                )

    def _covers_again(self, spec: WatchSpec) -> bool:
        """A waiting watch over an area, device, … that covers a sensor again."""
        if not covers_more(spec.target, spec.integration):
            return False
        group = {k: v for k, v in spec.target.items() if k in GROUP_KEYS}
        return any(
            sensor_status(self.hass, e) == STATUS_PRESENT
            for e in resolve_entities(self.hass, group, spec.integration)
        )

    # --------------------------------------------------------------- registry

    @callback
    def _entity_registry_changed(self, event: Event[Any]) -> None:
        data = event.data
        action = data.get("action")
        if action == "update" and (old := data.get("old_entity_id")):
            new = str(data["entity_id"])
            if any(
                old
                in (
                    r.evaluator.watched()
                    if isinstance(r.evaluator, CustomEvaluator)
                    else ()
                )
                for r in self.manager.runners.values()
            ):
                self._apply_renames({str(old): new})
        elif action == "remove":
            self._drop_deleted_from_lists(str(data.get("entity_id") or ""))
        elif action == "create" or (
            # Moved to an area or labelled: a waiting watch may cover it.
            action == "update"
            and {"area_id", "labels"} & set(data.get("changes") or {})
        ):
            self._schedule_offers()

    @callback
    def _device_registry_changed(self, event: Event[Any]) -> None:
        action = event.data.get("action")
        if action == "remove":
            self._drop_deleted_from_lists()
        elif action == "update" and {"area_id", "labels"} & set(
            event.data.get("changes") or {}
        ):
            self._schedule_offers()

    @callback
    def _drop_deleted_from_lists(self, removed: str = "") -> None:
        """Deleted devices and entities leave the Ignored / Count anyway lists, silently.

        Only what is certainly deleted: a device id the device registry no
        longer has, an entity id just removed from the registry or listed by
        it as deleted (however long ago).
        """
        options = dict(self.entry.options)
        devices = dr.async_get(self.hass)
        entities = er.async_get(self.hass)
        deleted = {e.entity_id for e in entities.deleted_entities.values()}
        if removed:
            deleted.add(removed)

        def entity_gone(entity_id: str) -> bool:
            return entity_id in deleted and entities.async_get(entity_id) is None

        changed = False
        for key in (CONF_EXCLUDE_DEVICES, CONF_MEDIA_COUNTED):
            values = list(options.get(key) or [])
            kept = [d for d in values if devices.async_get(d) is not None]
            if kept != values:
                options[key] = kept
                changed = True
        values = list(options.get(CONF_EXCLUDE_ENTITIES) or [])
        kept = [e for e in values if not entity_gone(e)]
        if kept != values:
            options[CONF_EXCLUDE_ENTITIES] = kept
            changed = True
        snoozed = dict(options.get(CONF_SNOOZED_DEVICES) or {})
        left = {d: v for d, v in snoozed.items() if devices.async_get(d) is not None}
        if left != snoozed:
            options[CONF_SNOOZED_DEVICES] = left
            changed = True
        batteries = dict(options.get(CONF_SNOOZED_BATTERIES) or {})
        left = {e: v for e, v in batteries.items() if not entity_gone(e)}
        if left != batteries:
            options[CONF_SNOOZED_BATTERIES] = left
            changed = True
        if changed:
            LOGGER.debug("Deleted devices or entities left the ignore lists")
            self.manager.update_options_quietly(options)

    # ------------------------------------------------------------------ card

    def facts(self, runner: Runner) -> dict[str, Any]:
        """For the card: the gone, turned-off and can't-report sensors, waiting."""
        evaluator = runner.evaluator
        if not isinstance(evaluator, CustomEvaluator):
            return {}
        gone = []
        for entity_id in evaluator.missing:
            snap = self.memory.snapshots.get(entity_id)
            best = self.suggestion(runner.key, entity_id)
            since = evaluator.gone_since.get(entity_id)
            gone.append(
                {
                    "entity_id": entity_id,
                    "name": evaluator.name_of(entity_id),
                    "since": since.isoformat() if since else None,
                    "safety": safety_kind(snap, entity_id),
                    "suggestion": best.as_dict() if best else None,
                }
            )
        cant = []
        for entity_id in evaluator.cant_report:
            why = why_cant_report(self.hass, entity_id)
            cant.append(
                {
                    "entity_id": entity_id,
                    "name": evaluator.name_of(entity_id),
                    "integration": why[0] if why else None,
                    "turned_off": bool(why and why[1]),
                }
            )
        return {
            "sensors_gone": gone,
            "sensors_off": [
                {"entity_id": e, "name": evaluator.name_of(e)}
                for e in evaluator.disabled
            ],
            "cant_report": cant,
            "waiting": evaluator.spec.waiting,
            "waiting_for": [
                {
                    "entity_id": str(item["entity_id"]),
                    "name": display_name(
                        self.hass,
                        str(item["entity_id"]),
                        self.memory.snapshots.get(str(item["entity_id"])),
                    ),
                }
                for item in evaluator.spec.waiting_for
            ],
            "gone_mode": evaluator.gone_all_mode,
            # The card is inside Home Assistant: Repairs directly (0.6.5).
            "fix_url": REPAIRS_PATH,
        }
