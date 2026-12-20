"""Every ``watchfor/*`` answer the test suite produces, held to the card's contract.

Imported by conftest.py. While a test runs, each ``watchfor/*`` command the
integration registers answers through a connection that checks the result
(and every ``subscribe_status`` event) against frontend/contract/ws-contract.json;
a test whose answers don't fit fails at teardown, naming the field.

The fields seen are gathered over the whole run (from the xdist workers too).
When the whole suite ran (no ``-k``/``-m``, no single files), every field of
the contract must have been seen in an answer or in a real fixture, except the
ones its ``$rare`` lists with a reason (and those must still be unseen), so the
contract never keeps a field the integration no longer sends.
"""

from __future__ import annotations

from collections.abc import Callable, Generator
from pathlib import Path
import sys
from typing import Any
from unittest.mock import patch

from homeassistant.components import websocket_api
import pytest

from .ws_contract import ROOT, Contract, load, real_fixtures, validate, validate_type

_CONTRACT: Contract | None = None
_SEEN: set[str] = set()
_PROBLEMS: list[str] = []
TESTS_DIR = ROOT / "tests"


def contract() -> Contract:
    """The contract, read once per process."""
    global _CONTRACT  # noqa: PLW0603
    if _CONTRACT is None:
        _CONTRACT = load()
    return _CONTRACT


class _Checked:
    """An ActiveConnection whose answers to one command are checked."""

    def __init__(self, real: Any, command: str) -> None:
        self._real = real
        self._command = command

    def __getattr__(self, name: str) -> Any:
        return getattr(self._real, name)

    def _check(self, value: Any) -> None:
        if self._command not in contract().commands:
            _PROBLEMS.append(f"{self._command}: not in the contract")
            return
        result = validate(contract(), self._command, value, self._command)
        _SEEN.update(result.seen)
        _PROBLEMS.extend(result.errors)

    def send_result(self, msg_id: int, result: Any = None) -> None:
        if self._command != "watchfor/subscribe_status":
            self._check(result)
        self._real.send_result(msg_id, result)

    def send_message(self, message: Any) -> None:
        if isinstance(message, dict) and message.get("type") == "event":
            self._check(message.get("event"))
        self._real.send_message(message)


# The builders behind the answers, checked whenever they return (tests call many
# of them directly): module, function (Class.method), the contract's type, and
# whether the dict is only a part of that type (its fields may be left out).
BUILDERS: tuple[tuple[str, str, str, bool], ...] = (
    ("websocket", "build_payload", "#StatusPayload", False),
    ("websocket", "build_entry_payload", "#Entry", False),
    ("settings", "settings_payload", "#Settings", False),
    ("history", "async_get_history", "#HistoryPayload", False),
    ("history", "async_watch_incidents", "#WatchIncidents", False),
    ("history", "recent_incidents", "#RecentIncident[]", False),
    ("history", "build_bars", "#HistoryBar[]", False),
    ("latest", "async_get_latest", "#LatestPayload", False),
    ("server_charts", "async_get_server_charts", "#ServerCharts", False),
    ("silenced", "silenced_payload", "#Silenced", False),
    ("report", "card_items", "#WatchItem[]", False),
    ("extras", "upcoming_maintenance", "#Maintenance[]", False),
    ("other_homes", "other_homes_line", "#OtherHomes|null", False),
    ("watches", "DeviceHealthEvaluator.battery_rows", "#Battery[]", False),
    ("sensors", "Candidate.as_dict", "#Candidate", False),
    ("home", "HomeChannel.facts", "#Home|null", False),
    ("host", "HostMonitor.card", "#HaHost", True),
    ("host", "HostMonitor.settings", "#HostSettings", False),
    ("z2m", "Z2mAvailability.facts", "#Z2m|null", False),
    ("extras", "DashboardExtras.last_resolved", "#LastResolved|null", False),
    ("heartbeats", "HeartbeatManager.long_offline", "#LongOffline[]", False),
    ("heartbeats", "HeartbeatManager.watches_payload", "#Watch[]", True),
    ("heartbeats", "HeartbeatManager._scope_facts", "#Watch", True),
    ("heartbeats", "HeartbeatManager._ping_facts", "#Watch", True),
    ("heartbeats", "HeartbeatManager._pending_facts", "#Watch", True),
    ("heartbeats", "HeartbeatManager._back_facts", "#Watch", True),
    ("heartbeats", "HeartbeatManager._zigbee_facts", "#Watch", True),
    ("heartbeats", "HeartbeatManager._backup_facts", "#Watch", True),
    ("gone", "GoneSensors.facts", "#Watch", True),
    ("cant_check", "cant_check_facts", "#Watch", True),
)
_TOOL = 4
_WATCHED: dict[Any, tuple[str, str, bool]] = {}


def _code_of(module: str, name: str) -> Any:
    import importlib  # noqa: PLC0415

    obj: Any = importlib.import_module(f"custom_components.watchfor.{module}")
    for part in name.split("."):
        obj = getattr(obj, part)
    obj = getattr(obj, "fget", obj)  # a property
    obj = getattr(obj, "__func__", obj)  # a class/static method
    return obj.__code__


def _returned(code: Any, _offset: int, value: Any) -> Any:
    where, expr, partial = _WATCHED[code]
    result = validate_type(contract(), expr, value, partial=partial)
    _SEEN.update(result.seen)
    _PROBLEMS.extend(f"{where}: {e}" for e in result.errors)
    return None


def _watch_builders() -> None:
    """Check what the builders return (sys.monitoring: only these functions)."""
    if _WATCHED:
        return
    monitoring = sys.monitoring
    if monitoring.get_tool(_TOOL) is None:
        monitoring.use_tool_id(_TOOL, "watchfor-ws-contract")
    monitoring.register_callback(_TOOL, monitoring.events.PY_RETURN, _returned)
    for module, name, expr, partial in BUILDERS:
        code = _code_of(module, name)
        _WATCHED[code] = (f"{module}.{name}", expr, partial)
        monitoring.set_local_events(_TOOL, code, monitoring.events.PY_RETURN)


def _wrapped(handler: Callable[..., Any]) -> Callable[..., Any]:
    command = handler._ws_command  # type: ignore[attr-defined]

    def checked(hass: Any, connection: Any, msg: dict[str, Any]) -> Any:
        return handler(hass, _Checked(connection, command), msg)

    checked._ws_command = command  # type: ignore[attr-defined]
    checked._ws_schema = handler._ws_schema  # type: ignore[attr-defined]
    return checked


@pytest.fixture(autouse=True)
def ws_contract_checked() -> Generator[None]:
    """Check every watchfor/* answer of this test against the contract."""
    register = websocket_api.async_register_command

    def checked_register(hass: Any, command_or_handler: Any, *args: Any) -> None:
        command = getattr(command_or_handler, "_ws_command", None)
        if not args and isinstance(command, str) and command.startswith("watchfor/"):
            command_or_handler = _wrapped(command_or_handler)
        register(hass, command_or_handler, *args)

    _watch_builders()
    _PROBLEMS.clear()
    with patch.object(websocket_api, "async_register_command", checked_register):
        yield
    problems = list(dict.fromkeys(_PROBLEMS))
    _PROBLEMS.clear()
    assert not problems, (
        "websocket answers that break the card's contract:\n" + "\n".join(problems[:30])
    )


def _whole_suite(config: pytest.Config) -> bool:
    if config.option.keyword or config.option.markexpr or config.option.deselect:
        return False
    args = [Path(a.split("::")[0]).resolve() for a in config.args]
    return all(a in (ROOT, TESTS_DIR) for a in args)


def pytest_sessionfinish(session: pytest.Session, exitstatus: int) -> None:
    """Workers hand their fields over; the controller checks every field was seen."""
    config = session.config
    if hasattr(config, "workerinput"):
        config.workeroutput["ws_contract_seen"] = sorted(_SEEN)  # type: ignore[attr-defined]
        return
    if exitstatus not in (0, 1) or not _whole_suite(config):
        return
    c = contract()
    seen = set(_SEEN)
    for _name, fixture in real_fixtures():
        command = str(fixture["request"]["type"])
        body = fixture.get("result", fixture.get("event"))
        if "error" not in fixture and command in c.commands:
            seen |= validate(c, command, body).seen
    fields = c.fields()
    unseen = sorted(k for k, rare in fields.items() if k not in seen and not rare)
    stale = sorted(k for k, rare in fields.items() if rare and k in seen)
    if unseen or stale:
        reporter = config.pluginmanager.get_plugin("terminalreporter")
        lines = [
            *(f"never sent by any test or fixture: {k}" for k in unseen),
            *(f"listed in $rare but sent now (take it out): {k}" for k in stale),
        ]
        if reporter is not None:
            reporter.write_sep("=", "websocket contract: fields")
            for line in lines:
                reporter.write_line(line)
        session.exitstatus = pytest.ExitCode.TESTS_FAILED


@pytest.hookimpl(optionalhook=True)
def pytest_testnodedown(node: Any, error: Any) -> None:
    """A worker's fields (xdist)."""
    _SEEN.update(getattr(node, "workeroutput", {}).get("ws_contract_seen", []))
