"""Fake Zigbee2MQTT devices for the local WatchFor test Home Assistant (stdlib only).

Publishes Zigbee2MQTT-style MQTT discovery, availability and state messages through
`podman exec watchfor-mosquitto mosquitto_pub`. Use it via scripts/fake-z2m.sh.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
from typing import Any
import urllib.error
import urllib.request

BROKER_CONTAINER = os.environ.get("WATCHFOR_MOSQ_CONTAINER", "watchfor-mosquitto")
DEV_DIR = Path(
    os.environ.get(
        "WATCHFOR_HA_DEV_DIR", str(Path(__file__).resolve().parents[1] / ".dev")
    )
)
ENV_FILE = DEV_DIR / "ha-test.env"

BASE = "zigbee2mqtt"
BRIDGE_IEEE = "0x00124b0024c1d2e3"
BRIDGE_ID = f"zigbee2mqtt_bridge_{BRIDGE_IEEE}"
BRIDGE_ENTITY = "binary_sensor.zigbee2mqtt_bridge_connection_state"
Z2M_VERSION = "2.6.3"
ORIGIN = {
    "name": "Zigbee2MQTT",
    "sw_version": Z2M_VERSION,
    "url": "https://www.zigbee2mqtt.io",
}


@dataclass
class Device:
    friendly: str
    ieee: str
    manufacturer: str
    model: str
    model_id: str
    sw_version: str | None
    initial: dict[str, Any]
    entities: list[dict[str, Any]] = field(default_factory=list)

    @property
    def slug(self) -> str:
        return self.friendly.lower().replace(" ", "_")

    @property
    def state_topic(self) -> str:
        return f"{BASE}/{self.friendly}"

    @property
    def availability_topic(self) -> str:
        return f"{BASE}/{self.friendly}/availability"


def _battery() -> dict[str, Any]:
    return {
        "component": "sensor",
        "object": "battery",
        "name": "Battery",
        "device_class": "battery",
        "state_class": "measurement",
        "unit_of_measurement": "%",
        "entity_category": "diagnostic",
        "value_template": "{{ value_json.battery }}",
    }


def _linkquality() -> dict[str, Any]:
    return {
        "component": "sensor",
        "object": "linkquality",
        "name": "Linkquality",
        "icon": "mdi:signal",
        "state_class": "measurement",
        "unit_of_measurement": "lqi",
        "entity_category": "diagnostic",
        "value_template": "{{ value_json.linkquality }}",
    }


DEVICES: list[Device] = [
    Device(
        friendly="Front door",
        ieee="0x00158d000a1b2c01",
        manufacturer="Aqara",
        model="Door and window sensor",
        model_id="MCCGQ11LM",
        sw_version="3000-0001",
        initial={"battery": 100, "contact": True, "linkquality": 120, "voltage": 3025},
        entities=[
            {
                "component": "binary_sensor",
                "object": "contact",
                "name": "Contact",
                "device_class": "door",
                # Zigbee2MQTT: contact=true means closed, so "on" (open) is false.
                "payload_on": False,
                "payload_off": True,
                "value_template": "{{ value_json.contact }}",
            },
            _battery(),
            _linkquality(),
        ],
    ),
    Device(
        friendly="Kitchen leak sensor",
        ieee="0x00158d000a1b2c02",
        manufacturer="Aqara",
        model="Water leak sensor",
        model_id="SJCGQ11LM",
        sw_version="3000-0001",
        initial={
            "battery": 87,
            "water_leak": False,
            "linkquality": 96,
            "voltage": 2985,
        },
        entities=[
            {
                "component": "binary_sensor",
                "object": "water_leak",
                "name": "Water leak",
                "device_class": "moisture",
                "payload_on": True,
                "payload_off": False,
                "value_template": "{{ value_json.water_leak }}",
            },
            _battery(),
        ],
    ),
    Device(
        friendly="Freezer thermometer",
        ieee="0x00158d000a1b2c03",
        manufacturer="Aqara",
        model="Temperature and humidity sensor",
        model_id="WSDCGQ11LM",
        sw_version="3000-0001",
        initial={
            "battery": 64,
            "temperature": -18.5,
            "linkquality": 72,
            "voltage": 2905,
        },
        entities=[
            {
                "component": "sensor",
                "object": "temperature",
                "name": "Temperature",
                "device_class": "temperature",
                "state_class": "measurement",
                "unit_of_measurement": "°C",
                "value_template": "{{ value_json.temperature }}",
            },
            _battery(),
        ],
    ),
    Device(
        friendly="Coffee plug",
        ieee="0x00158d000a1b2c04",
        manufacturer="Aqara",
        model="Smart plug (EU)",
        model_id="SP-EUC01",
        sw_version="20",
        initial={"state": "OFF", "power": 0, "linkquality": 148},
        entities=[
            {
                "component": "switch",
                "object": "switch",
                "name": None,  # main feature: entity is named after the device
                "default_entity_id": "switch.coffee_plug",
                "command_topic": f"{BASE}/Coffee plug/set",
                "payload_on": "ON",
                "payload_off": "OFF",
                "state_on": "ON",
                "state_off": "OFF",
                "value_template": "{{ value_json.state }}",
            },
            {
                "component": "sensor",
                "object": "power",
                "name": "Power",
                "device_class": "power",
                "state_class": "measurement",
                "unit_of_measurement": "W",
                "value_template": "{{ value_json.power }}",
            },
        ],
    ),
    Device(
        friendly="Hallway motion",
        ieee="0x00158d000a1b2c05",
        manufacturer="Aqara",
        model="Motion sensor",
        model_id="RTCGQ11LM",
        sw_version="3000-0001",
        initial={
            "battery": 15,
            "occupancy": False,
            "illuminance": 41,
            "linkquality": 84,
            "voltage": 2805,
        },
        entities=[
            {
                "component": "binary_sensor",
                "object": "occupancy",
                "name": "Occupancy",
                "device_class": "motion",
                "payload_on": True,
                "payload_off": False,
                "value_template": "{{ value_json.occupancy }}",
            },
            _battery(),
        ],
    ),
]
BY_NAME = {d.friendly.casefold(): d for d in DEVICES}
BATTERY_DEVICES = [d.friendly for d in DEVICES if "battery" in d.initial]


def entity_id(dev: Device, ent: dict[str, Any]) -> str:
    return (
        ent.get("default_entity_id") or f"{ent['component']}.{dev.slug}_{ent['object']}"
    )


# --- discovery payloads -----------------------------------------------------------


def bridge_messages() -> list[tuple[str, str]]:
    config = {
        "name": "Connection state",
        "unique_id": f"bridge_{BRIDGE_IEEE}_connection_state_zigbee2mqtt",
        "default_entity_id": "binary_sensor.zigbee2mqtt_bridge_connection_state",
        "device_class": "connectivity",
        "entity_category": "diagnostic",
        "state_topic": f"{BASE}/bridge/state",
        "value_template": "{{ value_json.state }}",
        "payload_on": "online",
        "payload_off": "offline",
        "device": {
            "identifiers": [BRIDGE_ID],
            "manufacturer": "Zigbee2MQTT",
            "model": "Bridge",
            "name": "Zigbee2MQTT Bridge",
            "hw_version": "zStack3x0 20240710",
            "sw_version": Z2M_VERSION,
        },
        "origin": ORIGIN,
    }
    return [
        (
            f"homeassistant/binary_sensor/1221051039810110150109113116116_{BRIDGE_IEEE}/connection_state/config",
            json.dumps(config),
        )
    ]


def device_messages(dev: Device) -> list[tuple[str, str]]:
    out = []
    for ent in dev.entities:
        payload = {k: v for k, v in ent.items() if k not in ("component", "object")}
        payload.setdefault("default_entity_id", entity_id(dev, ent))
        payload.update(
            unique_id=f"{dev.ieee}_{ent['object']}_zigbee2mqtt",
            state_topic=dev.state_topic,
            availability=[
                {
                    "topic": f"{BASE}/bridge/state",
                    "value_template": "{{ value_json.state }}",
                },
                {
                    "topic": dev.availability_topic,
                    "value_template": "{{ value_json.state }}",
                },
            ],
            availability_mode="all",
            device={
                "identifiers": [f"zigbee2mqtt_{dev.ieee}"],
                "manufacturer": dev.manufacturer,
                "model": dev.model,
                "model_id": dev.model_id,
                "name": dev.friendly,
                **({"sw_version": dev.sw_version} if dev.sw_version else {}),
                "via_device": BRIDGE_ID,
            },
            origin=ORIGIN,
        )
        out.append(
            (
                f"homeassistant/{ent['component']}/{dev.ieee}/{ent['object']}/config",
                json.dumps(payload),
            )
        )
    return out


# --- MQTT via podman exec ---------------------------------------------------------


def publish(messages: list[tuple[str, str]], retain: bool = True) -> None:
    """Publish several messages with one `podman exec` (payloads shell-quoted)."""
    flag = "-r " if retain else ""
    script = "\n".join(
        f"mosquitto_pub -h 127.0.0.1 {flag}-t {shlex.quote(t)} -m {shlex.quote(p)}"
        for t, p in messages
    )
    subprocess.run(
        ["podman", "exec", "-i", BROKER_CONTAINER, "sh", "-e", "-s"],
        input=script + "\n",
        text=True,
        check=True,
    )


def read_retained(topic: str) -> str | None:
    res = subprocess.run(
        [
            "podman",
            "exec",
            BROKER_CONTAINER,
            "mosquitto_sub",
            "-h",
            "127.0.0.1",
            "-t",
            topic,
            "-C",
            "1",
            "-W",
            "2",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    out = res.stdout.strip()
    return out or None


def current_state(dev: Device) -> dict[str, Any]:
    raw = read_retained(dev.state_topic)
    if raw:
        try:
            value = json.loads(raw)
            if isinstance(value, dict):
                return value
        except json.JSONDecodeError:
            pass
    return dict(dev.initial)


def update_state(dev: Device, **changes: Any) -> None:
    state = current_state(dev)
    state.update(changes)
    publish([(dev.state_topic, json.dumps(state))])
    print(f"{dev.friendly}: {json.dumps(changes)}")


def set_availability(dev: Device, online: bool) -> None:
    publish(
        [
            (
                dev.availability_topic,
                json.dumps({"state": "online" if online else "offline"}),
            )
        ]
    )
    print(f"{dev.friendly}: {'online' if online else 'offline'}")


# --- commands ---------------------------------------------------------------------


def cmd_init() -> None:
    msgs = [(f"{BASE}/bridge/state", json.dumps({"state": "online"}))]
    msgs += bridge_messages()
    for dev in DEVICES:
        msgs += device_messages(dev)
        msgs.append((dev.availability_topic, json.dumps({"state": "online"})))
        msgs.append((dev.state_topic, json.dumps(dev.initial)))
    publish(msgs)
    print(f"published {len(msgs)} retained messages ({len(DEVICES)} devices + bridge)")


def cmd_init_if_missing() -> None:
    probe = device_messages(DEVICES[0])[0][0]
    if read_retained(probe):
        print("[fake-z2m] discovery already on the broker (state left as is)")
        return
    cmd_init()


def cmd_purge() -> None:
    msgs: list[tuple[str, str]] = [(t, "") for t, _ in bridge_messages()]
    for dev in DEVICES:
        msgs += [(t, "") for t, _ in device_messages(dev)]
        msgs += [(dev.availability_topic, ""), (dev.state_topic, "")]
    msgs.append((f"{BASE}/bridge/state", ""))
    publish(msgs)
    print("removed discovery + retained state (HA deletes the MQTT entities)")


def cmd_list() -> None:
    print(f"{'device':<22} {'entity_id':<48} topic")
    print(f"{'Zigbee2MQTT Bridge':<22} {BRIDGE_ENTITY:<48} {BASE}/bridge/state")
    for dev in DEVICES:
        for ent in dev.entities:
            print(f"{dev.friendly:<22} {entity_id(dev, ent):<48} {dev.state_topic}")


def cmd_state() -> None:
    env: dict[str, str] = {}
    if ENV_FILE.exists():
        for line in ENV_FILE.read_text().splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, _, v = line.partition("=")
                env[k.strip()] = v.strip()
    url = env.get("HA_URL", "http://127.0.0.1:8123")
    req = urllib.request.Request(
        f"{url}/api/states",
        headers={"Authorization": f"Bearer {env.get('HA_TOKEN', '')}"},
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            states = {s["entity_id"]: s for s in json.load(resp)}
    except urllib.error.HTTPError as err:
        sys.exit(
            f"HA returned HTTP {err.code} (token in {ENV_FILE} missing or invalid?)"
        )
    rows = [("Zigbee2MQTT Bridge", "binary_sensor.zigbee2mqtt_bridge_connection_state")]
    rows += [(d.friendly, entity_id(d, e)) for d in DEVICES for e in d.entities]
    width = max(len(r[1]) for r in rows)
    for device, eid in rows:
        st = states.get(eid)
        if st is None:
            value = "(missing)"
        else:
            unit = st["attributes"].get("unit_of_measurement", "")
            value = f"{st['state']} {unit}".rstrip()
        print(f"{device:<20} {eid:<{width}}  {value}")


def need_device(name: str) -> Device:
    dev = BY_NAME.get(name.casefold())
    if dev is None:
        sys.exit(
            f"unknown device {name!r}; known: {', '.join(d.friendly for d in DEVICES)}"
        )
    return dev


def main(argv: list[str]) -> None:
    if not argv or argv[0] in ("-h", "--help", "help"):
        print(USAGE)
        return
    cmd, args = argv[0], argv[1:]
    if cmd == "init":
        cmd_init()
    elif cmd == "init-if-missing":
        cmd_init_if_missing()
    elif cmd == "purge":
        cmd_purge()
    elif cmd == "list":
        cmd_list()
    elif cmd == "state":
        cmd_state()
    elif cmd in ("offline", "online") and len(args) == 1:
        set_availability(need_device(args[0]), cmd == "online")
    elif cmd == "bridge" and args in (["online"], ["offline"]):
        publish([(f"{BASE}/bridge/state", json.dumps({"state": args[0]}))])
        print(f"bridge: {args[0]} (all fake devices follow it)")
    elif cmd == "battery" and len(args) == 2:
        dev = need_device(args[0])
        if "battery" not in dev.initial:
            sys.exit(
                f"{dev.friendly} is mains powered (no battery); "
                f"battery devices: {', '.join(BATTERY_DEVICES)}"
            )
        pct = int(args[1])
        if not 0 <= pct <= 100:
            sys.exit("battery must be 0..100")
        update_state(dev, battery=pct)
    elif cmd == "door" and args in (["open"], ["closed"]):
        update_state(BY_NAME["front door"], contact=args[0] == "closed")
    elif cmd == "leak" and args in (["on"], ["off"]):
        update_state(BY_NAME["kitchen leak sensor"], water_leak=args[0] == "on")
    elif cmd == "motion" and args in (["on"], ["off"]):
        update_state(BY_NAME["hallway motion"], occupancy=args[0] == "on")
    elif cmd == "temp" and len(args) == 1:
        update_state(BY_NAME["freezer thermometer"], temperature=float(args[0]))
    elif cmd == "plug" and args in (["on"], ["off"]):
        on = args[0] == "on"
        update_state(
            BY_NAME["coffee plug"], state="ON" if on else "OFF", power=3.5 if on else 0
        )
    else:
        print(USAGE, file=sys.stderr)
        sys.exit(2)


USAGE = """usage: scripts/fake-z2m.sh <command>

  init                     publish discovery + initial states (retained), all devices
  init-if-missing          same, only when the broker has no discovery yet (dev-up.sh)
  list                     devices, entity_ids and state topics
  state                    Home Assistant states of the fake entities (REST API,
                           token from ha-test.env, never printed)
  offline <device>         device goes unavailable   e.g. offline "Front door"
  online <device>          device back online
  bridge offline|online    whole Zigbee2MQTT bridge down/up (every fake device follows)
  battery <device> <pct>   e.g. battery "Hallway motion" 15
  door open|closed         Front door contact
  leak on|off              Kitchen leak sensor
  motion on|off            Hallway motion occupancy
  temp <celsius>           Freezer thermometer, e.g. temp -4
  plug on|off              Coffee plug state (switching it in HA works too)
  purge                    remove all fake devices from HA (empty retained discovery)

devices: Front door, Kitchen leak sensor, Freezer thermometer, Coffee plug,
         Hallway motion"""


if __name__ == "__main__":
    main(sys.argv[1:])
