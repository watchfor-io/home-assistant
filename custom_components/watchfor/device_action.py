"""Device actions for WatchFor monitors.

Check now, pause, resume, acknowledge the open incident, start a maintenance
window. Each runs the integration's own action for that monitor, so the same
permissions, checks and errors apply.
"""

from __future__ import annotations

from typing import Any, Final

from homeassistant.components.device_automation import (
    InvalidDeviceAutomationConfig,
)
from homeassistant.const import CONF_DEVICE_ID, CONF_DOMAIN, CONF_TYPE
from homeassistant.core import Context, HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType, TemplateVarsType
import probatio

from .const import DOMAIN
from .device_automation import (
    CONF_DURATION,
    DEFAULT_DURATION,
    loaded_entry,
    resolve_device,
)
from .services import (
    ATTR_CONFIG_ENTRY_ID,
    ATTR_DEVICE_ID,
    ATTR_DURATION,
    SERVICE_ACKNOWLEDGE,
    SERVICE_CHECK_NOW,
    SERVICE_PAUSE,
    SERVICE_RESUME,
    SERVICE_START_MAINTENANCE,
)

CHECK_NOW: Final = "check_now"
PAUSE: Final = "pause"
RESUME: Final = "resume"
ACKNOWLEDGE: Final = "acknowledge"
START_MAINTENANCE: Final = "start_maintenance"

SERVICES: Final = {
    CHECK_NOW: SERVICE_CHECK_NOW,
    PAUSE: SERVICE_PAUSE,
    RESUME: SERVICE_RESUME,
    ACKNOWLEDGE: SERVICE_ACKNOWLEDGE,
    START_MAINTENANCE: SERVICE_START_MAINTENANCE,
}
DURATION_FIELD: Final = probatio.All(
    probatio.Coerce(int), probatio.Range(min=5, max=43200)
)

ACTION_SCHEMA: Final = cv.DEVICE_ACTION_BASE_SCHEMA.extend(
    {
        probatio.Required(CONF_TYPE): probatio.In(SERVICES),
        probatio.Optional(CONF_DURATION): DURATION_FIELD,
    }
)


async def async_get_actions(
    hass: HomeAssistant, device_id: str
) -> list[dict[str, Any]]:
    """List the actions of a monitor device."""
    target = resolve_device(hass, device_id)
    if target is None or target.kind != "monitor":
        return []
    return [
        {CONF_DOMAIN: DOMAIN, CONF_DEVICE_ID: device_id, CONF_TYPE: action}
        for action in SERVICES
    ]


async def async_get_action_capabilities(
    hass: HomeAssistant, config: ConfigType
) -> dict[str, probatio.Schema]:
    """The maintenance length the automation editor asks for."""
    if config[CONF_TYPE] != START_MAINTENANCE:
        return {}
    return {
        "extra_fields": probatio.Schema(
            {
                probatio.Required(
                    CONF_DURATION,
                    default=DEFAULT_DURATION,
                    description={"suffix": "min"},
                ): DURATION_FIELD
            }
        )
    }


async def async_call_action_from_config(
    hass: HomeAssistant,
    config: ConfigType,
    variables: TemplateVarsType,
    context: Context | None,
) -> None:
    """Run the integration's action for this monitor."""
    device_id: str = config[CONF_DEVICE_ID]
    target = resolve_device(hass, device_id)
    entry = loaded_entry(hass, target) if target else None
    if target is None or target.kind != "monitor" or entry is None:
        raise InvalidDeviceAutomationConfig(
            translation_domain=DOMAIN,
            translation_key="automation_device_missing",
            translation_placeholders={"device_id": device_id},
        )
    data: dict[str, Any] = {
        ATTR_CONFIG_ENTRY_ID: entry.entry_id,
        ATTR_DEVICE_ID: device_id,
    }
    if config[CONF_TYPE] == START_MAINTENANCE:
        data[ATTR_DURATION] = config.get(CONF_DURATION, DEFAULT_DURATION)
        data[ATTR_DEVICE_ID] = [device_id]
    await hass.services.async_call(
        DOMAIN, SERVICES[config[CONF_TYPE]], data, blocking=True, context=context
    )
