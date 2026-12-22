"""0.7.4: Matter and Thread in Device health (matter.py).

The registry entries are shaped as Home Assistant 2026.12's Matter
integration makes them (see tests/fixtures/matter/): a node's device with
its primary entity, Matter's disabled diagnostic sensors ("thread_channel",
"thread_routing_role", "thread_network_name" on a Thread device, "wifi_rssi"
on a Wi-Fi one), child devices for a node's endpoints, a bridge's devices
via the bridge. While Matter can't reach its server its enabled entities are
restored "unavailable" (restored: true).

Thread is only tested here: there is no Thread hardware in this project's
QA (the real-HA rig's "Thread" devices are matter.js devices over IP that
report the Thread diagnostics cluster).
"""

from __future__ import annotations

import asyncio
from collections.abc import Generator
from dataclasses import dataclass, field
from datetime import datetime, timedelta
import json
import os
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, patch

from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers import (
    device_registry as dr,
    entity_registry as er,
    issue_registry as ir,
)
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.watchfor import describe
from custom_components.watchfor.addons import AddonWatch
from custom_components.watchfor.const import CONF_UNAVAILABLE_MINUTES, DOMAIN
from custom_components.watchfor.matter import (
    GROUP_NETWORK,
    GROUP_THREAD,
    MatterGroup,
    count_nodes,
    device_label,
    matter_group,
    matter_networks,
    network_of,
    root_device,
)
from custom_components.watchfor.report import card_items
from custom_components.watchfor.watches import DeviceHealthEvaluator, memory_key

from .conftest import (
    NOW,
    MockClient,
    entry_options,
    make_config_entry,
    setup_entry,
)
from .test_home import home_ping, last_report, settle  # noqa: F401
from .test_v061_review import DEVICE_OPTIONS
from .test_v072_system_health import _app, supervised  # noqa: F401

FIXTURES = Path(__file__).parent / "fixtures" / "matter"
THREAD = ("thread_channel", "thread_routing_role", "thread_network_name")
CHILD_NAMES = ("Left", "Right", "Middle", "Top", "Bottom")


@dataclass
class Rig:
    """A Matter config entry and its nodes, as Home Assistant registers them."""

    hass: HomeAssistant
    entry: MockConfigEntry
    # Node name → (device id, primary entity id); child devices' entities too.
    nodes: dict[str, tuple[str, str]] = field(default_factory=dict)
    children: dict[str, list[tuple[str, str]]] = field(default_factory=dict)
    count: int = 0

    def node(
        self,
        name: str,
        network: str | None = None,
        *,
        children: int = 0,
        via: str | None = None,
        domain: str = "light",
    ) -> str:
        """A node: its device, its primary entity, its network's diagnostics."""
        devices = dr.async_get(self.hass)
        entities = er.async_get(self.hass)
        self.count += 1
        node_id = f"{self.count:016X}"
        device = devices.async_get_or_create(
            config_entry_id=self.entry.entry_id,
            identifiers={
                ("matter", f"deviceid_CAFE0000CAFE0000-{node_id}-MatterNodeDevice")
            },
            name=name,
            manufacturer="Matter.js",
            model="Virtual",
            via_device_id=self.nodes[via][0] if via else None,
        )
        unique = f"CAFE0000CAFE0000-{node_id}-MatterNodeDevice"
        primary = entities.async_get_or_create(
            domain,
            "matter",
            f"{unique}-1-MatterLight-6-0",
            device_id=device.id,
            config_entry=self.entry,
        ).entity_id
        for key in (
            THREAD
            if network == "thread"
            else ("wifi_rssi",)
            if network == "wifi"
            else ()
        ):
            entities.async_get_or_create(
                "sensor",
                "matter",
                f"{unique}-0-{key}",
                device_id=device.id,
                config_entry=self.entry,
                translation_key=key,
                entity_category=EntityCategory.DIAGNOSTIC,
                disabled_by=er.RegistryEntryDisabler.INTEGRATION,
            )
        self.nodes[name] = (device.id, primary)
        for n in range(children):
            child = devices.async_get_or_create_child(
                config_entry_id=self.entry.entry_id,
                identifiers={("matter", f"{unique}-endpoint-{n + 2}")},
                # As Home Assistant names a node's endpoints (the rig's
                # power strip: "Left", "Right").
                name=CHILD_NAMES[n],
                parent_device_id=device.id,
            )
            outlet = entities.async_get_or_create(
                "switch",
                "matter",
                f"{unique}-{n + 2}-MatterPlug-6-0",
                device_id=child.id,
                config_entry=self.entry,
            ).entity_id
            self.children.setdefault(name, []).append((child.id, outlet))
        return device.id

    def entity_ids(self, *names: str) -> list[str]:
        """The enabled entities of these nodes (and their child devices)."""
        picked = names or tuple(self.nodes)
        return [self.nodes[n][1] for n in picked] + [
            e for n in picked for _, e in self.children.get(n, [])
        ]

    def set(self, state: str, *names: str, restored: bool = False) -> None:
        attrs = {"restored": True} if restored else {}
        for entity_id in self.entity_ids(*names):
            self.hass.states.async_set(entity_id, state, attrs)


@pytest.fixture
def rig(hass: HomeAssistant) -> Generator[Rig]:
    """A Matter entry that runs (its server up)."""
    entry = MockConfigEntry(domain="matter", title="Matter")
    entry.add_to_hass(hass)
    entry.mock_state(hass, ConfigEntryState.LOADED)
    yield Rig(hass, entry)
    entry.mock_state(hass, ConfigEntryState.NOT_LOADED)


def _health(hass: HomeAssistant, **options: Any) -> DeviceHealthEvaluator:
    return DeviceHealthEvaluator(
        hass, "device_health", "Device health", {"unavailable_minutes": 15, **options}
    )


def _down(
    rig: Rig, evaluator: DeviceHealthEvaluator, freezer: FrozenDateTimeFactory
) -> datetime:
    """Matter ran (seen once), then its server went away: SETUP_RETRY, restored."""
    freezer.move_to(NOW)
    rig.set("on")
    evaluator.evaluate(NOW)
    rig.entry.mock_state(
        rig.hass, ConfigEntryState.SETUP_RETRY, "Failed to connect to matter server"
    )
    rig.set("unavailable", restored=True)
    went = NOW + timedelta(minutes=1)
    evaluator.evaluate(went)
    return went


# ------------------------------------------------------------- the registry


async def test_the_recorded_registry_says_the_networks(hass: HomeAssistant) -> None:
    """What a real Home Assistant registered for the rig's matter.js devices.

    Matter's own Thread and Wi-Fi sensors (disabled by Matter, diagnostic:
    only in the registry) say each device's network; a child device and a
    bridged one say none of their own (they inherit theirs).
    """
    recorded = json.loads((FIXTURES / "registry.json").read_text())
    for entity in recorded["entities"]:
        if entity["translation_key"] in (*THREAD, "wifi_rssi"):
            assert entity["disabled_by"] == "integration"
            assert entity["entity_category"] == "diagnostic"
    entry = MockConfigEntry(domain="matter")
    entry.add_to_hass(hass)
    devices = dr.async_get(hass)
    ids: dict[str, str] = {}
    names: dict[str, str] = {}
    # Parents and bridges first.
    for device in sorted(
        recorded["devices"],
        key=lambda d: bool(d["parent_device_id"] or d["via_device_id"]),
    ):
        if device["parent_device_id"]:
            made = devices.async_get_or_create_child(
                config_entry_id=entry.entry_id,
                identifiers={("matter", device["id"])},
                name=device["name"],
                parent_device_id=ids[device["parent_device_id"]],
            )
        else:
            made = devices.async_get_or_create(
                config_entry_id=entry.entry_id,
                identifiers={("matter", device["id"])},
                name=device["name"],
                model=device["model"],
                via_device_id=(
                    ids[device["via_device_id"]] if device["via_device_id"] else None
                ),
            )
        ids[device["id"]] = made.id
        names[made.id] = device["name"]
    entities = er.async_get(hass)
    for entity in recorded["entities"]:
        entities.async_get_or_create(
            entity["domain"],
            "matter",
            entity["entity_id"],
            device_id=ids[entity["device_id"]],
            config_entry=entry,
            translation_key=entity["translation_key"],
            entity_category=EntityCategory(entity["entity_category"])
            if entity["entity_category"]
            else None,
            disabled_by=er.RegistryEntryDisabler(entity["disabled_by"])
            if entity["disabled_by"]
            else None,
        )
    networks = matter_networks(hass)
    assert {names[d]: n for d, n in networks.items()} == {
        "Hall light": "thread",
        "Desk plug": "thread",
        "Front door sensor": "thread",
        "Kettle plug": "wifi",
    }
    by_name = {v: k for k, v in names.items()}
    assert network_of(devices, networks, by_name["Left"]) == ""
    assert device_label(devices, by_name["Left"]) == "Power strip Left"
    assert count_nodes(devices, [by_name["Left"], by_name["Right"]]) == 1
    assert network_of(devices, networks, by_name["Garden light"]) == ""


async def test_networks_from_the_registry(hass: HomeAssistant, rig: Rig) -> None:
    """Thread and Wi-Fi from Matter's sensors; a child and a bridged device inherit."""
    thread = rig.node("Thread lamp", "thread", children=2)
    wifi = rig.node("Wi-Fi plug", "wifi")
    bridge = rig.node("Bridge", "wifi")
    bridged = rig.node("Bridged lamp", via="Bridge")
    plain = rig.node("Ethernet lamp")
    # Another integration's "thread_status" (HomeKit) is no Matter marker.
    other = MockConfigEntry(domain="homekit_controller")
    other.add_to_hass(hass)
    accessory = dr.async_get(hass).async_get_or_create(
        config_entry_id=other.entry_id, identifiers={("homekit_controller", "x")}
    )
    er.async_get(hass).async_get_or_create(
        "sensor",
        "homekit_controller",
        "x-thread",
        device_id=accessory.id,
        config_entry=other,
        translation_key="thread_status",
    )
    networks = matter_networks(hass)
    assert networks == {thread: "thread", wifi: "wifi", bridge: "wifi"}
    devices = dr.async_get(hass)
    child, _ = rig.children["Thread lamp"][0]
    assert network_of(devices, networks, child) == "thread"
    assert network_of(devices, networks, bridged) == "wifi"
    assert network_of(devices, networks, plain) == ""
    assert network_of(devices, networks, "gone") == ""
    assert root_device(devices, child) == thread
    assert root_device(devices, thread) == thread
    assert count_nodes(devices, [thread, child, wifi]) == 2


async def test_a_device_with_both_markers_is_on_thread(
    hass: HomeAssistant, rig: Rig
) -> None:
    """Never both, but Thread wins (its sensors name the network it routes on)."""
    device = rig.node("Odd", "wifi")
    er.async_get(hass).async_get_or_create(
        "sensor",
        "matter",
        "odd-thread",
        device_id=device,
        config_entry=rig.entry,
        translation_key="thread_channel",
    )
    assert matter_networks(hass) == {device: "thread"}


def _group(offline: dict[str, str], online: dict[str, str]) -> MatterGroup | None:
    """matter_group over plain names: name → network."""
    nets = {**offline, **online}
    return matter_group(
        [(NOW + timedelta(minutes=n), d) for n, d in enumerate(offline)],
        list(nets),
        nets.__getitem__,
        lambda d: d.split("/")[0],
    )


def test_the_grouping_rules() -> None:
    """At least 3 nodes, 80 %; Thread only while Wi-Fi mostly works."""
    t = {f"t{n}": "thread" for n in range(5)}
    w = {f"w{n}": "wifi" for n in range(3)}
    # 4 of 5 Thread nodes, Wi-Fi fine: Thread.
    group = _group({k: t[k] for k in list(t)[:4]}, {"t4": "thread", **w})
    assert group is not None
    assert (group.kind, group.count, group.since) == (GROUP_THREAD, 4, NOW)
    assert group.device_ids == ("t0", "t1", "t2", "t3")
    # 3 of 5: not 80 %.
    assert (
        _group({k: t[k] for k in list(t)[:3]}, {"t3": "thread", "t4": "thread", **w})
        is None
    )
    # Thread and Wi-Fi alike: every network.
    group = _group({**t, **w}, {})
    assert group is not None
    assert (group.kind, group.count) == (GROUP_NETWORK, 8)
    # Only 2 Thread nodes (all of them), nothing else: too few to say.
    assert _group({"t0": "thread", "t1": "thread"}, {}) is None
    # No marker at all, all offline: every network (it never says Thread).
    group = _group({"a": "", "b": "", "c": ""}, {})
    assert group is not None
    assert group.kind == GROUP_NETWORK
    # Thread all offline, no Wi-Fi, the unmarked ones fine: Thread.
    group = _group({"t0": "thread", "t1": "thread", "t2": "thread"}, {"a": ""})
    assert group is not None
    assert group.kind == GROUP_THREAD
    # Nothing offline.
    assert _group({}, {**t}) is None


def test_a_node_counts_once_with_its_child_devices() -> None:
    """A strip's outlets are one node: 3 nodes offline, not 7."""
    offline = {
        "strip": "thread",
        "strip/1": "thread",
        "strip/2": "thread",
        "strip/3": "thread",
        "s2": "thread",
        "s3": "thread",
    }
    nets = {**offline, "w": "wifi"}
    group = matter_group(
        [(NOW, d) for d in offline],
        list(nets),
        nets.__getitem__,
        lambda d: d.split("/")[0],
    )
    assert group is not None
    assert (group.kind, group.count, len(group.device_ids)) == (GROUP_THREAD, 3, 6)
    # A node whose outlets are online counts as online.
    group = matter_group(
        [(NOW, "s2"), (NOW, "s3")],
        list(nets),
        nets.__getitem__,
        lambda d: d.split("/")[0],
    )
    assert group is None


async def test_a_child_device_is_named_with_its_device(
    hass: HomeAssistant, rig: Rig, freezer: FrozenDateTimeFactory
) -> None:
    """ "Power strip Left", never a bare "Left"; a name the user gave as it is."""
    rig.node("Power strip", children=2)
    rig.node("Lamp")
    devices = dr.async_get(hass)
    (left, _), (right, _) = rig.children["Power strip"]
    assert device_label(devices, left) == "Power strip Left"
    devices.async_update_child_device(right, name_by_user="Kettle")
    assert device_label(devices, right) == "Kettle"
    assert device_label(devices, rig.nodes["Lamp"][0]) == "Lamp"
    assert device_label(devices, "gone") is None
    # Already named after its device: as it is.
    strip = rig.nodes["Power strip"][0]
    child = devices.async_get_or_create_child(
        config_entry_id=rig.entry.entry_id,
        identifiers={("matter", "strip-3")},
        name="Power strip USB",
        parent_device_id=strip,
    )
    assert device_label(devices, child.id) == "Power strip USB"
    # In Device health's lines.
    evaluator = _health(hass)
    result = await _offline_for(rig, evaluator, freezer, ["Power strip"])
    assert "Power strip Left: offline" in result.reason


# ------------------------------------------------- A1: the server is away


async def test_matter_server_away_is_an_outage(
    hass: HomeAssistant, rig: Rig, freezer: FrozenDateTimeFactory
) -> None:
    """Its line says to check the Matter Server, never "moved them?"; nodes counted."""
    rig.node("Kitchen light", "thread")
    rig.node("Desk lamp", "wifi")
    rig.node("Power strip", "thread", children=3)
    evaluator = _health(hass)
    went = _down(rig, evaluator, freezer)
    # Within the "gone after" time: a retry is no news.
    assert evaluator.evaluate(went + timedelta(minutes=14)).ok is True
    result = evaluator.evaluate(went + timedelta(minutes=15))
    assert result.ok is False
    since = describe.format_time(went, went + timedelta(minutes=15))
    assert result.reason == (
        f"matter offline since {since} (3 devices can't report) — check that the "
        "Matter Server app or server is running"
    )
    assert "Moved them" not in result.reason
    assert result.problems == 3
    (row,) = [c for c in card_items(result.items) if c["kind"] == "integration"]
    assert row["entry_state"] == "matter_down"
    assert row["value"] == 3
    assert row["detail"] == "Failed to connect to matter server"
    # The strip's outlets are its node: the issue counts 3, and every device
    # is left out by "Stop watching".
    (stuck,) = evaluator.stuck.values()
    assert (stuck.count, len(stuck.device_ids)) == (3, 6)


async def test_matter_app_running_again_says_home_assistant_retries(
    hass: HomeAssistant, rig: Rig, freezer: FrozenDateTimeFactory
) -> None:
    """The Matter Server app runs again, the entry still waits: within 10 min."""
    rig.node("Kitchen light", "thread")
    evaluator = _health(hass)
    asked: list[str] = []
    running: dict[str, bool | None] = {"core_matter_server": None}

    def app_running(slug: str, _now: datetime) -> bool | None:
        asked.append(slug)
        return running[slug]

    evaluator.app_running = app_running
    went = _down(rig, evaluator, freezer)
    at = went + timedelta(minutes=20)
    assert "check that the Matter Server app" in evaluator.evaluate(at).reason
    running["core_matter_server"] = True
    result = evaluator.evaluate(at + timedelta(minutes=1))
    assert result.reason.endswith(
        "(1 device can't report) — the Matter Server app runs again; Home "
        "Assistant retries within 10 min, or reload matter in Settings › "
        "Devices & services"
    )
    (row,) = [c for c in card_items(result.items) if c["kind"] == "integration"]
    assert row["entry_state"] == "matter_back"
    assert set(asked) == {"core_matter_server"}
    # Stopped again: back to "check".
    running["core_matter_server"] = False
    assert "check that" in evaluator.evaluate(at + timedelta(minutes=2)).reason


async def test_z_wave_js_app_running_again(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """Z-Wave JS the same, and the stick named in case it is the stick."""
    zwave = MockConfigEntry(domain="zwave_js", title="Z-Wave JS")
    zwave.add_to_hass(hass)
    zwave.mock_state(hass, ConfigEntryState.LOADED)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=zwave.entry_id, identifiers={("zwave_js", "lock")}, name="Lock"
    )
    lock = (
        er.async_get(hass)
        .async_get_or_create(
            "lock", "zwave_js", "front", device_id=device.id, config_entry=zwave
        )
        .entity_id
    )
    evaluator = _health(hass)
    evaluator.app_running = lambda slug, _now: slug == "core_zwave_js"
    freezer.move_to(NOW)
    hass.states.async_set(lock, "locked")
    evaluator.evaluate(NOW)
    zwave.mock_state(hass, ConfigEntryState.SETUP_RETRY)
    hass.states.async_set(lock, "unavailable", {"restored": True})
    evaluator.evaluate(NOW + timedelta(minutes=1))
    result = evaluator.evaluate(NOW + timedelta(minutes=17))
    assert result.reason.endswith(
        "(1 device can't report) — the Z-Wave JS app runs again; Home Assistant "
        "retries within 10 min (if it still can't, check the Z-Wave stick), or "
        "reload zwave_js in Settings › Devices & services"
    )
    (row,) = [c for c in card_items(result.items) if c["kind"] == "integration"]
    assert row["entry_state"] == "zwave_back"
    zwave.mock_state(hass, ConfigEntryState.NOT_LOADED)


async def test_matter_outage_end_to_end(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    hass_storage: dict[str, Any],
    rig: Rig,
) -> None:
    """WatchFor's Devices offline check, and the Repairs issue: an outage to fix."""
    rig.node("Kitchen light", "thread")
    rig.node("Desk lamp", "wifi")
    rig.entry.mock_state(
        hass, ConfigEntryState.SETUP_RETRY, "Failed to connect to matter server"
    )
    rig.set("unavailable", restored=True)
    entry = make_config_entry(
        options=entry_options(**DEVICE_OPTIONS, **{CONF_UNAVAILABLE_MINUTES: 5})
    )
    key = memory_key(entry.entry_id, "device_health")
    hass_storage[key] = {
        "version": 1,
        "key": key,
        "data": {
            "loaded": {
                rig.entry.entry_id: (dt_util.utcnow() - timedelta(days=1)).isoformat()
            }
        },
    }
    await setup_entry(hass, entry)
    for _ in range(7):
        await settle(hass, freezer, 60)
    checks = {c["key"]: c for c in last_report(home_ping)["checks"]}
    offline = checks["devices_offline"]
    assert offline["status"] == "problem"
    assert offline["summary"].startswith("matter offline since ")
    assert offline["summary"].endswith(
        "(2 devices can't report) — check that the Matter Server app or server is "
        "running"
    )
    (issue,) = [i for (d, _), i in ir.async_get(hass).issues.items() if d == DOMAIN]
    assert issue.translation_key == "matter_down"
    assert issue.translation_placeholders is not None
    assert issue.translation_placeholders["devices"] == "2 devices"


# --------------------------------------------- A2 / A2': Matter runs


async def _offline_for(
    rig: Rig,
    evaluator: DeviceHealthEvaluator,
    freezer: FrozenDateTimeFactory,
    offline: list[str],
    minutes: int = 16,
) -> Any:
    freezer.move_to(NOW)
    rig.set("on")
    evaluator.evaluate(NOW)
    rig.set("unavailable", *offline)
    return evaluator.evaluate(NOW + timedelta(minutes=minutes))


async def test_thread_devices_offline_together(
    hass: HomeAssistant, rig: Rig, freezer: FrozenDateTimeFactory
) -> None:
    """Thread nodes offline, Wi-Fi fine: one Thread line, its devices grouped."""
    for name in ("Hall", "Porch", "Garage", "Attic"):
        rig.node(name, "thread")
    rig.node("Strip", "thread", children=2)
    rig.node("Desk lamp", "wifi")
    rig.node("Ceiling", "wifi")
    evaluator = _health(hass)
    result = await _offline_for(
        rig, evaluator, freezer, ["Hall", "Porch", "Garage", "Strip"]
    )
    since = describe.format_time(NOW, NOW + timedelta(minutes=16))
    assert result.ok is False
    assert result.reason == (
        f"Thread devices offline since {since} (4 devices can't report) — check "
        "your Thread border router or Home Assistant's IPv6 network"
    )
    assert result.problems == 1
    assert evaluator.split.offline == (result.reason,)
    card = card_items(result.items)
    (summary,) = [c for c in card if c["kind"] == "integration"]
    assert (summary["name"], summary["value"], summary["hint"]) == (
        "Thread",
        4,
        "thread",
    )
    assert len([c for c in card if c.get("group") == "Thread"]) == 6
    # Never offered "stop watching Matter".
    assert evaluator.abandoned == {}
    assert evaluator.matter is not None
    assert evaluator.matter.kind == GROUP_THREAD


async def test_the_server_marks_them_offline_over_minutes(
    hass: HomeAssistant, rig: Rig, freezer: FrozenDateTimeFactory
) -> None:
    """The rig: 7 devices power-cut at once went "unavailable" from 82 s to
    279 s (each at its subscription's timeout). Once 3 are offline for the
    "gone after" time, the others offline now are in the group: one line."""
    for name in ("Strip", "Bridge", "Ceiling"):
        rig.node(name, "wifi")
    for name in ("Kettle", "Hall", "Desk", "Door"):
        rig.node(name, "thread")
    evaluator = _health(hass)
    freezer.move_to(NOW)
    rig.set("on")
    evaluator.evaluate(NOW)
    for name, seconds in (("Strip", 82), ("Bridge", 84), ("Ceiling", 88)):
        freezer.move_to(NOW + timedelta(seconds=seconds))
        rig.set("unavailable", name)
    for name, seconds in (("Kettle", 141), ("Hall", 164), ("Desk", 172)):
        freezer.move_to(NOW + timedelta(seconds=seconds))
        rig.set("unavailable", name)
    # 2 of them past the 15 minutes: said one by one (not enough to say more).
    at = NOW + timedelta(minutes=15, seconds=85)
    freezer.move_to(at)
    result = evaluator.evaluate(at)
    assert evaluator.matter is None
    assert result.reason == "Strip: offline · Bridge: offline"
    # The third: all 6 offline now, one line (the sleepy sensor still reports).
    at = NOW + timedelta(minutes=15, seconds=90)
    freezer.move_to(at)
    result = evaluator.evaluate(at)
    assert evaluator.matter is not None
    assert (evaluator.matter.kind, evaluator.matter.count) == ("matter_network", 6)
    assert result.reason.startswith("Matter devices offline since ")
    assert "(6 devices can't report)" in result.reason
    assert evaluator.matter.since == NOW + timedelta(seconds=82)
    # On the card: every one of the 6 in the group, offline since its time.
    members = [i for i in result.items if i.group]
    assert len(members) == 6
    assert all(not i.ok and i.state == "unavailable" for i in members)
    assert {i.name: i.since for i in members}["Desk"] == NOW + timedelta(seconds=172)


async def test_matter_devices_offline_on_every_network(
    hass: HomeAssistant, rig: Rig, freezer: FrozenDateTimeFactory
) -> None:
    """Thread and Wi-Fi alike while the server runs: Home Assistant's network."""
    for name in ("Hall", "Porch", "Garage"):
        rig.node(name, "thread")
    for name in ("Desk lamp", "Ceiling"):
        rig.node(name, "wifi")
    evaluator = _health(hass)
    result = await _offline_for(rig, evaluator, freezer, list(rig.nodes))
    assert result.reason.startswith("Matter devices offline since ")
    assert result.reason.endswith(
        "(5 devices can't report) — the Matter Server runs but reaches none: check "
        "Home Assistant's network (Matter needs IPv6)"
    )
    (summary,) = [c for c in card_items(result.items) if c["kind"] == "integration"]
    assert (summary["name"], summary["hint"]) == ("matter", "matter_network")


async def test_a_few_matter_devices_are_said_one_by_one(
    hass: HomeAssistant, rig: Rig, freezer: FrozenDateTimeFactory
) -> None:
    """2 of 5 Thread nodes: their own lines, as any device (and no grouping)."""
    for name in ("Hall", "Porch", "Garage", "Attic", "Den"):
        rig.node(name, "thread")
    evaluator = _health(hass)
    result = await _offline_for(rig, evaluator, freezer, ["Hall", "Porch"])
    assert result.reason == "Hall: offline · Porch: offline"
    assert evaluator.matter is None
    # Back: nothing held.
    rig.set("on")
    assert evaluator.evaluate(NOW + timedelta(minutes=17)).ok is True


async def test_matter_never_gets_the_abandoned_suggestion(
    hass: HomeAssistant, rig: Rig, freezer: FrozenDateTimeFactory
) -> None:
    """Under 3 nodes but many child devices: one by one, never "moved them?"."""
    rig.node("Strip", children=5)
    rig.node("Lamp")
    evaluator = _health(hass)
    result = await _offline_for(rig, evaluator, freezer, ["Strip"])
    assert evaluator.abandoned == {}
    assert evaluator.matter is None
    assert result.reason.startswith("Strip")
    assert "devices offline" not in result.reason


@pytest.mark.parametrize("lang", ["lt", "de", "nl", "fr", "pl", "es", "pt", "pt-BR"])
def test_matter_texts_in_every_language(lang: str) -> None:
    """Every new line exists, with its placeholders filled."""
    for key in (
        "matter_stuck",
        "matter_retrying",
        "zwave_retrying",
        "thread_devices_offline",
        "matter_network_down",
    ):
        text = describe.text(lang, key, integration="Matter", since="x", count="3")
        assert "{" not in text
        assert text != describe.text(
            "en", key, integration="Matter", since="x", count="3"
        )


def test_lithuanian_border_router_term() -> None:
    """The owner's term: "Thread maršrutizatorius (border router)"."""
    assert "Thread maršrutizatorių (border router)" in describe.text(
        "lt", "thread_devices_offline", since="nuo 14:02", count="8 prietaisai"
    )


# ------------------------------------------ the Supervisor's word on the app


async def test_server_app_state_from_the_supervisor(
    hass: HomeAssistant,
    supervised: dict[str, Any],  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """Asked in the background, at most once a minute; an old answer is no answer."""
    slug = "core_matter_server"
    supervised["addons"][slug] = _app("Matter Server", state="started")
    supervised["refresh"]()
    watch = AddonWatch(hass, {})
    freezer.move_to(NOW)
    # Not known yet; asked (its answer comes at once here).
    assert watch.server_running(slug, NOW) is None
    await hass.async_block_till_done()
    assert supervised["asked"] == [slug]
    assert watch.server_running(slug, NOW + timedelta(seconds=30)) is True
    assert supervised["asked"] == [slug]
    # A minute on: asked again; the answer of a minute ago still holds.
    supervised["fresh"][slug] = _app("Matter Server")
    freezer.move_to(NOW + timedelta(minutes=1))
    assert watch.server_running(slug, NOW + timedelta(minutes=1)) is True
    await hass.async_block_till_done()
    assert watch.server_running(slug, NOW + timedelta(minutes=1)) is False
    # No answer: not known (never "it runs").
    supervised["fresh"][slug] = RuntimeError("Supervisor busy")
    freezer.move_to(NOW + timedelta(minutes=2))
    watch.server_running(slug, NOW + timedelta(minutes=2))
    await hass.async_block_till_done()
    assert watch.server_running(slug, NOW + timedelta(minutes=2)) is None
    # Two minutes without a new answer (the Supervisor hangs): not known.
    supervised["fresh"][slug] = _app("Matter Server", state="started")
    watch.server_running(slug, NOW + timedelta(minutes=2))
    await hass.async_block_till_done()
    gate = asyncio.Event()
    supervised["gate"] = gate
    assert watch.server_running(slug, NOW + timedelta(minutes=3)) is True
    assert watch.server_running(slug, NOW + timedelta(minutes=4)) is None
    gate.set()
    await hass.async_block_till_done()


async def test_server_app_state_without_the_supervisor(hass: HomeAssistant) -> None:
    """Container or Core: never known."""
    assert AddonWatch(hass, {}).server_running("core_matter_server", NOW) is None


async def test_the_app_is_not_reported_twice(
    hass: HomeAssistant,
    supervised: dict[str, Any],  # noqa: F811
) -> None:
    """Device health tells about Matter's outage: System health leaves its app out."""
    supervised["addons"] = {
        "core_matter_server": _app("Matter Server"),
        "core_zwave_js": _app("Z-Wave JS"),
        "core_mosquitto": _app("Mosquitto broker"),
    }
    supervised["refresh"]()
    for domain in ("matter", "zwave_js"):
        MockConfigEntry(domain=domain).add_to_hass(hass)
    watch = AddonWatch(hass, {})
    watch.outage_reported = lambda domain: domain == "matter"
    now = dt_util.utcnow()
    watch.news(now, False, "en")
    watch.confirmed = {"core_zwave_js", "core_mosquitto"}
    news = watch.news(now + timedelta(minutes=30), False, "en")
    assert [i.key for i in news.items] == ["core_mosquitto", "core_zwave_js"]
    # Device health stops telling (its watch switched off): the app counts
    # from then on, 20 minutes as any app.
    watch.outage_reported = lambda _: False
    watch.confirmed |= {"core_matter_server"}
    news = watch.news(now + timedelta(minutes=31), False, "en")
    assert "core_matter_server" not in [i.key for i in news.items]
    news = watch.news(now + timedelta(minutes=51), False, "en")
    assert "core_matter_server" in [i.key for i in news.items]


async def test_device_health_says_which_outage_it_reports(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    hass_storage: dict[str, Any],
    rig: Rig,
) -> None:
    """The home's managers pass Device health's stuck integrations to the apps."""
    rig.node("Kitchen light", "thread")
    rig.entry.mock_state(hass, ConfigEntryState.SETUP_RETRY)
    rig.set("unavailable", restored=True)
    entry = make_config_entry(
        options=entry_options(**DEVICE_OPTIONS, **{CONF_UNAVAILABLE_MINUTES: 5})
    )
    key = memory_key(entry.entry_id, "device_health")
    hass_storage[key] = {
        "version": 1,
        "key": key,
        "data": {
            "loaded": {
                rig.entry.entry_id: (dt_util.utcnow() - timedelta(days=1)).isoformat()
            }
        },
    }
    await setup_entry(hass, entry)
    manager = entry.runtime_data.heartbeats
    assert manager.addons.outage_reported("matter") is False
    for _ in range(7):
        await settle(hass, freezer, 60)
    assert manager.addons.outage_reported("matter") is True
    assert manager.addons.outage_reported("zwave_js") is False


# ------------------------------------------------ the card's payloads (vitest)

CARD_FIXTURE = (
    Path(__file__).parents[1] / "frontend" / "test" / "fixtures" / "v074-matter.json"
)


def _scrubbed(value: Any, ids: dict[str, str]) -> Any:
    """Registry ids (random per run) as stable placeholders."""
    if isinstance(value, dict):
        return {k: _scrubbed(v, ids) for k, v in value.items()}
    if isinstance(value, list):
        return [_scrubbed(v, ids) for v in value]
    if isinstance(value, str) and value in ids:
        return ids[value]
    return value


async def test_the_cards_matter_payloads(
    hass: HomeAssistant, rig: Rig, freezer: FrozenDateTimeFactory
) -> None:
    """What the card gets for each Matter case, kept in frontend/test/fixtures.

    The card's tests and the harness read these (never hand-made ones). Run
    with WATCHFOR_WRITE_FIXTURES=1 to write them again.
    """
    for name in ("Hall light", "Porch light", "Garage light", "Attic light"):
        rig.node(name, "thread")
    rig.node("Power strip", "thread", children=2)
    rig.node("Desk lamp", "wifi")
    rig.node("Ceiling light", "wifi")
    ids = {rig.entry.entry_id: "matter-entry"}
    for n, (device_id, _) in enumerate(rig.nodes.values()):
        ids[device_id] = f"matter-device-{n + 1}"
    for name, children in rig.children.items():
        for n, (device_id, _) in enumerate(children):
            ids[device_id] = f"{ids[rig.nodes[name][0]]}-outlet-{n + 1}"

    def watch(evaluator: DeviceHealthEvaluator, result: Any) -> dict[str, Any]:
        return {
            "id": "device_health",
            "name": "Device health",
            "kind": "preset",
            "state": "failing",
            "reason": result.reason,
            "severity": "warning",
            "icon": "mdi:devices",
            "icon_hint": "device_health",
            "problems": result.problems,
            # In a stable order (devices come by their random registry ids).
            "items": sorted(
                card_items(result.items),
                key=lambda i: (i.get("group") or "", i["kind"], i["name"]),
            ),
        }

    found: dict[str, Any] = {}
    # Named as a real Home Assistant names it (Matter loaded: "Matter").
    named = patch(
        "custom_components.watchfor.watches.integration_name",
        lambda _hass, domain: "Matter" if domain == "matter" else domain,
    )
    named.start()
    for lang in ("en", "lt"):
        hass.config.language = lang
        # Thread devices offline together (Matter runs).
        evaluator = _health(hass)
        result = await _offline_for(
            rig,
            evaluator,
            freezer,
            ["Hall light", "Porch light", "Garage light", "Power strip"],
        )
        found[f"thread_{lang}"] = watch(evaluator, result)
        # Every Matter device offline while the server runs.
        evaluator = _health(hass)
        result = await _offline_for(rig, evaluator, freezer, list(rig.nodes))
        found[f"network_{lang}"] = watch(evaluator, result)
        # The Matter Server away; then its app running again.
        evaluator = _health(hass)
        went = _down(rig, evaluator, freezer)
        result = evaluator.evaluate(went + timedelta(minutes=16))
        found[f"matter_down_{lang}"] = watch(evaluator, result)
        evaluator.app_running = lambda _slug, _now: True
        result = evaluator.evaluate(went + timedelta(minutes=17))
        found[f"matter_back_{lang}"] = watch(evaluator, result)
        rig.entry.mock_state(hass, ConfigEntryState.LOADED)
    named.stop()
    hass.config.language = "en"
    found = _scrubbed(found, ids)
    if os.environ.get("WATCHFOR_WRITE_FIXTURES"):
        CARD_FIXTURE.parent.mkdir(parents=True, exist_ok=True)
        CARD_FIXTURE.write_text(
            json.dumps(found, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
    assert json.loads(CARD_FIXTURE.read_text(encoding="utf-8")) == found
