"""Onboard and prepare the local WatchFor test Home Assistant (dev/test only).

Subcommands:
  setup    onboarding (owner user, location, analytics off, integration step), a
           long-lived token, wait for RUNNING, MQTT config entry -> 127.0.0.1:1883
  areas    put the fake Zigbee2MQTT devices into Kitchen / Hallway (only if unassigned)
  summary  short overview (no secrets)
  states   current HA states of the fake Zigbee2MQTT entities

Throwaway credentials are kept ONLY in $WATCHFOR_HA_DEV_DIR/ha-test.env (mode 600)
as HA_URL, HA_USER, HA_PASSWORD, HA_TOKEN. Nothing secret is ever printed.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime
import os
from pathlib import Path
import secrets
import sys
from typing import Any

import aiohttp

DEV_DIR = Path(
    os.environ.get(
        "WATCHFOR_HA_DEV_DIR", str(Path(__file__).resolve().parents[1] / ".dev")
    )
)
ENV_FILE = DEV_DIR / "ha-test.env"
HA_URL = f"http://127.0.0.1:{os.environ.get('HA_PORT', '8123')}"
CLIENT_ID = f"{HA_URL}/"
REDIRECT_URI = f"{HA_URL}/?auth_callback=1"

CORE_CONFIG = {
    "location_name": "Test Home",
    "latitude": 54.687,
    "longitude": 25.28,
    "elevation": 112,
    "unit_system": "metric",
    "time_zone": "Europe/Vilnius",
    "country": "LT",
    "currency": "EUR",
    "language": "en",
}

# Fake Zigbee2MQTT devices (keep in sync with scripts/fake_z2m.py): device name -> area
DEVICE_AREAS = {
    "zigbee2mqtt_0x00158d000a1b2c01": "Hallway",  # Front door
    "zigbee2mqtt_0x00158d000a1b2c02": "Kitchen",  # Kitchen leak sensor
    "zigbee2mqtt_0x00158d000a1b2c03": "Kitchen",  # Freezer thermometer
    "zigbee2mqtt_0x00158d000a1b2c04": "Kitchen",  # Coffee plug
    "zigbee2mqtt_0x00158d000a1b2c05": "Hallway",  # Hallway motion
}
Z2M_ENTITIES = [
    "binary_sensor.zigbee2mqtt_bridge_connection_state",
    "binary_sensor.front_door_contact",
    "sensor.front_door_battery",
    "sensor.front_door_linkquality",
    "binary_sensor.kitchen_leak_sensor_water_leak",
    "sensor.kitchen_leak_sensor_battery",
    "sensor.freezer_thermometer_temperature",
    "sensor.freezer_thermometer_battery",
    "switch.coffee_plug",
    "sensor.coffee_plug_power",
    "binary_sensor.hallway_motion_occupancy",
    "sensor.hallway_motion_battery",
]


class SetupError(RuntimeError):
    """Readable failure (never contains secrets)."""


# --- env file ---------------------------------------------------------------------


def read_env() -> dict[str, str]:
    """Read KEY=value lines from the env file (missing file -> empty)."""
    if not ENV_FILE.exists():
        return {}
    env: dict[str, str] = {}
    for raw in ENV_FILE.read_text().splitlines():
        line = raw.strip()
        if line and not line.startswith("#") and "=" in line:
            key, _, value = line.partition("=")
            env[key.strip()] = value.strip()
    return env


def write_env(env: dict[str, str]) -> None:
    """Write the env file atomically with mode 600."""
    DEV_DIR.mkdir(parents=True, exist_ok=True)
    tmp = ENV_FILE.with_suffix(".env.tmp")
    lines = [
        "# Throwaway local Home Assistant test credentials (dev only). Never commit.",
        *(
            f"{key}={env[key]}"
            for key in ("HA_URL", "HA_USER", "HA_PASSWORD", "HA_TOKEN")
            if key in env
        ),
    ]
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as fh:
        fh.write("\n".join(lines) + "\n")
    os.chmod(tmp, 0o600)
    os.replace(tmp, ENV_FILE)


# --- HTTP / websocket helpers ------------------------------------------------------


async def http_json(
    session: aiohttp.ClientSession,
    method: str,
    path: str,
    *,
    token: str | None = None,
    json: Any = None,
    data: dict[str, str] | None = None,
    ok: tuple[int, ...] = (200,),
) -> Any:
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    async with session.request(
        method, HA_URL + path, headers=headers, json=json, data=data
    ) as resp:
        if resp.status not in ok:
            body = (await resp.text())[:300]
            raise SetupError(f"{method} {path} -> HTTP {resp.status}: {body}")
        if resp.content_type == "application/json":
            return await resp.json()
        return await resp.text()


async def ws_call(
    session: aiohttp.ClientSession, token: str, *messages: dict[str, Any]
) -> list[Any]:
    """Run websocket commands in order; return their results."""
    results: list[Any] = []
    async with session.ws_connect(HA_URL + "/api/websocket") as ws:
        msg = await ws.receive_json()
        if msg.get("type") != "auth_required":
            raise SetupError(f"unexpected websocket greeting: {msg.get('type')}")
        await ws.send_json({"type": "auth", "access_token": token})
        msg = await ws.receive_json()
        if msg.get("type") != "auth_ok":
            raise SetupError("websocket auth failed")
        for i, payload in enumerate(messages, start=1):
            await ws.send_json({"id": i, **payload})
            while True:
                msg = await ws.receive_json()
                if msg.get("id") == i and msg.get("type") == "result":
                    break
            if not msg.get("success"):
                err = msg.get("error", {})
                raise SetupError(
                    f"websocket {payload['type']} failed: "
                    f"{err.get('code')} {err.get('message')}"
                )
            results.append(msg.get("result"))
    return results


async def token_from_code(session: aiohttp.ClientSession, code: str) -> str:
    tok = await http_json(
        session,
        "POST",
        "/auth/token",
        data={"grant_type": "authorization_code", "code": code, "client_id": CLIENT_ID},
    )
    return str(tok["access_token"])


async def login(session: aiohttp.ClientSession, env: dict[str, str]) -> str:
    """Log in with the stored owner credentials; return a short-lived access token."""
    if not env.get("HA_USER") or not env.get("HA_PASSWORD"):
        raise SetupError(
            f"Home Assistant is already onboarded but {ENV_FILE} has no credentials. "
            "Run scripts/dev-down.sh --wipe and scripts/dev-up.sh again."
        )
    flow = await http_json(
        session,
        "POST",
        "/auth/login_flow",
        json={
            "client_id": CLIENT_ID,
            "handler": ["homeassistant", None],
            "redirect_uri": REDIRECT_URI,
        },
    )
    result = await http_json(
        session,
        "POST",
        f"/auth/login_flow/{flow['flow_id']}",
        json={
            "username": env["HA_USER"],
            "password": env["HA_PASSWORD"],
            "client_id": CLIENT_ID,
        },
    )
    if result.get("type") != "create_entry":
        raise SetupError(f"login failed ({result.get('errors')})")
    return await token_from_code(session, str(result["result"]))


async def token_valid(session: aiohttp.ClientSession, token: str | None) -> bool:
    if not token:
        return False
    async with session.get(
        HA_URL + "/api/", headers={"Authorization": f"Bearer {token}"}
    ) as resp:
        return resp.status == 200


# --- setup steps ------------------------------------------------------------------


async def onboarding_status(session: aiohttp.ClientSession) -> dict[str, bool]:
    async with session.get(HA_URL + "/api/onboarding") as resp:
        if resp.status == 404:  # onboarding finished earlier (views not registered)
            return {
                "user": True,
                "core_config": True,
                "analytics": True,
                "integration": True,
            }
        if resp.status != 200:
            raise SetupError(f"GET /api/onboarding -> HTTP {resp.status}")
        return {step["step"]: bool(step["done"]) for step in await resp.json()}


async def do_onboarding(
    session: aiohttp.ClientSession, env: dict[str, str]
) -> str | None:
    """Finish the open onboarding steps; return an access token if one was made."""
    status = await onboarding_status(session)
    if all(status.values()):
        print("[onboard] already onboarded")
        return None

    access: str | None = None
    if not status.get("user"):
        env.update(
            HA_URL=HA_URL,
            HA_USER=f"testowner{secrets.token_hex(3)}",
            HA_PASSWORD=secrets.token_urlsafe(24),
        )
        env.pop("HA_TOKEN", None)
        write_env(env)  # persist before creating the user so a crash can't lose them
        res = await http_json(
            session,
            "POST",
            "/api/onboarding/users",
            json={
                "client_id": CLIENT_ID,
                "name": "Test Owner",
                "username": env["HA_USER"],
                "password": env["HA_PASSWORD"],
                "language": "en",
            },
        )
        access = await token_from_code(session, str(res["auth_code"]))
        print("[onboard] owner user created (credentials in ha-test.env)")
    else:
        access = await login(session, env)

    if not status.get("core_config"):
        await ws_call(session, access, {"type": "config/core/update", **CORE_CONFIG})
        await http_json(
            session, "POST", "/api/onboarding/core_config", token=access, json={}
        )
        print("[onboard] location: Test Home (LT, Europe/Vilnius, metric, EUR)")
    if not status.get("analytics"):
        # Analytics preferences stay at their defaults (everything off).
        await http_json(
            session, "POST", "/api/onboarding/analytics", token=access, json={}
        )
        print("[onboard] analytics step done (nothing enabled)")
    if not status.get("integration"):
        await http_json(
            session,
            "POST",
            "/api/onboarding/integration",
            token=access,
            json={"client_id": CLIENT_ID, "redirect_uri": REDIRECT_URI},
        )
        print("[onboard] integration step done")
    return access


async def ensure_token(
    session: aiohttp.ClientSession, env: dict[str, str], access: str | None
) -> str:
    if await token_valid(session, env.get("HA_TOKEN")):
        return env["HA_TOKEN"]
    access = access or await login(session, env)
    stamp = datetime.now(UTC).strftime("%Y%m%d%H%M%S")
    [llat] = await ws_call(
        session,
        access,
        {
            "type": "auth/long_lived_access_token",
            "client_name": f"watchfor-dev-env {stamp}",
            "lifespan": 3650,
        },
    )
    env.update(HA_URL=HA_URL, HA_TOKEN=str(llat))
    write_env(env)
    print("[onboard] long-lived access token stored in ha-test.env")
    return str(llat)


async def wait_running(
    session: aiohttp.ClientSession, token: str, max_wait: float = 240
) -> dict[str, Any]:
    loop = asyncio.get_running_loop()
    deadline = loop.time() + max_wait
    while True:
        try:
            cfg = await http_json(session, "GET", "/api/config", token=token)
            if cfg.get("state") == "RUNNING":
                return dict(cfg)
        except SetupError, aiohttp.ClientError:
            pass
        if loop.time() > deadline:
            raise SetupError("Home Assistant did not reach RUNNING in time")
        await asyncio.sleep(2)


def _defaults_from_schema(schema: list[dict[str, Any]]) -> dict[str, Any]:
    """Fill a serialized data_schema with its defaults (recursing into sections)."""
    values: dict[str, Any] = {}
    for field in schema:
        name = field["name"]
        if field.get("type") == "expandable":
            values[name] = _defaults_from_schema(field.get("schema", []))
        elif "default" in field:
            values[name] = field["default"]
    return values


async def ensure_mqtt(session: aiohttp.ClientSession, token: str) -> None:
    entries = await http_json(
        session, "GET", "/api/config/config_entries/entry?domain=mqtt", token=token
    )
    if entries:
        print(f"[mqtt] config entry present ({entries[0].get('state')})")
        return
    # Abort MQTT flows left open by an earlier, interrupted run.
    [progress] = await ws_call(session, token, {"type": "config_entries/flow/progress"})
    for stale in progress:
        if (
            stale.get("handler") == "mqtt"
            and stale.get("context", {}).get("source") == "user"
        ):
            await http_json(
                session,
                "DELETE",
                f"/api/config/config_entries/flow/{stale['flow_id']}",
                token=token,
                ok=(200, 404),
            )
    flow = await http_json(
        session,
        "POST",
        "/api/config/config_entries/flow",
        token=token,
        json={"handler": "mqtt", "show_advanced_options": False},
    )
    if flow.get("type") != "form" or flow.get("step_id") != "broker":
        raise SetupError(
            f"unexpected MQTT flow start: {flow.get('type')} {flow.get('step_id')}"
        )
    payload = _defaults_from_schema(flow.get("data_schema", []))
    payload.update(broker="127.0.0.1", port=1883)
    # Required section fields without defaults: no client certificate, no TLS.
    payload.setdefault("other_settings", {}).update(
        set_client_cert=False, set_ca_cert="off"
    )
    flow_path = f"/api/config/config_entries/flow/{flow['flow_id']}"
    try:
        result = await http_json(session, "POST", flow_path, token=token, json=payload)
    except SetupError:
        await http_json(session, "DELETE", flow_path, token=token)
        raise
    if result.get("type") != "create_entry":
        await http_json(session, "DELETE", flow_path, token=token, ok=(200, 404))
        raise SetupError(
            f"MQTT flow did not finish: {result.get('type')} "
            f"errors={result.get('errors')}"
        )
    for _ in range(30):
        entries = await http_json(
            session, "GET", "/api/config/config_entries/entry?domain=mqtt", token=token
        )
        if entries and entries[0].get("state") == "loaded":
            break
        await asyncio.sleep(1)
    print(
        "[mqtt] config entry created -> 127.0.0.1:1883 "
        f"({entries[0].get('state') if entries else '?'})"
    )


async def cmd_setup() -> None:
    env = read_env()
    async with aiohttp.ClientSession() as session:
        access = await do_onboarding(session, env)
        token = await ensure_token(session, env, access)
        cfg = await wait_running(session, token)
        print(f"[onboard] Home Assistant {cfg.get('version')} is RUNNING")
        await ensure_mqtt(session, token)


async def cmd_areas() -> None:
    env = read_env()
    token = env.get("HA_TOKEN", "")
    async with aiohttp.ClientSession() as session:
        devices: list[dict[str, Any]] = []
        for _ in range(20):  # discovery is processed asynchronously
            [devices] = await ws_call(
                session, token, {"type": "config/device_registry/list"}
            )
            found = {
                ident[1]
                for dev in devices
                for ident in dev.get("identifiers", [])
                if ident[0] == "mqtt" and ident[1] in DEVICE_AREAS
            }
            if found == set(DEVICE_AREAS):
                break
            await asyncio.sleep(1)
        [areas] = await ws_call(session, token, {"type": "config/area_registry/list"})
        by_name = {a["name"].casefold(): a["area_id"] for a in areas}
        for wanted in sorted(set(DEVICE_AREAS.values())):
            if wanted.casefold() not in by_name:
                [created] = await ws_call(
                    session,
                    token,
                    {"type": "config/area_registry/create", "name": wanted},
                )
                by_name[wanted.casefold()] = created["area_id"]
                print(f"[areas] created area {wanted}")
        updates = []
        for dev in devices:
            for ident in dev.get("identifiers", []):
                if (
                    ident[0] == "mqtt"
                    and ident[1] in DEVICE_AREAS
                    and not dev.get("area_id")
                ):
                    area_id = by_name[DEVICE_AREAS[ident[1]].casefold()]
                    updates.append(
                        {
                            "type": "config/device_registry/update",
                            "device_id": dev["id"],
                            "area_id": area_id,
                        }
                    )
        if updates:
            await ws_call(session, token, *updates)
            print(f"[areas] assigned {len(updates)} device(s) to Kitchen/Hallway")


async def _states(
    session: aiohttp.ClientSession, token: str
) -> dict[str, dict[str, Any]]:
    states = await http_json(session, "GET", "/api/states", token=token)
    return {s["entity_id"]: s for s in states}


async def cmd_states() -> None:
    env = read_env()
    async with aiohttp.ClientSession() as session:
        states = await _states(session, env.get("HA_TOKEN", ""))
    width = max(len(e) for e in Z2M_ENTITIES)
    for entity_id in Z2M_ENTITIES:
        st = states.get(entity_id)
        if st is None:
            print(f"{entity_id:<{width}}  (missing)")
            continue
        unit = st["attributes"].get("unit_of_measurement", "")
        print(f"{entity_id:<{width}}  {st['state']} {unit}".rstrip())


DEMO_EXAMPLES = [
    "light.bed_light",
    "media_player.living_room",
    "sensor.outside_temperature_battery",
    "update.demo_update_no_install",
    "event.backup_automatic_backup",
]


async def cmd_summary() -> None:
    env = read_env()
    token = env.get("HA_TOKEN", "")
    async with aiohttp.ClientSession() as session:
        cfg = await http_json(session, "GET", "/api/config", token=token)
        for _ in range(15):  # fresh discovery needs a moment before states arrive
            states = await _states(session, token)
            if all(
                e in states and states[e]["state"] != "unknown"
                for e in Z2M_ENTITIES[:1]
            ) and all(e in states for e in Z2M_ENTITIES):
                break
            await asyncio.sleep(1)
        mqtt = await http_json(
            session, "GET", "/api/config/config_entries/entry?domain=mqtt", token=token
        )
        wf = await http_json(
            session,
            "GET",
            "/api/config/config_entries/entry?domain=watchfor",
            token=token,
        )
        [registry] = await ws_call(
            session, token, {"type": "config/entity_registry/list"}
        )
    demo_count = sum(1 for e in registry if e.get("platform") == "demo")
    print()
    print("WatchFor HA test environment")
    print(f"  URL            {HA_URL}  (login: see {ENV_FILE}, mode 600)")
    print(
        f"  Home Assistant {cfg.get('version')}  "
        f"location '{cfg.get('location_name')}'  tz {cfg.get('time_zone')}"
    )
    print(
        f"  MQTT entry     {mqtt[0]['state'] if mqtt else 'missing'}  "
        "(broker 127.0.0.1:1883 inside the pod)"
    )
    print(
        "  watchfor entry "
        f"{', '.join(e['state'] for e in wf) if wf else 'not configured yet'}"
    )
    print(
        f"  entities       {len(states)} total, "
        f"{demo_count} from the demo integration, e.g.:"
    )
    for entity_id in DEMO_EXAMPLES:
        st = states.get(entity_id)
        print(f"    {entity_id:<42} {st['state'] if st else '(missing)'}")
    print("  fake Zigbee2MQTT entities:")
    width = max(len(e) for e in Z2M_ENTITIES)
    for entity_id in Z2M_ENTITIES:
        st = states.get(entity_id)
        value = (
            f"{st['state']} {st['attributes'].get('unit_of_measurement', '')}".rstrip()
            if st
            else "(missing)"
        )
        print(f"    {entity_id:<{width}}  {value}")
    print("  drive them with: scripts/fake-z2m.sh help")


def main() -> int:
    commands = {
        "setup": cmd_setup,
        "areas": cmd_areas,
        "summary": cmd_summary,
        "states": cmd_states,
    }
    if len(sys.argv) != 2 or sys.argv[1] not in commands:
        print(__doc__)
        return 2
    try:
        asyncio.run(commands[sys.argv[1]]())
    except SetupError as err:
        print(f"[ha_onboard] ERROR: {err}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
