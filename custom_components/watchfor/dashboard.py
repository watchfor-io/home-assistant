"""The WatchFor dashboard in the sidebar.

A storage-mode dashboard (``/watchfor``) whose whole config is the card's
strategy, ``{"strategy": {"type": "custom:watchfor"}}``: it builds itself
from the organization and stays editable like any dashboard the person made.

Rules:

* Only a dashboard this integration created is ever changed or deleted; its
  id is kept in the entry data. The person's own dashboards are never
  touched.
* If any dashboard already uses the WatchFor strategy (one the person made,
  e.g. ``/dashboard-watchfor``), none is created: it is theirs and stays
  as it is.
* If ``/watchfor`` is taken by anything else, nothing is created.
* If the person deletes our dashboard by hand, it is not brought back: the
  option is switched off instead.

Home Assistant 2026.12 keeps the dashboards collection private to the
``lovelace`` integration. The collection behind its public websocket
command ``lovelace/dashboards/create`` is the one the dashboards page
itself uses, so creating and deleting go through exactly the same code
(validation, panel registration, storage) as clicks in Settings ›
Dashboards. If that ever changes, the feature switches itself off quietly.
"""

from __future__ import annotations

from collections.abc import Mapping
import inspect
from typing import Any

from homeassistant.components.lovelace import LOVELACE_DATA
from homeassistant.components.lovelace.const import ConfigNotFound
from homeassistant.components.lovelace.dashboard import (
    DashboardsCollection,
    LovelaceConfig,
)
from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
import probatio

from .const import (
    CONF_DASHBOARD_ID,
    CONF_SIDEBAR_DASHBOARD,
    DASHBOARD_ICON,
    DASHBOARD_STRATEGY,
    DASHBOARD_TITLE,
    DASHBOARD_URL_PATH,
    DOMAIN,
    LOGGER,
)

CREATE_COMMAND = "lovelace/dashboards/create"


def dashboards_collection(hass: HomeAssistant) -> DashboardsCollection | None:
    """Return Home Assistant's live dashboards collection, if reachable."""
    handlers: Mapping[str, Any] = hass.data.get("websocket_api") or {}
    registered = handlers.get(CREATE_COMMAND)
    if not registered:
        return None
    handler = inspect.unwrap(registered[0])
    owner = getattr(handler, "__self__", None)
    collection = getattr(owner, "storage_collection", None)
    if isinstance(collection, DashboardsCollection):
        return collection
    return None


def is_watchfor_config(config: object) -> bool:
    """Return True for a dashboard config built by the WatchFor strategy."""
    if not isinstance(config, Mapping):
        return False
    strategy = config.get("strategy")
    return isinstance(strategy, Mapping) and strategy.get("type") == DASHBOARD_STRATEGY


async def async_find_watchfor_dashboards(hass: HomeAssistant) -> list[str]:
    """URL paths of every dashboard that uses the WatchFor strategy."""
    lovelace = hass.data.get(LOVELACE_DATA)
    if lovelace is None:
        return []
    found: list[str] = []
    dashboards: dict[str | None, LovelaceConfig] = dict(lovelace.dashboards)
    for url_path, config in dashboards.items():
        try:
            data = await config.async_load(False)
        except ConfigNotFound, HomeAssistantError, OSError, ValueError:
            continue
        if is_watchfor_config(data):
            found.append(url_path or "lovelace")
    return found


def _wanted(entry: ConfigEntry[Any]) -> bool:
    return bool(entry.options.get(CONF_SIDEBAR_DASHBOARD, True))


def _set_dashboard_id(
    hass: HomeAssistant, entry: ConfigEntry[Any], dashboard_id: str | None
) -> None:
    data = {k: v for k, v in entry.data.items() if k != CONF_DASHBOARD_ID}
    if dashboard_id:
        data[CONF_DASHBOARD_ID] = dashboard_id
    hass.config_entries.async_update_entry(entry, data=data)


async def async_sync_dashboard(hass: HomeAssistant, entry: ConfigEntry[Any]) -> str:
    """Create or remove our sidebar dashboard to match the option.

    Returns what happened, for logs and tests: ``created``, ``removed``,
    ``kept``, ``user_owned``, ``taken``, ``gone``, ``off`` or ``unavailable``.
    """
    if hass.config.recovery_mode:
        return "unavailable"
    collection = dashboards_collection(hass)
    if collection is None:
        LOGGER.debug("Dashboards are not available; no WatchFor dashboard")
        return "unavailable"
    ours: str | None = entry.data.get(CONF_DASHBOARD_ID)
    exists = ours is not None and ours in collection.data

    if not _wanted(entry):
        if exists:
            await collection.async_delete_item(str(ours))
            _set_dashboard_id(hass, entry, None)
            return "removed"
        if ours is not None:
            _set_dashboard_id(hass, entry, None)
        return "off"

    if exists:
        return "kept"
    if ours is not None:
        # Deleted by hand in Settings › Dashboards: respect that.
        _set_dashboard_id(hass, entry, None)
        hass.config_entries.async_update_entry(
            entry, options={**entry.options, CONF_SIDEBAR_DASHBOARD: False}
        )
        return "gone"
    if await async_find_watchfor_dashboards(hass):
        return "user_owned"
    lovelace = hass.data.get(LOVELACE_DATA)
    if lovelace is not None and DASHBOARD_URL_PATH in lovelace.dashboards:
        return "taken"
    try:
        item = await collection.async_create_item(
            {
                "url_path": DASHBOARD_URL_PATH,
                "title": DASHBOARD_TITLE,
                "icon": DASHBOARD_ICON,
                "show_in_sidebar": True,
                "require_admin": False,
                "allow_single_word": True,
            }
        )
    except HomeAssistantError, probatio.Invalid:
        # The address is in use (a panel, or a YAML dashboard).
        return "taken"
    dashboard_id = str(item["id"])
    _set_dashboard_id(hass, entry, dashboard_id)
    if (
        lovelace is not None
        and (config := lovelace.dashboards.get(item["url_path"])) is not None
    ):
        await config.async_save({"strategy": {"type": DASHBOARD_STRATEGY}})
    return "created"


async def async_remove_dashboard(hass: HomeAssistant, entry: ConfigEntry[Any]) -> str:
    """Remove our dashboard with the integration (never the person's own).

    When another WatchFor organization is still connected and wants the
    dashboard, it takes the dashboard over instead.
    """
    ours: str | None = entry.data.get(CONF_DASHBOARD_ID)
    if ours is None:
        return "none"
    collection = dashboards_collection(hass)
    if collection is None or ours not in collection.data:
        return "none"
    for other in hass.config_entries.async_entries(DOMAIN):
        if (
            other.entry_id != entry.entry_id
            and other.state is ConfigEntryState.LOADED
            and _wanted(other)
            and other.data.get(CONF_DASHBOARD_ID) is None
        ):
            _set_dashboard_id(hass, other, ours)
            return "handed_over"
    await collection.async_delete_item(ours)
    return "removed"
