"""Setup: sign in (or paste a key) → what should WatchFor watch? → done.

1. Connect — "Sign in with WatchFor (or create a free account)" via OAuth,
   or paste an API key (advanced: another server).
2. We look around: the plan's free monitor slots, what the home has (leak
   sensors, smoke alarms, a freezer…), and whether Home Assistant answers
   from the internet (a real check from WatchFor's probes).
3. One form with sensible, pre-ticked defaults and a "Start monitoring"
   button; the monitors are created in WatchFor right there.
"""

from __future__ import annotations

import asyncio
import base64
from collections.abc import Mapping
from dataclasses import replace
import hashlib
import json
import logging
import re
import time
from typing import Any, Final, override
from urllib.parse import urlsplit

from homeassistant.config_entries import (
    SOURCE_REAUTH,
    SOURCE_RECONFIGURE,
    ConfigEntry,
    ConfigEntryState,
    ConfigFlowResult,
)
from homeassistant.const import CONF_API_KEY, EVENT_HOMEASSISTANT_STOP
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.data_entry_flow import FlowResultType, section
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.config_entry_oauth2_flow import AbstractOAuth2FlowHandler
from homeassistant.helpers.selector import (
    BooleanSelector,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)
from homeassistant.util import dt as dt_util
import probatio

from . import describe
from .api import (
    Home,
    Plan,
    WatchForAuthenticationError,
    WatchForClient,
    WatchForError,
    WatchForForbiddenError,
    WatchForNotFoundError,
    WatchForRateLimitError,
    normalize_server,
)
from .auth import (
    SCOPES_BY_ACCESS,
    OAuthUnavailableError,
    WatchForOAuth2Implementation,
    async_forget_client_id,
    async_get_client_id,
    async_offers_home_only,
)
from .const import (
    ACCESS_HOME_ONLY,
    ACCESS_READ,
    ACCESS_WRITE,
    ALL_PRESETS,
    API_KEYS_PATH,
    AUTH_API_KEY,
    AUTH_OAUTH,
    CONF_ACCESS,
    CONF_AUTH_TYPE,
    CONF_BATTERY_INTEGRATIONS_EXCLUDED,
    CONF_CLIENT_ID,
    CONF_DEVICE_INTEGRATIONS_EXCLUDED,
    CONF_EXTRA_TAGS,
    CONF_HOME,
    CONF_IGNORE_ORPHANED,
    CONF_MONITOR_SCOPE,
    CONF_MONITOR_TAGS,
    CONF_ORGANIZATION_ID,
    CONF_ORGANIZATION_NAME,
    CONF_OUTSIDE_MONITORS,
    CONF_PRESETS,
    CONF_PRIVATE_MODE,
    CONF_SERVER,
    CONF_SHOW_HOSTS,
    CONF_SHOW_MONITORS,
    CONF_SIDEBAR_DASHBOARD,
    CONF_WATCHES,
    DATA_FRESH_SETUP,
    DEFAULT_BATTERY_INTEGRATIONS_EXCLUDED,
    DEFAULT_SERVER,
    DOMAIN,
    PRESET_ALIVE,
    PRESET_BACKUPS,
    PRESET_DEVICE_HEALTH,
    PRESET_SYSTEM_HEALTH,
    PRESET_ZIGBEE,
    PRIVACY_URL,
    REAUTH_HOME,
    SCOPE_ALL,
    SCOPE_TAGS,
    SIGNUP_PATH,
    SMART_SCOPE_LIMIT,
    TAG_HOME_ASSISTANT,
    USER_AGENT,
    home_url,
    markdown_text,
)
from .discovery import Suggestion, async_discover, battery_count
from .heartbeats import async_monitor_tags, monitor_name
from .home import (
    REFUSAL_KEYS,
    STATE_PAUSED,
    STATE_WAITING_FOR_SLOT,
    assign_check_keys,
    async_instance_hash,
    check_defs,
    home_data,
    home_name,
    registration_body,
    watched_lines,
)
from .home_report import clean_text
from .options_flow import (
    CONF_DEVICE_INTEGRATIONS,
    WatchForOptionsFlow,
    device_integrations_field,
    excluded_integrations,
)
from .outside import Diagnosis, Region, async_diagnose, async_pick_region, public_url
from .watches import BackupEvaluator
from .zigbee import KIND_Z2M, ZigbeeCoordinator, async_find_coordinators

_LOGGER = logging.getLogger(__name__)

# The server's feature for setting up email/Telegram/app alerts from here.
ALERT_ROUTE: Final = "alert_route"

# The links WatchFor may hand out (contract rest.ts): Home Assistant opens
# nothing else.
TELEGRAM_LINK_RE = re.compile(
    r"https://t\.me/[A-Za-z0-9_]{5,32}\?start=[A-Za-z0-9_-]{1,64}", re.ASCII
)
PLAY_URL_RE = re.compile(
    r"https://play\.google\.com/store/apps/details\?id=io\.watchfor\.android"
    r"(?:&[A-Za-z0-9._~%=-]{1,100})?",
    re.ASCII,
)
QR_URL_RE = re.compile(
    r"(https://[a-z0-9.-]{1,253}(?::[0-9]{1,5})?)"
    r"/api/v1/homes/[0-9a-f-]{36}/alert-route/app-qr\.png",
    re.ASCII,
)

CONF_OUTSIDE = "outside_checks"
# Telegram pairing in the onboarding: look every 5 s, for up to 5 minutes.
TELEGRAM_POLL_SECONDS = 5.0
TELEGRAM_WAIT_SECONDS = 300.0
CONF_CHECK_REACHABLE = "check_reachable"
CONF_SUGGESTIONS = "suggestions"
OUTSIDE_INTERVAL = 300
# The from-outside checks: one for the address, one for its certificate.
OUTSIDE_MONITORS = 2


def _said(err: WatchForError) -> str:
    """WatchFor's reason, as text (the menu escapes it where it shows it)."""
    return clean_text(err.message, 200) or f"HTTP {err.status}"


def valid_server(server: str) -> bool:
    """Https only; plain http only for a server on this machine."""
    parts = urlsplit(server.strip())
    host = (parts.hostname or "").lower()
    if parts.scheme == "https" and host:
        return True
    return parts.scheme == "http" and host in ("localhost", "127.0.0.1", "::1")


def _zigbee_default(hass: HomeAssistant, coordinators: list[ZigbeeCoordinator]) -> bool:
    """Tick the Zigbee watch for a Zigbee2MQTT bridge or a running ZHA."""
    for coordinator in coordinators:
        if coordinator.kind == KIND_Z2M:
            return True
        entry = hass.config_entries.async_get_entry(str(coordinator.config_entry_id))
        if entry is not None and entry.state is ConfigEntryState.LOADED:
            return True
    return False


class WatchForConfigFlow(AbstractOAuth2FlowHandler, domain=DOMAIN):
    """Config flow for WatchFor."""

    DOMAIN = DOMAIN
    # 0.7.0: minor 2 (one mode). The major stays 1, so 0.6.x still loads the
    # entry after a downgrade (Home Assistant refuses a newer major).
    VERSION = 1
    MINOR_VERSION = 2

    def __init__(self) -> None:
        """Initialize."""
        super().__init__()
        self._server = DEFAULT_SERVER
        self._entry_data: dict[str, Any] = {}
        self._client: WatchForClient | None = None
        self._organizations: list[dict[str, Any]] = []
        # The home may be registered and changed (read + write, or "Read +
        # this home only"); ``_home_only``: nothing else may (0.7).
        self._can_write = True
        self._home_only = False
        # The access chosen for a sign-in (None: not asked, or not offered).
        self._access: str | None = None
        self._plan: Plan | None = None
        self._monitor_count = 0
        self._host_count = 0
        self._suggestions: list[Suggestion] = []
        self._diagnosis: Diagnosis | None = None
        self._public_url: str | None = None
        self._package_input: dict[str, Any] = {}
        self._region: Region | None = None
        self._analyze_task: asyncio.Task[None] | None = None
        self._created: list[str] = []
        # One home, one channel (0.6.0): the home WatchFor registered, the
        # options to create the entry with, and the onboarding's last word.
        self._home: Home | None = None
        # The entry was made (else closing the flow removes the new home).
        self._finished = False
        # This flow's POST created the home (never remove one that existed),
        # or resumed a paused one (paused again if the setup is closed).
        self._home_created = False
        self._home_resumed = False
        # A paused home that could not be resumed: no alerts until it is.
        self._home_paused = False
        # GET or POST /homes said 404: no homes for this organization yet.
        self._homes_unavailable = False
        # POST /homes refused (403): WatchFor's reason, as text.
        self._refused_reason = ""
        self._options: dict[str, Any] = {}
        self._onboarding_result = ""
        self._telegram_task: asyncio.Task[bool] | None = None
        self._telegram_link = ""
        self._app_links: dict[str, str] = {}
        # Private mode, as chosen in setup (off unless chosen).
        self._private = False

    @property
    @override
    def logger(self) -> logging.Logger:
        return _LOGGER

    @staticmethod
    @callback
    @override
    def async_get_options_flow(config_entry: ConfigEntry) -> WatchForOptionsFlow:
        return WatchForOptionsFlow()

    # ------------------------------------------------------------ step 1

    @override
    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Choose how to connect."""
        options = ["oauth", "api_key"]
        return self.async_show_menu(
            step_id="user",
            menu_options=options,
            description_placeholders={"signup_url": self._signup_url()},
        )

    def _signup_url(self) -> str:
        return f"{self._server}{SIGNUP_PATH}"

    async def async_step_oauth(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Sign in with WatchFor (OAuth 2.1 + PKCE, dynamic registration).

        Where the server offers "Read + this home only", the person picks
        the access first; elsewhere it is read + write, as before.
        """
        if self._access is None and await async_offers_home_only(
            self.hass, self._server
        ):
            return await self.async_step_access()
        return await self._async_sign_in(self._access or ACCESS_WRITE)

    async def async_step_access(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """What may Home Assistant change in WatchFor (where it is offered)."""
        return self.async_show_menu(
            step_id="access",
            menu_options=["access_write", "access_home_only", "access_read"],
        )

    async def async_step_access_write(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Read + write: the home, monitors, incidents and maintenance."""
        return await self._async_sign_in(ACCESS_WRITE)

    async def async_step_access_home_only(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Read, and change only this home (``homes:own``)."""
        return await self._async_sign_in(ACCESS_HOME_ONLY)

    async def async_step_access_read(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Read only: monitors in Home Assistant, no home in WatchFor."""
        return await self._async_sign_in(ACCESS_READ)

    async def _async_sign_in(self, access: str) -> ConfigFlowResult:
        self._access = access
        try:
            client_id = await async_get_client_id(
                self.hass, self._server, home_only=access == ACCESS_HOME_ONLY
            )
        except OAuthUnavailableError, RuntimeError:
            return self.async_abort(reason="oauth_unavailable")
        self.flow_impl = WatchForOAuth2Implementation(
            self.hass, self._server, client_id, SCOPES_BY_ACCESS[access]
        )
        self._entry_data = {
            CONF_AUTH_TYPE: AUTH_OAUTH,
            CONF_SERVER: self._server,
            CONF_CLIENT_ID: client_id,
            CONF_ACCESS: access,
        }
        return await self.async_step_auth()

    @override
    async def async_step_creation(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Exchange the code; on failure, register a fresh client next time."""
        result = await super().async_step_creation(user_input)
        if result["type"] is FlowResultType.ABORT:
            await async_forget_client_id(self.hass, self._server)
        return result

    @override
    async def async_step_authorize_rejected(
        self, data: None = None
    ) -> ConfigFlowResult:
        """WatchFor refused (e.g. invalid_client): start clean next time."""
        await async_forget_client_id(self.hass, self._server)
        return await super().async_step_authorize_rejected(data)

    @override
    async def async_oauth_create_entry(self, data: dict[str, Any]) -> ConfigFlowResult:
        """Signed in: pick the organization, then continue the setup."""
        self._entry_data.update(data)
        token = str(data["token"]["access_token"])

        async def provider() -> str:
            return token

        self._client = WatchForClient(
            async_get_clientsession(self.hass),
            provider,
            server=self._server,
            user_agent=USER_AGENT,
        )
        try:
            self._organizations = await self._client.list_organizations()
        except WatchForError:
            return self.async_abort(reason="cannot_connect")
        if not self._organizations:
            return self.async_abort(reason="no_organization")
        if len(self._organizations) == 1:
            return await self._async_use_organization(self._organizations[0])
        return await self.async_step_organization()

    async def async_step_organization(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Several organizations: which one should this home use?"""
        if user_input is not None:
            org = next(
                o
                for o in self._organizations
                if o.get("id") == user_input["organization"]
            )
            return await self._async_use_organization(org)
        default = next(
            (o["id"] for o in self._organizations if o.get("is_default")),
            self._organizations[0]["id"],
        )
        return self.async_show_form(
            step_id="organization",
            data_schema=probatio.Schema(
                {
                    probatio.Required("organization", default=default): SelectSelector(
                        SelectSelectorConfig(
                            options=[
                                SelectOptionDict(
                                    value=str(o["id"]),
                                    label=f"{o.get('name')} ({o.get('plan')}, {o.get('role')})",
                                )
                                for o in self._organizations
                            ],
                            mode=SelectSelectorMode.LIST,
                        )
                    )
                }
            ),
        )

    async def _async_use_organization(self, org: Mapping[str, Any]) -> ConfigFlowResult:
        assert self._client is not None
        self._client.organization_id = str(org["id"])
        # Owners and admins may change things, as far as the access allows.
        self._can_write = (
            org.get("role") in ("owner", "admin") and self._access != ACCESS_READ
        )
        self._home_only = self._can_write and self._access == ACCESS_HOME_ONLY
        self._entry_data[CONF_ORGANIZATION_ID] = str(org["id"])
        self._entry_data[CONF_ORGANIZATION_NAME] = str(org.get("name") or "WatchFor")
        return await self._async_after_auth()

    async def async_step_api_key(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Paste an API key (advanced: another WatchFor server)."""
        errors: dict[str, str] = {}
        if user_input is not None:
            key = user_input[CONF_API_KEY].strip()
            server = (user_input.get("advanced") or {}).get(CONF_SERVER) or self._server
            if not valid_server(server):
                errors["base"] = "invalid_server"
                return await self._api_key_form(errors)
            self._server = normalize_server(server)
            client = WatchForClient(
                async_get_clientsession(self.hass),
                key,
                server=self._server,
                user_agent=USER_AGENT,
            )
            try:
                identity = await client.get_me()
            except WatchForAuthenticationError:
                errors["base"] = "invalid_auth"
            except WatchForError:
                errors["base"] = "cannot_connect"
            else:
                if not identity.organization.id:
                    errors["base"] = "invalid_auth"
                else:
                    client.organization_id = identity.organization.id
                    self._client = client
                    # A key's own scope decides (0.7: "homes:own" changes
                    # only this home).
                    self._can_write = identity.can_write or identity.home_only
                    self._home_only = identity.home_only
                    self._entry_data = {
                        CONF_AUTH_TYPE: AUTH_API_KEY,
                        CONF_SERVER: self._server,
                        CONF_API_KEY: key,
                        CONF_ORGANIZATION_ID: identity.organization.id,
                        CONF_ORGANIZATION_NAME: identity.organization.name,
                    }
                    if not self._can_write and self.source not in (
                        SOURCE_REAUTH,
                        SOURCE_RECONFIGURE,
                    ):
                        return await self.async_step_read_only()
                    return await self._async_after_auth()
        return await self._api_key_form(errors)

    async def _api_key_form(self, errors: dict[str, str]) -> ConfigFlowResult:
        # Which key to make: read + write, or (where the server offers it)
        # one of three accesses.
        offers = await async_offers_home_only(self.hass, self._server)
        return self.async_show_form(
            step_id="api_key",
            data_schema=probatio.Schema(
                {
                    probatio.Required(probatio.Secret(CONF_API_KEY)): TextSelector(
                        TextSelectorConfig(type=TextSelectorType.PASSWORD)
                    ),
                    probatio.Optional("advanced"): section(
                        probatio.Schema(
                            {
                                probatio.Optional(
                                    CONF_SERVER, default=self._server
                                ): TextSelector(
                                    TextSelectorConfig(type=TextSelectorType.URL)
                                )
                            }
                        ),
                        {"collapsed": True},
                    ),
                }
            ),
            errors=errors,
            description_placeholders={
                "keys_url": f"{self._server}{API_KEYS_PATH}",
                "signup_url": self._signup_url(),
                "scopes": describe.text(
                    describe.language(self.hass),
                    "key_scopes_choice" if offers else "key_scopes_write",
                ),
            },
        )

    async def async_step_read_only(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Explain what a read-only key can and cannot do."""
        if user_input is not None:
            return await self._async_after_auth()
        return self.async_show_form(
            step_id="read_only",
            data_schema=probatio.Schema({}),
            description_placeholders={"keys_url": f"{self._server}{API_KEYS_PATH}"},
        )

    async def _async_after_auth(self) -> ConfigFlowResult:
        org_id = self._entry_data[CONF_ORGANIZATION_ID]
        if self.source in (SOURCE_REAUTH, SOURCE_RECONFIGURE):
            entry = (
                self._get_reauth_entry()
                if self.source == SOURCE_REAUTH
                else self._get_reconfigure_entry()
            )
            if entry.unique_id != org_id:
                return self.async_abort(reason="wrong_organization")
            # A new sign-in or key: the home is asked for again at once (a
            # refusal before is the old credential's).
            home = {
                k: v
                for k, v in (entry.data.get(CONF_HOME) or {}).items()
                if k not in REFUSAL_KEYS
            }
            updates = dict(self._entry_data)
            if CONF_HOME in entry.data:
                updates[CONF_HOME] = home
            return self.async_update_reload_and_abort(entry, data_updates=updates)
        await self.async_set_unique_id(org_id)
        self._abort_if_unique_id_configured()
        return await self.async_step_analyze()

    # ------------------------------------------------------------ step 2

    async def async_step_analyze(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Look at the plan, the home and the internet address."""
        if self._analyze_task is not None and self._analyze_task.done():
            self._analyze_task = None
            return self.async_show_progress_done(
                next_step_id="homes_unavailable"
                if self._homes_unavailable
                else "package"
            )
        if self._analyze_task is None:
            self._analyze_task = self.hass.async_create_task(
                self._async_analyze(), "watchfor setup analysis"
            )
        return self.async_show_progress(
            step_id="analyze",
            progress_action="analyze",
            progress_task=self._analyze_task,
        )

    async def _async_analyze(self) -> None:
        client = self._client
        assert client is not None
        self._suggestions = async_discover(self.hass)
        try:
            self._plan = await client.get_plan()
        except WatchForError:
            self._plan = None
        try:
            summary = await client.get_summary()
            self._monitor_count = summary.monitors_total
            self._host_count = summary.hosts_total
        except WatchForError:
            self._monitor_count = self._plan.monitors_used if self._plan else 0
        # Nothing about the home's address is sent here: the outside-in check
        # runs only if the person ticks it on the next form.
        self._public_url = public_url(self.hass)
        if self._can_write:
            # Homes for this organization? Said before the questions (one
            # read; the home is still asked for at the end).
            try:
                await client.list_homes(max_items=1)
            except WatchForNotFoundError:
                self._homes_unavailable = True
            except WatchForError as err:
                _LOGGER.debug("Homes not listed at setup: %s", err)

    async def async_step_homes_unavailable(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """No WatchFor Homes for this organization yet: said before anything."""
        if user_input is not None:
            return await self.async_step_package()
        return self.async_show_form(
            step_id="homes_unavailable",
            data_schema=probatio.Schema({}),
            description_placeholders={
                "organization": markdown_text(
                    self._entry_data.get(CONF_ORGANIZATION_NAME) or "WatchFor"
                )
            },
        )

    # ------------------------------------------------------------ step 3

    def _package_schema(self) -> probatio.Schema:
        backups_ready = BackupEvaluator(self.hass, PRESET_BACKUPS, "", {}).scheduled
        fields: dict[Any, Any] = {}
        if self._can_write:
            fields[probatio.Required(PRESET_ALIVE, default=True)] = BooleanSelector()
            fields[probatio.Required(PRESET_BACKUPS, default=backups_ready)] = (
                BooleanSelector()
            )
            fields[probatio.Required(PRESET_DEVICE_HEALTH, default=True)] = (
                BooleanSelector()
            )
            fields[probatio.Required(PRESET_SYSTEM_HEALTH, default=True)] = (
                BooleanSelector()
            )
            if coordinators := async_find_coordinators(self.hass):
                fields[
                    probatio.Required(
                        PRESET_ZIGBEE, default=_zigbee_default(self.hass, coordinators)
                    )
                ] = BooleanSelector()
            if self._suggestions:
                fields[
                    probatio.Optional(
                        CONF_SUGGESTIONS,
                        default=[s.key for s in self._suggestions],
                    )
                ] = SelectSelector(
                    SelectSelectorConfig(
                        options=[
                            SelectOptionDict(
                                value=s.key, label=f"{s.label} — {s.preview}"
                            )
                            for s in self._suggestions
                        ],
                        multiple=True,
                        mode=SelectSelectorMode.LIST,
                    )
                )
            if self._public_url:
                fields[probatio.Required(CONF_CHECK_REACHABLE, default=False)] = (
                    BooleanSelector()
                )
        fields[probatio.Required(CONF_SHOW_MONITORS, default=True)] = BooleanSelector()
        fields[probatio.Required(CONF_SIDEBAR_DASHBOARD, default=True)] = (
            BooleanSelector()
        )
        if self._can_write:
            selector, ticked, _ = device_integrations_field(self.hass, [])
            fields[probatio.Optional("advanced")] = section(
                probatio.Schema(
                    {
                        probatio.Optional(
                            CONF_DEVICE_INTEGRATIONS, default=ticked
                        ): selector,
                        probatio.Required(
                            CONF_IGNORE_ORPHANED, default=True
                        ): BooleanSelector(),
                        probatio.Optional(CONF_EXTRA_TAGS, default=[]): TextSelector(
                            TextSelectorConfig(multiple=True)
                        ),
                    }
                ),
                {"collapsed": True},
            )
        if self._monitor_count + self._host_count > SMART_SCOPE_LIMIT:
            fields[probatio.Required(CONF_MONITOR_SCOPE, default=SCOPE_TAGS)] = (
                SelectSelector(
                    SelectSelectorConfig(
                        options=[SCOPE_TAGS, SCOPE_ALL],
                        translation_key="monitor_scope",
                        mode=SelectSelectorMode.LIST,
                    )
                )
            )
        return probatio.Schema(fields)

    def _package_placeholders(self) -> dict[str, str]:
        plan = self._plan
        if plan is None or plan.max_monitors is None or plan.max_monitors < 0:
            slots = "∞"
            limit = "∞"
        else:
            slots = str(plan.monitors_left)
            limit = str(plan.max_monitors)
        lang = describe.language(self.hass)
        if self._public_url is None:
            outside = describe.text(lang, "outside_not_public")
        else:
            outside = describe.text(lang, "outside_ask", url=self._public_url)
        found = [s.found for s in self._suggestions]
        if names := sorted(
            {
                c.name
                for c in async_find_coordinators(self.hass)
                if _zigbee_default(self.hass, [c])
            }
        ):
            found.insert(0, describe.text(lang, "zigbee_found", names=", ".join(names)))
        used = str(plan.monitors_used if plan else self._monitor_count)
        return {
            # One home, however many watches it has.
            "plan_line": describe.text(
                lang,
                "plan_line_home",
                plan=markdown_text(plan.name) if plan else "?",
                used=used,
                limit=limit,
                free_slots=slots,
            ),
            "plan": markdown_text(plan.name) if plan else "?",
            "used": used,
            "limit": limit,
            "free_slots": slots,
            "monitors": str(self._monitor_count),
            "hosts": str(self._host_count),
            "found": ", ".join(found) or "—",
            "batteries": describe.plural(
                lang, "battery_device", battery_count(self.hass)
            ),
            "url": self._public_url or "—",
            "outside": outside,
            "home": self.hass.config.location_name or "Home",
            "privacy_url": PRIVACY_URL,
        }

    def _package_busy(self, error: str = "homes_busy") -> ConfigFlowResult:
        """The same choices again, to submit once more.

        WatchFor said "too many requests", or couldn't make the home now.
        """
        placeholders = self._package_placeholders()
        placeholders.setdefault("needed", "0")
        return self.async_show_form(
            step_id="package",
            data_schema=self.add_suggested_values_to_schema(
                self._package_schema(), self._package_input
            ),
            errors={"base": error},
            description_placeholders=placeholders,
            last_step=True,
        )

    async def async_step_package(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """What should WatchFor watch? (pre-ticked; one click to start)."""
        placeholders = self._package_placeholders()
        if user_input is not None:
            # A home is one slot, however many watches it has.
            self._package_input = dict(user_input)
            if user_input.get(CONF_CHECK_REACHABLE) and self._public_url:
                return await self.async_step_outside()
            return await self.async_step_privacy()
        placeholders.setdefault("needed", "0")
        return self.async_show_form(
            step_id="package",
            data_schema=self.add_suggested_values_to_schema(
                self._package_schema(), user_input or {}
            ),
            description_placeholders=placeholders,
            last_step=True,
        )

    async def async_step_outside(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """The person agreed: check the public address once from outside."""
        client = self._client
        assert client is not None
        if user_input is not None:
            merged = {**self._package_input, **user_input}
            plan = self._plan
            if (
                plan is not None
                and plan.monitors_left is not None
                and plan.monitors_left < OUTSIDE_MONITORS
            ):
                # Two monitors that don't fit the plan: not made.
                merged[CONF_OUTSIDE] = False
            self._package_input = merged
            return await self.async_step_privacy()
        if self._diagnosis is None:
            self._diagnosis = await async_diagnose(client, self._public_url)
            if self._diagnosis.reachable:
                self._region = await async_pick_region(self.hass, client)
        lang = describe.language(self.hass)
        diagnosis = self._diagnosis
        fields: dict[Any, Any] = {}
        if diagnosis.reachable and self._region is not None:
            result = describe.text(
                lang,
                "outside_reachable",
                url=diagnosis.url,
                region=markdown_text(self._region.name),
            )
            fields[probatio.Required(CONF_OUTSIDE, default=True)] = BooleanSelector()
        else:
            result = describe.text(
                lang,
                "outside_unreachable",
                url=diagnosis.url,
                # The checking server's own words: text, never Markdown.
                detail=markdown_text(diagnosis.message),
            )
        return self.async_show_form(
            step_id="outside",
            data_schema=probatio.Schema(fields),
            description_placeholders={
                "result": result,
                "region": markdown_text(self._region.name) if self._region else "—",
            },
            last_step=True,
        )

    async def async_step_privacy(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Sensor names in WatchFor, or private (verdicts and counts only)?"""
        if not self._can_write:
            # A read-only key sends nothing about the home.
            return await self._async_start_monitoring(self._package_input)
        return self.async_show_menu(
            step_id="privacy",
            menu_options=["share_names", "private_names"],
            description_placeholders={"privacy_url": PRIVACY_URL},
        )

    async def async_step_share_names(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Reports name the sensors, rooms and battery levels."""
        return await self._async_start_monitoring(self._package_input)

    async def async_step_private_names(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Private mode: names stay in Home Assistant."""
        self._private = True
        return await self._async_start_monitoring(self._package_input)

    async def _async_start_monitoring(
        self, user_input: Mapping[str, Any]
    ) -> ConfigFlowResult:
        client = self._client
        assert client is not None
        presets = {key: bool(user_input.get(key)) for key in ALL_PRESETS}
        advanced = user_input.get("advanced") or {}
        chosen = set(user_input.get(CONF_SUGGESTIONS) or [])
        watches = [dict(s.spec) for s in self._suggestions if s.key in chosen]
        options: dict[str, Any] = {
            CONF_PRESETS: presets,
            CONF_WATCHES: watches,
            CONF_SHOW_MONITORS: bool(user_input.get(CONF_SHOW_MONITORS, True)),
            CONF_SHOW_HOSTS: True,
            CONF_MONITOR_SCOPE: user_input.get(CONF_MONITOR_SCOPE, SCOPE_ALL),
            CONF_MONITOR_TAGS: [TAG_HOME_ASSISTANT],
            CONF_SIDEBAR_DASHBOARD: bool(user_input.get(CONF_SIDEBAR_DASHBOARD, True)),
            CONF_EXTRA_TAGS: [
                str(t).strip().lower()
                for t in advanced.get(CONF_EXTRA_TAGS) or []
                if str(t).strip()
            ],
            CONF_IGNORE_ORPHANED: bool(advanced.get(CONF_IGNORE_ORPHANED, True)),
            CONF_PRIVATE_MODE: self._private,
            # Phones' batteries running low is normal: not device health.
            CONF_BATTERY_INTEGRATIONS_EXCLUDED: list(
                DEFAULT_BATTERY_INTEGRATIONS_EXCLUDED
            ),
        }
        if CONF_DEVICE_INTEGRATIONS in advanced:
            _, _, listed = device_integrations_field(self.hass, [])
            options[CONF_DEVICE_INTEGRATIONS_EXCLUDED] = excluded_integrations(
                listed, advanced[CONF_DEVICE_INTEGRATIONS], []
            )
        # Check keys before WatchFor knows any: Safety watches take their
        # kind's preset key (named "Water leak" even in private mode).
        assign_check_keys(self.hass, options[CONF_WATCHES], set())
        if self._can_write:
            try:
                self._home = await self._async_register_home(client, options)
            except WatchForRateLimitError:
                return self._package_busy()
            except WatchForForbiddenError as err:
                # This key or sign-in may not add homes (a member, a read
                # scope, a "this home only" key of another install): say
                # WatchFor's reason; finish without a home, or go back.
                self._refused_reason = clean_text(err.message, 300) or "HTTP 403"
                self._options = options
                return await self.async_step_home_refused()
            except WatchForError as err:
                # Not "no homes": an outage or a refusal. Nothing was made,
                # the person submits again.
                _LOGGER.debug("Home not registered at setup: %s", err)
                return self._package_busy("cannot_connect")
        outside = bool(
            user_input.get(CONF_OUTSIDE)
            and self._diagnosis
            and self._region
            # "Read + this home only" may not make other monitors.
            and not self._home_only
        )
        if self._home is not None:
            # One channel for the whole home: no monitor per watch.
            home = self._home
            self._entry_data[CONF_HOME] = {
                **home_data(home, previous={}),
                "registered": sorted(d.key for d in check_defs(self.hass, options)),
                "private_sent": self._private,
                # What WatchFor did with this install's old monitors: told
                # once, after setup (home.py).
                **(
                    {"legacy_removed": home.legacy_removed}
                    if home.legacy_removed
                    else {}
                ),
                **({"legacy_paused": home.legacy_paused} if home.legacy_paused else {}),
            }
            if outside:
                await self._async_create_outside(client, options)
            self._options = options
            return await self.async_step_watched()
        # No home: a read-only connection, or no homes for this organization
        # yet (Repairs says so; asked again once a day).
        if self._homes_unavailable:
            self._entry_data[CONF_HOME] = {
                "unavailable": True,
                "unavailable_at": dt_util.utcnow().isoformat(),
            }
        if outside and self._can_write:
            await self._async_create_outside(client, options)
        return self._create_without_home(
            options, "created_no_home" if self._can_write else "created_read_only"
        )

    def _create_without_home(
        self, options: dict[str, Any], description: str, **placeholders: str
    ) -> ConfigFlowResult:
        title = self._entry_data.get(CONF_ORGANIZATION_NAME) or "WatchFor"
        if self.unique_id:
            self.hass.data.setdefault(DATA_FRESH_SETUP, set()).add(self.unique_id)
        self._finished = True
        return self.async_create_entry(
            title=title,
            data=self._entry_data,
            options=options,
            description=description,
            description_placeholders={
                "created": self._created_lines(),
                "privacy_url": PRIVACY_URL,
                "dashboard_url": f"{self._server}/dashboard",
                **placeholders,
            },
        )

    async def async_step_home_refused(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """WatchFor refused to add the home (403): its reason, and two ways on."""
        return self.async_show_menu(
            step_id="home_refused",
            menu_options=["refused_finish", "refused_back"],
            description_placeholders={"reason": markdown_text(self._refused_reason)},
        )

    async def async_step_refused_finish(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Finish without a home: Repairs offers to reconnect (asked daily)."""
        self._entry_data[CONF_HOME] = {
            "blocked": True,
            "blocked_at": dt_util.utcnow().isoformat(),
            "blocked_reason": self._refused_reason,
        }
        return self._create_without_home(
            self._options,
            "created_home_blocked",
            reason=markdown_text(self._refused_reason),
        )

    async def async_step_refused_back(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Back to the start: another sign-in or key (an owner's or admin's)."""
        self._access = None
        self._client = None
        self._entry_data = {}
        self._refused_reason = ""
        self._homes_unavailable = False
        return await self.async_step_user()

    async def _async_register_home(
        self, client: WatchForClient, options: Mapping[str, Any]
    ) -> Home | None:
        """``POST /homes`` for a new install.

        None when WatchFor has no homes for this organization yet (404): the
        entry is made without a home and the integration asks again once a
        day (home.py). Anything else (403 included) is raised.
        """
        instance = await async_instance_hash(self.hass)
        body = registration_body(self.hass, instance, options, private=self._private)
        # Per attempt: this flow and this body (a double submit gets the
        # same answer; a later setup asks afresh, never a cached old home).
        key = hashlib.sha256(
            json.dumps([self.flow_id, body], sort_keys=True).encode()
        ).hexdigest()[:32]
        try:
            home = await client.create_home(body, idempotency_key=key)
        except WatchForRateLimitError:
            # Busy, never "no homes": the person submits again in a moment.
            raise
        except WatchForNotFoundError:
            _LOGGER.debug("No homes for this organization yet")
            self._homes_unavailable = True
            return None
        if not home.id or not home.ping_url:
            raise WatchForError("WatchFor answered POST /homes without a home")
        # Only a home this POST made (201) is removed if the setup is closed.
        self._home_created = home.created
        if home.state == STATE_PAUSED:
            # Added again after a removal that paused it: watched again.
            try:
                resumed = await client.resume_home(home.id)
            except WatchForError as err:
                # Still paused: setup says so, and Repairs keeps saying it.
                _LOGGER.debug("Home not resumed: %s", err)
                self._home_paused = True
            else:
                self._home_resumed = True
                home = replace(
                    resumed,
                    ping_url=home.ping_url,
                    created=home.created,
                    legacy_removed=home.legacy_removed,
                    legacy_paused=home.legacy_paused,
                )
        return home

    # ------------------------------------------------------- step 4 (homes)

    def _test_row(self) -> str:
        """The alerting row a test alert goes through: Safety when there is one."""
        groups = {d.group for d in check_defs(self.hass, self._options)}
        for row in (
            "safety",
            "devices_offline",
            "batteries_critical",
            "system",
            "watches",
            "batteries_low",
        ):
            if row in groups:
                return row
        return "safety"

    async def _route_text(self) -> tuple[str, bool]:
        """Who hears of a problem now ("Alerts go to o***@gmail.com").

        True when nobody would be told (email then comes first).
        """
        lang = describe.language(self.hass)
        assert self._client is not None
        assert self._home is not None
        try:
            route = await self._client.get_home_alert_route(self._home.id)
        except WatchForError as err:
            _LOGGER.debug("Alert route not read: %s", err)
            return "", False
        if route.nobody_told or not route.recipients:
            return describe.text(lang, "home_nobody"), True
        return (
            describe.text(
                lang,
                "home_route_email",
                to=markdown_text(
                    ", ".join(r.label for r in route.recipients if r.label) or "—"
                ),
            ),
            False,
        )

    async def async_step_watched(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Here's what's watched; test alert; where alerts go; finish."""
        result, self._onboarding_result = self._onboarding_result, ""
        recipient, nobody = await self._route_text()
        # Email, Telegram and the app are set up from here only where WatchFor
        # says it can (its features list "alert_route"); elsewhere in WatchFor.
        routes = self._home is not None and ALERT_ROUTE in (self._home.features or ())
        # An API key has no email of its own (WatchFor refuses it): no email.
        email = self._entry_data.get(CONF_AUTH_TYPE) != AUTH_API_KEY
        if nobody and not routes:
            recipient = describe.text(
                describe.language(self.hass), "home_nobody_watchfor"
            )
        elif nobody and not email:
            recipient = describe.text(describe.language(self.hass), "home_nobody_key")
        if not routes:
            menu = ["finish", "test_alert"]
        elif not email:
            menu = ["finish", "test_alert", "telegram", "app"]
        elif nobody:
            # Nobody would be told: one-click email before anything else.
            menu = ["email", "finish", "test_alert", "telegram", "app"]
        else:
            menu = ["finish", "email", "test_alert", "telegram", "app"]
        return self.async_show_menu(
            step_id="watched",
            menu_options=menu,
            description_placeholders={
                "home": home_name(self.hass),
                # Paused in WatchFor (re-added, resume refused): said first.
                "headline": describe.text(
                    describe.language(self.hass),
                    "home_headline_paused"
                    if self._home_paused
                    else "home_headline_waiting"
                    if self._home is not None
                    and self._home.state == STATE_WAITING_FOR_SLOT
                    else "home_headline",
                    home=markdown_text(home_name(self.hass)),
                ),
                "watched": "\n".join(
                    f"- {line}" for line in watched_lines(self.hass, self._options)
                ),
                "recipient": recipient,
                # A quote, so it stands out; masked labels ("o***@…") are
                # escaped, never markdown.
                "result": f"> {markdown_text(result)}" if result else "",
            },
        )

    async def async_step_test_alert(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Send a test alert through the Safety row's channels; say how it went."""
        assert self._client is not None
        assert self._home is not None
        lang = describe.language(self.hass)
        try:
            results = await self._client.home_test_alert(
                self._home.id, self._test_row()
            )
        except WatchForError as err:
            self._onboarding_result = describe.text(
                lang, "home_test_failed", error=err.message[:200]
            )
            return await self.async_step_watched()
        sent = [r for r in results if r.ok]
        failed = [r for r in results if not r.ok]
        if sent:
            self._onboarding_result = describe.text(
                lang,
                "home_test_ok",
                channels=", ".join(r.channel_name or r.channel_type for r in sent),
            )
        elif failed:
            self._onboarding_result = describe.text(
                lang,
                "home_test_failed",
                error="; ".join((r.error or r.channel_type)[:120] for r in failed),
            )
        else:
            self._onboarding_result = describe.text(lang, "home_test_none")
        return await self.async_step_watched()

    async def async_step_email(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Alerts to the account's email (one click)."""
        assert self._client is not None
        assert self._home is not None
        lang = describe.language(self.hass)
        try:
            answer = await self._client.start_home_alert_route(self._home.id, "email")
        except WatchForError as err:
            self._onboarding_result = describe.text(
                lang, "route_email_failed", error=_said(err)
            )
        else:
            self._onboarding_result = describe.text(
                lang, "home_route_email", to=str(answer.get("to") or "—")
            )
        return await self.async_step_watched()

    async def async_step_app(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """The WatchFor app: an install link and a QR code, then back."""
        assert self._client is not None
        assert self._home is not None
        if user_input is not None:
            return await self.async_step_watched()
        lang = describe.language(self.hass)
        try:
            answer = await self._client.start_home_alert_route(self._home.id, "app")
        except WatchForError as err:
            self._onboarding_result = describe.text(
                lang, "route_app_failed", error=_said(err)
            )
            return await self.async_step_watched()
        play_url = str(answer.get("play_url") or "")
        qr_url = str(answer.get("qr_url") or "")
        if not PLAY_URL_RE.fullmatch(play_url):
            # Only the app's own Play page is ever shown.
            self._onboarding_result = describe.text(lang, "home_link_invalid")
            return await self.async_step_watched()
        # The QR image only from the WatchFor this install talks to. It needs
        # this connection's credentials: read here and shown inline.
        qr = QR_URL_RE.fullmatch(qr_url)
        image = ""
        if qr and qr.group(1) == self._server:
            try:
                png = await self._client.get_home_app_qr(self._home.id)
            except WatchForError as err:
                _LOGGER.debug("App QR code not read: %s", err)
            else:
                image = "data:image/png;base64," + base64.b64encode(png).decode()
        self._app_links = {
            "play_url": play_url,
            "qr": describe.text(lang, "app_qr", url=image) if image else "",
        }
        return self.async_show_form(
            step_id="app",
            data_schema=probatio.Schema({}),
            description_placeholders=self._app_links,
        )

    async def async_step_telegram(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Telegram: open the bot link; we wait (up to 5 min) until it's paired."""
        assert self._client is not None
        assert self._home is not None
        if self._telegram_task is not None and self._telegram_task.done():
            return self.async_show_progress_done(next_step_id="telegram_done")
        if self._telegram_task is None:
            lang = describe.language(self.hass)
            try:
                answer = await self._client.start_home_alert_route(
                    self._home.id, "telegram"
                )
            except WatchForError as err:
                self._onboarding_result = describe.text(
                    lang, "route_telegram_failed", error=_said(err)
                )
                return await self.async_step_watched()
            link = str(answer.get("link") or "")
            if not TELEGRAM_LINK_RE.fullmatch(link):
                self._onboarding_result = describe.text(lang, "home_link_invalid")
                return await self.async_step_watched()
            self._telegram_link = link
            self._telegram_task = task = self.hass.async_create_task(
                self._async_wait_telegram(), "watchfor telegram pairing"
            )
            # Home Assistant stopping: the wait ends (never held open).

            @callback
            def stopping(_event: Event) -> None:
                task.cancel()

            unsub = self.hass.bus.async_listen(EVENT_HOMEASSISTANT_STOP, stopping)
            task.add_done_callback(lambda _: unsub())
        return self.async_show_progress(
            step_id="telegram",
            progress_action="telegram",
            progress_task=self._telegram_task,
            description_placeholders={"link": self._telegram_link},
        )

    async def _async_wait_telegram(self) -> bool:
        """Poll ``GET …/alert-route`` until Telegram is among the recipients."""
        assert self._client is not None
        assert self._home is not None
        deadline = time.monotonic() + TELEGRAM_WAIT_SECONDS
        while time.monotonic() < deadline:
            await asyncio.sleep(TELEGRAM_POLL_SECONDS)
            try:
                route = await self._client.get_home_alert_route(self._home.id)
            except WatchForError:
                continue
            if any(r.kind == "telegram" for r in route.recipients):
                return True
        return False

    async def async_step_telegram_done(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Back to the menu with the outcome."""
        task, self._telegram_task = self._telegram_task, None
        paired = task is not None and not task.cancelled() and task.result()
        self._onboarding_result = describe.text(
            describe.language(self.hass),
            "home_route_telegram" if paired else "home_route_pending",
        )
        return await self.async_step_watched()

    async def async_step_finish(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Create the entry: the first report goes out within seconds."""
        assert self._home is not None
        title = self._entry_data.get(CONF_ORGANIZATION_NAME) or "WatchFor"
        if self.unique_id:
            self.hass.data.setdefault(DATA_FRESH_SETUP, set()).add(self.unique_id)
        self._finished = True
        return self.async_create_entry(
            title=title,
            data=self._entry_data,
            options=self._options,
            description="created_home_paused"
            if self._home_paused
            else "created_home_more"
            if self._created
            else "created_home",
            description_placeholders={
                "home": home_name(self.hass),
                # Never a link from another host (0.6.7).
                "home_url": home_url(
                    self._server,
                    {"id": self._home.id, "dashboard_url": self._home.dashboard_url},
                ),
                "created": self._created_lines(),
                "privacy_url": PRIVACY_URL,
            },
        )

    def _created_lines(self) -> str:
        """What setup made in WatchFor, one "•" line each (names as WatchFor has them)."""
        return "\n".join(f"• {markdown_text(name)}" for name in self._created) or "—"

    @callback
    def async_remove(self) -> None:
        """Closed before "Finish setup": the home is put back as it was.

        A home this setup made goes (no orphan); one it resumed is paused
        again; one that existed is left alone. A Telegram wait ends.
        """
        if self._telegram_task is not None:
            self._telegram_task.cancel()
        if (
            self._finished
            or not (self._home_created or self._home_resumed)
            or self._home is None
            or self._client is None
        ):
            return
        client, home_id, created = self._client, self._home.id, self._home_created

        async def remove() -> None:
            try:
                if created:
                    await client.delete_home(home_id)
                else:
                    # It was paused before this setup resumed it: paused again.
                    await client.pause_home(home_id)
            except WatchForError as err:
                _LOGGER.debug("Home of a closed setup not put back: %s", err)

        self.hass.async_create_background_task(remove(), "watchfor setup closed")

    async def _async_create_outside(
        self, client: WatchForClient, options: Mapping[str, Any]
    ) -> None:
        assert self._diagnosis is not None
        assert self._region is not None
        url = self._diagnosis.url or ""
        tags = await async_monitor_tags(self.hass, options)
        host = url.split("//", 1)[-1].split("/", 1)[0]
        lang = describe.language(self.hass)
        for monitor_type, target, label, interval in (
            ("http", url, describe.text(lang, "outside_http_name"), OUTSIDE_INTERVAL),
            ("ssl", host, describe.text(lang, "outside_ssl_name"), 3600),
        ):
            body: dict[str, Any] = {
                "name": monitor_name(self.hass, label, options),
                "type": monitor_type,
                "target": target,
                "interval": interval,
                "tags": tags,
                "description": "Created by Home Assistant (WatchFor integration).",
            }
            if self._region.location_ids:
                body["locations"] = self._region.location_ids
            try:
                monitor = await client.create_monitor(body)
                self._created.append(monitor.name)
                self._entry_data.setdefault(CONF_OUTSIDE_MONITORS, []).append(
                    monitor.id
                )
            except WatchForError as err:
                _LOGGER.debug("Outside monitor %s not created: %s", monitor_type, err)

    # ---------------------------------------------------- reauth/reconfigure

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        """The key stopped working, or the sign-in expired.

        From Repairs' Reconnect (WatchFor refused to add the home with this
        connection): its own words, never "expired".
        """
        self._server = entry_data.get(CONF_SERVER, DEFAULT_SERVER)
        if entry_data.get(REAUTH_HOME):
            return await self.async_step_reauth_home()
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_home(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Reconnect so WatchFor can add this home."""
        entry = self._get_reauth_entry()
        if user_input is None:
            home = entry.data.get(CONF_HOME)
            reason = home.get("blocked_reason") if isinstance(home, Mapping) else None
            return self.async_show_form(
                step_id="reauth_home",
                data_schema=probatio.Schema({}),
                description_placeholders={
                    "organization": markdown_text(entry.title),
                    "reason": markdown_text(str(reason or "HTTP 403"), 300),
                },
            )
        if entry.data.get(CONF_AUTH_TYPE) == AUTH_OAUTH:
            return await self.async_step_oauth()
        return await self.async_step_api_key()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask to sign in again (OAuth) or paste a new key."""
        entry = self._get_reauth_entry()
        if entry.data.get(CONF_AUTH_TYPE) == AUTH_OAUTH:
            if user_input is None:
                return self.async_show_form(
                    step_id="reauth_confirm",
                    description_placeholders={
                        "organization": markdown_text(entry.title)
                    },
                )
            # A refresh that failed may mean WatchFor dropped the client.
            await async_forget_client_id(self.hass, self._server)
            return await self.async_step_oauth()
        return await self.async_step_api_key()

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Change the key (or sign in again)."""
        entry = self._get_reconfigure_entry()
        self._server = entry.data.get(CONF_SERVER, DEFAULT_SERVER)
        if entry.data.get(CONF_AUTH_TYPE) == AUTH_OAUTH:
            return await self.async_step_oauth()
        return await self.async_step_api_key()
