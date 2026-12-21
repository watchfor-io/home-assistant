"""Matter and Thread in Device health (0.7.4): which network a device is on, and an outage.

A Matter Server that goes away leaves its config entry retrying: Device
health says so as it does for Z-Wave JS ("Matter offline since 14:02 (12
devices can't report) — check that the Matter Server app or server is
running"), never "moved them to another integration?". While the entry runs,
many Matter devices offline together say where to look: only the ones on
Thread (a border router, or Home Assistant's IPv6 route to the Thread
network), or all of them, Thread and Wi-Fi alike (Home Assistant's network:
the Matter Server runs but reaches none).

Which network a device is on comes from Home Assistant's own Matter
diagnostic sensors, disabled by default, so only their entity registry
entries: "thread_channel", "thread_routing_role" and "thread_network_name" on
a Thread device, "wifi_rssi" on a Wi-Fi one. A child device (one endpoint of
a node) and a bridged device are on the network of their node and bridge. A
device without either (an Ethernet one, or one without the optional
diagnostics cluster) is of no known network: it never makes a Thread line.

Public API only: the entity and device registries (no Matter internals, no
mDNS, no frontend websocket commands).
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import datetime
from typing import Final

from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er

MATTER_DOMAIN: Final = "matter"
ZWAVE_DOMAIN: Final = "zwave_js"
# Home Assistant's Matter diagnostic sensors by translation key (matter/sensor.py).
THREAD_KEYS: Final = frozenset(
    {"thread_channel", "thread_routing_role", "thread_network_name"}
)
WIFI_KEYS: Final = frozenset({"wifi_rssi"})
NETWORK_THREAD: Final = "thread"
NETWORK_WIFI: Final = "wifi"
# The integrations whose devices hang off one server (an app on Home Assistant
# OS, its slug as each integration uses it: ADDON_SLUG), whose outage is the
# server's, never "moved to another integration".
SERVER_APPS: Final = {
    MATTER_DOMAIN: "core_matter_server",
    ZWAVE_DOMAIN: "core_zwave_js",
}
# Many Matter devices offline together: this many at least (nodes, not their
# endpoints), and this share of them.
GROUP_MIN: Final = 3
GROUP_SHARE: Final = 0.8
# The two groups: Thread devices only, or Matter's devices on every network.
GROUP_THREAD: Final = "thread"
GROUP_NETWORK: Final = "matter_network"


def matter_networks(hass: HomeAssistant) -> dict[str, str]:
    """Device id → "thread" or "wifi", for the Matter devices that say which.

    From the entity registry (disabled entries too: Home Assistant creates
    these sensors disabled).
    """
    found: dict[str, str] = {}
    for entry in er.async_get(hass).entities.values():
        if entry.platform != MATTER_DOMAIN or entry.device_id is None:
            continue
        if entry.translation_key in THREAD_KEYS:
            found[entry.device_id] = NETWORK_THREAD
        elif entry.translation_key in WIFI_KEYS:
            found.setdefault(entry.device_id, NETWORK_WIFI)
    return found


def root_device(devices: dr.DeviceRegistry, device_id: str) -> str:
    """The device a child device belongs to (one node, one device), else itself."""
    device = devices.async_get(device_id)
    if isinstance(device, dr.ChildDeviceEntry):
        return device.parent_device_id
    return device_id


def device_label(devices: dr.DeviceRegistry, device_id: str) -> str | None:
    """A device's name; a child device's with its device's (0.7.4).

    Home Assistant 2026.12 names a node's endpoints on their own ("Left",
    "Right" of a power strip): "Power strip Left" says which. A name the
    user gave, or one that already starts with its device's, as it is.
    """
    device = devices.async_get(device_id)
    if device is None:
        return None
    name = device.name_by_user or device.name
    if name and not device.name_by_user and isinstance(device, dr.ChildDeviceEntry):
        parent = devices.async_get(device.parent_device_id)
        own = (parent.name_by_user or parent.name) if parent else None
        if own and not name.startswith(own):
            return f"{own} {name}"
    return name


def network_of(
    devices: dr.DeviceRegistry, networks: dict[str, str], device_id: str
) -> str:
    """The network a Matter device is on ("" when it doesn't say).

    Its own marker, else its node's (a child device), else its bridge's (a
    bridged device is reached through the bridge).
    """
    root = root_device(devices, device_id)
    for candidate in (device_id, root):
        if (network := networks.get(candidate)) is not None:
            return network
    device = devices.async_get(root)
    if isinstance(device, dr.DeviceEntry) and device.via_device_id:
        return networks.get(device.via_device_id, "")
    return ""


@dataclass(frozen=True, slots=True)
class MatterGroup:
    """Matter devices offline together: on Thread only, or on every network."""

    kind: str
    # The devices grouped (their rows sit under the group's), how many nodes
    # that is (a child device is its node), since when the first went.
    device_ids: tuple[str, ...]
    count: int
    since: datetime


def matter_group(
    offline: Iterable[tuple[datetime, str]],
    watched: Iterable[str],
    network: Callable[[str], str],
    root: Callable[[str], str],
) -> MatterGroup | None:
    """Whether the Matter devices offline say where to look, and which ones.

    ``offline``: (since, device id) of the watched Matter devices offline
    (Device health passes them once enough are offline for the "gone after"
    time); ``watched``: every watched Matter device with a state (its
    integration running). Counted by node.

    - Thread: at least GROUP_MIN Thread nodes offline, GROUP_SHARE of them,
      while the Wi-Fi ones (if any) mostly aren't: the Thread ones.
    - Every network: at least GROUP_MIN nodes offline, GROUP_SHARE of all,
      otherwise: every one offline (the Matter Server reaches none).
    - Else None: they are said one by one, as any device.
    """
    # Node → its network (the first of its devices that says one).
    nodes: dict[str, str] = {}
    for device_id in watched:
        node = root(device_id)
        nodes[node] = nodes.get(node) or network(device_id)
    gone: dict[str, datetime] = {}
    gone_devices: dict[str, list[str]] = {}
    for since, device_id in offline:
        node = root(device_id)
        gone[node] = min(since, gone.get(node, since))
        gone_devices.setdefault(node, []).append(device_id)

    def share(of: list[str]) -> tuple[int, int]:
        return sum(node in gone for node in of), len(of)

    thread = [n for n, net in nodes.items() if net == NETWORK_THREAD]
    wifi = [n for n, net in nodes.items() if net == NETWORK_WIFI]
    thread_gone, thread_all = share(thread)
    wifi_gone, wifi_all = share(wifi)
    wifi_down = wifi_all > 0 and wifi_gone >= GROUP_SHARE * wifi_all
    if (
        thread_gone >= GROUP_MIN
        and thread_gone >= GROUP_SHARE * thread_all
        and not wifi_down
    ):
        picked = [n for n in thread if n in gone]
        kind = GROUP_THREAD
    elif len(gone) >= GROUP_MIN and len(gone) >= GROUP_SHARE * len(nodes):
        picked = list(gone)
        kind = GROUP_NETWORK
    else:
        return None
    return MatterGroup(
        kind=kind,
        device_ids=tuple(sorted(d for n in picked for d in gone_devices[n])),
        count=len(picked),
        since=min(gone[n] for n in picked),
    )


def count_nodes(devices: dr.DeviceRegistry, device_ids: Iterable[str]) -> int:
    """How many devices, a node's child devices counted once with it."""
    return len({root_device(devices, d) for d in device_ids})
