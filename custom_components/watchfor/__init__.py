"""WatchFor for Home Assistant.

Two-way integration with WatchFor (https://watchfor.io):

* WatchFor → Home Assistant: monitors, hosts and incidents become devices,
  entities, events and actions.
* Home Assistant → WatchFor: one home watches Home Assistant itself, its
  backups, devices and anything the user picks — from outside, so an alert
  still arrives when the power or the internet is gone.
"""

from __future__ import annotations

from typing import Any

from homeassistant.components import persistent_notification
from homeassistant.const import CONF_API_KEY, EVENT_CORE_CONFIG_UPDATE
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.exceptions import (
    ConfigEntryAuthFailed,
    ConfigEntryNotReady,
    OAuth2TokenRequestBaseError,
)
from homeassistant.helpers import (
    config_validation as cv,
    device_registry as dr,
    entity_registry as er,
    issue_registry as ir,
)
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.config_entry_oauth2_flow import OAuth2Session
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.start import async_at_started
from homeassistant.helpers.typing import ConfigType

from . import describe
from .abandoned import async_delete_issues
from .api import (
    WatchForAuthenticationError,
    WatchForClient,
    WatchForConnectionError,
    WatchForError,
)
from .auth import WatchForOAuth2Implementation
from .card import async_register_card
from .const import (
    ACCESS_READ,
    AUTH_OAUTH,
    CONF_ACCESS,
    CONF_AUTH_TYPE,
    CONF_CLIENT_ID,
    CONF_HOME,
    CONF_ORGANIZATION_ID,
    CONF_OUTSIDE_MONITORS,
    CONF_SERVER,
    DATA_FRESH_SETUP,
    DEFAULT_SERVER,
    DOMAIN,
    LOGGER,
    NEW_DEVICE_HOLD_SECONDS,
    PLATFORMS,
    SIGNAL_STATUS_UPDATED,
    USER_AGENT,
    legacy_monitor_ids,
)
from .coordinator import WatchForConfigEntry, WatchForCoordinator
from .dashboard import async_remove_dashboard, async_sync_dashboard
from .entity import device_model, org_device_name
from .errorlog import async_remove_error_log
from .extras import DashboardExtras, async_remove_extras
from .gone import (
    MISSING_ISSUE_PREFIX,
    MOVED_ISSUE_PREFIX,
    NEW_SENSOR_ISSUE_PREFIX,
    WAITING_ISSUE_PREFIX,
)
from .heartbeats import HeartbeatManager, async_delete_monitors
from .home import (
    ISSUE_HOME_BLOCKED,
    ISSUE_HOMES_UNAVAILABLE,
    ISSUE_PAUSED,
    ISSUE_TOO_MANY_CHECKS,
    ISSUE_UNMERGED,
    ISSUE_WAITING_FOR_SLOT,
    NOTICE_LEGACY,
    async_ensure_home_pinger,
    async_remove_home_store,
    async_stop_home_pinger,
)
from .quiet import async_quiet_reload, async_schedule_settle, drop_carries, is_quiet
from .restarts import async_remove_restarts
from .runtime import WatchForRuntime
from .safety import ISSUE_PREFIX as SAFETY_ISSUE_PREFIX
from .sensor import ENABLED_SINCE_0_2_0
from .sensors import async_remove_shared_memory
from .sensors_ws import async_setup_sensors_ws
from .services import async_setup_services
from .settings import async_setup_settings
from .watches import async_remove_memory
from .watches_ws import async_setup_watches_ws
from .websocket import async_setup_websocket
from .z2m import ISSUE_PREFIX as Z2M_ISSUE_PREFIX

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

CONF_REMOVE_MODE = "remove_mode"
# Entity defaults the entry has been brought up to (0.2.0 enabled a few
# sensors that 0.1.0 created disabled).
CONF_DEFAULTS_VERSION = "defaults_version"
DEFAULTS_VERSION = 2


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register actions, websocket commands and the card."""
    async_setup_services(hass)
    async_setup_websocket(hass)
    async_setup_settings(hass)
    async_setup_sensors_ws(hass)
    async_setup_watches_ws(hass)
    await async_register_card(hass)
    return True


def async_build_client(
    hass: HomeAssistant, entry: WatchForConfigEntry
) -> WatchForClient:
    """Build the API client for an entry (API key or OAuth token)."""
    server = entry.data.get(CONF_SERVER, DEFAULT_SERVER)
    session = async_get_clientsession(hass)
    if entry.data.get(CONF_AUTH_TYPE) == AUTH_OAUTH:
        implementation = WatchForOAuth2Implementation(
            hass, server, entry.data[CONF_CLIENT_ID]
        )
        oauth_session = OAuth2Session(hass, entry, implementation)

        async def token() -> str:
            try:
                await oauth_session.async_ensure_token_valid()
            except ConfigEntryAuthFailed as err:
                raise WatchForAuthenticationError(
                    "WatchFor sign-in expired", status=401
                ) from err
            except OAuth2TokenRequestBaseError as err:
                raise WatchForConnectionError(
                    f"Could not refresh the WatchFor sign-in: {err!r}"
                ) from err
            return str(oauth_session.token["access_token"])

        return WatchForClient(
            session,
            token,
            server=server,
            organization_id=entry.data.get(CONF_ORGANIZATION_ID),
            user_agent=USER_AGENT,
        )
    return WatchForClient(
        session,
        entry.data[CONF_API_KEY],
        server=server,
        organization_id=entry.data.get(CONF_ORGANIZATION_ID),
        user_agent=USER_AGENT,
    )


async def async_migrate_entry(hass: HomeAssistant, entry: WatchForConfigEntry) -> bool:
    """Minor version 2 (one mode, 0.7.0): nothing is removed.

    What a monitor per watch needed (``LEGACY_DATA_KEYS``,
    ``LEGACY_OPTION_KEYS``, 0.6's home keys) stays in place: 0.7 never reads
    it, and a downgrade to 0.6.x finds everything as it was. WatchFor
    removes an install's old per-watch monitors itself when its home is
    registered; Home Assistant never deletes or pings them.
    """
    if entry.version > 1:
        # A newer major (a downgrade from a later version): not ours to read.
        return False
    if entry.minor_version < 2:
        hass.config_entries.async_update_entry(entry, minor_version=2)
        LOGGER.debug("WatchFor entry %s: one mode (0.6 keys kept)", entry.title)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: WatchForConfigEntry) -> None:
    """Set up one WatchFor organization."""
    # The dead-man switch first: it needs only the stored ping URL, so an API
    # outage, a 429, a revoked key or an expired sign-in never stops it (and
    # never looks like "Home Assistant offline"). It survives setup retries.
    async_ensure_home_pinger(hass, entry)
    # A quiet reload: what didn't come back is settled in two minutes.
    async_schedule_settle(hass, entry.entry_id)
    client = async_build_client(hass, entry)
    try:
        identity = await client.get_me()
        can_write = identity.can_write
        home_only = identity.home_only
        if entry.data.get(CONF_AUTH_TYPE) == AUTH_OAUTH:
            orgs = await client.list_organizations()
            current = next(
                (
                    o
                    for o in orgs
                    if o.get("id") == entry.data.get(CONF_ORGANIZATION_ID)
                ),
                None,
            )
            if current is None:
                raise ConfigEntryAuthFailed(
                    translation_domain=DOMAIN, translation_key="organization_gone"
                )
            # Owners and admins may change things, as far as the sign-in's
            # access allows (0.7: read + write, this home only, or read).
            role = current.get("role") in ("owner", "admin")
            read_only = entry.data.get(CONF_ACCESS) == ACCESS_READ
            home_only = role and identity.home_only
            can_write = role and not home_only and not read_only
    except WatchForAuthenticationError as err:
        raise ConfigEntryAuthFailed(
            translation_domain=DOMAIN, translation_key="auth_failed"
        ) from err
    except WatchForError as err:
        raise ConfigEntryNotReady(
            translation_domain=DOMAIN,
            translation_key="cannot_connect",
            translation_placeholders={"error": err.message[:200]},
        ) from err

    coordinator = WatchForCoordinator(hass, entry, client)
    coordinator.seed_known_devices()
    fresh: set[str] = hass.data.get(DATA_FRESH_SETUP, set())
    if entry.unique_id in fresh:
        fresh.discard(entry.unique_id)
        coordinator.async_hold_new_devices(NEW_DEVICE_HOLD_SECONDS)
    await coordinator.async_config_entry_first_refresh()
    # 0.7.1 review: a quiet reload goes on from the urgencies last read.
    entry.async_on_unload(coordinator.async_hand_over)

    heartbeats = HeartbeatManager(
        hass, entry, client, can_write=can_write or home_only, home_only=home_only
    )
    entry.runtime_data = WatchForRuntime(
        client=client,
        coordinator=coordinator,
        heartbeats=heartbeats,
        organization_id=entry.data.get(CONF_ORGANIZATION_ID) or entry.unique_id or "",
        organization_name=entry.title,
        can_write=can_write,
        home_only=home_only,
    )
    org_device = dr.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(DOMAIN, f"org_{entry.runtime_data.organization_id}")},
        name=org_device_name(entry.title),
        manufacturer="WatchFor",
        model=device_model(describe.language(hass), "organization"),
        entry_type=dr.DeviceEntryType.SERVICE,
        configuration_url=client.dashboard_url(),
    )
    entry.runtime_data.org_device_id = org_device.id
    extras = DashboardExtras(hass, entry.entry_id)
    await extras.async_load()
    entry.runtime_data.extras = extras
    coordinator.on_resolved = lambda incident: extras.resolved(
        incident, client.dashboard_url(f"/incidents/{incident.id}")
    )
    _async_enable_new_defaults(hass, entry, coordinator)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    # Registered first: a start that fails half-way stops what it started
    # (the error counter on the root logger, listeners, timers) as the
    # failed setup unloads; never left behind for the next setup.
    entry.async_on_unload(heartbeats.async_stop)
    await heartbeats.async_start()

    @callback
    def status_changed() -> None:
        async_dispatcher_send(hass, SIGNAL_STATUS_UPDATED)

    entry.async_on_unload(coordinator.async_add_listener(status_changed))
    status_changed()

    @callback
    def started(_: HomeAssistant) -> None:
        # Dashboards are ready once Home Assistant has started.
        entry.async_create_background_task(
            hass, async_sync_dashboard(hass, entry), "watchfor sidebar dashboard"
        )

    entry.async_on_unload(async_at_started(hass, started))
    # Home Assistant's language changed: built-in watches' names and every
    # text in the new one. A reload (quiet: same boot, last verdicts).
    language = hass.config.language

    @callback
    def config_updated(_: Event[Any]) -> None:
        if hass.config.language != language:
            async_quiet_reload(hass, entry.entry_id)

    entry.async_on_unload(
        hass.bus.async_listen(EVENT_CORE_CONFIG_UPDATE, config_updated)
    )
    LOGGER.debug("WatchFor %s set up: %s watches", entry.title, len(heartbeats.runners))


@callback
def _async_enable_new_defaults(
    hass: HomeAssistant, entry: WatchForConfigEntry, coordinator: WatchForCoordinator
) -> None:
    """Enable the sensors that became default in 0.2.0 (once per entry).

    Only entities Home Assistant disabled because of the old default; a
    sensor the person disabled stays disabled.
    """
    if entry.data.get(CONF_DEFAULTS_VERSION, 1) >= DEFAULTS_VERSION:
        return
    keys = set(ENABLED_SINCE_0_2_0)
    if coordinator.plan is not None and coordinator.plan.allow_prometheus_metrics:
        keys.add("uptime_30d")
    registry = er.async_get(hass)
    for entity in er.async_entries_for_config_entry(registry, entry.entry_id):
        if (
            entity.domain == "sensor"
            and entity.disabled_by is er.RegistryEntryDisabler.INTEGRATION
            and "_monitor_" in entity.unique_id
            and any(entity.unique_id.endswith(f"_{key}") for key in keys)
        ):
            registry.async_update_entity(entity.entity_id, disabled_by=None)
    hass.config_entries.async_update_entry(
        entry, data={**entry.data, CONF_DEFAULTS_VERSION: DEFAULTS_VERSION}
    )


async def async_unload_entry(hass: HomeAssistant, entry: WatchForConfigEntry) -> None:
    """Unload a config entry."""
    await hass.config_entries.async_unload_platforms_or_raise(entry, PLATFORMS)
    # A clean stop, saved at once (the next setup is no unexpected restart).
    await entry.runtime_data.heartbeats.restarts.async_clean_stop()
    # 0.7.2: the error log's hour so far, for the next setup (a reload).
    await entry.runtime_data.heartbeats.errors.async_stop()
    async_stop_home_pinger(hass, entry.entry_id)
    if not is_quiet(hass, entry.entry_id):
        # Not a quiet reload: nothing may go on from an earlier one.
        drop_carries(hass, entry.entry_id)
    if entry.disabled_by is not None:
        # Disabled (not reloading): its suggestions would go stale.
        async_delete_issues(hass, entry.entry_id)


async def async_remove_entry(hass: HomeAssistant, entry: WatchForConfigEntry) -> None:
    """Delete (or pause) the home and the from-outside checks this entry made.

    Also removes the sidebar dashboard this entry created (never a dashboard
    the person made).
    """
    async_stop_home_pinger(hass, entry.entry_id)
    async_delete_issues(hass, entry.entry_id)
    drop_carries(hass, entry.entry_id)
    prefixes = tuple(
        f"{prefix}_{entry.entry_id}_"
        for prefix in (
            MISSING_ISSUE_PREFIX,
            MOVED_ISSUE_PREFIX,
            NEW_SENSOR_ISSUE_PREFIX,
            WAITING_ISSUE_PREFIX,
            SAFETY_ISSUE_PREFIX,
        )
    )
    for name in (
        ISSUE_UNMERGED,
        ISSUE_WAITING_FOR_SLOT,
        ISSUE_HOMES_UNAVAILABLE,
        ISSUE_HOME_BLOCKED,
        ISSUE_TOO_MANY_CHECKS,
        ISSUE_PAUSED,
    ):
        ir.async_delete_issue(hass, DOMAIN, f"{name}_{entry.entry_id}")
    # "Your old WatchFor monitors were replaced" goes with the entry.
    persistent_notification.async_dismiss(hass, NOTICE_LEGACY.format(entry.entry_id))
    others = [
        e
        for e in hass.config_entries.async_entries(DOMAIN)
        if e.entry_id != entry.entry_id
    ]
    for domain, issue_id in list(ir.async_get(hass).issues):
        if domain == DOMAIN and (
            issue_id.startswith(prefixes)
            # One Zigbee2MQTT tip per install: it goes with the last entry.
            or (not others and issue_id.startswith(f"{Z2M_ISSUE_PREFIX}_"))
        ):
            ir.async_delete_issue(hass, DOMAIN, issue_id)
    await async_remove_memory(hass, entry.entry_id)
    await async_remove_shared_memory(hass, entry.entry_id)
    await async_remove_extras(hass, entry.entry_id)
    await async_remove_dashboard(hass, entry)
    await async_remove_home_store(hass, entry.entry_id)
    await async_remove_restarts(hass, entry.entry_id)
    await async_remove_error_log(hass, entry.entry_id)
    home = entry.data.get(CONF_HOME) or {}
    home_id = str(home.get("id") or "")
    outside = [str(m) for m in entry.data.get(CONF_OUTSIDE_MONITORS) or []]
    if not home_id:
        # No home (Homes not available, or removed in WatchFor): 0.6's
        # monitors per watch would never be pinged again and alert, so they
        # go (or pause) with the entry, as in 0.6.x.
        outside += [m for m in legacy_monitor_ids(entry.data) if m not in outside]
    if not outside and not home_id:
        return
    mode = entry.options.get(CONF_REMOVE_MODE, "delete")
    if mode == "keep":
        return
    client = async_build_client(hass, entry)
    if home_id:
        # "delete": the home goes with its monitor, uptime, incidents and
        # rules; "pause": the home stops alerting and keeps all of it.
        try:
            if mode == "delete":
                await client.delete_home(home_id)
            else:
                await client.pause_home(home_id)
        except WatchForError as err:
            LOGGER.warning("Could not %s the WatchFor home: %s", mode, err.message)
    await async_delete_monitors(client, outside, pause_only=mode == "pause")


async def async_remove_config_entry_device(
    hass: HomeAssistant, entry: WatchForConfigEntry, device: dr.DeviceEntry
) -> bool:
    """Allow deleting devices of monitors/hosts Home Assistant no longer shows."""
    runtime = getattr(entry, "runtime_data", None)
    data = runtime.coordinator.data if runtime is not None else None
    for domain, identifier in device.identifiers:
        if domain != DOMAIN:
            continue
        if identifier.startswith("org_"):
            return False
        if data is None:
            return True
        if identifier.removeprefix("monitor_") in data.monitors:
            return False
        if identifier.removeprefix("host_") in data.hosts:
            return False
    return True
