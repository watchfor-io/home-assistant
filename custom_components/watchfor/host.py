"""Host resources (0.7): the machine Home Assistant runs on.

CPU, memory, disk and database size, read every minute:

* **Home Assistant OS and Supervised**: the disk from the Supervisor (its
  ``/host/info``, the numbers Settings › System › Storage shows), CPU and
  memory with psutil, as Home Assistant's own Hardware page does (the core
  container reads the machine's ``/proc``). ``source: "supervisor"``.
* **Container and Core**: all of it with psutil (``source: "psutil"``).
  The official image ships psutil; a Core install has it once any
  integration that needs it (System Monitor) is set up. Never a requirement
  of WatchFor: without it the rest of WatchFor works and the home says
  ``host_unavailable: "no_source"``.
* **Database**: the recorder's file, when it is SQLite.

Judged here against the limits in the options (README §2.5): CPU and memory
at or above their % for a while, the disk at or above its % or short of free
space, the database above a size (off unless set). The verdict is the
home's ``host_resources`` check; the readings ride along as the report's
``host`` block while WatchFor lists the ``host_resources`` feature. Sensors
(``host_sensor.py``) let people automate on the same numbers.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
import importlib
import math
import os
import time
from types import ModuleType
from typing import TYPE_CHECKING, Any, Final

from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.hassio import is_hassio
from homeassistant.util import dt as dt_util
import probatio

from . import describe
from .const import LOGGER, SIGNAL_STATUS_UPDATED
from .home_report import (
    GROUP_SYSTEM,
    HOST_SENDER_MAX_AGE_SECONDS,
    ORIGIN_PRESET,
    STATUS_OK,
    STATUS_PAUSED,
    STATUS_PROBLEM,
    STATUS_UNKNOWN,
    Check,
    HostLimits,
    HostReading,
    Item,
    host_pct,
)
from .quiet import carry_key, is_quiet, take_carry

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry

# Options: {"enabled": bool, <the host_limits fields>} (README §2.5 names).
CONF_HOST: Final = "host_resources"
HOST_CHECK_KEY: Final = "host_resources"
# Server features (README §7.1): what WatchFor accepts beyond v3.1.
FEATURE_HOST: Final = "host_resources"
FEATURE_PENDING: Final = "check_pending"

SOURCE_SUPERVISOR: Final = "supervisor"
SOURCE_PSUTIL: Final = "psutil"
UNAVAILABLE_NO_SOURCE: Final = "no_source"
UNAVAILABLE_PERMISSION: Final = "permission"
UNAVAILABLE_ERROR: Final = "error"

KIND_CPU: Final = "host_cpu"
KIND_MEMORY: Final = "host_memory"
KIND_DISK: Final = "host_disk"
KIND_DATABASE: Final = "host_database"
KINDS: Final = (KIND_CPU, KIND_MEMORY, KIND_DISK, KIND_DATABASE)

# Per resource: within its limit, past it (not long enough yet), a problem.
VERDICT_OK: Final = "ok"
VERDICT_OVER: Final = "over"
VERDICT_PROBLEM: Final = "problem"

GIB: Final = 1024**3
SAMPLE_SECONDS: Final = 60
# Without psutil: looked for again this often (System Monitor installs it).
SOURCE_RETRY_SECONDS: Final = 1800
# The first CPU reading measures this long (later ones: since the last).
FIRST_CPU_SECONDS: Final = 0.5
SIGNAL_HOST: Final = "watchfor_host_{}"
HARDWARE_PAGE: Final = "/config/hardware"
INSTALL_OS: Final = "Home Assistant OS"
FIX_URL: Final = "https://my.home-assistant.io/redirect/system_health/"

DEFAULT_LIMITS: Final = HostLimits()

# The settings commands (admins, the card's Settings › Host): whole
# percentages, minutes and GB (GiB, as Home Assistant's Storage page counts).
HOST_CHANGES_SCHEMA: Final = probatio.Schema(
    {
        probatio.Optional("enabled"): bool,
        probatio.Optional("cpu_pct"): probatio.All(
            probatio.Coerce(int), probatio.Range(min=50, max=100)
        ),
        probatio.Optional("cpu_for_min"): probatio.All(
            probatio.Coerce(int), probatio.Range(min=0, max=1440)
        ),
        probatio.Optional("mem_pct"): probatio.All(
            probatio.Coerce(int), probatio.Range(min=50, max=100)
        ),
        probatio.Optional("mem_for_min"): probatio.All(
            probatio.Coerce(int), probatio.Range(min=0, max=1440)
        ),
        probatio.Optional("disk_pct"): probatio.All(
            probatio.Coerce(int), probatio.Range(min=50, max=99)
        ),
        probatio.Optional("disk_free_min_gb"): probatio.All(
            probatio.Coerce(int), probatio.Range(min=0, max=1000)
        ),
        probatio.Optional("db_max_gb"): probatio.Any(
            None,
            probatio.All(probatio.Coerce(int), probatio.Range(min=1, max=1000)),
        ),
    }
)
# The option as stored (an Undo puts back what was there).
HOST_STORED_SCHEMA: Final = probatio.Schema(
    {
        probatio.Optional("enabled"): bool,
        probatio.Optional("cpu_pct"): probatio.Range(min=0, max=100),
        probatio.Optional("cpu_for_s"): probatio.All(
            int, probatio.Range(min=0, max=86_400)
        ),
        probatio.Optional("mem_pct"): probatio.Range(min=0, max=100),
        probatio.Optional("mem_for_s"): probatio.All(
            int, probatio.Range(min=0, max=86_400)
        ),
        probatio.Optional("disk_pct"): probatio.Range(min=0, max=100),
        probatio.Optional("disk_free_min_bytes"): probatio.All(
            int, probatio.Range(min=0)
        ),
        probatio.Optional("db_max_bytes"): probatio.Any(
            None, probatio.All(int, probatio.Range(min=1))
        ),
    }
)


def host_options(options: Mapping[str, Any]) -> Mapping[str, Any]:
    """The host option (empty: every default)."""
    value = options.get(CONF_HOST)
    return value if isinstance(value, Mapping) else {}


def host_enabled(options: Mapping[str, Any]) -> bool:
    """Host resources are watched (on unless switched off)."""
    return host_options(options).get("enabled", True) is not False


def host_limits(options: Mapping[str, Any]) -> HostLimits:
    """The limits in the options, each field defaulting on its own."""
    raw = host_options(options)
    base = DEFAULT_LIMITS

    def number(key: str, default: float) -> float:
        value = raw.get(key)
        return value if isinstance(value, int | float) else default

    def whole(key: str, default: int) -> int:
        value = raw.get(key)
        return value if isinstance(value, int) else default

    db = raw.get("db_max_bytes", base.db_max_bytes)
    return HostLimits(
        cpu_pct=number("cpu_pct", base.cpu_pct),
        cpu_for_s=whole("cpu_for_s", base.cpu_for_s),
        mem_pct=number("mem_pct", base.mem_pct),
        mem_for_s=whole("mem_for_s", base.mem_for_s),
        disk_pct=number("disk_pct", base.disk_pct),
        disk_free_min_bytes=whole("disk_free_min_bytes", base.disk_free_min_bytes),
        db_max_bytes=db if isinstance(db, int) and db >= 1 else None,
    )


def apply_host_changes(
    options: Mapping[str, Any], changes: Mapping[str, Any]
) -> dict[str, Any]:
    """The host option after a settings change (GB and minutes → bytes, s)."""
    result = dict(host_options(options))
    for key in ("enabled", "cpu_pct", "mem_pct", "disk_pct"):
        if key in changes:
            result[key] = changes[key]
    for key in ("cpu", "mem"):
        if f"{key}_for_min" in changes:
            result[f"{key}_for_s"] = changes[f"{key}_for_min"] * 60
    if "disk_free_min_gb" in changes:
        result["disk_free_min_bytes"] = changes["disk_free_min_gb"] * GIB
    if "db_max_gb" in changes:
        if changes["db_max_gb"] is None:
            result.pop("db_max_bytes", None)
        else:
            result["db_max_bytes"] = changes["db_max_gb"] * GIB
    return result


def gb_text(value: float, lang: str = "en") -> str:
    """Bytes as GB, one decimal under 100 ("2.4 GB", "31 GB"; "2,4 GB" in de)."""
    amount = value / GIB
    text = (f"{amount:.1f}" if amount < 100 else f"{amount:.0f}").removesuffix(".0")
    if lang in describe.DECIMAL_COMMA:
        text = text.replace(".", ",")
    return f"{text} GB"


def pct_text(value: float) -> str:
    """A percentage as people read it ("92 %").

    0.7 QA: one rule with WatchFor and the card: the value as sent (one
    decimal, ``host_pct``), halves rounded up (JavaScript's ``Math.round``),
    never Python's round-half-to-even on the raw reading.
    """
    return f"{math.floor(host_pct(value) + 0.5):d} %"


def minutes_text(seconds: int) -> str:
    """Minutes or hours ("15 min", "2 h"); empty for "at once"."""
    if seconds <= 0:
        return ""
    if seconds % 3600 == 0:
        return f"{seconds // 3600} h"
    return f"{max(round(seconds / 60), 1)} min"


# The last reading of each entry, carried over an entry's reload.
DATA_HOST_CARRY: Final = carry_key("host_carry")


class HostReadError(Exception):
    """A reading failed; ``reason`` says why (permission or error)."""

    def __init__(self, reason: str) -> None:
        """Remember why."""
        super().__init__(reason)
        self.reason = reason


@dataclass(slots=True)
class _Raw:
    """What one read returns before it is judged."""

    cpu_pct: float
    mem_pct: float
    mem_used: int
    mem_total: int
    disk_pct: float
    disk_free: int
    disk_total: int
    db_bytes: int | None


def _load_psutil() -> ModuleType | None:
    """psutil, or None where it isn't installed (Core without it).

    Home Assistant's own wrapper first (``psutil_home_assistant``, there
    with System Monitor): a copy of its own, so its CPU % since the last
    read is never shared with another integration's reads.
    """
    importlib.invalidate_caches()
    try:
        wrapper = importlib.import_module("psutil_home_assistant")
        own: ModuleType = wrapper.PsutilWrapper().psutil
    except Exception:  # noqa: BLE001 - not installed, or not as expected
        pass
    else:
        return own
    try:
        return importlib.import_module("psutil")
    except ImportError:
        return None


def cpu_busy_pct(before: Any, after: Any) -> float | None:
    """CPU busy % between two ``cpu_times()`` samples (None: no time passed).

    0.7 QA: one sampler kept between the minute ticks. ``cpu_percent()``
    measures since the last call *in the same thread*, and the executor's
    threads rotate: readings jumped between 0 and 50 %.
    """

    def split(times: Any) -> tuple[float, float]:
        fields = {k: float(v) for k, v in times._asdict().items()}
        total = sum(fields.values())
        # Linux counts guest time inside user and nice already.
        total -= fields.get("guest", 0.0) + fields.get("guest_nice", 0.0)
        idle = fields.get("idle", 0.0) + fields.get("iowait", 0.0)
        return total, total - idle

    total_1, busy_1 = split(before)
    total_2, busy_2 = split(after)
    if total_2 - total_1 <= 0:
        return None
    return min(max((busy_2 - busy_1) / (total_2 - total_1) * 100, 0.0), 100.0)


def _read_psutil(
    psutil: ModuleType, path: str | None, db_path: str | None, first: bool
) -> tuple[Any, Any, Any, Any, int | None]:
    """CPU times (twice the first time), memory, the disk at ``path`` and the database."""
    before = None
    if first:
        before = psutil.cpu_times()
        time.sleep(FIRST_CPU_SECONDS)
    times = psutil.cpu_times()
    memory = psutil.virtual_memory()
    disk = psutil.disk_usage(path) if path is not None else None
    size: int | None = None
    if db_path:
        try:
            size = os.path.getsize(db_path)
        except OSError:
            size = None
    return before, times, memory, disk, size


class HostMonitor:
    """Reads, judges and tells: one per config entry."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry[Any],
        on_change: Callable[[], None] | None = None,
    ) -> None:
        """Nothing is read until ``async_start``."""
        self.hass = hass
        self.entry = entry
        self._on_change = on_change
        self._psutil: ModuleType | None = None
        self.source = ""
        # Why there is no reading this time ("" while readings come).
        self.unavailable = ""
        self.installation = ""
        self.reading: HostReading | None = None
        self.verdicts: dict[str, str] = {}
        # When each resource went past its limit (CPU and memory wait).
        self._over: dict[str, datetime] = {}
        self._unsub: CALLBACK_TYPE | None = None
        # The CPU times of the last read (the next one's busy % is since then).
        self._cpu_times: Any = None
        self._next_source_try = 0.0
        self._started = False
        self._source_checked = False
        # Unloaded (perhaps while still starting): nothing more.
        self._stopped = False
        # 0.7.1: a quiet reload (options saved) goes on from the last reading, so
        # the sensors have their values at once (never "unknown").
        carried = take_carry(hass, DATA_HOST_CARRY, entry.entry_id)
        if carried is not None:
            self.source, self.unavailable, self.installation = carried[:3]
            self.reading, self.verdicts, self._over = carried[3:]

    # -------------------------------------------------------------- options

    @property
    def enabled(self) -> bool:
        """Host resources are watched (else the check is paused)."""
        return host_enabled(self.entry.options)

    @property
    def limits(self) -> HostLimits:
        """The limits the readings are judged against."""
        return host_limits(self.entry.options)

    @property
    def available(self) -> bool:
        """The install has a source (Supervisor or psutil)."""
        return bool(self.source)

    # ------------------------------------------------------------ lifecycle

    async def async_find_source(self) -> None:
        """Find the source now (before the home's checks are compared).

        QA final: the check list at a load had no host check until the first
        reading, so WatchFor heard it "removed" and "added" at every reload.
        """
        if not self._source_checked:
            await self._async_find_source()
            self._source_checked = True

    async def async_start(self) -> None:
        """Find the source, read once, then every minute."""
        await self.async_find_source()
        self.installation = await self._async_installation()
        if self._stopped:
            return
        self._started = True
        await self.async_sample()
        self._unsub = async_track_time_interval(
            self.hass,
            self._tick,
            timedelta(seconds=SAMPLE_SECONDS),
            name="WatchFor host resources",
            cancel_on_shutdown=True,
        )

    @callback
    def stop(self) -> None:
        """Read no more (entry unload); a quiet reload goes on from here."""
        if is_quiet(self.hass, self.entry.entry_id):
            self.hass.data.setdefault(DATA_HOST_CARRY, {})[self.entry.entry_id] = (
                self.source,
                self.unavailable,
                self.installation,
                self.reading,
                dict(self.verdicts),
                dict(self._over),
            )
        self._started = False
        self._stopped = True
        if self._unsub is not None:
            self._unsub()
            self._unsub = None

    async def _async_find_source(self) -> None:
        self._psutil = await self.hass.async_add_executor_job(_load_psutil)
        self._next_source_try = dt_util.utcnow().timestamp() + SOURCE_RETRY_SECONDS
        if self._psutil is None:
            self.source = ""
            self.unavailable = UNAVAILABLE_NO_SOURCE
            return
        self.source = SOURCE_SUPERVISOR if is_hassio(self.hass) else SOURCE_PSUTIL

    async def _async_installation(self) -> str:
        """The install type ("Home Assistant OS", …; empty when unknown)."""
        from homeassistant.helpers.system_info import (  # noqa: PLC0415
            async_get_system_info,
        )

        try:
            info = await async_get_system_info(self.hass)
        except Exception:  # noqa: BLE001 - only a label on the card
            return ""
        kind = str(info.get("installation_type") or "")
        return "" if kind == "Unknown" else kind

    async def _tick(self, _: datetime) -> None:
        if not self.source and dt_util.utcnow().timestamp() >= self._next_source_try:
            await self._async_find_source()
            if self.source:
                LOGGER.info("Host resources: psutil found, reading from now on")
        await self.async_sample()

    # -------------------------------------------------------------- reading

    def _db_path(self) -> str | None:
        """The recorder's SQLite file (None for another database or none)."""
        if "recorder" not in self.hass.config.components:
            return None
        try:
            from homeassistant.components.recorder import (  # noqa: PLC0415
                get_instance,
            )
            from homeassistant.components.recorder.util import (  # noqa: PLC0415
                dburl_to_path,
            )

            url = str(get_instance(self.hass).db_url)
        except Exception:  # noqa: BLE001 - recorder not set up (yet)
            return None
        if not url.startswith("sqlite"):
            return None
        path = dburl_to_path(url)
        return path if path and path != ":memory:" else None

    def _supervisor_disk(self) -> tuple[float, int, int]:
        """(used %, free, total) of the data disk as the Supervisor counts it."""
        from homeassistant.components.hassio import (  # noqa: PLC0415
            get_host_info,
        )

        try:
            info = get_host_info(self.hass)
            total = float(info["disk_total"]) * GIB
            used = float(info["disk_used"]) * GIB
            free = float(info["disk_free"]) * GIB
        except Exception as err:
            # Not ready yet, or no such field.
            raise HostReadError(UNAVAILABLE_ERROR) from err
        # NaN or infinity (never valid JSON, never a reading).
        if not all(math.isfinite(v) for v in (total, used, free)) or total <= 0:
            raise HostReadError(UNAVAILABLE_ERROR)
        return used / total * 100, int(free), int(total)

    async def _async_read(self) -> _Raw:
        psutil = self._psutil
        assert psutil is not None
        supervisor = self.source == SOURCE_SUPERVISOR
        disk = self._supervisor_disk() if supervisor else None
        first = self._cpu_times is None
        try:
            before, times, memory, usage, size = await self.hass.async_add_executor_job(
                _read_psutil,
                psutil,
                None if supervisor else self.hass.config.config_dir,
                self._db_path(),
                first,
            )
        except (PermissionError, psutil.AccessDenied) as err:
            raise HostReadError(UNAVAILABLE_PERMISSION) from err
        except Exception as err:
            # psutil fails in its own ways.
            raise HostReadError(UNAVAILABLE_ERROR) from err
        busy = cpu_busy_pct(before if first else self._cpu_times, times)
        self._cpu_times = times
        # No time between two reads (never in practice): the last reading stands.
        cpu = (
            busy
            if busy is not None
            else (self.reading.cpu_pct if self.reading else 0.0)
        )
        total = int(memory.total)
        used = max(min(total - int(memory.available), total), 0)
        if disk is None:
            disk = (float(usage.percent), int(usage.free), int(usage.total))
        return _Raw(
            cpu_pct=cpu,
            mem_pct=used / total * 100 if total else 0.0,
            mem_used=used,
            mem_total=total,
            disk_pct=disk[0],
            disk_free=min(disk[1], disk[2]),
            disk_total=disk[2],
            db_bytes=size,
        )

    async def async_sample(self) -> None:
        """Read once, judge, and tell when anything worth telling changed."""
        if not self._started or not self.source:
            return
        before = self._signature()
        now = dt_util.utcnow()
        try:
            raw = await self._async_read()
        except HostReadError as err:
            if self.unavailable != err.reason:
                LOGGER.debug("Host resources not read: %s", err.reason)
            self.unavailable = err.reason
        else:
            self.unavailable = ""
            self.reading = HostReading(
                cpu_pct=raw.cpu_pct,
                mem_pct=raw.mem_pct,
                disk_pct=raw.disk_pct,
                disk_free_bytes=raw.disk_free,
                disk_total_bytes=raw.disk_total,
                mem_used_bytes=raw.mem_used,
                mem_total_bytes=raw.mem_total,
                source=self.source,
                sampled_at=now,
                db_bytes=raw.db_bytes,
            )
            self._judge(self.reading, now)
        async_dispatcher_send(self.hass, SIGNAL_HOST.format(self.entry.entry_id))
        if self._signature() != before:
            async_dispatcher_send(self.hass, SIGNAL_STATUS_UPDATED)
        if self._on_change is not None:
            self._on_change()

    def _signature(self) -> tuple[Any, ...]:
        """What the card shows besides the numbers (they come from the sensors)."""
        return (
            self.source,
            self.unavailable,
            tuple(sorted(self.verdicts.items())),
            self.reading is None,
        )

    # -------------------------------------------------------------- judging

    def _judge(self, reading: HostReading, now: datetime) -> None:
        limits = self.limits
        verdicts: dict[str, str] = {}
        for kind, value, limit, hold in (
            (KIND_CPU, reading.cpu_pct, limits.cpu_pct, limits.cpu_for_s),
            (KIND_MEMORY, reading.mem_pct, limits.mem_pct, limits.mem_for_s),
        ):
            if host_pct(value) < limit:
                self._over.pop(kind, None)
                verdicts[kind] = VERDICT_OK
                continue
            since = self._over.setdefault(kind, now)
            held = (now - since).total_seconds() >= hold
            verdicts[kind] = VERDICT_PROBLEM if held else VERDICT_OVER
        full = host_pct(reading.disk_pct) >= limits.disk_pct or (
            limits.disk_free_min_bytes > 0
            and reading.disk_free_bytes < limits.disk_free_min_bytes
        )
        verdicts[KIND_DISK] = VERDICT_PROBLEM if full else VERDICT_OK
        if full:
            self._over.setdefault(KIND_DISK, now)
        else:
            self._over.pop(KIND_DISK, None)
        if limits.db_max_bytes is not None and reading.db_bytes is not None:
            big = reading.db_bytes > limits.db_max_bytes
            verdicts[KIND_DATABASE] = VERDICT_PROBLEM if big else VERDICT_OK
            if big:
                self._over.setdefault(KIND_DATABASE, now)
            else:
                self._over.pop(KIND_DATABASE, None)
        else:
            self._over.pop(KIND_DATABASE, None)
        self.verdicts = verdicts

    @property
    def status(self) -> str:
        """The check's status: ok, problem, unknown (can't read), paused."""
        if not self.enabled:
            return STATUS_PAUSED
        if self.unavailable or self.reading is None:
            return STATUS_UNKNOWN
        if VERDICT_PROBLEM in self.verdicts.values():
            return STATUS_PROBLEM
        return STATUS_OK

    def fresh_reading(self, now: datetime) -> HostReading | None:
        """The reading to send now (taken at most 10 minutes before, never after)."""
        reading = self.reading
        if reading is None or self.unavailable:
            return None
        age = (now - reading.sampled_at).total_seconds()
        if age < 0 or age > HOST_SENDER_MAX_AGE_SECONDS:
            return None
        return reading

    # ------------------------------------------------------------- the check

    def summary(self, lang: str) -> str:
        """The verdict in a few plain words ("Disk 92 % full · 2.4 GB free")."""
        status = self.status
        if status == STATUS_PAUSED:
            return describe.text(lang, "host_paused")
        if self.unavailable == UNAVAILABLE_PERMISSION:
            return describe.text(lang, "host_permission")
        if self.unavailable:
            return describe.text(lang, "host_error")
        if self.reading is None:
            return describe.text(lang, "host_first")
        reading = self.reading
        limits = self.limits
        parts: list[str] = []
        for kind in KINDS:
            if self.verdicts.get(kind) != VERDICT_PROBLEM:
                continue
            if kind == KIND_DISK:
                # 0.7 QA: the limit it crossed, then the free space (never
                # "65 % full · 153 GB free" as if that were the problem).
                over = host_pct(reading.disk_pct) >= limits.disk_pct
                parts.append(
                    describe.text(
                        lang,
                        "host_disk_full" if over else "host_disk_low",
                        pct=pct_text(reading.disk_pct),
                        limit=pct_text(limits.disk_pct),
                        min=gb_text(limits.disk_free_min_bytes, lang),
                        free=gb_text(reading.disk_free_bytes, lang),
                    )
                )
            elif kind == KIND_DATABASE:
                parts.append(
                    describe.text(
                        lang,
                        "host_db_big",
                        size=gb_text(reading.db_bytes or 0, lang),
                        limit=gb_text(limits.db_max_bytes or 0, lang),
                    )
                )
            else:
                cpu = kind == KIND_CPU
                hold = minutes_text(limits.cpu_for_s if cpu else limits.mem_for_s)
                parts.append(
                    describe.text(
                        lang,
                        ("host_cpu_high" if cpu else "host_mem_high")
                        + ("_for" if hold else ""),
                        pct=pct_text(limits.cpu_pct if cpu else limits.mem_pct),
                        time=hold,
                    )
                )
        if parts:
            return " · ".join(parts)
        return describe.text(
            lang, "host_ok_db" if KIND_DATABASE in self.verdicts else "host_ok"
        )

    def check(self, lang: str) -> Check | None:
        """The ``host_resources`` check now (None: no source on this install).

        Items (problems first) are named in Home Assistant's language; their
        state is the reading ("92 %"); private mode leaves both out (the
        builder) and WatchFor names them by kind.
        """
        if not self.available:
            return None
        status = self.status
        name = describe.text(lang, "host_check_name")
        base = Check(
            key=HOST_CHECK_KEY,
            group=GROUP_SYSTEM,
            name=name,
            status=status,
            origin=ORIGIN_PRESET,
            summary=self.summary(lang),
            severity="warning",
        )
        if status == STATUS_UNKNOWN:
            # Read once a minute: not read yet, or not this time.
            return replace(
                base,
                pending="sensors_unavailable" if self.unavailable else "first_check",
            )
        if status not in (STATUS_OK, STATUS_PROBLEM):
            return base
        reading = self.reading
        assert reading is not None
        values = {
            KIND_CPU: pct_text(reading.cpu_pct),
            KIND_MEMORY: pct_text(reading.mem_pct),
            KIND_DISK: pct_text(reading.disk_pct),
            KIND_DATABASE: gb_text(reading.db_bytes or 0, lang),
        }
        items = [
            Item(
                ok=self.verdicts[kind] != VERDICT_PROBLEM,
                name=describe.text(lang, f"host_item_{kind}"),
                kind=kind,
                state=values[kind],
                since=self._over.get(kind)
                if self.verdicts[kind] == VERDICT_PROBLEM
                else None,
            )
            for kind in KINDS
            if kind in self.verdicts
        ]
        items.sort(key=lambda i: i.ok)
        problems = sum(1 for i in items if not i.ok)
        return replace(
            base,
            counts=(problems, len(items) - problems),
            items=tuple(items),
            fix_url=FIX_URL if problems else "",
        )

    # --------------------------------------------------------------- the card

    def card(self) -> dict[str, Any]:
        """What the dashboard's Host tile and dialog need (no secrets, no names)."""
        limits = self.limits
        reading = self.reading
        result: dict[str, Any] = {
            "source": self.source or None,
            "unavailable": self.unavailable or None,
            "enabled": self.enabled,
            "status": self.status if self.available else None,
            "installation": self.installation or None,
            # Settings › System › Hardware: Home Assistant OS only.
            "hardware_page": HARDWARE_PAGE if self.installation == INSTALL_OS else None,
            "limits": {
                "cpu_pct": limits.cpu_pct,
                "cpu_for_s": limits.cpu_for_s,
                "mem_pct": limits.mem_pct,
                "mem_for_s": limits.mem_for_s,
                "disk_pct": limits.disk_pct,
                "disk_free_min_bytes": limits.disk_free_min_bytes,
                "db_max_bytes": limits.db_max_bytes,
            },
            "verdicts": dict(self.verdicts),
            "over_since": {k: v.isoformat() for k, v in self._over.items()},
            "reading": None,
        }
        if reading is not None:
            result["reading"] = {
                "cpu_pct": round(reading.cpu_pct, 1),
                "mem_pct": round(reading.mem_pct, 1),
                "disk_pct": round(reading.disk_pct, 1),
                "disk_free_bytes": reading.disk_free_bytes,
                "disk_total_bytes": reading.disk_total_bytes,
                "mem_used_bytes": reading.mem_used_bytes,
                "mem_total_bytes": reading.mem_total_bytes,
                "db_bytes": reading.db_bytes,
                "sampled_at": reading.sampled_at.isoformat(),
            }
        return result

    def settings(self) -> dict[str, Any]:
        """The Settings dialog's Host section: the limits as people set them."""
        limits = self.limits
        return {
            "enabled": self.enabled,
            "available": self.available,
            "unavailable": self.unavailable or None,
            "cpu_pct": round(limits.cpu_pct),
            "cpu_for_min": round(limits.cpu_for_s / 60),
            "mem_pct": round(limits.mem_pct),
            "mem_for_min": round(limits.mem_for_s / 60),
            "disk_pct": round(limits.disk_pct),
            "disk_free_min_gb": round(limits.disk_free_min_bytes / GIB),
            "db_max_gb": round(limits.db_max_bytes / GIB)
            if limits.db_max_bytes
            else None,
            "db_bytes": self.reading.db_bytes if self.reading else None,
        }
