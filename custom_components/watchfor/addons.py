"""Apps (add-ons) that should run but are stopped (0.7.2, HA OS and Supervised).

Home Assistant 2026 calls the Supervisor's add-ons "apps" (Settings › Apps).
An app set to start at boot whose state is "stopped" or "error" for 20
minutes is a System health problem; one that runs once and stops by design
("startup: once") never is, and neither is one the Supervisor already
reports as "failed to start at boot" (that repair counts already). 20, not
10: Home Assistant reads an app's "start at boot" again only every 15
minutes, so an app whose start at boot was just switched off is never
reported meanwhile. And before an app is first reported, the Supervisor is
asked once about it: Home Assistant's copy can be older still (it reads an
app again only while one of its entities is enabled). Running, or no longer
set to start at boot: not reported, its 20 minutes start again. No answer:
Home Assistant's copy stands.

Not while an update of the Supervisor's own installs (an ``update`` entity
of the ``hassio`` platform in progress: an app's, Home Assistant's, the
OS's, the Supervisor's; a Zigbee or ESPHome firmware update isn't one), a
backup runs (Home Assistant's backup manager, a Supervisor backup, restore
or update job seen in its events, or the Supervisor frozen for one) or Home
Assistant starts: a cold backup stops apps on purpose. Each time it is
held, the 20 minutes of an app not reported yet start again; an app already
reported stays reported, since the same time (never resolved and reopened
around every backup).

What WatchFor gets: an app's name only when it is a public catalogue name
(the official repository or one every Supervisor lists by default, as the
store names it); otherwise "an app". Private mode: a count only.

Without the Supervisor (Container, Core) there are no apps: nothing to do.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Coroutine, Mapping
from datetime import datetime, timedelta
from typing import Any, Final

from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers import entity_registry as er, issue_registry as ir
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.hassio import is_hassio
from homeassistant.util import dt as dt_util
import probatio

from . import describe
from .const import LOGGER
from .home_report import KIND_ADDON_STOPPED
from .matter import SERVER_APPS
from .report import ReportItem
from .watches import Grace, HealthNews

# An app counts once it has been stopped this long: longer than Home
# Assistant takes to read its "start at boot" again (every 15 minutes).
STOPPED_AFTER: Final = timedelta(minutes=20)
# How long the Supervisor may take to say how an app is, before its first
# report (then Home Assistant's copy stands).
CHECK_TIMEOUT: Final = 10
# Options (the dashboard's Ignore): for good, and until it runs again.
CONF_IGNORED_ADDONS: Final = "ignored_addons"
CONF_SNOOZED_ADDONS: Final = "snoozed_addons"
# What Ignored & paused shows as the snooze's end.
UNTIL_RUNNING: Final = "until_running"
ICON: Final = "mdi:puzzle-remove-outline"
# The Supervisor's states for an app that doesn't run.
STOPPED_STATES: Final = ("stopped", "error")
# Home Assistant's dispatcher signal with the Supervisor's events
# (hassio.const.EVENT_SUPERVISOR_EVENT; its jobs come as {"event": "job"}).
SUPERVISOR_EVENT: Final = "supervisor_event"
# The update entities that stop apps on purpose (the Supervisor's own).
SUPERVISOR_PLATFORM: Final = "hassio"
# Jobs that stop apps on purpose (a backup, a restore, an update).
BUSY_JOB_WORDS: Final = ("backup", "restore", "update")
# A job whose end never came (an event lost) stops holding after this.
JOB_MAX_AGE: Final = timedelta(hours=3)
MAX_JOBS: Final = 50
# The Supervisor busy with itself (frozen for a backup, starting, stopping).
BUSY_SUPERVISOR_STATES: Final = ("freeze", "setup", "startup", "shutdown", "stopping")
# Home Assistant's backup manager at work.
BUSY_BACKUP_STATES: Final = ("create_backup", "receive_backup", "restore_backup")
# The Supervisor's own repair for an app that failed to start at boot.
BOOT_FAIL_ISSUE: Final = "issue_addon_boot_fail"
# 0.7.3: apps Home Assistant stops itself when their integration is disabled
# (Matter's and Z-Wave JS's, by the slug each integration uses, its
# ADDON_SLUG), their "start at boot" left on: never "app stopped" while every
# entry of that integration is disabled (the user's choice). Merely failing,
# or not set up at all: they count as any app.
PAIRED_INTEGRATIONS: Final = {slug: domain for domain, slug in SERVER_APPS.items()}
# 0.7.4: how long the Supervisor's answer about a server's app stands (Device
# health asks each minute while Matter or Z-Wave JS can't reach its server).
APP_STATE_FOR: Final = timedelta(minutes=1)
# Public catalogues: the official repository, and those every Supervisor
# lists by default (the community's, ESPHome's, Music Assistant's).
PUBLIC_REPOSITORY: Final = "core"
# The longest slug taken back from the card (the Supervisor's own limit is
# 60, its older apps may be a little longer).
SLUG_MAX: Final = 64
PUBLIC_REPOSITORY_URLS: Final = frozenset(
    {
        "https://github.com/hassio-addons/repository",
        "https://github.com/esphome/home-assistant-addon",
        "https://github.com/music-assistant/home-assistant-addon",
    }
)


def _slug(value: Any) -> str:
    """An app's slug as the card sends it back.

    The Supervisor's own pattern (letters, digits, "-", "_" and "."; 0.7.3:
    a dot too, as in "e92a3241_paradox_alarm_interface_3.x"), at most 64
    long; never only dots.
    """
    if (
        isinstance(value, str)
        and 0 < len(value) <= SLUG_MAX
        and all(c.isascii() and (c.isalnum() or c in "_-.") for c in value)
        and value.strip(".")
    ):
        return value
    raise probatio.Invalid("not an app")


# The settings commands (admins), each with its way back.
ADDON_CHANGES: Final = {
    probatio.Optional("ignore_addon"): _slug,
    probatio.Optional("unignore_addon"): _slug,
    probatio.Optional("snooze_addon"): _slug,
    probatio.Optional("unsnooze_addon"): _slug,
}


def _word(value: object) -> str:
    """An enum's value ("auto", "stopped") or the text itself."""
    return str(getattr(value, "value", value) or "")


def _url(value: object) -> str:
    return str(value or "").strip().lower().removesuffix("/").removesuffix(".git")


def public_names(store: Mapping[str, Any]) -> dict[str, str]:
    """Slug → name of the apps in a public catalogue (the Supervisor's store)."""
    repositories = store.get("repositories")
    public = {PUBLIC_REPOSITORY} | {
        str(repo.get("slug"))
        for repo in (repositories if isinstance(repositories, list) else [])
        if isinstance(repo, Mapping)
        and (_url(repo.get("source")) in PUBLIC_REPOSITORY_URLS)
    }
    addons = store.get("addons")
    return {
        str(addon["slug"]): str(addon["name"])
        for addon in (addons if isinstance(addons, list) else [])
        if isinstance(addon, Mapping)
        and addon.get("slug")
        and addon.get("name")
        and str(addon.get("repository")) in public
    }


class AddonWatch:
    """Apps set to start at boot that are stopped, for System health."""

    def __init__(self, hass: HomeAssistant, options: Mapping[str, Any]) -> None:
        """Nothing is read until System health asks."""
        self.hass = hass
        self.ignored: set[str] = set(options.get(CONF_IGNORED_ADDONS) or [])
        self.snoozed: set[str] = set(options.get(CONF_SNOOZED_ADDONS) or [])
        self.stopped_since: dict[str, datetime] = {}
        # The apps System health reported at its last look; those the
        # Supervisor confirmed (or didn't answer about) before their first
        # report, and those it is being asked about.
        self.reported: set[str] = set()
        self.confirmed: set[str] = set()
        self._checking: set[str] = set()
        # Runs that question (the manager's: a task that goes with the entry).
        self.background: Callable[[Coroutine[Any, Any, None], str], object] = (
            hass.async_create_background_task
        )
        # Supervisor jobs seen running (uuid → when first seen).
        self.jobs: dict[str, datetime] = {}
        self._unsub: CALLBACK_TYPE | None = None
        # Snoozes that ended (it runs again, or it was removed).
        self.on_released: Callable[[list[str]], None] = lambda _: None
        # 0.7.4: whether Device health already reports an integration's outage
        # (its devices can't report because its server is away): its app
        # isn't reported here too (one outage, one alert). The manager's.
        self.outage_reported: Callable[[str], bool] = lambda _: False
        # 0.7.4: apps seen running, and whether the first look was while Home
        # Assistant started (an app not seen running since "hasn't started").
        self._seen_started: set[str] = set()
        self._booting: bool | None = None
        # 0.7.4: the Supervisor's answers about the server apps (slug →
        # running, when it answered), and those being asked.
        self._app_states: dict[str, tuple[bool, datetime]] = {}
        self._asking: set[str] = set()

    @property
    def supervised(self) -> bool:
        """HA OS or Supervised (with the Supervisor's integration loaded)."""
        return is_hassio(self.hass) and "hassio" in self.hass.config.components

    @callback
    def start(self) -> None:
        """Follow the Supervisor's jobs (backups, restores, updates)."""
        if is_hassio(self.hass):
            self._unsub = async_dispatcher_connect(
                self.hass, SUPERVISOR_EVENT, self._supervisor_event
            )

    @callback
    def stop(self) -> None:
        """Stop following them (unload)."""
        if self._unsub is not None:
            self._unsub()
            self._unsub = None

    @callback
    def _supervisor_event(self, event: Any) -> None:
        if not isinstance(event, Mapping) or event.get("event") != "job":
            return
        data = event.get("data")
        if not isinstance(data, Mapping):
            return
        uuid = str(data.get("uuid") or "")
        name = str(data.get("name") or "")
        if not uuid or not any(word in name for word in BUSY_JOB_WORDS):
            return
        if data.get("done") is True:
            self.jobs.pop(uuid, None)
        elif uuid in self.jobs or len(self.jobs) < MAX_JOBS:
            self.jobs.setdefault(uuid, dt_util.utcnow())

    def busy(self, now: datetime) -> bool:
        """A backup, a restore or an update is running."""
        self.jobs = {u: at for u, at in self.jobs.items() if now - at < JOB_MAX_AGE}
        if self.jobs:
            return True
        registry = er.async_get(self.hass)
        if any(
            state.attributes.get("in_progress")
            and (entity := registry.async_get(state.entity_id)) is not None
            and entity.platform == SUPERVISOR_PLATFORM
            for state in self.hass.states.async_all("update")
        ):
            return True
        return self._backup_running() or self._supervisor_busy()

    def _backup_running(self) -> bool:
        if "backup" not in self.hass.config.components:
            return False
        try:
            from homeassistant.components.backup import (  # noqa: PLC0415
                async_get_manager,
            )

            state = str(async_get_manager(self.hass).state)
        except Exception:  # noqa: BLE001 - the backup manager not ready
            return False
        return state in BUSY_BACKUP_STATES

    def _supervisor_busy(self) -> bool:
        try:
            from homeassistant.components.hassio import (  # noqa: PLC0415
                get_info,
            )

            state = str(get_info(self.hass).get("state") or "")
        except Exception:  # noqa: BLE001 - the Supervisor not ready
            return False
        return state in BUSY_SUPERVISOR_STATES

    def _boot_fail_repairs(self) -> set[str]:
        """Apps the Supervisor already reports as failed at boot (Repairs)."""
        return {
            str((issue.translation_placeholders or {}).get("reference") or "")
            for issue in ir.async_get(self.hass).issues.values()
            if issue.domain == "hassio"
            and issue.translation_key == BOOT_FAIL_ISSUE
            and issue.active
            and issue.dismissed_version is None
        }

    def _names(self) -> dict[str, str]:
        """Public catalogue names, from the Supervisor's store.

        0.7.3 (HACS review): through hassio's public get_store only, read
        while an app is shown (a minute at most), never Home Assistant's
        own copy in hass.data.
        """
        try:
            from homeassistant.components.hassio import (  # noqa: PLC0415
                get_store,
            )

            store = get_store(self.hass)
        except Exception:  # noqa: BLE001 - the Supervisor not ready
            return {}
        return public_names(store) if isinstance(store, Mapping) else {}

    def news(self, now: datetime, starting: bool, lang: str) -> HealthNews:
        """System health's rows and lines.

        While Home Assistant starts or the Supervisor is busy, the clock of
        an app not reported yet starts again; one already reported stays,
        since the same time.
        """
        if not self.supervised:
            return HealthNews()
        try:
            from homeassistant.components.hassio import (  # noqa: PLC0415
                get_addons_info,
            )

            addons = get_addons_info(self.hass)
        except Exception:  # noqa: BLE001 - the Supervisor not ready
            return HealthNews()
        hold = starting or self.busy(now)
        if self._booting is None:
            # 0.7.4: first looked while Home Assistant starts (not a reload).
            self._booting = starting
        reported = self._boot_fail_repairs()
        released = sorted(s for s in self.snoozed if s not in addons)
        candidates: dict[str, Mapping[str, Any]] = {}
        for slug, info in sorted(addons.items()):
            if not isinstance(info, Mapping):
                continue
            state = str(info.get("state") or "")
            if state == "started":
                self._seen_started.add(slug)
            if slug in self.snoozed and state == "started":
                released.append(slug)
            if (
                state in STOPPED_STATES
                and str(info.get("boot") or "") == "auto"
                and str(info.get("startup") or "") != "once"
                and slug not in self.ignored | self.snoozed | reported
                and not self._integration_disabled(slug)
                and not self._outage_reported(slug)
            ):
                candidates[slug] = info
        before = self.stopped_since
        self.stopped_since = {
            slug: now if hold and slug not in self.reported else before.get(slug, now)
            for slug in candidates
        }
        if released:
            self.snoozed -= set(released)
            self.on_released(sorted(released))
        due = [
            slug
            for slug in candidates
            if now - self.stopped_since[slug] >= STOPPED_AFTER
        ]
        self.confirmed &= set(due)
        for slug in due:
            if slug not in self.reported | self.confirmed | self._checking:
                self._check(slug)
        shown = [
            (slug, candidates[slug])
            for slug in due
            if slug in self.reported or slug in self.confirmed
        ]
        self.reported = {slug for slug, _ in shown}
        names = self._names() if shown else {}
        items: list[ReportItem] = []
        lines: list[str] = []
        for slug, addon in shown:
            since = self.stopped_since[slug]
            public = names.get(slug)
            lines.append(
                describe.text(lang, "addon_stopped", name=public)
                if public
                else describe.text(lang, "addon_stopped_unnamed")
            )
            items.append(
                ReportItem(
                    kind=KIND_ADDON_STOPPED,
                    ok=False,
                    # The card shows its own name; WatchFor a public one only.
                    name=str(addon.get("name") or slug),
                    report_name=public or describe.text(lang, "addon_unnamed"),
                    id=slug if public else None,
                    state=describe.text(lang, f"addon_state_{addon.get('state')}"),
                    since=since,
                    icon=ICON,
                    detail=describe.text(lang, "addon_hint"),
                    key=slug,
                )
            )
        return HealthNews(
            items=tuple(items),
            lines=tuple(lines),
            held=starting and len(shown) < len(candidates),
            grace=None if hold else self._grace(now, candidates, lang),
        )

    def _grace(
        self, now: datetime, candidates: Mapping[str, Mapping[str, Any]], lang: str
    ) -> Grace | None:
        """The apps stopped, not reported yet: when each is (0.7.4).

        Its own name (the card's only, as its row); "hasn't started yet"
        when not seen running since Home Assistant started (a reboot's apps
        start after it), else "stopped". Due but waiting for the
        Supervisor's own word: in a moment.
        """
        # Not one the Supervisor just said runs, or no longer starts at boot
        # (its clock was dropped; it counts again from the next look).
        waiting = sorted(
            (since + STOPPED_AFTER, str(info.get("name") or slug), slug)
            for slug, info in candidates.items()
            if slug not in self.reported
            and (since := self.stopped_since.get(slug)) is not None
        )
        if not waiting:
            return None
        not_started = all(slug not in self._seen_started for _, _, slug in waiting)
        kind = "app_not_started" if self._booting and not_started else "app_stopped"
        return Grace(
            describe.join_items(lang, [name for _, name, _ in waiting]),
            describe.text(lang, f"grace_{kind}"),
            max(waiting[0][0], now),
            kind,
            len(waiting),
        )

    def _integration_disabled(self, slug: str) -> bool:
        """Its paired integration (PAIRED_INTEGRATIONS) is there, every entry disabled."""
        domain = PAIRED_INTEGRATIONS.get(slug)
        if domain is None:
            return False
        entries = self.hass.config_entries.async_entries(domain, include_ignore=False)
        return bool(entries) and all(e.disabled_by is not None for e in entries)

    def _outage_reported(self, slug: str) -> bool:
        """Device health reports its paired integration's outage (0.7.4)."""
        domain = PAIRED_INTEGRATIONS.get(slug)
        return domain is not None and self.outage_reported(domain)

    def server_running(self, slug: str, now: datetime) -> bool | None:
        """Whether a server's app runs, as the Supervisor said within a minute (0.7.4).

        Device health asks while Matter or Z-Wave JS can't reach its server:
        with the app running again, Home Assistant only waits for its next
        try (up to 10 minutes after a long outage). The Supervisor's own
        answer (Home Assistant's copy of an app's state can be old), asked in
        the background at most once a minute. None without a Supervisor,
        before it answered, when it didn't, or when its answer is old.
        """
        if not self.supervised:
            return None
        known = self._app_states.get(slug)
        if (known is None or now - known[1] >= APP_STATE_FOR) and (
            slug not in self._asking
        ):
            self._asking.add(slug)
            self.background(self._async_app_state(slug), "watchfor app state")
        if known is None or now - known[1] >= 2 * APP_STATE_FOR:
            return None
        return known[0]

    async def _async_app_state(self, slug: str) -> None:
        from homeassistant.components.hassio import (  # noqa: PLC0415
            get_supervisor_client,
        )

        try:
            async with asyncio.timeout(CHECK_TIMEOUT):
                info = await get_supervisor_client(self.hass).addons.addon_info(slug)
        except Exception as err:  # noqa: BLE001 - no answer: not known
            LOGGER.debug("Could not ask the Supervisor about an app: %r", err)
            self._app_states.pop(slug, None)
        else:
            self._app_states[slug] = (_word(info.state) == "started", dt_util.utcnow())
        finally:
            self._asking.discard(slug)

    @callback
    def _check(self, slug: str) -> None:
        """Ask the Supervisor about an app once, before its first report."""
        self._checking.add(slug)
        self.background(self._async_check(slug), "watchfor app check")

    async def _async_check(self, slug: str) -> None:
        try:
            still = await self._still_stopped(slug)
        except Exception as err:  # noqa: BLE001 - no answer: the cached info stands
            LOGGER.debug("Could not ask the Supervisor about an app: %r", err)
            still = True
        finally:
            self._checking.discard(slug)
        if still:
            self.confirmed.add(slug)
        else:
            # Running, or no longer set to start at boot (Home Assistant's
            # copy is older): its 20 minutes start again.
            self.stopped_since.pop(slug, None)

    async def _still_stopped(self, slug: str) -> bool:
        """The Supervisor's own answer: stopped, and set to start at boot."""
        from homeassistant.components.hassio import (  # noqa: PLC0415
            get_supervisor_client,
        )

        async with asyncio.timeout(CHECK_TIMEOUT):
            info = await get_supervisor_client(self.hass).addons.addon_info(slug)
        return _word(info.boot) == "auto" and _word(info.state) in STOPPED_STATES

    def own_names(self) -> dict[str, str]:
        """Every installed app's own name (Ignored & paused), read once."""
        try:
            from homeassistant.components.hassio import (  # noqa: PLC0415
                get_addons_info,
            )

            addons = get_addons_info(self.hass)
        except Exception:  # noqa: BLE001 - no Supervisor (any more)
            return {}
        return {
            slug: str(info.get("name") or slug)
            for slug, info in addons.items()
            if isinstance(info, Mapping)
        }


def apply_addon_changes(options: dict[str, Any], changes: Mapping[str, Any]) -> None:
    """Ignore an app (or count it again), in place."""
    for key, field, add in (
        ("ignore_addon", CONF_IGNORED_ADDONS, True),
        ("unignore_addon", CONF_IGNORED_ADDONS, False),
        ("snooze_addon", CONF_SNOOZED_ADDONS, True),
        ("unsnooze_addon", CONF_SNOOZED_ADDONS, False),
    ):
        if key not in changes:
            continue
        slugs = [s for s in options.get(field) or [] if s != changes[key]]
        if add:
            slugs.append(changes[key])
        if slugs:
            options[field] = sorted(slugs)
        else:
            options.pop(field, None)


def addon_undo(before: Mapping[str, Any], changes: Mapping[str, Any]) -> dict[str, Any]:
    """The way back from what this change did (a delta)."""
    undo: dict[str, Any] = {}
    for key, field, back, added in (
        ("ignore_addon", CONF_IGNORED_ADDONS, "unignore_addon", True),
        ("unignore_addon", CONF_IGNORED_ADDONS, "ignore_addon", False),
        ("snooze_addon", CONF_SNOOZED_ADDONS, "unsnooze_addon", True),
        ("unsnooze_addon", CONF_SNOOZED_ADDONS, "snooze_addon", False),
    ):
        slug = changes.get(key)
        if slug is not None and (slug in (before.get(field) or [])) is not added:
            undo[back] = slug
    return undo
