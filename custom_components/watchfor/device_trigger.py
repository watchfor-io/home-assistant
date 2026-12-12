"""Device triggers for WatchFor monitors, servers and Home health watches.

Monitor: went down, recovered, certificate or domain expires within N days,
incident opened / acknowledged / resolved. Server: went offline, came back
online, disk above N %. Home health watch: reports a problem, OK again.
"""

from __future__ import annotations

from typing import Any, Final

from homeassistant.components.device_automation import (
    DEVICE_TRIGGER_BASE_SCHEMA,
    InvalidDeviceAutomationConfig,
)
from homeassistant.components.homeassistant.triggers import (
    event as event_trigger,
    numeric_state as numeric_state_trigger,
    state as state_trigger,
)
from homeassistant.const import (
    CONF_DEVICE_ID,
    CONF_DOMAIN,
    CONF_ENTITY_ID,
    CONF_FOR,
    CONF_PLATFORM,
    CONF_TYPE,
)
from homeassistant.core import CALLBACK_TYPE, HomeAssistant
from homeassistant.helpers import config_validation as cv, entity_registry as er
from homeassistant.helpers.trigger import TriggerActionType, TriggerInfo
from homeassistant.helpers.typing import ConfigType
import probatio

from .const import (
    DOMAIN,
    EVENT_INCIDENT,
    EVENT_TYPE_ACKNOWLEDGED,
    EVENT_TYPE_OPENED,
    EVENT_TYPE_RESOLVED,
    MONITOR_STATUSES,
)
from .device_automation import (
    ATTR_DISK_USED,
    CONF_DAYS,
    CONF_PERCENT,
    DEFAULT_DAYS,
    DEFAULT_PERCENT,
    KEY_DOMAIN_DAYS,
    KEY_ONLINE,
    KEY_SSL_DAYS,
    KEY_STATUS,
    DeviceTarget,
    resolve_device,
)

WENT_DOWN: Final = "went_down"
RECOVERED: Final = "recovered"
CERTIFICATE_EXPIRES: Final = "certificate_expires"
DOMAIN_EXPIRES: Final = "domain_expires"
INCIDENT_OPENED: Final = "incident_opened"
INCIDENT_ACKNOWLEDGED: Final = "incident_acknowledged"
INCIDENT_RESOLVED: Final = "incident_resolved"
WENT_OFFLINE: Final = "went_offline"
CAME_ONLINE: Final = "came_online"
DISK_ABOVE: Final = "disk_above"
WATCH_PROBLEM: Final = "watch_problem"
WATCH_OK: Final = "watch_ok"

INCIDENT_EVENTS: Final = {
    INCIDENT_OPENED: EVENT_TYPE_OPENED,
    INCIDENT_ACKNOWLEDGED: EVENT_TYPE_ACKNOWLEDGED,
    INCIDENT_RESOLVED: EVENT_TYPE_RESOLVED,
}
TRIGGER_TYPES: Final = {
    WENT_DOWN,
    RECOVERED,
    CERTIFICATE_EXPIRES,
    DOMAIN_EXPIRES,
    *INCIDENT_EVENTS,
    WENT_OFFLINE,
    CAME_ONLINE,
    DISK_ABOVE,
    WATCH_PROBLEM,
    WATCH_OK,
}

DAYS_FIELD: Final = probatio.All(probatio.Coerce(int), probatio.Range(min=1, max=365))
PERCENT_FIELD: Final = probatio.All(
    probatio.Coerce(int), probatio.Range(min=1, max=100)
)

TRIGGER_SCHEMA: Final = DEVICE_TRIGGER_BASE_SCHEMA.extend(
    {
        probatio.Required(CONF_TYPE): probatio.In(TRIGGER_TYPES),
        probatio.Optional(CONF_ENTITY_ID): cv.entity_id_or_uuid,
        probatio.Optional(CONF_DAYS): DAYS_FIELD,
        probatio.Optional(CONF_PERCENT): PERCENT_FIELD,
        probatio.Optional(CONF_FOR): cv.positive_time_period_dict,
    }
)
# State changes that can wait "for at least" a while before firing.
STATE_TRIGGERS: Final = {
    WENT_DOWN,
    RECOVERED,
    WENT_OFFLINE,
    CAME_ONLINE,
    WATCH_PROBLEM,
    WATCH_OK,
}


def _base(device_id: str, trigger_type: str, **extra: Any) -> dict[str, Any]:
    return {
        CONF_PLATFORM: "device",
        CONF_DOMAIN: DOMAIN,
        CONF_DEVICE_ID: device_id,
        CONF_TYPE: trigger_type,
        **extra,
    }


def available_triggers(target: DeviceTarget) -> list[dict[str, Any]]:
    """The triggers this device offers (only for entities that are enabled)."""
    device_id = target.device_id
    out: list[dict[str, Any]] = []
    if target.kind == "monitor":
        if KEY_STATUS in target.entities:
            out += [_base(device_id, WENT_DOWN), _base(device_id, RECOVERED)]
        if KEY_SSL_DAYS in target.entities:
            out.append(_base(device_id, CERTIFICATE_EXPIRES))
        if KEY_DOMAIN_DAYS in target.entities:
            out.append(_base(device_id, DOMAIN_EXPIRES))
        out += [_base(device_id, kind) for kind in INCIDENT_EVENTS]
    elif target.kind == "host":
        if KEY_ONLINE in target.entities:
            out += [
                _base(device_id, WENT_OFFLINE),
                _base(device_id, CAME_ONLINE),
                _base(device_id, DISK_ABOVE),
            ]
    else:
        for entry_id in target.watches.values():
            out += [
                _base(device_id, WATCH_PROBLEM, **{CONF_ENTITY_ID: entry_id}),
                _base(device_id, WATCH_OK, **{CONF_ENTITY_ID: entry_id}),
            ]
    return out


async def async_get_triggers(
    hass: HomeAssistant, device_id: str
) -> list[dict[str, Any]]:
    """List the device's triggers."""
    target = resolve_device(hass, device_id)
    return available_triggers(target) if target else []


async def async_get_trigger_capabilities(
    hass: HomeAssistant, config: ConfigType
) -> dict[str, probatio.Schema]:
    """The number the automation editor asks for."""
    if config[CONF_TYPE] in (CERTIFICATE_EXPIRES, DOMAIN_EXPIRES):
        return {
            "extra_fields": probatio.Schema(
                {
                    probatio.Required(
                        CONF_DAYS, default=DEFAULT_DAYS, description={"suffix": "d"}
                    ): DAYS_FIELD
                }
            )
        }
    if config[CONF_TYPE] == DISK_ABOVE:
        return {
            "extra_fields": probatio.Schema(
                {
                    probatio.Required(
                        CONF_PERCENT,
                        default=DEFAULT_PERCENT,
                        description={"suffix": "%"},
                    ): PERCENT_FIELD
                }
            )
        }
    if config[CONF_TYPE] in STATE_TRIGGERS:
        return {
            "extra_fields": probatio.Schema(
                {probatio.Optional(CONF_FOR): cv.positive_time_period_dict}
            )
        }
    return {}


def _entity(target: DeviceTarget, key: str) -> str:
    if (entity_id := target.entities.get(key)) is None:
        raise InvalidDeviceAutomationConfig(
            translation_domain=DOMAIN,
            translation_key="automation_entity_missing",
            translation_placeholders={"device_id": target.device_id, "key": key},
        )
    return entity_id


async def async_attach_trigger(
    hass: HomeAssistant,
    config: ConfigType,
    action: TriggerActionType,
    trigger_info: TriggerInfo,
) -> CALLBACK_TYPE:
    """Attach a trigger by handing it to Home Assistant's own state/event triggers."""
    trigger_type: str = config[CONF_TYPE]
    target = resolve_device(hass, config[CONF_DEVICE_ID])
    if target is None:
        raise InvalidDeviceAutomationConfig(
            translation_domain=DOMAIN,
            translation_key="automation_device_missing",
            translation_placeholders={"device_id": config[CONF_DEVICE_ID]},
        )

    if trigger_type in INCIDENT_EVENTS:
        event_config = event_trigger.TRIGGER_SCHEMA(
            {
                event_trigger.EventTriggerArgument.PLATFORM: "event",
                event_trigger.EventTriggerArgument.EVENT_TYPE: EVENT_INCIDENT,
                event_trigger.EventTriggerArgument.EVENT_DATA: {
                    "type": INCIDENT_EVENTS[trigger_type],
                    "monitor_id": target.object_id,
                },
            }
        )
        return await event_trigger.async_attach_trigger(
            hass, event_config, action, trigger_info, platform_type="device"
        )

    if trigger_type in (CERTIFICATE_EXPIRES, DOMAIN_EXPIRES, DISK_ABOVE):
        numeric: ConfigType = {CONF_PLATFORM: "numeric_state"}
        if trigger_type == DISK_ABOVE:
            numeric[CONF_ENTITY_ID] = _entity(target, KEY_ONLINE)
            numeric["attribute"] = ATTR_DISK_USED
            numeric["above"] = config.get(CONF_PERCENT, DEFAULT_PERCENT)
        else:
            key = (
                KEY_SSL_DAYS if trigger_type == CERTIFICATE_EXPIRES else KEY_DOMAIN_DAYS
            )
            numeric[CONF_ENTITY_ID] = _entity(target, key)
            # Whole days: "within N days" is "fewer than N + 1 days left".
            numeric["below"] = config.get(CONF_DAYS, DEFAULT_DAYS) + 1
        numeric = await numeric_state_trigger.async_validate_trigger_config(
            hass, numeric
        )
        return await numeric_state_trigger.async_attach_trigger(
            hass, numeric, action, trigger_info, platform_type="device"
        )

    state: ConfigType = {CONF_PLATFORM: "state"}
    if trigger_type in (WENT_DOWN, RECOVERED):
        state[CONF_ENTITY_ID] = _entity(target, KEY_STATUS)
        if trigger_type == WENT_DOWN:
            # A real status change only: not unavailable → down after a failed
            # poll, a reload or an options change while the monitor is down.
            state["from"] = [s for s in MONITOR_STATUSES if s != "down"]
            state["to"] = "down"
        else:
            state["from"] = ["down", "degraded"]
            state["to"] = "up"
    elif trigger_type in (WENT_OFFLINE, CAME_ONLINE):
        state[CONF_ENTITY_ID] = _entity(target, KEY_ONLINE)
        if trigger_type == WENT_OFFLINE:
            state["from"] = "on"
            state["to"] = "off"
        else:
            state["from"] = "off"
            state["to"] = "on"
    else:
        if CONF_ENTITY_ID not in config:
            raise InvalidDeviceAutomationConfig(
                translation_domain=DOMAIN,
                translation_key="automation_entity_missing",
                translation_placeholders={
                    "device_id": target.device_id,
                    "key": "watch",
                },
            )
        state[CONF_ENTITY_ID] = (
            er.async_resolve_entity_id(er.async_get(hass), config[CONF_ENTITY_ID])
            or config[CONF_ENTITY_ID]
        )
        if trigger_type == WATCH_PROBLEM:
            # off → on only, as for the other direction: a reload while the
            # problem lasts (unavailable → on) is the same problem.
            state["from"] = "off"
            state["to"] = "on"
        else:
            state["from"] = "on"
            state["to"] = "off"
    if CONF_FOR in config:
        state[CONF_FOR] = config[CONF_FOR]
    state = await state_trigger.async_validate_trigger_config(hass, state)
    return await state_trigger.async_attach_trigger(
        hass, state, action, trigger_info, platform_type="device"
    )
