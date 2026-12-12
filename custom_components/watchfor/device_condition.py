"""Device conditions for WatchFor monitors, servers and Home health watches.

Monitor: is down, is up, certificate or domain expires within N days, has an
open incident. Server: offline, online, disk above N %. Home health watch:
reports a problem, is OK.
"""

from __future__ import annotations

from typing import Any, Final

from homeassistant.components.device_automation import (
    InvalidDeviceAutomationConfig,
)
from homeassistant.const import (
    CONF_CONDITION,
    CONF_DEVICE_ID,
    CONF_DOMAIN,
    CONF_ENTITY_ID,
    CONF_TYPE,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import (
    condition,
    config_validation as cv,
    entity_registry as er,
)
from homeassistant.helpers.typing import ConfigType, TemplateVarsType
import probatio

from .const import DOMAIN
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
    has_open_incident,
    number_state,
    resolve_device,
)
from .device_trigger import DAYS_FIELD, PERCENT_FIELD

IS_DOWN: Final = "is_down"
IS_UP: Final = "is_up"
CERTIFICATE_WITHIN: Final = "certificate_within"
DOMAIN_WITHIN: Final = "domain_within"
HAS_OPEN_INCIDENT: Final = "has_open_incident"
IS_OFFLINE: Final = "is_offline"
IS_ONLINE: Final = "is_online"
DISK_ABOVE: Final = "disk_above"
WATCH_IS_PROBLEM: Final = "watch_is_problem"
WATCH_IS_OK: Final = "watch_is_ok"

CONDITION_TYPES: Final = {
    IS_DOWN,
    IS_UP,
    CERTIFICATE_WITHIN,
    DOMAIN_WITHIN,
    HAS_OPEN_INCIDENT,
    IS_OFFLINE,
    IS_ONLINE,
    DISK_ABOVE,
    WATCH_IS_PROBLEM,
    WATCH_IS_OK,
}

CONDITION_SCHEMA: Final = cv.DEVICE_CONDITION_BASE_SCHEMA.extend(
    {
        probatio.Required(CONF_TYPE): probatio.In(CONDITION_TYPES),
        probatio.Optional(CONF_ENTITY_ID): cv.entity_id_or_uuid,
        probatio.Optional(CONF_DAYS): DAYS_FIELD,
        probatio.Optional(CONF_PERCENT): PERCENT_FIELD,
    }
)


def _base(device_id: str, condition_type: str, **extra: Any) -> dict[str, Any]:
    return {
        CONF_CONDITION: "device",
        CONF_DOMAIN: DOMAIN,
        CONF_DEVICE_ID: device_id,
        CONF_TYPE: condition_type,
        **extra,
    }


def available_conditions(target: DeviceTarget) -> list[dict[str, Any]]:
    """The conditions this device offers."""
    device_id = target.device_id
    out: list[dict[str, Any]] = []
    if target.kind == "monitor":
        if KEY_STATUS in target.entities:
            out += [_base(device_id, IS_DOWN), _base(device_id, IS_UP)]
        if KEY_SSL_DAYS in target.entities:
            out.append(_base(device_id, CERTIFICATE_WITHIN))
        if KEY_DOMAIN_DAYS in target.entities:
            out.append(_base(device_id, DOMAIN_WITHIN))
        out.append(_base(device_id, HAS_OPEN_INCIDENT))
    elif target.kind == "host":
        if KEY_ONLINE in target.entities:
            out += [
                _base(device_id, IS_OFFLINE),
                _base(device_id, IS_ONLINE),
                _base(device_id, DISK_ABOVE),
            ]
    else:
        for entry_id in target.watches.values():
            out += [
                _base(device_id, WATCH_IS_PROBLEM, **{CONF_ENTITY_ID: entry_id}),
                _base(device_id, WATCH_IS_OK, **{CONF_ENTITY_ID: entry_id}),
            ]
    return out


async def async_get_conditions(
    hass: HomeAssistant, device_id: str
) -> list[dict[str, Any]]:
    """List the device's conditions."""
    target = resolve_device(hass, device_id)
    return available_conditions(target) if target else []


async def async_get_condition_capabilities(
    hass: HomeAssistant, config: ConfigType
) -> dict[str, probatio.Schema]:
    """The number the automation editor asks for."""
    if config[CONF_TYPE] in (CERTIFICATE_WITHIN, DOMAIN_WITHIN):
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
    return {}


@callback
def async_condition_from_config(
    hass: HomeAssistant, config: ConfigType
) -> condition.ConditionCheckerType:
    """Build the check; it reads entity states, so it never calls WatchFor."""
    condition_type: str = config[CONF_TYPE]
    device_id: str = config[CONF_DEVICE_ID]
    days: int = config.get(CONF_DAYS, DEFAULT_DAYS)
    percent: int = config.get(CONF_PERCENT, DEFAULT_PERCENT)
    watch_ref: str | None = config.get(CONF_ENTITY_ID)
    if condition_type in (WATCH_IS_PROBLEM, WATCH_IS_OK) and watch_ref is None:
        raise InvalidDeviceAutomationConfig(
            translation_domain=DOMAIN,
            translation_key="automation_entity_missing",
            translation_placeholders={"device_id": device_id, "key": "watch"},
        )

    def entity(key: str) -> str | None:
        target = resolve_device(hass, device_id)
        return target.entities.get(key) if target else None

    def state_is(entity_id: str | None, value: str) -> bool:
        state = hass.states.get(entity_id) if entity_id else None
        return state is not None and state.state == value

    @callback
    def check(hass: HomeAssistant, variables: TemplateVarsType = None) -> bool:
        if condition_type == IS_DOWN:
            return state_is(entity(KEY_STATUS), "down")
        if condition_type == IS_UP:
            return state_is(entity(KEY_STATUS), "up")
        if condition_type in (CERTIFICATE_WITHIN, DOMAIN_WITHIN):
            key = (
                KEY_SSL_DAYS
                if condition_type == CERTIFICATE_WITHIN
                else KEY_DOMAIN_DAYS
            )
            left = number_state(hass, entity(key))
            return left is not None and left <= days
        if condition_type == HAS_OPEN_INCIDENT:
            target = resolve_device(hass, device_id)
            return bool(target and has_open_incident(hass, target))
        if condition_type == IS_OFFLINE:
            return state_is(entity(KEY_ONLINE), "off")
        if condition_type == IS_ONLINE:
            return state_is(entity(KEY_ONLINE), "on")
        if condition_type == DISK_ABOVE:
            online = entity(KEY_ONLINE)
            state = hass.states.get(online) if online else None
            used = state.attributes.get(ATTR_DISK_USED) if state else None
            return isinstance(used, (int, float)) and used > percent
        entity_id = er.async_resolve_entity_id(er.async_get(hass), watch_ref or "")
        return state_is(
            entity_id, "on" if condition_type == WATCH_IS_PROBLEM else "off"
        )

    return check
