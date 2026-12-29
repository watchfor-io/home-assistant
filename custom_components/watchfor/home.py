"""One home, one channel: every watch in one report to one token.

WatchFor knows this Home Assistant as one *home* with one token. Home
Assistant sends

* an **alive ping** (an empty POST) every ``X-WatchFor-Alive-Seconds``: the
  home's dead-man switch ("Home Assistant unreachable");
* one **``watchfor.report/v3``** with the verdict of every watch: on change
  (3 s after the first change, at least 5 s apart) and every 10 minutes,
  always to the token itself, never ``/fail``.

WatchFor turns each check's verdict into its own alert rules and incidents
("Home · Water leak"). Home Assistant still decides WHAT is a problem.

One mode (0.7.0): every install, also one that had a monitor per watch
before (0.5.x, 0.6.x), simply registers its home with ``POST /homes``.
WatchFor removes that install's old per-watch monitors itself (or pauses
them while the home waits for a slot); Home Assistant never deletes or
pings them. An organization without homes (``POST /homes`` → 404 or 403)
gets one calm note in Repairs, and Home Assistant asks again once a day:
the watches are checked in Home Assistant only until then.
"""

from __future__ import annotations

import asyncio
from collections import deque
from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from functools import partial
import hashlib
import json
import re
import secrets
import time
from typing import TYPE_CHECKING, Any, Final

import aiohttp
from homeassistant.components import persistent_notification
from homeassistant.const import EVENT_HOMEASSISTANT_STOP, __version__ as ha_version
from homeassistant.core import CALLBACK_TYPE, Event, HassJob, HomeAssistant, callback
from homeassistant.helpers import (
    entity_registry as er,
    instance_id,
    issue_registry as ir,
)
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.dispatcher import (
    async_dispatcher_connect,
    async_dispatcher_send,
)
from homeassistant.helpers.event import async_call_later
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from . import describe
from .api import (
    Home,
    HomeAlerting,
    WatchForConflictError,
    WatchForConnectionError,
    WatchForError,
    WatchForForbiddenError,
    WatchForNotFoundError,
    WatchForRateLimitError,
    clamp_alive,
    normalize_server,
    send_home_ping,
)
from .const import (
    ALIVE_PERIOD_SECONDS,
    ALL_PRESETS,
    CONF_HOME,
    CONF_PRESETS,
    CONF_PRIVATE_MODE,
    CONF_REPORT_OK_ITEMS,
    CONF_SERVER,
    CONF_WATCHES,
    DOMAIN,
    LEGACY_HEARTBEATS,
    LOGGER,
    PRESET_ALIVE,
    PRESET_BACKUPS,
    PRESET_DEVICE_HEALTH,
    PRESET_SYSTEM_HEALTH,
    PRESET_ZIGBEE,
    REPAIRS_URL,
    USER_AGENT,
    VERSION,
    backoff,
    home_url,
    integration_url,
    markdown_text,
    with_query,
)
from .home_report import (
    CAUSE_SENSORS_GONE,
    GROUP_BATTERIES_CRITICAL,
    GROUP_BATTERIES_LOW,
    GROUP_DEVICES_OFFLINE,
    GROUP_SAFETY,
    GROUP_SYSTEM,
    GROUP_WATCHES,
    LAST_PROBLEM_SECONDS,
    LEVEL_CRITICAL,
    MAX_CHECKS,
    MODE_CHANGE,
    MODE_REFRESH,
    ORIGIN_PRESET,
    ORIGIN_WATCH,
    PENDING_STARTING,
    REFRESH_SECONDS,
    STATUS_OK,
    STATUS_PAUSED,
    STATUS_PROBLEM,
    STATUS_UNKNOWN,
    Battery,
    Check,
    Item,
    LastProblem,
    Source,
    build_home_report,
    clean_text,
    iso_time,
    order_checks,
)
from .host import FEATURE_HOST, FEATURE_PENDING, HOST_CHECK_KEY
from .other_homes import GONE_RULE_SUFFIX
from .report import (
    KIND_BATTERY,
    KIND_COORDINATOR,
    KIND_DEVICE,
    KIND_EVENT,
    KIND_INTEGRATION,
    ReportItem,
    private_system_rows,
)
from .watches import (
    BACK_DEVICES,
    CONDITION_STATE_IS,
    PENDING_GONE,
    PENDING_NOT_IN_HA,
    PENDING_ZHA_NOT_RUN,
    PENDING_ZIGBEE,
    PENDING_ZIGBEE_AWAY,
    CustomEvaluator,
    DeviceHealthEvaluator,
    DeviceSplit,
    WatchResult,
    WatchSpec,
    explicit_entities,
)

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry

    from .heartbeats import HeartbeatManager, Runner

STATE_ACTIVE: Final = "active"
STATE_WAITING_FOR_SLOT: Final = "waiting_for_slot"
STATE_PAUSED: Final = "paused"
# Paused in WatchFor, or waiting for a slot: alive pings and the 10-minute
# refresh only, no change reports (fixtures README §9).
QUIET_STATES: Final = (STATE_PAUSED, STATE_WAITING_FOR_SLOT)
CHECKS_NOT_PRIVATE: Final = "checks_not_private"
# WatchFor's rules for the home itself (lib/homes/alert-settings.ts): its
# liveness ("the home went silent") and the safety net when reports stop.
HOME_ALIVE_RULES: Final = (
    "Home Assistant unreachable",
    "Home Assistant: checks not reporting",
)
STATE_WAITING_FIRST_REPORT: Final = "waiting_first_report"
# A report delivered while the home waits for its first one: WatchFor makes
# it active right after, so the state shown is asked again this soon (not a
# whole alive period later).
STATE_REFRESH_SECONDS: Final = 5.0
# A home waiting for its first report after it went (a grant, a resume): the
# alive ping every 15 s for up to 3 minutes, so "active" shows within seconds
# of WatchFor's minute sweep.
FIRST_REPORT_PING_SECONDS: Final = 15.0
FIRST_REPORT_FOLLOW_SECONDS: Final = 180.0
# Sending (contract defaults.json "client_budget"). A watch already waits 3 s
# after a change before it evaluates; the report then gathers what else
# changed in the same moment.
CHANGE_DEBOUNCE_SECONDS: Final = 0.25
MIN_GAP_SECONDS: Final = 5.0
# A new boot's first report waits this long after the load (contract
# client_budget.firstReportAfterLoadSeconds), so it rarely shares a receive
# second with the last report of the boot before.
FIRST_REPORT_AFTER_LOAD_SECONDS: Final = 3.0
GENERAL_PER_MINUTE: Final = 20
SAFETY_PER_MINUTE: Final = 4
RETRY_SECONDS: Final = 30.0
RATE_LIMIT_SECONDS: Final = 60.0
REFUSED_BACKOFF_MAX: Final = 600.0
# Asking WatchFor about the home (it may have been removed or unmerged).
VERIFY_SECONDS: Final = 1800.0
# POST /homes again after a refusal.
REGISTER_RETRY: Final = timedelta(hours=6)
# Homes not available for the organization (404/403): asked once a day.
REGISTER_RETRY_UNAVAILABLE: Final = timedelta(days=1)
# An outage, a lost answer, a request still in progress: again in a minute,
# doubling up to 15 minutes.
RETRY_FAST_SECONDS: Final = 60.0
RETRY_FAST_MAX_SECONDS: Final = 900.0
CHECKS_RETRY_MAX_SECONDS: Final = 1800.0
# A check's name as the blueprints say it (with fixed words around it).
CHECK_NAME_SPOKEN_MAX: Final = 60
# A forced look at the home (a report's 404) at most this often.
VERIFY_FORCED_SECONDS: Final = 600.0
# The alive ping on a 404/410: again after a minute, doubling to 10 minutes.
ALIVE_GONE_RETRY_SECONDS: Final = 60.0
ALIVE_GONE_RETRY_MAX_SECONDS: Final = 600.0
STORE_VERSION: Final = 1
STORE_SAVE_DELAY: Final = 10.0

SIGNAL_HOME_STATE: Final = "watchfor_home_state_{}"
# 0.7.1: an alive ping got through (a restart's window can go at once).
SIGNAL_HOME_ALIVE: Final = "watchfor_home_alive_{}"
DATA_HOME_ALIVE: Final = f"{DOMAIN}_home_pingers"
ISSUE_WAITING_FOR_SLOT: Final = "home_waiting_for_slot"
ISSUE_UNMERGED: Final = "home_unmerged"
# 0.7: POST /homes said 404/403: no homes for this organization yet.
ISSUE_HOMES_UNAVAILABLE: Final = "homes_unavailable"
# 0.7: POST /homes said 403: this connection can't add the home (a member, a
# read-only scope, a "this home only" credential bound to another install).
ISSUE_HOME_BLOCKED: Final = "home_blocked"
# What the entry keeps while POST /homes is refused (gone once it works).
REFUSAL_KEYS: Final = (
    "unavailable",
    "unavailable_at",
    "blocked",
    "blocked_at",
    "blocked_reason",
)
# 0.7: what WatchFor did with this install's old per-watch monitors.
NOTICE_LEGACY: Final = "watchfor_legacy_monitors_{}"
ISSUE_TOO_MANY_CHECKS: Final = "home_too_many_checks"
ISSUE_PAUSED: Final = "home_paused"
# 0.6.7: a ping address outside the WatchFor server, so nothing was sent.
ISSUE_PING_REFUSED: Final = "ping_refused"
PING_URL_REFUSED: Final = "ping_url_refused"
DATA_PING_REFUSED: Final = f"{DOMAIN}_ping_refused"

# The built-in watches' check keys ("Device health" is three checks:
# devices offline, low and critical batteries).
PRESET_CHECK_KEYS: Final = {
    PRESET_BACKUPS: "backups",
    PRESET_SYSTEM_HEALTH: "system_health",
    PRESET_ZIGBEE: "zigbee",
    PRESET_DEVICE_HEALTH: "devices_offline",
}
# A Safety watch of one kind takes its kind's preset key (contract
# HOME_PRESET_CHECK_KEYS): the first of a kind only, given once (README §10).
PRESET_KEYS_BY_FAMILY: Final = {
    "leak": "leak",
    "smoke": "smoke_gas_co",
    "doors": "door_window",
}
SAFETY_PRESET_KEYS: Final = frozenset(PRESET_KEYS_BY_FAMILY.values())
# Sensors whose watch belongs to Safety by what it watches (life safety).
SAFETY_WATCH_CLASSES: Final = frozenset(
    {"moisture", "smoke", "gas", "carbon_monoxide", "safety"}
)
# A battery is a safety battery when its device has one of these, watched
# by a Safety watch (its own critical limit).
SAFETY_DEVICE_CLASSES: Final = frozenset(
    {
        "moisture",
        "smoke",
        "gas",
        "carbon_monoxide",
        "safety",
        "door",
        "window",
        "garage_door",
        "opening",
    }
)


# ------------------------------------------------------------------- checks


@dataclass(frozen=True, slots=True)
class CheckDef:
    """A check as WatchFor registers it (key, group, name, origin)."""

    key: str
    group: str
    name: str
    origin: str
    paused: bool = False
    waiting_since: str = ""

    def registration(self) -> dict[str, Any]:
        """``{key, origin, group, name}`` for ``POST /homes``."""
        return {
            "key": self.key,
            "origin": self.origin,
            "group": self.group,
            # Cleaned as WatchFor cleans it: a name empty once cleaned is a 400.
            "name": clean_text(self.name, 120) or self.key,
        }

    def with_pause(self) -> dict[str, Any]:
        """The same plus ``paused`` (and when it started) for ``PUT /checks``."""
        data = {**self.registration(), "paused": self.paused}
        if self.paused and (since := dt_util.parse_datetime(self.waiting_since)):
            data["waiting_since"] = iso_time(since)
        return data


def registry_class(hass: HomeAssistant, entity_id: str) -> str | None:
    """The device class of an entity as the registry knows it."""
    entry = er.async_get(hass).async_get(entity_id)
    if entry is None:
        return None
    value = entry.device_class or entry.original_device_class
    return str(value) if value else None


def watch_group(hass: HomeAssistant, spec: WatchSpec) -> str:
    """Safety or "My watches" for a custom watch.

    Set when the watch was made (leak, smoke, door suggestions); otherwise a
    watch over leak, smoke, gas or CO sensors that alerts on "on" is Safety.
    """
    if spec.group in (GROUP_SAFETY, GROUP_WATCHES):
        return spec.group
    entities = explicit_entities(spec.target)
    if (
        spec.condition == CONDITION_STATE_IS
        and entities
        and all(
            e.startswith("binary_sensor.")
            and registry_class(hass, e) in SAFETY_WATCH_CLASSES
            for e in entities
        )
    ):
        return GROUP_SAFETY
    return GROUP_WATCHES


# The home itself ("Home Assistant online"): WatchFor's "unreachable" row.
ROW_UNREACHABLE: Final = "unreachable"
# WatchFor's severity for a problem of each group, as its default rows set it
# (www lib/homes/contract/rules.ts: DEFAULT_HOME_ROWS urgency, then the
# urgency's rule severity). The contract's defaults.json pins both ("rows",
# "urgency_rules"); a test compares this table with it, so drift is loud.
DEFAULT_GROUP_SEVERITY: Final = {
    ROW_UNREACHABLE: "critical",
    GROUP_SAFETY: "critical",
    GROUP_DEVICES_OFFLINE: "warning",
    GROUP_BATTERIES_LOW: "info",
    GROUP_BATTERIES_CRITICAL: "warning",
    GROUP_SYSTEM: "warning",
    GROUP_WATCHES: "warning",
}
SEVERITY_ORDER: Final = ("critical", "warning", "info")
# An urgency set in WatchFor → its rules' severity (the same rules.ts table:
# "urgency_rules" in defaults.json; the digest's rules are info).
URGENCY_SEVERITY: Final = {
    "critical": "critical",
    "warning": "warning",
    "digest": "info",
}


def preset_group(key: str) -> str:
    """The group of a preset's one check (Device health has three)."""
    return GROUP_DEVICES_OFFLINE if key == PRESET_ZIGBEE else GROUP_SYSTEM


def watchfor_severity(
    hass: HomeAssistant,
    key: str,
    spec: WatchSpec | None,
    alerting: HomeAlerting | None = None,
    failing: Collection[str] = (),
) -> str:
    """How WatchFor alerts on a watch's problem (QA 0.7.1: one severity).

    The urgency WatchFor alerts its check with (``GET /homes/{id}/alerting``:
    the check's own, else its row's), as last read; never read (or not
    there), its group's default: the home itself and Safety critical, the
    rest a warning. Device health: the worst of its failing checks
    (``failing``: their groups), the worst of all three while none fails
    (0.7.1 review: one low battery was red because critical batteries are
    critical). Never the "How urgent" stored in Home Assistant: WatchFor
    alerts by what is set there, so a Freezer stored as critical was red on
    the card and amber in WatchFor. An open incident's own severity wins on
    the card.
    """
    pairs = _judged_pairs(hass, key, spec, failing)
    found = {_check_severity(alerting, check, group) for check, group in pairs}
    return next(level for level in SEVERITY_ORDER if level in found)


def watchfor_alerts_off(
    hass: HomeAssistant,
    key: str,
    spec: WatchSpec | None,
    alerting: HomeAlerting | None,
    failing: Collection[str] = (),
) -> bool:
    """WatchFor sends no alert for the watch's problem (0.7.1): its checks off.

    As last read (the check's own, else its row's); never read: False (the
    defaults alert on everything). Device health by its failing checks, as
    its severity (0.7.1 review: offline devices whose check is off said
    nothing because the batteries' checks were on); all three while none
    fails.
    """
    if alerting is None:
        return False
    return not any(
        alerting.checks_enabled.get(check, alerting.rows_enabled.get(group, True))
        for check, group in _judged_pairs(hass, key, spec, failing)
    )


def device_health_failing(split: DeviceSplit) -> tuple[str, ...]:
    """Device health's failing checks, by group: offline, low or critical batteries.

    As the home's report fails them (``_device_checks``).
    """
    return tuple(
        group
        for group, problems in (
            (GROUP_DEVICES_OFFLINE, split.offline),
            (GROUP_BATTERIES_LOW, split.low),
            (GROUP_BATTERIES_CRITICAL, split.critical),
        )
        if problems
    )


def _judged_pairs(
    hass: HomeAssistant, key: str, spec: WatchSpec | None, failing: Collection[str]
) -> list[tuple[str, str]]:
    """The checks a watch's problem is judged by: the failing ones, else all."""
    pairs = _check_pairs(hass, key, spec)
    return [pair for pair in pairs if pair[1] in failing] or pairs


def _check_pairs(
    hass: HomeAssistant, key: str, spec: WatchSpec | None
) -> list[tuple[str, str]]:
    """A watch's checks in WatchFor: (check key, its group's row)."""
    if key == PRESET_ALIVE:
        # The home itself: a row, no check of its own.
        return [("", ROW_UNREACHABLE)]
    if spec is not None:
        return [(home_key(spec), watch_group(hass, spec))]
    if key == PRESET_DEVICE_HEALTH:
        return [
            (group, group)
            for group in (
                GROUP_DEVICES_OFFLINE,
                GROUP_BATTERIES_LOW,
                GROUP_BATTERIES_CRITICAL,
            )
        ]
    return [(PRESET_CHECK_KEYS.get(key, key), preset_group(key))]


def _check_severity(alerting: HomeAlerting | None, check: str, group: str) -> str:
    """One check's severity: as set in WatchFor, else its group's default."""
    urgency = None
    if alerting is not None:
        urgency = alerting.checks.get(check) or alerting.rows.get(group)
    return URGENCY_SEVERITY.get(urgency or "") or DEFAULT_GROUP_SEVERITY.get(
        group, "warning"
    )


def is_private(options: Mapping[str, Any]) -> bool:
    """Private mode: verdicts and counts only leave the home."""
    return bool(options.get(CONF_PRIVATE_MODE, False))


def spec_family(hass: HomeAssistant, spec: WatchSpec) -> str:
    """leak, smoke, doors or garage when a watch names one kind of sensor."""
    kinds = {
        SAFETY_KINDS.get(registry_class(hass, e) or "", "")
        for e in explicit_entities(spec.target)
    }
    return next(iter(kinds)) if len(kinds) == 1 else ""


def home_key(spec: WatchSpec) -> str:
    """A watch's check key in the home: given once, else ``watch_<id>``."""
    return spec.check_key or spec.key


# WatchFor's own line for a home check's problem when Home Assistant sent no
# summary (its incident's "detected"): English, never this home's words.
WATCHFOR_PROBLEM_LINE: Final = "Home Assistant reports a problem"

# A clock time as the home's "must happen by" sentence writes it ("06:00").
_CLOCK_RE: Final = re.compile(r"\b([01]\d|2[0-3]):([0-5]\d)\b")


def key_map(options: Mapping[str, Any]) -> dict[str, str]:
    """Runner key → check key (Device health → devices offline, watches)."""
    keys: dict[str, str] = dict(PRESET_CHECK_KEYS)
    for raw in options.get(CONF_WATCHES) or []:
        spec = WatchSpec.from_dict(raw)
        keys[spec.key] = home_key(spec)
    return keys


def assign_check_keys(
    hass: HomeAssistant,
    watches: list[dict[str, Any]],
    registered: set[str] | None,
) -> bool:
    """Give each watch without one its check key (in place; True: changed).

    The first Safety watch of a kind (leak, smoke/gas/CO, door/window) takes
    the kind's preset key, so even a private home names it ("Water leak").
    ``registered``: every key this home ever registered (None: unknown, so
    every watch counts as known). Never a watch WatchFor already knows by
    its ``watch_<id>`` key (a key change would start its history and rules
    over), and never a preset key the home had before (a new watch would
    silently continue an old check's history).
    """
    taken = {str(w["check_key"]) for w in watches if w.get("check_key")}
    changed = False
    for watch in watches:
        if watch.get("check_key"):
            continue
        spec = WatchSpec.from_dict(watch)
        key = spec.key
        preset = (
            PRESET_KEYS_BY_FAMILY.get(spec_family(hass, spec), "")
            if watch_group(hass, spec) == GROUP_SAFETY
            else ""
        )
        if (
            preset
            and preset not in taken
            and registered is not None
            and spec.key not in registered
            and preset not in registered
        ):
            key = preset
        watch["check_key"] = key
        taken.add(key)
        changed = True
    return changed


def release_stale_presets(hass: HomeAssistant, watches: list[dict[str, Any]]) -> bool:
    """A preset-keyed watch edited to another kind goes back to ``watch_<id>``.

    The safer of the two choices: a "Water leak" check that now watches a
    door would alert under the wrong name (in private mode, the only name
    WatchFor shows). Its own key starts a fresh history; the preset key is
    never handed out again for this home. A watch whose sensors are all gone
    (nothing known about them any more) keeps its key.
    """
    families = {key: family for family, key in PRESET_KEYS_BY_FAMILY.items()}
    changed = False
    for watch in watches:
        key = str(watch.get("check_key") or "")
        if key not in families:
            continue
        spec = WatchSpec.from_dict(watch)
        known = {
            SAFETY_KINDS.get(cls, "")
            for e in explicit_entities(spec.target)
            if (cls := registry_class(hass, e)) is not None
        }
        if known and known != {families[key]}:
            watch["check_key"] = spec.key
            changed = True
    return changed


def check_defs(
    hass: HomeAssistant,
    options: Mapping[str, Any],
    extra: Sequence[CheckDef] = (),
) -> list[CheckDef]:
    """Every check of the enabled watches (at most 64), in a stable order."""
    return all_check_defs(hass, options, extra)[:MAX_CHECKS]


def all_check_defs(
    hass: HomeAssistant,
    options: Mapping[str, Any],
    extra: Sequence[CheckDef] = (),
) -> list[CheckDef]:
    """Every check of the enabled watches, however many (the first 64 report).

    ``extra``: checks judged outside the watches (0.7: host resources), after
    the person's watches.
    """
    lang = describe.language(hass)
    presets = options.get(CONF_PRESETS) or {}
    defs: list[CheckDef] = []
    for key in ALL_PRESETS:
        if key == PRESET_ALIVE or not presets.get(key):
            continue
        if key == PRESET_DEVICE_HEALTH:
            defs += [
                CheckDef(
                    GROUP_DEVICES_OFFLINE,
                    GROUP_DEVICES_OFFLINE,
                    describe.text(lang, "check_devices_offline"),
                    ORIGIN_PRESET,
                ),
                CheckDef(
                    GROUP_BATTERIES_LOW,
                    GROUP_BATTERIES_LOW,
                    describe.text(lang, "check_batteries_low"),
                    ORIGIN_PRESET,
                ),
                CheckDef(
                    GROUP_BATTERIES_CRITICAL,
                    GROUP_BATTERIES_CRITICAL,
                    describe.text(lang, "check_batteries_critical"),
                    ORIGIN_PRESET,
                ),
            ]
            continue
        defs.append(
            CheckDef(
                PRESET_CHECK_KEYS[key],
                preset_group(key),
                describe.text(lang, f"preset_{key}"),
                ORIGIN_PRESET,
            )
        )
    from .discovery import kind_label  # noqa: PLC0415

    private = is_private(options)
    families = {key: family for family, key in PRESET_KEYS_BY_FAMILY.items()}
    for index, raw in enumerate(options.get(CONF_WATCHES) or [], start=1):
        spec = WatchSpec.from_dict(raw)
        key = home_key(spec)
        preset = key in SAFETY_PRESET_KEYS
        if not private:
            name = spec.name
        elif preset:
            # A Safety preset keeps its kind's generic name ("Water leak").
            name = kind_label(lang, families[key])
        else:
            # "Watch 3", the contract's own (English) form.
            name = f"Watch {index}"
        defs.append(
            CheckDef(
                key,
                watch_group(hass, spec),
                name,
                ORIGIN_PRESET if preset else ORIGIN_WATCH,
                paused=spec.waiting,
                waiting_since=spec.waiting_since,
            )
        )
    # Built-in extras (the host check) after the person's watches: over the
    # 64-check limit, a watch is never the one left out for them.
    defs += extra
    return defs


async def async_instance_hash(hass: HomeAssistant) -> str:
    """The full sha256 of Home Assistant's instance id (64 hex)."""
    uuid = await instance_id.async_get(hass)
    return hashlib.sha256(uuid.encode()).hexdigest()


PRIVATE_HOME_NAME: Final = "Home"


def home_name(hass: HomeAssistant, options: Mapping[str, Any] | None = None) -> str:
    """The home's name ("Home" when unnamed), at most 120 characters.

    With ``options`` in private mode: "Home". Home Assistant's location name
    is often an address, and the home's name is in every alert's title.
    """
    if options is not None and is_private(options):
        return PRIVATE_HOME_NAME
    return clean_text(hass.config.location_name or "", 120) or "Home"


def install_facts() -> list[str]:
    """What WatchFor shows about this install and learns only from POST /homes."""
    return [VERSION, ha_version[:40]]


def registration_body(
    hass: HomeAssistant,
    instance: str,
    options: Mapping[str, Any],
    *,
    private: bool | None = None,
    extra: Sequence[CheckDef] = (),
) -> dict[str, Any]:
    """The body of ``POST /homes`` (strict on the server: known fields only)."""
    body: dict[str, Any] = {
        "platform": "home_assistant",
        "instance_id": instance,
        "name": home_name(hass, options),
        "platform_version": ha_version[:40],
        "integration_version": VERSION,
        "time_zone": str(hass.config.time_zone),
        "language": hass.config.language or "en",
        "checks": [d.registration() for d in check_defs(hass, options, extra)],
    }
    # Private mode is Home Assistant's choice and WatchFor's stored setting:
    # on every POST, never left out (a stale "on" from an earlier install
    # would refuse every new watch's name).
    body["private"] = is_private(options) if private is None else private
    return body


# 0.6.x's own: kept (0.7 ignores them) so a downgrade finds its home again.
# Only "unmerged" goes once a home is there (0.6 would never ping it), and
# "mode" says "home" (0.6 then reports through it at once).
MODE_HOME_06: Final = "home"


def home_data(home: Home, *, previous: Mapping[str, Any]) -> dict[str, Any]:
    """What the entry keeps about its home (never the ping URL in logs)."""
    data = {
        **{k: v for k, v in previous.items() if k != "unmerged"},
        "mode": MODE_HOME_06,
        "id": home.id,
        "monitor_id": home.monitor_id,
        "ping_url": home.ping_url or str(previous.get("ping_url") or ""),
        "state": home.state,
        # Believed within 60–3600 s only (a period WatchFor echoes on a ping
        # is held to the same bounds).
        "alive_seconds": clamp_alive(
            home.alive_seconds or previous.get("alive_seconds"), ALIVE_PERIOD_SECONDS
        ),
        "silence_seconds": home.silence_seconds,
        "dashboard_url": home.dashboard_url,
    }
    # v3.2: the newest answer's list (none from an older server: nothing new
    # is sent).
    data.pop("features", None)
    if home.features is not None:
        data["features"] = list(home.features)
    return data


def _count(value: object) -> int:
    """A stored count (0 for anything that isn't a positive whole number)."""
    return value if isinstance(value, int) and value > 0 else 0


def has_home(entry: ConfigEntry[Any]) -> bool:
    """The entry has a home in WatchFor to report to."""
    data = entry.data.get(CONF_HOME) or {}
    return bool(data.get("ping_url")) and bool(data.get("id"))


# Safety sensors by kind, for "What's watched" (the suggestion kinds).
SAFETY_KINDS: Final = {
    "moisture": "leak",
    "smoke": "smoke",
    "gas": "smoke",
    "carbon_monoxide": "smoke",
    "safety": "smoke",
    "door": "doors",
    "window": "doors",
    "opening": "doors",
    "garage_door": "garage",
}


def watched_lines(hass: HomeAssistant, options: Mapping[str, Any]) -> list[str]:
    """What the home's report covers, one line per group ("Safety: …")."""
    from .discovery import battery_count  # noqa: PLC0415

    lang = describe.language(hass)
    presets = options.get(CONF_PRESETS) or {}
    lines: list[str] = []
    kinds: dict[str, set[str]] = {}
    watches = 0
    for raw in options.get(CONF_WATCHES) or []:
        spec = WatchSpec.from_dict(raw)
        if watch_group(hass, spec) != GROUP_SAFETY:
            watches += 1
            continue
        for entity_id in explicit_entities(spec.target):
            kind = SAFETY_KINDS.get(registry_class(hass, entity_id) or "", "")
            if kind:
                kinds.setdefault(kind, set()).add(entity_id)
    if kinds:
        lines.append(
            describe.text(
                lang,
                "watched_safety",
                items=", ".join(
                    describe.plural(lang, f"kind_{kind}", len(ids))
                    for kind, ids in sorted(kinds.items())
                ),
            )
        )
    if presets.get(PRESET_DEVICE_HEALTH):
        health = DeviceHealthEvaluator(hass, PRESET_DEVICE_HEALTH, "", options)
        lines.append(
            describe.text(
                lang,
                "watched_devices",
                devices=describe.plural(lang, "device", health.watched_count),
                batteries=describe.plural(lang, "battery_device", battery_count(hass)),
            )
        )
    system = [
        describe.text(lang, text)
        for key, text in (
            (PRESET_BACKUPS, "watched_backups"),
            (PRESET_SYSTEM_HEALTH, "watched_updates"),
            (PRESET_ZIGBEE, "watched_zigbee"),
        )
        if presets.get(key)
    ]
    if system:
        lines.append(describe.text(lang, "watched_system", items=", ".join(system)))
    if watches:
        lines.append(describe.text(lang, "watched_watches", count=watches))
    return lines or [describe.text(lang, "watched_nothing")]


# ------------------------------------------------------------------ verdicts


def _plain(item: ReportItem) -> Item:
    return Item(
        ok=item.ok,
        # 0.7.2: an app outside the public catalogue is "an app" for WatchFor.
        name=item.name if item.report_name is None else item.report_name,
        id=item.id or "",
        area=item.area or "",
        kind=item.kind,
        state=item.state or "",
        since=item.since,
        icon=item.icon or "",
        device_class=item.device_class or "",
        integration=item.integration or "",
    )


def _battery(item: ReportItem) -> Item | None:
    """A battery item with its level (a binary "battery low" one: level only)."""
    if item.level is None:
        return None
    return replace(
        _plain(item),
        battery=Battery(pct=item.pct, level=item.level, safety=bool(item.safety)),
    )


def _rows(result: WatchResult, *, private: bool = False) -> list[ReportItem]:
    """What WatchFor gets: no grouped members, nothing left uncounted.

    Private mode (0.7.2): System health's error spikes and stopped apps by
    kind only.
    """
    rows = [i for i in result.items if i.group is None and not i.quiet]
    return private_system_rows(rows) if private else rows


@dataclass(slots=True)
class _Carry:
    """What a reload of the entry keeps (in this process only)."""

    boot: str
    seq: int
    private: bool
    latest: dict[str, Check]
    sent_fp: dict[str, tuple[Any, ...]]
    sent_status: dict[str, str]
    # QA final: a reload inside the start's hold keeps the hold (its start
    # and its end: a shorter grace never ends it early) and each check's
    # track (a problem before the start stays one).
    booted_at: datetime | None = None
    hold_until: datetime | None = None
    tracks: dict[str, _Track] = field(default_factory=dict)
    # 0.7.1: the watches whose start hold ended early (what they read is back),
    # and when Home Assistant had started (what reported since is back).
    released: set[str] = field(default_factory=set)
    ha_started_at: datetime | None = None
    # When the entry unloaded: a setup later than the restart grace (one
    # that failed, a disable and enable days apart) starts afresh.
    written_at: datetime = field(default_factory=dt_util.utcnow)


# The entries' carried state between unload and setup (a reload).
DATA_CARRY: Final = f"{DOMAIN}_home_carry"
# 0.7.1 QA batch 10: each entry's PUT /checks, one at a time across reloads
# (entry id → lock).
DATA_CHECKS_LOCK: Final = f"{DOMAIN}_checks_lock"
# A list that keeps changing while it goes: sent at most this often in a row.
CHECKS_PUT_ROUNDS: Final = 3


@dataclass(slots=True)
class _Track:
    """A check's history as far as the report needs it."""

    status: str = STATUS_UNKNOWN
    since: datetime | None = None
    problem_since: datetime | None = None
    summary: str = ""
    cause: str = ""
    last: LastProblem | None = None
    # 0.7.2 QA: the problem's severity as sent (a held verdict repeats it).
    severity: str = ""

    def as_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "since": self.since.isoformat() if self.since else None,
            "problem_since": self.problem_since.isoformat()
            if self.problem_since
            else None,
            "summary": self.summary,
            "cause": self.cause,
            "severity": self.severity,
            "last": {
                "at": self.last.at.isoformat(),
                "cleared_at": self.last.cleared_at.isoformat(),
                "summary": self.last.summary,
                "cause": self.last.cause,
            }
            if self.last
            else None,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> _Track:
        last = data.get("last")
        at = cleared = None
        if isinstance(last, Mapping):
            at = dt_util.parse_datetime(str(last.get("at") or ""))
            cleared = dt_util.parse_datetime(str(last.get("cleared_at") or ""))
        status = str(data.get("status") or STATUS_UNKNOWN)
        return cls(
            status=status if status in (STATUS_OK, STATUS_PROBLEM) else STATUS_UNKNOWN,
            since=dt_util.parse_datetime(str(data.get("since") or "")),
            problem_since=dt_util.parse_datetime(str(data.get("problem_since") or "")),
            summary=str(data.get("summary") or ""),
            cause=str(data.get("cause") or ""),
            severity=str(data.get("severity") or ""),
            last=LastProblem(
                at=at,
                cleared_at=cleared,
                summary=str(last.get("summary") or ""),
                cause=str(last.get("cause") or ""),
            )
            if at is not None and cleared is not None and isinstance(last, Mapping)
            else None,
        )


# ------------------------------------------------------------------- channel


class HomeChannel:
    """The home of one config entry: registration, verdicts and reports."""

    def __init__(self, manager: HeartbeatManager) -> None:
        """Read what the entry knows about its home; nothing starts yet."""
        self.manager = manager
        self.hass = manager.hass
        self.entry = manager.entry
        self.instance = ""
        # A new id at every start, never stored (≥ 96 random bits): WatchFor
        # drops late reports of the boots it saw replaced. A reload (options
        # saved) goes on with the same boot and count, and the last verdicts:
        # never a restart nor a burst of "unknown" for unchanged checks.
        carried: _Carry | None = self.hass.data.get(DATA_CARRY, {}).pop(
            self.entry.entry_id, None
        )
        if (
            carried is not None
            and dt_util.utcnow() - carried.written_at > manager.restart_grace
        ):
            # Not a reload but a later start: a new boot, nothing carried.
            carried = None
        self._carried = carried
        self.boot = self._carried.boot if self._carried else secrets.token_urlsafe(16)
        self.seq = self._carried.seq if self._carried else 0
        # The start's hold goes on through a reload (set up while it lasted).
        self._hold_floor: datetime | None = None
        if self._carried is not None and self._carried.hold_until is not None:
            self._hold_floor = self._carried.hold_until
            if manager.booted_at is None:
                manager.booted_at = self._carried.booted_at
            manager.released = set(self._carried.released)
            manager.ha_started_at = self._carried.ha_started_at
        self._store: Store[dict[str, Any]] = Store(
            self.hass, STORE_VERSION, f"{DOMAIN}.home_{self.entry.entry_id}"
        )
        self._tracks: dict[str, _Track] = {}
        # Schedule ("happens by") watches: when it last happened, and the
        # deadline it missed (a problem until it happens again).
        self._occurred: dict[str, datetime] = {}
        self._missed: dict[str, datetime] = {}
        self._latest: dict[str, Check] = {}
        self._started_at = dt_util.utcnow()
        self._loaded = time.monotonic()
        # Sending.
        self._change_at: float | None = None
        self._last_attempt = 0.0
        # The checks of the report being built and sent (None otherwise).
        self._sending_fp: dict[str, tuple[Any, ...]] | None = None
        # Asked for the home's state again after a report while waiting.
        self._state_asked = False
        self._last_delivered: float | None = None
        self._wait_until = 0.0
        self._backoff = 0.0
        self._general: deque[float] = deque()
        self._safety: deque[float] = deque()
        self._sent_fp: dict[str, tuple[Any, ...]] = {}
        self._sent_status: dict[str, str] = {}
        self._timer: CALLBACK_TYPE | None = None
        self._timer_at: float | None = None
        self._busy = False
        self._stopped = False
        self._unsubs: list[CALLBACK_TYPE] = []
        self._next_verify = 0.0
        self._next_forced_verify = 0.0
        self._register_after: datetime | None = None
        self._registering = False
        self._fast_backoff = 0.0
        self._checks_backoff = 0.0
        self._checks_retry_at: float | None = None
        # The versions re-POST (an upgrade): again from the minute tick
        # after a failure (1 min doubling to 15) until it got through.
        self._facts_backoff = 0.0
        self._facts_retry_at: float | None = None
        # For diagnostics and the card.
        self.reports_sent = 0
        self.coalesced = 0
        self.last_result: str | None = None
        self.last_report_at: datetime | None = None
        self.last_error: str | None = None
        # 0.7: host resources are observed once the history is loaded.
        self._host_ready = False
        self._host_registered = False

    # ------------------------------------------------------------ lifecycle

    @property
    def data(self) -> Mapping[str, Any]:
        """What the entry keeps about its home."""
        return self.entry.data.get(CONF_HOME) or {}

    @property
    def home_id(self) -> str:
        """The home's id in WatchFor ("" before registration)."""
        return str(self.data.get("id") or "")

    @property
    def monitor_id(self) -> str:
        """The home monitor (the restart window covers it)."""
        return str(self.data.get("monitor_id") or "")

    @property
    def url(self) -> str:
        """The home's page in WatchFor, on this entry's server only (0.6.7)."""
        return home_url(self.manager.client.server, self.data)

    @property
    def active(self) -> bool:
        """Registered: there is a home in WatchFor to report to."""
        return bool(self.home_id) and bool(self.data.get("ping_url"))

    @property
    def unavailable(self) -> bool:
        """POST /homes said WatchFor has no homes for this organization yet."""
        return bool(self.data.get("unavailable")) and not self.active

    @property
    def blocked(self) -> bool:
        """POST /homes said this connection may not add the home (403)."""
        return bool(self.data.get("blocked")) and not self.active

    @property
    def removed(self) -> bool:
        """The home was removed in WatchFor (Repairs offers to add it again)."""
        return bool(self.data.get("removed")) and not self.active

    async def async_start(self) -> None:
        """Load the history; with a home sync the checks and start reporting."""
        self.instance = await async_instance_hash(self.hass)
        self._persist_groups()
        keys = set(self._defs())
        # 0.7.2 review (round 6): a watch turned on just now starts without
        # the history it had before it was off (never its old problem time,
        # nor a last problem that ended while it was off). Round 7: every
        # check of it (Device health: its battery checks too).
        checks = self.check_keys()
        fresh = {
            check for key in self.manager.fresh_keys for check in checks.get(key, [key])
        }
        stored = await self._store.async_load() or {}
        dropped = False
        for key, raw in (stored.get("tracks") or {}).items():
            # History of removed watches goes (saved without it).
            if isinstance(raw, Mapping) and str(key) in keys - fresh:
                self._tracks[str(key)] = _Track.from_dict(raw)
            else:
                dropped = True
        for name, target in (("occurred", self._occurred), ("missed", self._missed)):
            for key, value in (stored.get(name) or {}).items():
                # 0.7.3 review: only of the checks there now (a watch removed,
                # or "must happen by" turned off and on again, starts afresh).
                if str(key) not in keys - fresh:
                    dropped = True
                elif when := dt_util.parse_datetime(str(value)):
                    target[str(key)] = when
        if self._carried is not None:
            # The tracks as they were (the store may not have them yet).
            for key, track in self._carried.tracks.items():
                if key in keys - fresh:
                    self._tracks[key] = track
        if dropped:
            self._save()
        if (carried := self._carried) is not None and carried.private == self.private:
            # A reload: the last verdicts (and what WatchFor was told) carry
            # over for the checks still there, so the load's first report
            # never turns them "unknown". Each watch updates them as it runs.
            self._latest = {k: c for k, c in carried.latest.items() if k in keys}
            self._sent_fp = {k: v for k, v in carried.sent_fp.items() if k in keys}
            self._sent_status = {
                k: v for k, v in carried.sent_status.items() if k in keys
            }
        self._carried = None
        self._unsubs.append(
            async_dispatcher_connect(
                self.hass,
                SIGNAL_HOME_STATE.format(self.entry.entry_id),
                self._state_heard,
            )
        )
        self._sync_limit_issue()
        self._host_ready = True
        self._host_registered = bool(self._extra_defs())
        self.host_changed()
        self._sync_legacy()
        if (until := self._start_until(dt_util.utcnow())) is not None:
            # The hold's end as set now: options changed later (a shorter
            # grace) never end it early, also through a reload.
            self._hold_floor = until
            # When the start's hold ends, the checks it held say their
            # verdict at once (never "starting" until their watch runs again).
            self._unsubs.append(
                async_call_later(
                    self.hass,
                    (until - dt_util.utcnow()).total_seconds() + 1,
                    HassJob(
                        self._hold_ended, "watchfor start hold", cancel_on_shutdown=True
                    ),
                )
            )
        if self.active:
            self._sync_issues(str(self.data.get("state") or ""))
            self.manager.background(self.async_sync_checks(), "watchfor home checks")
            if (
                self.manager.can_write
                and self.data.get("sent_facts") != install_facts()
            ):
                # Updated (the integration or Home Assistant): WatchFor shows
                # the versions it was last told, so they go again (never from
                # a read-only connection: WatchFor would refuse it).
                self.manager.background(self._async_post_facts(), "watchfor home facts")
            # A report within 60 s of every load, in every state, even while
            # Home Assistant is still starting (checks not judged yet go as
            # unknown): WatchFor's "checks not reporting" counts from it.
            self.request_refresh()
            return
        if self.removed:
            # Removed in WatchFor: Repairs asks before it comes back (also
            # after a restart).
            self._removed_issue()
            return
        refused = "blocked_at" if self.blocked else "unavailable_at"
        tried = dt_util.parse_datetime(str(self.data.get(refused) or ""))
        if (self.unavailable or self.blocked) and tried is not None:
            # Asked once a day, restarts included; Repairs says so meanwhile.
            self._register_after = tried + REGISTER_RETRY_UNAVAILABLE
            if self.blocked:
                self._blocked_issue()
            else:
                self._unavailable_issue()
        if self.manager.can_write:
            self.manager.background(self.async_register(), "watchfor home")

    def covers(self, key: str) -> bool:
        """The watch is one of the home's (at most 64) checks."""
        return key_map(self.entry.options).get(key, key) in self._defs()

    def over_limit(self) -> list[str]:
        """The watches beyond the home's 64 checks (never sent to WatchFor).

        Their own names, as Home Assistant shows them (private mode only
        changes what WatchFor gets). The built-in checks come first, so the
        ones left over are always watches of the person's own.
        """
        defs = all_check_defs(self.hass, self.entry.options, self._extra_defs())
        left = {d.key for d in defs[MAX_CHECKS:]}
        if not left:
            return []
        return [
            spec.name
            for spec in (
                WatchSpec.from_dict(raw)
                for raw in self.entry.options.get(CONF_WATCHES) or []
            )
            if home_key(spec) in left
        ]

    @callback
    def _sync_limit_issue(self) -> None:
        """More than 64 checks: Repairs names the watches not sent to WatchFor."""
        issue_id = f"{ISSUE_TOO_MANY_CHECKS}_{self.entry.entry_id}"
        left = self.over_limit() if self.active else []
        if not left:
            ir.async_delete_issue(self.hass, DOMAIN, issue_id)
            return
        lang = describe.language(self.hass)
        ir.async_create_issue(
            self.hass,
            DOMAIN,
            issue_id,
            is_fixable=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key=ISSUE_TOO_MANY_CHECKS,
            translation_placeholders={
                "count": str(len(left)),
                "limit": str(MAX_CHECKS),
                "watches": markdown_text(describe.join_items(lang, left), 400),
            },
        )

    @callback
    def _persist_groups(self) -> None:
        """Write each watch's group and check key once, never recompute them.

        A leak watch stays Safety when its sensor is removed later, and its
        check keeps its key (a preset key only for a watch WatchFor doesn't
        know yet).
        """
        watches = [dict(w) for w in self.entry.options.get(CONF_WATCHES) or []]
        missing = [w for w in watches if not w.get("group")]
        for watch in missing:
            watch["group"] = watch_group(self.hass, WatchSpec.from_dict(watch))
        if "registered" in self.data:
            registered: set[str] | None = set(self.data["registered"])
        else:
            # Never registered: nothing is known yet. Registered before
            # 0.6.0's preset keys: every watch is known by its own key.
            registered = None if self.home_id else set()
        released = release_stale_presets(self.hass, watches)
        keyed = assign_check_keys(self.hass, watches, registered)
        if missing or keyed or released:
            self.manager.update_options_quietly(
                {**self.entry.options, CONF_WATCHES: watches}
            )

    @callback
    def stop(self) -> None:
        """Send nothing more (entry unload); a reload goes on from here."""
        self._stopped = True
        self._cancel_timer()
        while self._unsubs:
            self._unsubs.pop()()
        self.hass.data.setdefault(DATA_CARRY, {})[self.entry.entry_id] = _Carry(
            boot=self.boot,
            seq=self.seq,
            private=self.private,
            latest=dict(self._latest),
            sent_fp=dict(self._sent_fp),
            sent_status=dict(self._sent_status),
            booted_at=self.manager.booted_at,
            hold_until=self._start_until(dt_util.utcnow()),
            tracks={k: replace(t) for k, t in self._tracks.items()},
            released=set(self.manager.released),
            ha_started_at=self.manager.ha_started_at,
            written_at=dt_util.utcnow(),
        )

    def _save(self) -> None:
        self._store.async_delay_save(self._stored, STORE_SAVE_DELAY)

    def _stored(self) -> dict[str, Any]:
        return {
            "tracks": {k: t.as_dict() for k, t in self._tracks.items()},
            "occurred": {k: v.isoformat() for k, v in self._occurred.items()},
            "missed": {k: v.isoformat() for k, v in self._missed.items()},
        }

    @callback
    def _set_data(self, **changes: Any) -> None:
        data = {**self.data, **changes}
        self.hass.config_entries.async_update_entry(
            self.entry, data={**self.entry.data, CONF_HOME: data}
        )

    # --------------------------------------------------------- registration

    def _idempotency_key(self, body: Mapping[str, Any], now: datetime) -> str:
        """One key per attempt (the client's own retries reuse it).

        Asking again later (a lost answer) is a new request with a fresh
        answer, not the cached first one.
        """
        raw = json.dumps(
            [self.entry.entry_id, body.get("instance_id"), now.timestamp()],
            sort_keys=True,
        )
        return hashlib.sha256(raw.encode()).hexdigest()[:32]

    async def async_register(self) -> None:
        """``POST /homes``: register this install's home (no claim, one mode).

        Organizations without homes answer 404 (or 403): one note in Repairs,
        asked again once a day. An outage, a lost answer or a request still
        in progress is asked again within minutes.
        """
        now = dt_util.utcnow()
        if self._registering or self._stopped or self.active:
            return
        if self._register_after is not None and now < self._register_after:
            return
        self._registering = True
        try:
            await self._async_register(now)
        finally:
            self._registering = False

    @callback
    def _retry_soon(self, now: datetime) -> None:
        """Ask again in a minute, then less and less often (15 min at most)."""
        self._fast_backoff = min(
            max(self._fast_backoff * 2, RETRY_FAST_SECONDS), RETRY_FAST_MAX_SECONDS
        )
        self._register_after = now + timedelta(seconds=self._fast_backoff)

    async def _async_register(self, now: datetime) -> None:
        body = registration_body(
            self.hass, self.instance, self.entry.options, extra=self._extra_defs()
        )
        try:
            home = await self.manager.client.create_home(
                body, idempotency_key=self._idempotency_key(body, now)
            )
        except WatchForRateLimitError as err:
            # Busy, never "no homes": asked again when WatchFor says.
            self._register_after = now + timedelta(
                seconds=max(err.retry_after or RETRY_FAST_SECONDS, 1.0)
            )
            return
        except WatchForNotFoundError:
            LOGGER.info(
                "WatchFor Homes isn't available for %s yet; asking again in a day",
                self.entry.title,
            )
            self._homes_unavailable(now)
            return
        except WatchForForbiddenError as err:
            LOGGER.warning(
                "WatchFor refused to add the home of %s (HTTP 403); "
                "asking again in a day",
                self.entry.title,
            )
            self._home_blocked(now, err)
            return
        except WatchForConflictError as err:
            if err.reason == CHECKS_NOT_PRIVATE and self.home_id:
                # Private mode, a check WatchFor knows still names something:
                # the private list first, then asked again soon.
                await self._async_put_checks(force=True)
            else:
                # Another 409 (the same request still in progress): soon.
                LOGGER.debug("POST /homes not done yet (%s)", err.code)
            self._retry_soon(now)
            return
        except WatchForError as err:
            LOGGER.debug("Could not register the home: %s", err)
            if err.status is not None and 400 <= err.status < 500:
                self._register_after = now + REGISTER_RETRY
            else:
                self._retry_soon(now)
            return
        if not home.id or not home.ping_url:
            LOGGER.debug("WatchFor answered POST /homes without a home")
            self._retry_soon(now)
            return
        if self._stopped:
            # Unloaded meanwhile: the next load registers (POST is idempotent).
            return
        self._fast_backoff = 0.0
        self._register_after = None
        for issue in (ISSUE_HOMES_UNAVAILABLE, ISSUE_HOME_BLOCKED):
            ir.async_delete_issue(self.hass, DOMAIN, f"{issue}_{self.entry.entry_id}")
        previous = {k: v for k, v in self.data.items() if k not in REFUSAL_KEYS}
        # The home's data whole (never merged): what 0.6 kept and the
        # refusal flags go.
        self.hass.config_entries.async_update_entry(
            self.entry,
            data={
                **self.entry.data,
                CONF_HOME: {
                    **home_data(home, previous=previous),
                    "registered": self._registered_with(
                        str(c["key"]) for c in body["checks"]
                    ),
                    "private_sent": self.private,
                    "sent_facts": install_facts(),
                },
            },
        )
        LOGGER.info("WatchFor home registered for %s", self.entry.title)
        self.legacy_heard(home)
        self._sync_issues(home.state)
        self._sync_limit_issue()
        # The answer's features may let the host resources check in.
        self.host_changed()
        async_ensure_home_pinger(self.hass, self.entry)
        # The paused flags of waiting watches go with the list (POST has none).
        self.manager.background(self.async_sync_checks(), "watchfor home checks")
        self.request_refresh()
        self.manager.notify()

    @callback
    def _homes_unavailable(self, now: datetime) -> None:
        """No homes for this organization yet: one calm note, asked daily."""
        self._register_after = now + REGISTER_RETRY_UNAVAILABLE
        self._clear_refusal(ISSUE_HOME_BLOCKED)
        self._set_data(unavailable=True, unavailable_at=now.isoformat())
        self._unavailable_issue()
        self.manager.notify()

    @callback
    def _home_blocked(self, now: datetime, err: WatchForError) -> None:
        """POST /homes refused (403): Repairs offers to reconnect.

        Asked again once a day (a role may change in WatchFor meanwhile).
        """
        self._register_after = now + REGISTER_RETRY_UNAVAILABLE
        self._clear_refusal(ISSUE_HOMES_UNAVAILABLE)
        self._set_data(
            blocked=True,
            blocked_at=now.isoformat(),
            # WatchFor's own words, as text (Repairs shows them).
            blocked_reason=clean_text(err.message, 300),
        )
        self._blocked_issue()
        self.manager.notify()

    @callback
    def _clear_refusal(self, issue: str) -> None:
        """The other refusal is over: its note and flags go."""
        ir.async_delete_issue(self.hass, DOMAIN, f"{issue}_{self.entry.entry_id}")
        keys = (
            ("unavailable", "unavailable_at")
            if issue == ISSUE_HOMES_UNAVAILABLE
            else ("blocked", "blocked_at", "blocked_reason")
        )
        if any(k in self.data for k in keys):
            self.hass.config_entries.async_update_entry(
                self.entry,
                data={
                    **self.entry.data,
                    CONF_HOME: {k: v for k, v in self.data.items() if k not in keys},
                },
            )

    @callback
    def _blocked_issue(self) -> None:
        ir.async_create_issue(
            self.hass,
            DOMAIN,
            f"{ISSUE_HOME_BLOCKED}_{self.entry.entry_id}",
            is_fixable=True,
            severity=ir.IssueSeverity.WARNING,
            translation_key=ISSUE_HOME_BLOCKED,
            translation_placeholders={
                "organization": markdown_text(self.entry.title),
                "reason": markdown_text(
                    str(self.data.get("blocked_reason") or "HTTP 403"), 300
                ),
            },
            data={"entry_id": self.entry.entry_id},
        )

    @callback
    def _unavailable_issue(self) -> None:
        # An install from 0.5/0.6 (its refs kept) is told to stay on 0.6.x;
        # a new one only what it means.
        upgraded = LEGACY_HEARTBEATS in self.entry.data
        ir.async_create_issue(
            self.hass,
            DOMAIN,
            f"{ISSUE_HOMES_UNAVAILABLE}_{self.entry.entry_id}",
            is_fixable=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key=ISSUE_HOMES_UNAVAILABLE
            if upgraded
            else f"{ISSUE_HOMES_UNAVAILABLE}_new",
            translation_placeholders={"organization": markdown_text(self.entry.title)},
        )

    # ------------------------------------------ old per-watch monitors (0.7)

    @callback
    def legacy_heard(self, home: Home) -> None:
        """A POST /homes answer: what WatchFor did with the old monitors.

        Only a count above 0 is news (a later POST says 0): it is kept, and
        told once.
        """
        if not home.legacy_removed and not home.legacy_paused:
            return
        told = dict(self.data.get("legacy_told") or {})
        changes: dict[str, Any] = {}
        if home.legacy_removed:
            changes["legacy_removed"] = home.legacy_removed
            told.pop("removed", None)
        if home.legacy_paused:
            changes["legacy_paused"] = home.legacy_paused
            told.pop("paused", None)
        self._set_data(**changes, legacy_told=told)
        self._sync_legacy()

    @callback
    def _sync_legacy(self) -> None:
        """One calm notification about the old monitors, never twice.

        Paused while the home waits for a slot; once it has one WatchFor
        removes them, and the same notification says they were replaced.
        """
        data = self.data
        removed = _count(data.get("legacy_removed"))
        paused = _count(data.get("legacy_paused"))
        if not removed and not paused:
            return
        told = dict(data.get("legacy_told") or {})
        before = dict(told)
        changes: dict[str, Any] = {}
        state = str(data.get("state") or "")
        if (
            paused
            and self.active
            and state in (STATE_ACTIVE, STATE_WAITING_FIRST_REPORT)
        ):
            # The home got its slot: WatchFor removed the paused monitors.
            removed, paused = removed + paused, 0
            changes.update(legacy_removed=removed, legacy_paused=0)
            told.pop("removed", None)
            told.pop("paused", None)
        lang = describe.language(self.hass)
        notification_id = NOTICE_LEGACY.format(self.entry.entry_id)
        if paused and told.get("paused") != paused:
            told["paused"] = paused
            persistent_notification.async_create(
                self.hass,
                describe.plural(lang, "legacy_paused", paused),
                title=describe.text(lang, "legacy_title"),
                notification_id=notification_id,
            )
        if removed and told.get("removed") != removed:
            told["removed"] = removed
            persistent_notification.async_create(
                self.hass,
                describe.plural(lang, "legacy_removed", removed),
                title=describe.text(lang, "legacy_title"),
                notification_id=notification_id,
            )
        if changes or told != before:
            self._set_data(**changes, legacy_told=told)

    @callback
    def _state_heard(self, state: str) -> None:
        """The alive ping's answer: a new home state (or "gone")."""
        if state == "gone":
            self.manager.background(self._async_verify(force=True), "watchfor home")
            return
        before = self.data.get("state")
        if state != before:
            self._set_data(state=state)
            # Waiting again later (a resume): asked again after that report.
            self._state_asked = False
            self._sync_legacy()
            self.manager.notify()
        self._sync_issues(state)
        if self.active and before in QUIET_STATES and state != before:
            # Out of paused or waiting (to active, or the other one): the
            # whole home at once.
            self.request_refresh()

    async def _async_verify(self, *, force: bool = False) -> None:
        """Ask WatchFor whether the home still exists (unmerged, deleted).

        At most every 30 minutes, and a forced look at most every 10.
        """
        now = time.monotonic()
        if not self.home_id or now < (
            self._next_forced_verify if force else self._next_verify
        ):
            return
        self._next_verify = now + VERIFY_SECONDS
        if force:
            # Only a forced look holds the next forced one back: a home
            # removed minutes after a regular look is told at its first 404.
            self._next_forced_verify = now + VERIFY_FORCED_SECONDS
        try:
            home = await self.manager.client.get_home(self.home_id)
        except WatchForNotFoundError:
            await self._async_gone_if_token_gone()
            return
        except WatchForError as err:
            LOGGER.debug("Could not read the home: %s", err)
            return
        if home.state != self.data.get("state"):
            self._set_data(state=home.state)
            self._sync_legacy()
            self.manager.notify()
        self._heard(home)
        self._sync_issues(home.state)

    async def _async_gone_if_token_gone(self) -> None:
        """``GET /homes/{id}`` said 404: gone only if the home token agrees.

        The token unknown (404/410) or answering like a plain heartbeat (no
        ``X-WatchFor-Home-State``): the home is gone. The token still a home:
        homes are switched off in WatchFor for now; the home keeps working
        as it is.
        """
        try:
            answer = await send_home_ping(
                self.manager.session,
                str(self.data.get("ping_url") or ""),
                None,
                server=self.manager.client.server,
                user_agent=USER_AGENT,
            )
        except WatchForError as err:
            if err.status not in (404, 410):
                return
        else:
            if answer.home_state is not None:
                LOGGER.debug("Homes are off in WatchFor; the home keeps reporting")
                return
        self._home_gone()

    @callback
    def _home_gone(self) -> None:
        """The home is gone from WatchFor (removed there): nothing reports.

        Its id and token are forgotten (nothing pings it again); Repairs
        asks whether to add the home again (it was removed on purpose,
        maybe: never added back without asking).
        """
        if not self.home_id:
            return
        self._removed_issue()
        for name in (ISSUE_WAITING_FOR_SLOT, ISSUE_PAUSED, ISSUE_TOO_MANY_CHECKS):
            ir.async_delete_issue(self.hass, DOMAIN, f"{name}_{self.entry.entry_id}")
        data = {
            k: v
            for k, v in self.data.items()
            if k not in ("id", "ping_url", "checks_sig", "state")
        }
        extra: dict[str, Any] = {}
        refs = self.entry.data.get(LEGACY_HEARTBEATS)
        if isinstance(refs, Mapping):
            # 0.6's ref to the home's monitor and token goes with it (after a
            # downgrade 0.6.x would ping a dead token), as 0.6.x did.
            gone = {self.monitor_id, str(self.data.get("ping_url") or "")} - {""}
            extra[LEGACY_HEARTBEATS] = {
                key: ref
                for key, ref in refs.items()
                if not (
                    isinstance(ref, Mapping)
                    and (ref.get("monitor_id") in gone or ref.get("ping_url") in gone)
                )
            }
        self.hass.config_entries.async_update_entry(
            self.entry,
            data={
                **self.entry.data,
                **extra,
                # 0.6.x reads the same as its own "gone" after a downgrade.
                CONF_HOME: {
                    **data,
                    "removed": True,
                    "unmerged": True,
                    "mode": "legacy",
                },
            },
        )
        async_stop_home_pinger(self.hass, self.entry.entry_id)
        self._cancel_timer()
        LOGGER.warning(
            "The WatchFor home of %s was removed in WatchFor: nothing is "
            "reported until it is added again (Repairs)",
            self.entry.title,
        )
        self.manager.notify()

    @callback
    def _removed_issue(self) -> None:
        """Repairs: "Add this home to WatchFor again?" (made again on every start).

        Not persistent: Home Assistant writes a persistent note's words into
        the diagnostics file, and these name the organization.
        """
        ir.async_create_issue(
            self.hass,
            DOMAIN,
            f"{ISSUE_UNMERGED}_{self.entry.entry_id}",
            is_fixable=True,
            is_persistent=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key=ISSUE_UNMERGED,
            translation_placeholders={"organization": markdown_text(self.entry.title)},
            data={"entry_id": self.entry.entry_id},
        )

    @callback
    def _sync_issues(self, state: str) -> None:
        """Waiting for a free slot, or paused: a Repairs note while it lasts."""
        paused_id = f"{ISSUE_PAUSED}_{self.entry.entry_id}"
        if state == STATE_PAUSED:
            ir.async_create_issue(
                self.hass,
                DOMAIN,
                paused_id,
                is_fixable=False,
                severity=ir.IssueSeverity.WARNING,
                translation_key=ISSUE_PAUSED,
                translation_placeholders={
                    "organization": markdown_text(self.entry.title),
                    "url": self.url,
                },
            )
        else:
            ir.async_delete_issue(self.hass, DOMAIN, paused_id)
        issue_id = f"{ISSUE_WAITING_FOR_SLOT}_{self.entry.entry_id}"
        if state != STATE_WAITING_FOR_SLOT:
            ir.async_delete_issue(self.hass, DOMAIN, issue_id)
            return
        ir.async_create_issue(
            self.hass,
            DOMAIN,
            issue_id,
            is_fixable=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key=ISSUE_WAITING_FOR_SLOT,
            translation_placeholders={"organization": markdown_text(self.entry.title)},
            learn_more_url="https://watchfor.io/pricing",
        )

    async def async_sync_checks(self) -> None:
        """``PUT /homes/{id}/checks`` when the list changed since the last time.

        Private mode changed: on, the private list first and then POST
        /homes with ``private: true`` (WatchFor refuses to turn it on while a
        check would name something); off, POST first and then the list with
        names. A failure is tried again from the minute tick (1 min,
        doubling to 30).
        """
        if not self.manager.can_write:
            self._checks_retry_at = None
            return
        want = self.private
        if want != bool(self.data.get("private_sent")):
            if want:
                if await self._async_put_checks(force=True):
                    await self._async_post_private(want)
            elif await self._async_post_private(want):
                await self._async_put_checks(force=True)
            return
        await self._async_put_checks()

    async def _async_put_checks(self, *, force: bool = False) -> bool:
        """PUT the list when it changed (or ``force``): True once WatchFor has it.

        0.7.1 QA batch 10 (check names left in German after a fast lt → de →
        en switch: three overlapping reloads and a 429): one PUT at a time per
        entry, across reloads, in a task of its own that an unload never cuts
        off mid-way (a PUT cut off may still land, after the new run's). The
        list is read when its turn comes, and again once it went: still the
        current one, or the current one goes too. The signature is stored
        only after a PUT went through; a 429 or any failure keeps the old
        one, and the next try sends the list as it is then (never the
        client's own retry of an older one).
        """
        task = self.hass.async_create_background_task(
            self._async_put_checks_in_turn(force=force), "watchfor home checks list"
        )
        return await asyncio.shield(task)

    async def _async_put_checks_in_turn(self, *, force: bool) -> bool:
        locks: dict[str, asyncio.Lock] = self.hass.data.setdefault(DATA_CHECKS_LOCK, {})
        async with locks.setdefault(self.entry.entry_id, asyncio.Lock()):
            if (
                not force
                and self._checks_retry_at is not None
                and time.monotonic() < self._checks_retry_at
            ):
                # 0.7.1 review: queued behind a PUT that failed: the minute
                # tick tries again after its wait (never at once, past a 429).
                return False
            for _ in range(CHECKS_PUT_ROUNDS):
                if self._stopped:
                    # Unloaded meanwhile: the new run sends its own list.
                    return False
                defs = [
                    d.with_pause()
                    for d in check_defs(
                        self.hass, self.entry.options, self._extra_defs()
                    )
                ]
                signature = hashlib.sha256(
                    json.dumps(defs, sort_keys=True).encode()
                ).hexdigest()[:16]
                if signature == self.data.get("checks_sig") and not force:
                    self._checks_retry_at = None
                    return True
                try:
                    await self.manager.client.put_home_checks(
                        self.home_id, defs, retries=0
                    )
                except WatchForError as err:
                    if self._stopped:
                        # 0.7.1 review: unloaded (or removed) meanwhile: the
                        # next run tries again; never a Repairs issue about a
                        # home being removed.
                        return False
                    if isinstance(err, WatchForNotFoundError):
                        await self._async_gone_if_token_gone()
                        self._checks_later()
                    elif isinstance(err, WatchForRateLimitError):
                        self._checks_later(err.retry_after)
                    else:
                        LOGGER.debug(
                            "Could not update the home's checks: %s", err.status
                        )
                        self._checks_later()
                    return False
                if (
                    self.hass.config_entries.async_get_entry(self.entry.entry_id)
                    is None
                ):
                    # 0.7.1 review: removed meanwhile: nothing to keep it in.
                    return False
                self._checks_backoff = 0.0
                self._checks_retry_at = None
                live = sorted(str(d["key"]) for d in defs if not d.get("paused"))
                gone = set(self.data.get("checks_live") or ()) - set(live)
                if gone and not self._stopped:
                    # 0.7.2 QA final: a check removed or paused: WatchFor closed
                    # its incident; the card reads it again soon, as when a
                    # watch turns OK (never only at the next minute's poll).
                    self.manager.catch_up.watch_ok()
                self._set_data(
                    checks_sig=signature,
                    checks_live=live,
                    registered=self._registered_with(str(d["key"]) for d in defs),
                )
                force = False
            # Changed again each time it went: the rest from the next try.
            self._checks_later()
            return False

    def _registered_with(self, keys: Iterable[str]) -> list[str]:
        """Every key this home ever registered (a preset key is never reused)."""
        return sorted({*(self.data.get("registered") or []), *keys})

    async def _async_post_facts(self) -> None:
        """POST /homes again (no claim): the versions, time zone and language.

        Idempotent per install; WatchFor keeps the home's name and, once a
        claim is linked, its own settings (it applies a claim's settings only
        before that). After an upgrade WatchFor learns from it what to do
        with the old per-watch monitors, so a failure is tried again from the
        minute tick, never only at the next start: a passing failure (no
        answer, 5xx) after 1 minute, doubling to 15; a clear refusal (403,
        404) once a day, like the registration; busy (429) when WatchFor says.
        """
        now = dt_util.utcnow()
        body = registration_body(
            self.hass, self.instance, self.entry.options, extra=self._extra_defs()
        )
        try:
            home = await self.manager.client.create_home(
                body, idempotency_key=self._idempotency_key(body, now)
            )
        except WatchForRateLimitError as err:
            self._facts_retry_at = time.monotonic() + max(
                err.retry_after or RETRY_FAST_SECONDS, 1.0
            )
            return
        except (WatchForNotFoundError, WatchForForbiddenError) as err:
            LOGGER.debug("Versions refused by WatchFor (HTTP %s)", err.status)
            self._facts_retry_at = (
                time.monotonic() + REGISTER_RETRY_UNAVAILABLE.total_seconds()
            )
            return
        except WatchForError as err:
            LOGGER.debug("Versions not sent to WatchFor: %s %s", err.status, err.reason)
            self._facts_backoff = backoff(
                self._facts_backoff, RETRY_FAST_SECONDS, RETRY_FAST_MAX_SECONDS
            )
            self._facts_retry_at = time.monotonic() + self._facts_backoff
            return
        self._facts_backoff = 0.0
        self._facts_retry_at = None
        self._set_data(sent_facts=install_facts())
        self._heard(home)

    async def _async_post_private(self, private: bool, *, again: bool = True) -> bool:
        """POST /homes again with the new private setting (README §7).

        409 ``checks_not_private``: WatchFor still has a check that names
        something; the private list goes first, then this once more.
        """
        now = dt_util.utcnow()
        body = registration_body(
            self.hass,
            self.instance,
            self.entry.options,
            private=private,
            extra=self._extra_defs(),
        )
        try:
            home = await self.manager.client.create_home(
                body, idempotency_key=self._idempotency_key(body, now)
            )
        except WatchForError as err:
            if (
                err.reason == CHECKS_NOT_PRIVATE
                and again
                and await self._async_put_checks(force=True)
            ):
                return await self._async_post_private(private, again=False)
            LOGGER.debug("Private setting not stored: %s %s", err.status, err.reason)
            self._set_data(checks_sig="")
            self._checks_later()
            return False
        self._set_data(private_sent=private, sent_facts=install_facts())
        self._heard(home)
        # A home already in WatchFor keeps its stored name; the alert titles
        # carry it, so it follows the mode too (best effort).
        try:
            home = await self.manager.client.rename_home(
                self.home_id, home_name(self.hass, self.entry.options)
            )
        except WatchForError as err:
            LOGGER.debug("Home name not changed: %s", err.status)
        else:
            self._heard(home)
        return True

    @callback
    def _checks_later(self, retry_after: float | None = None) -> None:
        """Again from the minute tick: 1 min doubling to 30, or when told."""
        self._checks_backoff = min(
            max(self._checks_backoff * 2, RETRY_FAST_SECONDS), CHECKS_RETRY_MAX_SECONDS
        )
        self._checks_retry_at = time.monotonic() + max(
            self._checks_backoff, retry_after or 0.0
        )

    # -------------------------------------------------------------- verdicts

    def safety_devices(self) -> set[str]:
        """Devices with a leak, smoke or door sensor a Safety watch watches."""
        registry = er.async_get(self.hass)
        devices: set[str] = set()
        for runner in self.manager.runners.values():
            evaluator = runner.evaluator
            if (
                not isinstance(evaluator, CustomEvaluator)
                or watch_group(self.hass, evaluator.spec) != GROUP_SAFETY
            ):
                continue
            for entity_id in evaluator.entity_ids:
                entry = registry.async_get(entity_id)
                if (
                    entry is not None
                    and entry.device_id
                    and (entry.device_class or entry.original_device_class)
                    in SAFETY_DEVICE_CLASSES
                ):
                    devices.add(entry.device_id)
        return devices

    def _defs(self) -> dict[str, CheckDef]:
        return {
            d.key: d
            for d in check_defs(self.hass, self.entry.options, self._extra_defs())
        }

    def _include_ok(self) -> bool:
        return bool(self.entry.options.get(CONF_REPORT_OK_ITEMS, True))

    @property
    def private(self) -> bool:
        """Private mode: verdicts and counts only."""
        return is_private(self.entry.options)

    def checks_of(self, runner: Runner, now: datetime) -> list[Check]:
        """The verdicts of one watch; in private mode verdicts and counts only.

        No summaries here; the report leaves out what names an item (ids,
        names, areas, integrations, battery %) and WatchFor numbers them.
        """
        checks = self._checks_of(runner, now)
        if not self.private:
            return checks
        return [replace(c, summary="") for c in checks]

    def _checks_of(self, runner: Runner, now: datetime) -> list[Check]:
        defs = self._defs()
        evaluator = runner.evaluator
        if isinstance(evaluator, DeviceHealthEvaluator):
            return self._device_checks(runner, evaluator, defs)
        key = key_map(self.entry.options).get(runner.key, runner.key)
        definition = defs.get(key)
        if definition is None:
            return []
        base = Check(
            key=key,
            group=definition.group,
            name=definition.name,
            status=STATUS_UNKNOWN,
            origin=definition.origin,
        )
        if isinstance(evaluator, CustomEvaluator) and evaluator.spec.is_schedule:
            return [self._schedule_check(base, evaluator.spec, now)]
        result = runner.result
        if result is None:
            return [replace(base, pending=self._not_judged_yet())]
        if result.waiting:
            return [replace(base, status=STATUS_PAUSED, summary=result.reason)]
        severity = ""
        if isinstance(evaluator, CustomEvaluator):
            severity = evaluator.spec.severity
        ok = result.ok
        if ok is None and result.hold:
            track = self._tracks.get(key)
            if track is not None and track.status == STATUS_PROBLEM:
                # 0.7.2 QA: undecided (a sensor that can't report, not for long
                # yet): the last report stands as it was, its rule too ("sensors
                # gone" stays that, never the watch's own alarm at its
                # severity).
                return [self._last_problem(base, track, severity)]
            ok = (
                None
                if track is None or track.status == STATUS_UNKNOWN
                else (track.status == STATUS_OK)
            )
        if result.silent:
            ok = True
        if ok is None and result.pending in (PENDING_ZIGBEE, PENDING_ZIGBEE_AWAY):
            track = self._tracks.get(key)
            if (
                track is not None
                and track.status == STATUS_PROBLEM
                and track.cause == CAUSE_SENSORS_GONE
            ):
                # 0.7.3: held by its Zigbee coordinator after its sensors
                # already couldn't report (the coordinator watch turned on
                # mid-outage): "sensors gone" stands as WatchFor was told it,
                # never "unknown" beside its open incident. It closes when the
                # coordinator is back and the sensors read fine.
                return [self._last_problem(base, track, severity)]
        if ok is None:
            return [
                replace(
                    base,
                    status=STATUS_UNKNOWN,
                    summary=result.reason,
                    # 0.7.1 QA: a sensor seen before, out of Home Assistant now
                    # (the card: "Not in Home Assistant right now") is "its
                    # sensors left Home Assistant" to WatchFor, never "not
                    # seen yet" (README §2.7).
                    pending=PENDING_GONE
                    if result.pending == PENDING_NOT_IN_HA
                    # 0.7.2: a watch whose sensors a Zigbee coordinator hides
                    # past its grace ("Not checked", the card only) is
                    # "zigbee_waiting" to WatchFor (README §2.7).
                    # 0.7.3: a ZHA not run since the start ("Not running",
                    # the card only) is "zigbee_waiting" to WatchFor too.
                    else PENDING_ZIGBEE
                    if result.pending in (PENDING_ZIGBEE_AWAY, PENDING_ZHA_NOT_RUN)
                    else result.pending,
                    pending_until=result.until,
                )
            ]
        rows = _rows(result, private=self.private)
        items = [_plain(i) for i in rows if not i.ok or self._include_ok()]
        cant = not ok and result.cant_only
        gone = not ok and (
            result.gone_only or cant or (result.silent and result.gone == "all")
        )
        return [
            replace(
                base,
                status=STATUS_OK if ok else STATUS_PROBLEM,
                summary=result.reason,
                cause=CAUSE_SENSORS_GONE if gone else "",
                severity="warning"
                if cant
                else (result.severity or severity)
                if result.gone_only
                else ("" if ok else severity),
                fix_url=REPAIRS_URL if gone and not cant else "",
                counts=(
                    sum(1 for i in rows if not i.ok),
                    sum(1 for i in rows if i.ok),
                ),
                items=tuple(items),
            )
        ]

    def _last_problem(self, base: Check, track: _Track, severity: str) -> Check:
        """A watch's last problem as WatchFor was told it, for a held verdict.

        The check as last made (its rows too); after a restart, what the
        track kept: its words, its cause and its severity.
        """
        last = self._latest.get(base.key)
        if last is not None and last.status == STATUS_PROBLEM:
            return replace(last, name=base.name, group=base.group, origin=base.origin)
        return replace(
            base,
            status=STATUS_PROBLEM,
            summary=track.summary,
            cause=track.cause,
            severity=track.severity
            or ("warning" if track.cause == CAUSE_SENSORS_GONE else severity),
        )

    def _device_checks(
        self,
        runner: Runner,
        evaluator: DeviceHealthEvaluator,
        defs: Mapping[str, CheckDef],
    ) -> list[Check]:
        lang = describe.language(self.hass)
        result = runner.result
        split = evaluator.split
        rows = _rows(result) if result is not None else []
        include_ok = self._include_ok()
        offline_kinds = (KIND_DEVICE, KIND_COORDINATOR, KIND_INTEGRATION)
        offline = [
            _plain(i)
            for i in rows
            if i.kind in offline_kinds and (not i.ok or include_ok)
        ]
        batteries = [
            (i, b)
            for i in rows
            if i.kind == KIND_BATTERY and (b := _battery(i)) is not None
        ]
        low = [b for i, b in batteries if i.level != LEVEL_CRITICAL]
        critical = [b for i, b in batteries if i.level == LEVEL_CRITICAL]
        undecided = result is None or (split.hold and result.ok is not False)
        # Why they are unknown (v3.2): the watch's own reason, else starting.
        pending = (
            result.pending if result is not None else ""
        ) or self._not_judged_yet()

        def status(problems: bool, hold: bool = False, held: bool = False) -> str:
            # Not reported since the start (integration still loading, no
            # state yet): unknown, never a false "fine" that closes an
            # incident only to reopen it a minute later. 0.7.1 QA batch 10:
            # the same while all it judges is behind a Zigbee coordinator that
            # can't speak for it (``held``).
            if problems:
                return STATUS_PROBLEM
            return STATUS_UNKNOWN if undecided or hold or held else STATUS_OK

        def pending_of(hold: bool, held: bool) -> str:
            # Why: the start's (or the watch's own), else the coordinator's.
            return PENDING_ZIGBEE if held and not undecided and not hold else pending

        def held(problems: bool, hold: bool) -> bool:
            # 0.7.1 QA: undecided by the start's hold: its words say so, as the
            # card does ("Checking after restart · 0 of 1 device back"),
            # never "1 device online" beside a check that isn't judged yet.
            return (
                result is not None
                and split.starting
                and status(problems, hold) == STATUS_UNKNOWN
            )

        checks: list[Check] = []
        if (d := defs.get(GROUP_DEVICES_OFFLINE)) is not None:
            problem = bool(split.offline) and result is not None
            checks.append(
                Check(
                    key=d.key,
                    group=d.group,
                    name=d.name,
                    origin=d.origin,
                    status=status(problem, split.devices_hold, split.devices_held),
                    pending=pending_of(split.devices_hold, split.devices_held),
                    severity="warning" if problem else "",
                    summary=". ".join(
                        [*split.offline, *split.notes]
                        if problem
                        else [
                            describe.checking_back(lang, split.back, BACK_DEVICES),
                            *split.notes,
                        ]
                        if held(problem, split.devices_hold)
                        # "While Zigbee2MQTT Bridge is offline, devices not
                        # checked: 5", never "Nothing to check".
                        else list(split.not_checked)
                        if split.devices_held
                        else [
                            # Never "0 devices online" (nothing counted yet).
                            *(
                                [
                                    describe.text(
                                        lang,
                                        "devices_online",
                                        devices=describe.plural(
                                            lang, "device", split.devices
                                        ),
                                    )
                                ]
                                if split.devices
                                else []
                            ),
                            *split.notes,
                        ]
                    ),
                    counts=(
                        split.offline_problems,
                        max(split.devices - split.offline_problems, 0),
                    ),
                    items=tuple(offline),
                    # A failing integration: its page (disable or delete it).
                    fix_url=(
                        integration_url(min(i.domain for i in evaluator.stuck.values()))
                        if problem and evaluator.stuck
                        else ""
                    ),
                )
            )
        if (d := defs.get(GROUP_BATTERIES_LOW)) is not None:
            problem = bool(split.low) and result is not None
            if problem:
                # "Hallway motion: 15 % · Front door: 12 %".
                summary = describe.join_problems(lang, list(split.low))
            elif held(problem, split.batteries_hold):
                summary = describe.text(lang, "checking_restart")
            elif split.batteries_held:
                summary = ". ".join(split.not_checked)
            elif split.batteries:
                summary = describe.text(lang, "batteries_ok", count=split.batteries)
            else:
                summary = describe.text(lang, "batteries_none")
            checks.append(
                Check(
                    key=d.key,
                    group=d.group,
                    name=d.name,
                    origin=d.origin,
                    status=status(problem, split.batteries_hold, split.batteries_held),
                    pending=pending_of(split.batteries_hold, split.batteries_held),
                    severity="warning" if problem else "",
                    summary=summary,
                    counts=(
                        len(split.low),
                        max(split.batteries - len(split.low) - len(split.critical), 0),
                    ),
                    items=tuple(
                        b
                        for b in low
                        if b.battery is not None and (not b.ok or include_ok)
                    ),
                )
            )
        if (d := defs.get(GROUP_BATTERIES_CRITICAL)) is not None:
            problem = bool(split.critical) and result is not None
            checks.append(
                Check(
                    key=d.key,
                    group=d.group,
                    name=d.name,
                    origin=d.origin,
                    status=status(problem, split.batteries_hold, split.batteries_held),
                    pending=pending_of(split.batteries_hold, split.batteries_held),
                    severity="critical" if problem else "",
                    summary=describe.join_problems(lang, list(split.critical))
                    if problem
                    else describe.text(lang, "checking_restart")
                    if held(problem, split.batteries_hold)
                    else ". ".join(split.not_checked)
                    if split.batteries_held
                    else describe.text(lang, "batteries_none_critical"),
                    counts=(
                        len(split.critical),
                        max(split.batteries - len(split.critical), 0),
                    ),
                    items=tuple(critical),
                )
            )
        return checks

    def _schedule_check(self, base: Check, spec: WatchSpec, now: datetime) -> Check:
        """A "must happen by" watch, judged here (0.5 left it to WatchFor).

        A deadline that passes while Home Assistant runs without the event
        since the deadline before is a problem until it happens again.
        """
        lang = describe.language(self.hass)
        key = base.key
        hour, _, minute = spec.deadline.partition(":")
        grace = timedelta(minutes=max(spec.for_minutes, 1))
        local = dt_util.as_local(now)
        deadline = local.replace(
            hour=int(hour), minute=int(minute or 0), second=0, microsecond=0
        )
        if deadline + grace > local:
            deadline -= timedelta(days=1)
        deadline_utc = dt_util.as_utc(deadline)
        occurred = self._occurred.get(key)
        missed = self._missed.get(key)
        if (
            missed is not None
            and dt_util.as_local(missed).strftime("%H:%M")
            != f"{int(hour):02d}:{int(minute or 0):02d}"
        ):
            # 0.7.3 review: its time was changed since (never "missed 07:00"
            # on the card beside WatchFor's "by 09:00"): judged afresh.
            missed = None
            self._missed.pop(key, None)
            self._save()
        if missed is not None and occurred is not None and occurred > missed:
            missed = None
            self._missed.pop(key, None)
            self._save()
        if (
            missed is None
            and deadline_utc + grace >= self._started_at
            and (
                occurred is None or occurred <= deadline_utc + grace - timedelta(days=1)
            )
        ):
            missed = deadline_utc
            self._missed[key] = missed
            self._save()
        time_text = f"{int(hour):02d}:{int(minute or 0):02d}"
        if missed is not None:
            return replace(
                base,
                status=STATUS_PROBLEM,
                severity=spec.severity,
                summary=describe.text(lang, "schedule_missed", time=time_text),
                counts=(1, 0),
                items=(
                    Item(
                        ok=False,
                        name=spec.name,
                        kind=KIND_EVENT,
                        since=dt_util.as_utc(missed),
                    ),
                ),
            )
        if occurred is not None:
            summary = describe.text(
                lang,
                "schedule_happened",
                time=describe.format_time(occurred, now),
            )
        else:
            summary = describe.text(lang, "schedule_expected", time=time_text)
        return replace(base, status=STATUS_OK, summary=summary, counts=(0, 1))

    @callback
    def occurrence(self, runner: Runner) -> None:
        """A "must happen by" watch's event happened."""
        self._occurred[key_map(self.entry.options).get(runner.key, runner.key)] = (
            dt_util.utcnow()
        )
        self._save()
        self.observe(runner)

    # ------------------------------------------------------------ observing

    def _track(self, check: Check, now: datetime) -> Check:
        """Remember transitions; add ``since`` and a recent ``last_problem``."""
        track = self._tracks.setdefault(check.key, _Track())
        status = check.status
        changed = False
        if status in (STATUS_OK, STATUS_PROBLEM) and status != track.status:
            if status == STATUS_PROBLEM:
                track.problem_since = track.problem_since or now
            elif track.problem_since is not None:
                track.last = LastProblem(
                    at=track.problem_since,
                    cleared_at=now,
                    summary=track.summary[:200],
                    cause=track.cause,
                )
                track.problem_since = None
            track.status = status
            track.since = now
            changed = True
        if status == STATUS_PROBLEM and (
            track.summary != check.summary
            or track.cause != check.cause
            or track.severity != check.severity
        ):
            track.summary, track.cause = check.summary, check.cause
            track.severity = check.severity
            changed = True
        if changed:
            self._save()
        last = track.last
        recent = (
            last
            if last is not None
            and status == STATUS_OK
            and (now - last.cleared_at).total_seconds() <= LAST_PROBLEM_SECONDS
            else None
        )
        since = track.since if status in (STATUS_OK, STATUS_PROBLEM) else None
        return replace(
            check,
            since=since if check.since is None else check.since,
            last_problem=recent,
        )

    @staticmethod
    def _fingerprint(check: Check) -> tuple[Any, ...]:
        """What makes a report worth sending now (not a battery's 1 %)."""
        return (
            check.status,
            check.cause,
            # How urgent WatchFor should treat it: a change goes at once.
            check.severity,
            check.summary,
            check.name,
            check.group,
            tuple(sorted(i.id or i.name for i in check.items if not i.ok)),
        )

    @callback
    def _hold_ended(self, _: datetime) -> None:
        """The start's hold is over: every check is observed again, once."""
        if self._stopped:
            return
        for runner in self.manager.runners.values():
            self.observe(runner)
        self.host_changed()

    @callback
    def observe(self, runner: Runner) -> None:
        """A watch was evaluated: remember its verdicts; send a change soon."""
        now = dt_util.utcnow()
        for check in self.checks_of(runner, now):
            self.observe_check(check, now)

    def _start_until(self, now: datetime) -> datetime | None:
        """The end of the start's hold (set up while Home Assistant started)."""
        booted = self.manager.booted_at
        if booted is None:
            return None
        until: datetime = booted + self.manager.restart_grace
        if self._hold_floor is not None and self._hold_floor > until:
            # Set before a reload that shortened the grace: never earlier.
            until = self._hold_floor
        return until if now < until else None

    def hold_end(self) -> datetime | None:
        """When the start's hold ends at the latest (None: not starting now)."""
        return self._start_until(dt_util.utcnow())

    def _released(self, key: str) -> bool:
        """0.7.1: the start's hold ended early for this check's watch.

        Everything it reads that reported before the restart is back, so its
        verdict goes at once (the watch decides; see ``Evaluator.start_hold``).
        """
        released = self.manager.released
        return bool(released) and any(
            key in keys
            for runner_key, keys in self.check_keys().items()
            if runner_key in released
        )

    def _held_at_start(self, check: Check, now: datetime) -> Check:
        """Never a "recovered" WatchFor didn't see, while Home Assistant starts.

        0.7 QA: for a few minutes after a start, entities are unavailable or
        stale (a Zigbee bridge still down reads as fine within its grace). A
        check whose last verdict sent was a problem stays "starting" until the
        start's hold ends, so WatchFor never resolves (and reopens) it. Any
        check still "starting" says until when (the latest). 0.7.1: the hold
        ends early for a watch once what it reads is back.
        """
        until = self._start_until(now)
        if until is None:
            return check
        if check.status == STATUS_UNKNOWN and check.pending == PENDING_STARTING:
            return replace(check, pending_until=check.pending_until or until)
        track = self._tracks.get(check.key)
        if (
            check.status == STATUS_OK
            and track is not None
            and track.status == STATUS_PROBLEM
            and not self._released(check.key)
        ):
            return replace(
                check,
                status=STATUS_UNKNOWN,
                summary=self._hold_words(check.key),
                pending=PENDING_STARTING,
                pending_until=until,
                counts=None,
                items=(),
            )
        return check

    def _hold_words(self, key: str) -> str:
        """A check held by the start, in the card's words (0.7.1 QA).

        "Checking after restart · 0 of 1 sensor back" while its watch counts
        what is back, else "Checking after restart"; nothing in private mode.
        """
        if self.private:
            return ""
        lang = describe.language(self.hass)
        for runner_key, keys in self.check_keys().items():
            runner = self.manager.runners.get(runner_key)
            if key in keys and runner is not None and runner.evaluator is not None:
                evaluator = runner.evaluator
                if evaluator.back_unit:
                    return describe.checking_back(
                        lang, evaluator.back, evaluator.back_unit
                    )
        return describe.text(lang, "checking_restart")

    @callback
    def observe_check(self, check: Check, now: datetime | None = None) -> None:
        """A verdict (a watch's, or one judged outside them): a change soon."""
        now = now or dt_util.utcnow()
        check = self._held_at_start(check, now)
        judged = check.key in self._latest
        track = self._tracks.get(check.key)
        was = (track.status, track.cause) if track is not None else None
        tracked = self._track(check, now)
        self._latest[check.key] = tracked
        if (
            judged
            and check.status == STATUS_PROBLEM
            and (was is None or was != (STATUS_PROBLEM, check.cause))
        ):
            # 0.7.2 QA final: a problem WatchFor is told of now (a watch
            # failing, one that can't check, a sensor gone, a Zigbee outage;
            # or the same check with another cause): it opens an incident,
            # so read WatchFor again soon (one refresh for all of them). Not
            # its first verdict since the start: what was open then is read
            # on the first poll.
            self.manager.catch_up.watch_failing()
        sent = self._sent_fp if self._sending_fp is None else self._sending_fp
        if self._fingerprint(tracked) != sent.get(check.key):
            self.request_change()

    def current_checks(self, now: datetime) -> list[Check]:
        """Every configured check as known now (unknown until evaluated)."""
        result: list[Check] = []
        for definition in self._defs().values():
            check = self._latest.get(definition.key)
            if check is None:
                check = self._held_at_start(
                    Check(
                        key=definition.key,
                        group=definition.group,
                        name=definition.name,
                        status=STATUS_PAUSED if definition.paused else STATUS_UNKNOWN,
                        origin=definition.origin,
                        pending="" if definition.paused else self._not_judged_yet(),
                    ),
                    now,
                )
            elif check.last_problem is not None and (
                (now - check.last_problem.cleared_at).total_seconds()
                > LAST_PROBLEM_SECONDS
            ):
                check = replace(check, last_problem=None)
            if self.private and check.last_problem is not None:
                # An episode from before private mode may name a sensor.
                check = replace(
                    check, last_problem=replace(check.last_problem, summary="")
                )
            result.append(check)
        return result

    @callback
    def tick(self) -> None:
        """Every minute: schedule deadlines, the 10-minute refresh, the home."""
        if self._stopped:
            return
        if not self.active:
            if self.manager.can_write and not self.data.get("removed"):
                self.manager.background(self.async_register(), "watchfor home")
            return
        for runner in self.manager.runners.values():
            evaluator = runner.evaluator
            if isinstance(evaluator, CustomEvaluator) and evaluator.spec.is_schedule:
                self.observe(runner)
        self._plan()
        self.manager.background(self._async_verify(), "watchfor home check")
        if (
            self._checks_retry_at is not None
            and time.monotonic() >= self._checks_retry_at
        ):
            self._checks_retry_at = None
            self.manager.background(self.async_sync_checks(), "watchfor home checks")
        if (
            self._facts_retry_at is not None
            and time.monotonic() >= self._facts_retry_at
        ):
            self._facts_retry_at = None
            self.manager.background(self._async_post_facts(), "watchfor home facts")

    # --------------------------------------------------------------- sending

    @callback
    def request_change(self) -> None:
        """Something changed: a report within 3 s (debounced, newest wins).

        Not while the home is paused or waits for a slot: the 10-minute
        refresh carries the news then.
        """
        if self.data.get("state") in QUIET_STATES:
            return
        if self._change_at is None:
            self._change_at = time.monotonic()
        self._plan()

    @callback
    def request_refresh(self) -> None:
        """Send everything now (start-up, a switch of mode).

        Before the first report since load nothing more is needed: that one
        is planned already and carries everything.
        """
        if self._last_delivered is not None:
            self._last_delivered = None
        self._plan()

    def _room(self, window: deque[float], limit: int, now: float) -> float:
        """When fewer than ``limit`` reports went in the last 60 s."""
        while window and window[0] <= now - 60:
            window.popleft()
        return now if len(window) < limit else window[-limit] + 60

    def _safety_news(self) -> bool:
        """A Safety check went into or out of a problem since WatchFor was told.

        Only that is priority news; ok ↔ unknown (a sensor briefly
        unavailable) goes in the next ordinary report.
        """
        if self._last_delivered is None:
            return False
        return any(
            check.group == GROUP_SAFETY
            and (self._sent_status.get(key) == STATUS_PROBLEM)
            != (check.status == STATUS_PROBLEM)
            for key, check in self._latest.items()
        )

    def _due(self, now: float) -> float:
        """When the next report may go (debounce, gap, Retry-After, budget).

        Safety news may also use the safety reserve; anything else waits for
        the general budget (the newest report then goes: nothing is lost).
        """
        refresh_at = (
            self._last_delivered + REFRESH_SECONDS
            if self._last_delivered is not None
            else now
        )
        at = refresh_at
        if self._change_at is not None:
            at = min(
                at,
                max(
                    self._change_at + CHANGE_DEBOUNCE_SECONDS,
                    self._last_attempt + MIN_GAP_SECONDS,
                ),
            )
        room = self._room(self._general, GENERAL_PER_MINUTE, now)
        if self._change_at is not None and self._safety_news():
            room = min(room, self._room(self._safety, SAFETY_PER_MINUTE, now))
        return max(
            at,
            self._wait_until,
            room,
            self._last_attempt + MIN_GAP_SECONDS,
            self._loaded + FIRST_REPORT_AFTER_LOAD_SECONDS,
        )

    @callback
    def _plan(self) -> None:
        if self._stopped or not self.active:
            # Nothing to report to (not registered, or removed in WatchFor).
            return
        now = time.monotonic()
        at = self._due(now)
        if self._timer is not None and self._timer_at is not None:
            if self._timer_at <= at:
                return
            self._cancel_timer()
        self._timer_at = at
        self._timer = async_call_later(
            self.hass,
            max(at - now, 0.0),
            HassJob(self._fire, "watchfor home report", cancel_on_shutdown=True),
        )

    @callback
    def _cancel_timer(self) -> None:
        if self._timer is not None:
            self._timer()
        self._timer = None
        self._timer_at = None

    @callback
    def _fire(self, _: datetime) -> None:
        self._timer = None
        self._timer_at = None
        self.manager.background(self._async_run(), "watchfor home report")

    async def _async_run(self) -> None:
        if self._busy or self._stopped:
            return
        self._busy = True
        try:
            now = time.monotonic()
            if self.manager.paused:
                # New options are loading: the reloaded entry reports at once.
                self._wait_until = now + MIN_GAP_SECONDS
            elif now >= self._due(now):
                await self._async_send(now)
        finally:
            self._busy = False
        self._plan()

    def _summary(self, checks: Sequence[Check]) -> str:
        lang = describe.language(self.hass)
        home = home_name(self.hass, self.entry.options)
        problems = [c for c in order_checks(checks) if c.status == STATUS_PROBLEM]
        if problems and self.private:
            # Counts only: no watch's name in the headline.
            return f"{home} · {describe.plural(lang, 'checks_problem', len(problems))}"
        if problems:
            return describe.text(
                lang,
                "home_problems",
                home=home,
                count=len(problems),
                names=", ".join(c.name for c in problems),
            )
        return describe.text(lang, "home_ok", home=home, count=len(checks))

    def source(self) -> Source:
        """The report's ``source``."""
        return Source(
            name=home_name(self.hass, self.entry.options),
            version=VERSION,
            instance=self.instance,
            platform_version=ha_version,
            time_zone=str(self.hass.config.time_zone),
            language=self.hass.config.language or "",
            private=self.private,
        )

    async def async_build(
        self, mode: str, priority: bool, now: datetime
    ) -> tuple[str, list[Check]]:
        """The report body (and the checks in it) as of now.

        The checks are read here; the JSON and its trimming to 9,800 bytes
        (up to a few hundred ms for a huge home) run in the executor.
        """
        checks = self.current_checks(now)
        if not self.feature(FEATURE_PENDING):
            # An older server: no reasons (v3.2, README §7.1).
            checks = [replace(c, pending="", pending_until=None) for c in checks]
        self.seq += 1
        body = await self.hass.async_add_executor_job(
            partial(
                build_home_report,
                summary=self._summary(checks),
                mode=mode,
                sent_at_ms=int(now.timestamp() * 1000),
                source=self.source(),
                checks=checks,
                priority=priority,
                boot=self.boot,
                seq=self.seq,
                **self._host_fields(now),
            )
        )
        return body, checks

    async def _async_send(self, now: float) -> None:
        ping_url = str(self.data.get("ping_url") or "")
        # The first report since start-up is a refresh (the whole home anew).
        change = (
            self._change_at is not None
            and self._last_delivered is not None
            and self.data.get("state") not in QUIET_STATES
        )
        mode = MODE_CHANGE if change else MODE_REFRESH
        utc = dt_util.utcnow()

        # At most 4 safety reports a minute: more safety news goes plain.
        priority = (
            change
            and self._safety_news()
            and self._room(self._safety, SAFETY_PER_MINUTE, now) <= now
        )
        if not priority and self._room(self._general, GENERAL_PER_MINUTE, now) > now:
            # The general budget is used up and this is no safety news.
            return
        # A change while the body is built is news for the next report.
        self._change_at = None
        (self._safety if priority else self._general).append(now)
        self._last_attempt = now
        # What goes out now: an evaluation while it is built and sent compares
        # with this, not with the report before (no second, identical report).
        self._sending_fp = {
            c.key: self._fingerprint(c) for c in self.current_checks(utc)
        }
        try:
            body, checks = await self.async_build(mode, priority, utc)
            try:
                answer = await send_home_ping(
                    self.manager.session,
                    ping_url,
                    body,
                    server=self.manager.client.server,
                    priority=priority,
                    user_agent=USER_AGENT,
                )
            except WatchForRateLimitError as err:
                self._not_sent(
                    "rate_limited", now, err.retry_after or RATE_LIMIT_SECONDS
                )
                return
            except WatchForConnectionError:
                self._not_sent("connection", now, RETRY_SECONDS)
                return
            except WatchForError as err:
                if err.code == PING_URL_REFUSED:
                    # Never sent: the same address the alive ping refuses.
                    async_ping_refused(
                        self.hass, self.entry.entry_id, "home", refused=True
                    )
                    self._not_sent(PING_URL_REFUSED, now, RETRY_SECONDS)
                    return
                if err.status == 413:
                    # Over 10,240 bytes (never meant to happen: the budget is
                    # 9,800): dropped, never sent again; the next report is
                    # trimmed as usual.
                    LOGGER.warning(
                        "WatchFor refused a home report as too large (%d checks, %d bytes)",
                        len(checks),
                        len(body.encode()),
                    )
                    self.last_error = "too_large"
                    self.last_result = "not_sent"
                    self._backoff = min(
                        max(self._backoff * 2, RETRY_SECONDS), REFUSED_BACKOFF_MAX
                    )
                    self._wait_until = now + self._backoff
                    if change and self._change_at is None:
                        # The news it carried goes in the rebuilt report.
                        self._change_at = now
                    return
                if err.status in (404, 410):
                    self._not_sent(str(err.status), now, RETRY_SECONDS)
                    async_dispatcher_send(
                        self.hass, SIGNAL_HOME_STATE.format(self.entry.entry_id), "gone"
                    )
                    return
                if err.status is None or err.status >= 500:
                    self._not_sent(str(err.status), now, RETRY_SECONDS)
                    return
                self._backoff = min(
                    max(self._backoff * 2, RETRY_SECONDS), REFUSED_BACKOFF_MAX
                )
                self._not_sent(str(err.status), now, self._backoff)
                LOGGER.warning("WatchFor refused the home report (HTTP %s)", err.status)
                return
            self._backoff = 0.0
            self.reports_sent += 1
            self.last_error = None
            self.last_report_at = utc
            self._last_delivered = now
            self._sent_fp = {c.key: self._fingerprint(c) for c in checks}
            self._sent_status = {c.key: c.status for c in checks}
            if answer.coalesced:
                # Kept by WatchFor and published at its window's end (newest wins).
                self.coalesced += 1
                self.last_result = "coalesced"
                self._wait_until = now + (answer.retry_after or MIN_GAP_SECONDS)
            else:
                self.last_result = "published"
            pinger = async_get_home_pinger(self.hass, self.entry.entry_id)
            if pinger is not None:
                pinger.heard(answer.alive_seconds, answer.home_state)
                waiting = answer.home_state or self.data.get("state")
                if waiting == STATE_WAITING_FIRST_REPORT and not self._state_asked:
                    # The first report (after setup, a grant or a resume) is
                    # in: WatchFor's minute sweep makes the home active, and
                    # quick pings tell it here (and the card) within seconds.
                    self._state_asked = True
                    pinger.follow(STATE_REFRESH_SECONDS)
        finally:
            self._sending_fp = None

    def _not_sent(self, error: str, now: float, wait: float) -> None:
        """Not delivered: the newest report goes after ``wait`` (nothing lost)."""
        self.last_error = error
        self.last_result = "not_sent"
        self._wait_until = now + wait
        if self._change_at is None:
            self._change_at = now

    # ------------------------------------------- 0.7: features, host resources

    def feature(self, name: str) -> bool:
        """WatchFor's newest Home answer lists ``name`` (README §7.1)."""
        features = self.data.get("features")
        return isinstance(features, list) and name in features

    @callback
    def _heard(self, home: Home) -> None:
        """A Home answer: keep its features; the host check follows them.

        Every POST /homes answer (registration, versions, private mode) may
        also say what WatchFor did with this install's old monitors.
        """
        if not isinstance(home, Home):
            # An answer without a body (a server that sent none).
            return
        self.legacy_heard(home)
        features = list(home.features) if home.features is not None else None
        if features == self.data.get("features"):
            return
        data = {k: v for k, v in self.data.items() if k != "features"}
        if features is not None:
            data["features"] = features
        self.hass.config_entries.async_update_entry(
            self.entry, data={**self.entry.data, CONF_HOME: data}
        )
        self.host_changed()

    def _extra_defs(self) -> list[CheckDef]:
        """The host resources check, while WatchFor takes it and a source exists.

        Switched off in the options: still registered, paused (its history
        and rules stay). No source on this install: not registered at all.
        """
        host = getattr(self.manager, "host", None)
        if host is None or not host.available or not self.feature(FEATURE_HOST):
            return []
        lang = describe.language(self.hass)
        return [
            CheckDef(
                HOST_CHECK_KEY,
                GROUP_SYSTEM,
                describe.text(lang, "host_check_name"),
                ORIGIN_PRESET,
                paused=not host.enabled,
            )
        ]

    @callback
    def host_changed(self) -> None:
        """Host resources were read (or WatchFor's features changed)."""
        if not self._host_ready or self._stopped:
            return
        registered = bool(self._extra_defs())
        if registered != self._host_registered:
            # It came or went (a source found, the feature listed): the list.
            self._host_registered = registered
            self._sync_limit_issue()
            if self.active and self.home_id:
                self.manager.background(
                    self.async_sync_checks(), "watchfor home checks"
                )
        if not registered:
            self._latest.pop(HOST_CHECK_KEY, None)
            return
        check = self.manager.host.check(describe.language(self.hass))
        if check is not None and self.active:
            self.observe_check(check)

    def _host_fields(self, now: datetime) -> dict[str, Any]:
        """``host`` (or ``host_unavailable``) for the report, as WatchFor allows."""
        host = getattr(self.manager, "host", None)
        if host is None or not self.feature(FEATURE_HOST) or not host.enabled:
            return {}
        if not host.available:
            return {"host_unavailable": "no_source"}
        reading = host.fresh_reading(now)
        if reading is None:
            return {"host_unavailable": host.unavailable} if host.unavailable else {}
        return {"host": replace(reading, limits=host.limits)}

    def host_reported(self) -> bool:
        """WatchFor gets host resources as a check now (registered, not off)."""
        host = getattr(self.manager, "host", None)
        return bool(
            self.active and host is not None and host.enabled and self._extra_defs()
        )

    def _not_judged_yet(self) -> str:
        """Why a watch has no verdict yet: Home Assistant just started, else new."""
        return "starting" if self.manager.booted_at is not None else "first_check"

    # ------------------------------------------------------------ inspection

    def diagnostics(self) -> dict[str, Any]:
        """For diagnostics (no token, no URL)."""
        pinger = async_get_home_pinger(self.hass, self.entry.entry_id)
        return {
            "registered": bool(self.home_id),
            "state": self.data.get("state"),
            "unavailable": self.unavailable,
            "blocked": self.blocked,
            "removed": bool(self.data.get("removed")),
            "legacy_removed": _count(self.data.get("legacy_removed")),
            "legacy_paused": _count(self.data.get("legacy_paused")),
            "alive_seconds": pinger.period if pinger else None,
            "alive_last_error": pinger.last_error if pinger else None,
            "reports_sent": self.reports_sent,
            "coalesced": self.coalesced,
            "last_result": self.last_result,
            "last_error": self.last_error,
            "last_report": self.last_report_at.isoformat()
            if self.last_report_at
            else None,
            "checks": len(self._defs()),
            "over_limit": len(self.over_limit()),
        }

    def facts(self) -> dict[str, Any] | None:
        """For the card: the home in WatchFor (None before registration)."""
        if not self.home_id:
            return None
        return {
            "state": self.data.get("state"),
            "url": self.url,
            "last_report_at": self.last_report_at.isoformat()
            if self.last_report_at
            else None,
            # 0.6.5: a watch's recent incidents are the home monitor's, told
            # apart by rule name (WatchFor names a check's rule after it).
            "monitor_id": self.monitor_id or None,
            # 0.7.1: its Alerting page in WatchFor (a check turned off there is
            # turned on again there); the payload keeps it for admins only.
            "alerting_url": with_query(self.url, tab="alerting"),
            # 0.7: watches beyond the 64 checks, never sent to WatchFor (their
            # names, for one honest line in Home health).
            "over_limit": self.over_limit(),
            "check_limit": MAX_CHECKS,
            # 0.7: waiting for a home slot: where to free one (the Homes page)
            # or change the plan, on this entry's server (never from an answer).
            **(
                {
                    "slots_url": self.manager.client.dashboard_url("/homes"),
                    "plans_url": f"{self.manager.client.server}/pricing",
                }
                if self.data.get("state") == STATE_WAITING_FOR_SLOT
                else {}
            ),
        }

    def check_for_rule(
        self, rule_name: str | None, check_key: str | None = None
    ) -> tuple[str, str] | None:
        """The check a home incident's rule judges: (key, local name).

        By the check's key when the rule says it (0.7.2 QA: a rule's name is
        in the language of the day it was made, so a rename or a language
        switch lost the match); else by WatchFor's rule names after the
        checks as registered ("<name>", "<name>: sensors gone"). The name said
        here is Home Assistant's own (the watch's, in its language; a
        preset's words), as text: never WatchFor's.
        """
        if not rule_name and not check_key:
            return None
        runners = {
            check: runner for runner, check in key_map(self.entry.options).items()
        }
        for key, check in self._defs().items():
            if check_key is not None:
                if key != check_key:
                    continue
            elif rule_name not in (
                (name := check.registration()["name"]),
                f"{name}{GONE_RULE_SUFFIX}",
            ):
                continue
            runner = self.manager.runners.get(runners.get(key, ""))
            # The watch's own name (never "Watch 3" of private mode); Device
            # health's three checks and the host check: their own words.
            local = (
                runner.name
                if runner is not None and runner.key != PRESET_DEVICE_HEALTH
                else check.name
            )
            return key, clean_text(local, CHECK_NAME_SPOKEN_MAX) or key
        return None

    def problem_since(self, runner_key: str) -> datetime | None:
        """Since when WatchFor has been told of this watch's problem (kept)."""
        for key in self.check_keys().get(runner_key, []):
            track = self._tracks.get(key)
            if track is not None and track.status == STATUS_PROBLEM:
                return track.problem_since
        return None

    def held_until(self, runner_key: str, now: datetime) -> datetime | None:
        """The start hold's end while it holds a check of this watch, else None.

        What WatchFor is told (unknown, "starting") is what the card shows:
        a watch that was a problem and reads fine during the hold is never
        "OK" there either.
        """
        if (until := self._start_until(now)) is None:
            return None
        for key in self.check_keys().get(runner_key, []):
            check = self._latest.get(key)
            if (
                check is not None
                and check.status == STATUS_UNKNOWN
                and check.pending == PENDING_STARTING
                and check.pending_until == until
            ):
                return until
        return None

    def missed_at(self, runner_key: str) -> datetime | None:
        """When a "must happen by" watch's event last missed its time.

        0.7.3 review: what WatchFor was told (``_schedule_check``, by its
        check's key, which a watch made from a suggestion keeps), for the
        card; None once the event happened again.
        """
        for key in self.check_keys().get(runner_key, []):
            if (missed := self._missed.get(key)) is not None:
                return missed
        return None

    def check_keys(self) -> dict[str, list[str]]:
        """Runner key → its checks' keys (0.7 QA: an incident's rule says its key).

        A rule's name is in the language of the day it was made; its key never
        changes. "Home Assistant online" is the home itself: key ``alive``.
        """
        result: dict[str, list[str]] = {}
        for runner_key, check_key in key_map(self.entry.options).items():
            result[runner_key] = (
                [GROUP_DEVICES_OFFLINE, GROUP_BATTERIES_LOW, GROUP_BATTERIES_CRITICAL]
                if runner_key == PRESET_DEVICE_HEALTH
                else [check_key]
            )
        result[PRESET_ALIVE] = [PRESET_ALIVE]
        return result

    def local_rule_name(self, key: str | None, kind: str | None) -> str | None:
        """An incident's rule as Home Assistant says it now (None: not this home's check).

        The check's name in Home Assistant's language (a watch's as shown),
        "<check>: sensors gone" for its gone rule; the home's own rules keep
        WatchFor's fixed words.
        """
        if not key or kind in ("liveness", "stale"):
            return None
        lang = describe.language(self.hass)
        for runner_key, keys in self.check_keys().items():
            if key not in keys:
                continue
            if runner_key == PRESET_DEVICE_HEALTH:
                definition = self._defs().get(key)
                name = definition.name if definition else None
            else:
                runner = self.manager.runners.get(runner_key)
                name = runner.name if runner else None
            if not name:
                return None
            return (
                describe.text(lang, "rule_gone", name=name) if kind == "gone" else name
            )
        return None

    def rule_label(self, incident: Any) -> str | None:
        """For an incident's title: its check as named here, if it is this home's."""
        if (
            not self.monitor_id
            or getattr(incident, "monitor_id", None) != self.monitor_id
        ):
            return None
        return self.local_rule_name(
            getattr(incident, "check_key", None), getattr(incident, "check_kind", None)
        )

    def home_words(self, incident: Any) -> bool:
        """Whether an incident's reason is this home's own words for its check.

        0.7.3 review: the card leads with it then. Never WatchFor's fixed
        English: "sensors gone", its fallback for an empty summary, or a
        private home's counts (WatchFor rebuilds those itself).
        """
        said = getattr(incident, "reason", None) or getattr(incident, "detected", None)
        return (
            self.rule_label(incident) is not None
            and getattr(incident, "check_kind", None) == "problem"
            and not self.private
            and bool(said)
            and said != WATCHFOR_PROBLEM_LINE
        )

    def missed_time(self, incident: Any) -> str | None:
        """The deadline a "must happen by" watch's incident missed ("06:00"), else None.

        0.7.3 QA: the card words it itself, in the user's language and time
        format, open or closed, also once the event happened (the incident's
        reason is this home's sentence of that day, in its language). The
        time as the incident said it; a private home's (WatchFor's counts,
        no time) the watch's deadline.
        """
        if (
            self.rule_label(incident) is None
            or getattr(incident, "check_kind", None) != "problem"
        ):
            return None
        key = getattr(incident, "check_key", None)
        for raw in self.entry.options.get(CONF_WATCHES) or []:
            spec = WatchSpec.from_dict(raw)
            if home_key(spec) != key:
                continue
            if not spec.is_schedule:
                return None
            said = getattr(incident, "reason", None) or getattr(
                incident, "detected", None
            )
            if found := _CLOCK_RE.search(str(said or "")):
                return f"{found[1]}:{found[2]}"
            hour, _, minute = spec.deadline.partition(":")
            return f"{int(hour):02d}:{int(minute or 0):02d}"
        return None

    def check_names(self) -> dict[str, list[str]]:
        """Runner key → the names its checks are registered with (0.6.5).

        Exactly as WatchFor got them (private names in private mode): its
        rules are named after them, so the card can tell which of the home
        monitor's incidents are a watch's. Device health has three checks.
        """
        defs = self._defs()
        keys = key_map(self.entry.options)
        result: dict[str, list[str]] = {}
        for runner_key, check_key in keys.items():
            group = (
                (GROUP_DEVICES_OFFLINE, GROUP_BATTERIES_LOW, GROUP_BATTERIES_CRITICAL)
                if runner_key == PRESET_DEVICE_HEALTH
                else (check_key,)
            )
            names = [defs[k].registration()["name"] for k in group if k in defs]
            if names:
                result[runner_key] = names
        # 0.7: "Home Assistant online" is the home's own liveness: WatchFor's
        # rules for it are fixed words (never a check's name), so its
        # incidents (the home went silent) show on that watch too.
        result[PRESET_ALIVE] = list(HOME_ALIVE_RULES)
        return result


# ------------------------------------------------------------------- alive


@dataclass(slots=True)
class HomeAlivePinger:
    """The home's dead-man switch: an empty POST every alive period.

    Needs only the home's ping URL (no API key, no sign-in), so an API
    outage never looks like "Home Assistant unreachable". The period follows
    ``X-WatchFor-Alive-Seconds`` from the next ping on.
    """

    hass: HomeAssistant
    entry_id: str
    ping_url: str
    period: int = ALIVE_PERIOD_SECONDS
    # The entry's WatchFor server: a ping URL elsewhere is never pinged.
    server: str = ""
    session: aiohttp.ClientSession | None = None
    pings_sent: int = 0
    last_ping: datetime | None = None
    last_error: str | None = None
    state: str | None = None
    missing: bool = False
    _stopped: bool = False
    _gone_backoff: float = 0.0
    # Until when a home waiting for its first report is pinged quickly.
    _follow_until: float = 0.0
    _timer: CALLBACK_TYPE | None = None
    _unsubs: list[CALLBACK_TYPE] = field(default_factory=list)
    _task: asyncio.Task[None] | None = None

    @callback
    def start(self) -> None:
        """Ping now and then every period (until Home Assistant stops)."""
        self.session = async_get_clientsession(self.hass)
        self._unsubs.append(
            self.hass.bus.async_listen(EVENT_HOMEASSISTANT_STOP, self._on_stop)
        )
        self._task = self.hass.async_create_background_task(
            self._run(), "watchfor home alive"
        )

    @callback
    def stop(self) -> None:
        """Stop pinging."""
        self._stopped = True
        while self._unsubs:
            self._unsubs.pop()()
        if self._timer is not None:
            self._timer()
            self._timer = None
        if self._task is not None and not self._task.done():
            self._task.cancel()

    @callback
    def _on_stop(self, _: Event[Any]) -> None:
        self.stop()

    @callback
    def follow(self, wait: float) -> None:
        """The first report is in: a ping within ``wait``, then quick ones.

        Every 15 s while the home still waits for its first report (WatchFor
        makes it active within a minute), for 3 minutes at most.
        """
        self._follow_until = time.monotonic() + FIRST_REPORT_FOLLOW_SECONDS
        self.soon(wait)

    @callback
    def soon(self, wait: float) -> None:
        """The next alive ping within ``wait`` (a new state is expected)."""
        if self._stopped or self.missing:
            return
        self._schedule(wait)

    @callback
    def _schedule(self, wait: float) -> None:
        if self._timer is not None:
            self._timer()
        self._timer = async_call_later(
            self.hass,
            wait,
            HassJob(self._fire, "watchfor home alive", cancel_on_shutdown=True),
        )

    @callback
    def _fire(self, _: datetime) -> None:
        self._timer = None
        entry = self.hass.config_entries.async_get_entry(self.entry_id)
        if entry is None or entry.disabled_by is not None:
            async_stop_home_pinger(self.hass, self.entry_id)
            return
        self._task = self.hass.async_create_background_task(
            self._run(), "watchfor home alive"
        )

    async def _run(self) -> None:
        """One alive ping, then the next one.

        A 404/410 never stops the dead-man: WatchFor is told, and the ping
        goes on, after a minute and then less often (10 minutes at most).
        Only the home's removal (``HomeChannel._home_gone``) stops it.
        """
        wait: float | None = None
        retry_after = 0.0
        try:
            await self._ping()
        except WatchForRateLimitError as err:
            self.last_error = "rate_limited"
            retry_after = err.retry_after or 0.0
        except WatchForError as err:
            self.last_error = err.code or str(err.status)
            if err.code == PING_URL_REFUSED:
                async_ping_refused(self.hass, self.entry_id, "home", refused=True)
            elif err.status in (404, 410):
                self.missing = True
                self._gone_backoff = min(
                    max(self._gone_backoff * 2, ALIVE_GONE_RETRY_SECONDS),
                    ALIVE_GONE_RETRY_MAX_SECONDS,
                )
                wait = self._gone_backoff
                async_dispatcher_send(
                    self.hass, SIGNAL_HOME_STATE.format(self.entry_id), "gone"
                )
            else:
                LOGGER.debug("Home alive ping not delivered: %s", self.last_error)
        else:
            self.missing = False
            self._gone_backoff = 0.0
            async_ping_refused(self.hass, self.entry_id, "home", refused=False)
        finally:
            # Whatever happened, the next ping is planned (until stop()), at
            # the period as of this answer (X-WatchFor-Alive-Seconds).
            if not self._stopped:
                period = float(self.period)
                if (
                    self.state == STATE_WAITING_FIRST_REPORT
                    and time.monotonic() < self._follow_until
                ):
                    period = min(period, FIRST_REPORT_PING_SECONDS)
                self._schedule(wait if wait is not None else max(period, retry_after))

    async def _ping(self) -> None:
        assert self.session is not None
        answer = await send_home_ping(
            self.session,
            self.ping_url,
            None,
            server=normalize_server(self.server),
            user_agent=USER_AGENT,
        )
        self.pings_sent += 1
        self.last_ping = dt_util.utcnow()
        self.last_error = None
        self.heard(answer.alive_seconds, answer.home_state)
        async_dispatcher_send(self.hass, SIGNAL_HOME_ALIVE.format(self.entry_id))

    @callback
    def heard(self, alive_seconds: int | None, state: str | None) -> None:
        """An answer of the ingest: follow the period, pass a new state on.

        The token answers again (a report got through): an alive ping held
        back after 404s goes on its normal period at once.
        """
        if self.missing:
            self.missing = False
            self._gone_backoff = 0.0
            if not self._stopped:
                self._schedule(float(alive_seconds or self.period))
        if alive_seconds is not None and alive_seconds != self.period:
            self.period = alive_seconds
            entry = self.hass.config_entries.async_get_entry(self.entry_id)
            if entry is not None:
                home = dict(entry.data.get(CONF_HOME) or {})
                home["alive_seconds"] = alive_seconds
                self.hass.config_entries.async_update_entry(
                    entry, data={**entry.data, CONF_HOME: home}
                )
        if state and state != self.state:
            self.state = state
            async_dispatcher_send(
                self.hass, SIGNAL_HOME_STATE.format(self.entry_id), state
            )


@callback
def async_ensure_home_pinger(hass: HomeAssistant, entry: ConfigEntry[Any]) -> None:
    """Start (or keep) the home's alive ping from the stored URL."""
    pingers: dict[str, HomeAlivePinger] = hass.data.setdefault(DATA_HOME_ALIVE, {})
    data = entry.data.get(CONF_HOME) or {}
    ping_url = str(data.get("ping_url") or "")
    current = pingers.get(entry.entry_id)
    if current is not None and current.ping_url == ping_url and not current.missing:
        return
    async_stop_home_pinger(hass, entry.entry_id)
    if ping_url:
        pinger = HomeAlivePinger(
            hass,
            entry.entry_id,
            ping_url,
            period=clamp_alive(data.get("alive_seconds"), ALIVE_PERIOD_SECONDS),
            server=str(entry.data.get(CONF_SERVER) or ""),
        )
        pingers[entry.entry_id] = pinger
        pinger.start()


@callback
def async_ping_refused(
    hass: HomeAssistant, entry_id: str, source: str, *, refused: bool
) -> None:
    """Pings refused for their address: one Repairs note per entry (0.6.7).

    The client sends nothing to an address outside the WatchFor server the
    entry is set up with (``ping_url_refused``). Repairs says so in plain
    words, never with the address (it holds the token). ``source`` is the
    pinger ("home", "alive" or a watch's key); the note goes once every
    refused one has delivered again.
    """
    refused_by: dict[str, set[str]] = hass.data.setdefault(DATA_PING_REFUSED, {})
    sources = refused_by.setdefault(entry_id, set())
    issue_id = f"{ISSUE_PING_REFUSED}_{entry_id}"
    if not refused:
        if source in sources:
            sources.discard(source)
            if not sources:
                ir.async_delete_issue(hass, DOMAIN, issue_id)
        return
    first = not sources
    sources.add(source)
    if not first:
        return
    entry = hass.config_entries.async_get_entry(entry_id)
    server = normalize_server(str((entry.data if entry else {}).get(CONF_SERVER) or ""))
    LOGGER.warning(
        "WatchFor gave a ping address outside %s: nothing was sent to it", server
    )
    ir.async_create_issue(
        hass,
        DOMAIN,
        issue_id,
        is_fixable=False,
        is_persistent=False,
        severity=ir.IssueSeverity.ERROR,
        translation_key=ISSUE_PING_REFUSED,
        translation_placeholders={
            "organization": markdown_text(entry.title if entry else "WatchFor"),
            "server": markdown_text(server),
        },
    )


@callback
def async_stop_home_pinger(hass: HomeAssistant, entry_id: str) -> None:
    """Stop the home's alive ping."""
    pinger = hass.data.get(DATA_HOME_ALIVE, {}).pop(entry_id, None)
    if pinger is not None:
        pinger.stop()


@callback
def async_get_home_pinger(hass: HomeAssistant, entry_id: str) -> HomeAlivePinger | None:
    """The running home alive ping of an entry, if any."""
    pinger: HomeAlivePinger | None = hass.data.get(DATA_HOME_ALIVE, {}).get(entry_id)
    return pinger


async def async_remove_home_store(hass: HomeAssistant, entry_id: str) -> None:
    """The per-check history of a removed entry goes with it (and its carry)."""
    hass.data.get(DATA_CARRY, {}).pop(entry_id, None)
    store: Store[dict[str, Any]] = Store(
        hass, STORE_VERSION, f"{DOMAIN}.home_{entry_id}"
    )
    await store.async_remove()
