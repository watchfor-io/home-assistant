"""Options: add a watch, edit/remove watches, presets, monitors shown, advanced."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Final, override
import uuid

from homeassistant.components.application_credentials import (
    ClientCredential,
    async_import_client_credential,
)
from homeassistant.config_entries import (
    ConfigEntryState,
    ConfigFlowResult,
    OptionsFlowWithReload,
)
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import section
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.selector import (
    BooleanSelector,
    DeviceSelector,
    DeviceSelectorConfig,
    EntitySelector,
    EntitySelectorConfig,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    StateSelector,
    StateSelectorConfig,
    TargetSelector,
    TargetSelectorConfig,
    TextSelector,
    TextSelectorConfig,
    TimeSelector,
    TimeSelectorConfig,
    make_selector_config_schema,
)
import probatio

from . import describe
from .auth import OAuthUnavailableError, async_get_client_id, async_offers_home_only
from .const import (
    ALL_PRESETS,
    AUTH_OAUTH,
    CONF_ASSIST_ACTIONS,
    CONF_AUTH_TYPE,
    CONF_BACKUP_MAX_AGE_HOURS,
    CONF_BATTERY_CRITICAL,
    CONF_BATTERY_CRITICAL_SAFETY,
    CONF_BATTERY_INTEGRATIONS_EXCLUDED,
    CONF_BATTERY_THRESHOLD,
    CONF_COORDINATORS_EXCLUDED,
    CONF_DEVICE_INTEGRATIONS_EXCLUDED,
    CONF_EXCLUDE_DEVICES,
    CONF_EXCLUDE_ENTITIES,
    CONF_EXTRA_TAGS,
    CONF_GONE_ALL,
    CONF_GONE_NEW_SENSOR,
    CONF_GONE_SOME,
    CONF_HOME,
    CONF_IGNORE_MEDIA,
    CONF_IGNORE_ORPHANED,
    CONF_INCLUDE_UNKNOWN,
    CONF_MONITOR_SCOPE,
    CONF_MONITOR_TAGS,
    CONF_MONITORS_VISIBLE_TO,
    CONF_NEW_SAFETY_SENSOR,
    CONF_POLL_INTERVAL,
    CONF_PRESETS,
    CONF_PRIVATE_MODE,
    CONF_REPORT_OK_ITEMS,
    CONF_RESTART_GRACE_MINUTES,
    CONF_SERVER,
    CONF_SHOW_HOSTS,
    CONF_SHOW_MONITORS,
    CONF_SIDEBAR_DASHBOARD,
    CONF_UNAVAILABLE_MINUTES,
    CONF_UPDATE_DAYS,
    CONF_VOICE_ACKNOWLEDGE,
    CONF_WATCHES,
    DEFAULT_BACKUP_MAX_AGE_HOURS,
    DEFAULT_BATTERY_CRITICAL,
    DEFAULT_BATTERY_CRITICAL_SAFETY,
    DEFAULT_BATTERY_THRESHOLD,
    DEFAULT_GONE_ALL,
    DEFAULT_GONE_NEW_SENSOR,
    DEFAULT_GONE_SOME,
    DEFAULT_IGNORE_MEDIA,
    DEFAULT_NEW_SAFETY_SENSOR,
    DEFAULT_POLL_INTERVAL,
    DEFAULT_RESTART_GRACE_MINUTES,
    DEFAULT_SERVER,
    DEFAULT_UNAVAILABLE_MINUTES,
    DEFAULT_UPDATE_DAYS,
    DOMAIN,
    GONE_ALL_MODES,
    GONE_SOME_MODES,
    MIN_POLL_INTERVAL,
    NEW_SENSOR_ASK,
    NEW_SENSOR_AUTO,
    PRESET_ZIGBEE,
    SCOPE_ALL,
    SCOPE_NONE,
    SCOPE_TAGS,
    TAG_HOME_ASSISTANT,
    VISIBLE_ADMINS,
    VISIBLE_EVERYONE,
    home_url,
    with_query,
)
from .discovery import watch_name
from .fixes import Fix, apply_fixes, forget_fixed
from .home import has_home, watch_group
from .home_report import GROUP_SAFETY
from .quiet import async_quiet_reload, mark_quiet
from .repairs import SensorSteps
from .watch_edit import check_watch, name_error, stored_watch, target_error
from .watches import (
    CONDITION_ABOVE,
    CONDITION_ATTRIBUTE_IS,
    CONDITION_BELOW,
    CONDITION_HAPPENS_BY,
    CONDITION_STALE,
    CONDITION_STATE_IS,
    CONDITION_STATE_NOT,
    CONDITION_UNAVAILABLE,
    CONDITIONS,
    TRIGGER_AUTOMATION,
    TRIGGER_EVENT,
    TRIGGER_STATE,
    CustomEvaluator,
    WatchSpec,
    describe_rule,
    integration_device_counts,
    resolve_entities,
    watch_has_sensitive,
)
from .zigbee import KIND_Z2M, ZigbeeCoordinator, async_find_coordinators

CONF_REMOVE_MODE = "remove_mode"
# The sensor groups step names at most this many sensors per watch.
SENSOR_GROUPS_LISTED = 30
# Per-condition field names, so the label says "Below" / "Above" / "State"
# instead of a generic "Value"; stored as "value" either way.
_VALUE_FIELDS = {
    CONDITION_BELOW: "below_value",
    CONDITION_ABOVE: "above_value",
    CONDITION_STATE_IS: "state",
    CONDITION_STATE_NOT: "state",
}
_DOOR_CLASSES = frozenset({"door", "window", "garage_door", "opening", "garage"})
_DEFAULT_STATES = {
    "binary_sensor": "on",
    "cover": "open",
    "lock": "unlocked",
    "person": "not_home",
    "device_tracker": "not_home",
    "alarm_control_panel": "triggered",
}
COMMON_STATES = [
    "on",
    "off",
    "open",
    "closed",
    "home",
    "not_home",
    "locked",
    "unlocked",
]


class _TimeNoSecondsConfig(TimeSelectorConfig, total=False):
    no_second: bool


class _TimeSelectorNoSeconds(TimeSelector):
    """HA's time selector without the seconds field.

    The frontend's time selector supports ``no_second``; the backend schema
    of 2026.12 doesn't list it yet, so this subclass only widens the schema.
    """

    CONFIG_SCHEMA = make_selector_config_schema({probatio.Optional("no_second"): bool})


def _default_state(ids: list[str]) -> str:
    """A sensible state to alert on for the picked entity's domain."""
    domain = ids[0].split(".", 1)[0] if ids else "binary_sensor"
    return _DEFAULT_STATES.get(domain, "on")


def _door_like(hass: HomeAssistant, ids: list[str]) -> bool:
    """Whether every picked entity is a door, window or garage door."""
    if not ids:
        return False
    registry = er.async_get(hass)
    for entity_id in ids:
        state = hass.states.get(entity_id)
        device_class = state.attributes.get("device_class") if state else None
        if device_class is None and (entry := registry.async_get(entity_id)):
            device_class = entry.device_class or entry.original_device_class
        if device_class not in _DOOR_CLASSES:
            return False
    return True


def _number(
    min_: float, max_: float, step: float = 1, unit: str | None = None
) -> NumberSelector:
    return NumberSelector(
        NumberSelectorConfig(
            min=min_,
            max=max_,
            step=step,
            mode=NumberSelectorMode.BOX,
            **({"unit_of_measurement": unit} if unit else {}),
        )
    )


CONF_DEVICE_INTEGRATIONS = "device_integrations"
CONF_BATTERY_INTEGRATIONS = "battery_integrations"
CONF_SCOPE_QUICK = "scope_quick"
QUICK_KEEP = "keep"
QUICK_MQTT = "only_mqtt"
QUICK_NONE = "none"
QUICK_ALL = "all"
CONF_COORDINATORS = "coordinators"


def device_integrations_field(
    hass: HomeAssistant, excluded: list[str] | set[str]
) -> tuple[SelectSelector, list[str], list[str]]:
    """Selector of integrations that have devices, with live counts.

    Returns (selector, ticked domains, every listed domain). Integrations
    that aren't running are listed but not ticked unless asked for.
    """
    lang = describe.language(hass)
    counts = integration_device_counts(hass)
    z2m = any(c.kind == KIND_Z2M for c in async_find_coordinators(hass))
    options: list[SelectOptionDict] = []
    ticked: list[str] = []
    for item in counts:
        name = item.name
        if item.domain == "mqtt" and z2m:
            name = f"{name} (Zigbee2MQTT)"
        label = describe.text(
            lang,
            "integration_devices",
            name=name,
            devices=describe.plural(lang, "device", item.devices),
        )
        if item.state != "loaded":
            label += f" ({describe.text(lang, 'integration_not_loaded')})"
        options.append(SelectOptionDict(value=item.domain, label=label))
        if item.state == "loaded" and item.domain not in excluded:
            ticked.append(item.domain)
    return (
        SelectSelector(
            SelectSelectorConfig(
                options=options, multiple=True, mode=SelectSelectorMode.LIST
            )
        ),
        ticked,
        [item.domain for item in counts],
    )


def excluded_integrations(
    listed: list[str], ticked: list[str], previous: list[str] | set[str]
) -> list[str]:
    """Integrations left out: unticked ones plus earlier ones not listed now."""
    chosen = set(ticked)
    keep = {d for d in previous if d not in listed}
    return sorted(keep | {d for d in listed if d not in chosen})


def device_scope_options(
    listed: list[str],
    devices: list[str],
    batteries: list[str],
    quick: str,
    options: Mapping[str, Any],
) -> dict[str, list[str]]:
    """The device health scope to store (options flow and dashboard settings).

    ``quick`` replaces both lists (only MQTT, none, every integration);
    integrations not listed now keep their earlier choice.
    """
    if quick == QUICK_MQTT:
        devices = batteries = [d for d in listed if d == "mqtt"]
    elif quick == QUICK_NONE:
        devices = batteries = []
    elif quick == QUICK_ALL:
        devices = batteries = list(listed)
    return {
        CONF_DEVICE_INTEGRATIONS_EXCLUDED: excluded_integrations(
            listed, devices, options.get(CONF_DEVICE_INTEGRATIONS_EXCLUDED) or []
        ),
        CONF_BATTERY_INTEGRATIONS_EXCLUDED: excluded_integrations(
            listed, batteries, options.get(CONF_BATTERY_INTEGRATIONS_EXCLUDED) or []
        ),
    }


def monitors_options(scope: str, tags: list[str], show_hosts: bool) -> dict[str, Any]:
    """Which monitors and servers appear (options flow and dashboard settings)."""
    clean = [t.strip().lower() for t in tags if t.strip()]
    return {
        CONF_SHOW_MONITORS: scope != SCOPE_NONE,
        CONF_MONITOR_SCOPE: scope,
        CONF_MONITOR_TAGS: clean or [TAG_HOME_ASSISTANT],
        CONF_SHOW_HOSTS: show_hosts,
    }


def coordinator_label(coordinator: ZigbeeCoordinator) -> str:
    """'Zigbee2MQTT Bridge' or 'ZHA'."""
    return coordinator.name


# Options applied in place by the options flow: never a reload.
IN_PLACE_OPTIONS: Final = frozenset({CONF_POLL_INTERVAL})


class WatchForOptionsFlow(SensorSteps, OptionsFlowWithReload):
    """Options flow."""

    def __init__(self) -> None:
        """Initialize."""
        self._draft: dict[str, Any] = {}
        self._editing: str | None = None
        # The edited watch's name as stored (kept as it is, never refused).
        self._stored_name: str | None = None
        # Fixing gone sensors (0.5.0): what is left to go through, and the fixes.
        self.queue: list[tuple[str, str]] = []
        self.fixes: list[Fix] = []

    @override
    def async_create_entry(
        self, *, data: Mapping[str, Any], **kwargs: Any
    ) -> ConfigFlowResult:
        """Save; reload only when something running uses what changed.

        QA final: the polling interval is applied in place (no reload: no
        "unavailable" flap in the logbook, nothing sent to WatchFor).
        """
        before = self.config_entry.options
        changed = {k for k in {*data, *before} if data.get(k) != before.get(k)}
        if changed and not changed <= IN_PLACE_OPTIONS:
            # Home Assistant reloads the entry: its entities keep their state.
            mark_quiet(self.hass, self.config_entry.entry_id)
        if changed and changed <= IN_PLACE_OPTIONS:
            self.automatic_reload = False
            runtime = getattr(self.config_entry, "runtime_data", None)
            if runtime is not None and CONF_POLL_INTERVAL in changed:
                runtime.coordinator.set_poll_interval(
                    int(data.get(CONF_POLL_INTERVAL, DEFAULT_POLL_INTERVAL))
                )
        return super().async_create_entry(data=data, **kwargs)

    @property
    def entry_id(self) -> str:  # type: ignore[override]
        """The entry being configured (for the sensor steps)."""
        return self.config_entry.entry_id

    async def _async_done(self) -> ConfigFlowResult:
        entry = self.config_entry
        options, _ = apply_fixes(entry.options, self.fixes, hass=self.hass)
        if forget_fixed(self.hass, entry.entry_id, self.fixes) and options == dict(
            entry.options
        ):
            # Only a sensor of an empty area forgotten: no options change to
            # reload on, so reload here.
            async_quiet_reload(self.hass, entry.entry_id)
        return self.async_create_entry(data=options)

    def _loaded(self) -> bool:
        return self.config_entry.state is ConfigEntryState.LOADED

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Main menu."""
        if not self._loaded():
            return self.async_abort(reason="not_loaded")
        menu = ["add_watch"]
        if self.config_entry.options.get(CONF_WATCHES):
            menu.append("manage_watches")
        menu += ["presets", "devices", "monitors", "gone", "ai", "advanced"]
        if self.config_entry.data.get(
            CONF_AUTH_TYPE
        ) == AUTH_OAUTH and await async_offers_home_only(
            self.hass, str(self.config_entry.data.get(CONF_SERVER) or DEFAULT_SERVER)
        ):
            # 0.7: what the sign-in may change in WatchFor (signed in again).
            menu.append("access")
        return self.async_show_menu(step_id="init", menu_options=menu)

    async def async_step_access(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Change the access: sign in to WatchFor again and pick it there."""
        if user_input is not None:
            self.config_entry.async_start_reauth(self.hass)
            return self.async_abort(reason="reauth_started")
        lang = describe.language(self.hass)
        access = self.config_entry.runtime_data.access
        return self.async_show_form(
            step_id="access",
            data_schema=probatio.Schema({}),
            description_placeholders={
                "current": describe.text(lang, f"access_{access}"),
            },
        )

    # ---------------------------------------------------------- add a watch

    async def async_step_add_watch(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Who to watch and what kind of condition."""
        errors: dict[str, str] = {}
        if user_input is not None:
            target = user_input.get("target") or {}
            integration = (user_input.get("integration") or "").strip()
            if code := target_error(target, integration, user_input["condition"]):
                errors["target"] = code
            # As the dashboard's editor: a longer name is refused, not cut.
            if code := name_error(str(user_input.get("name") or ""), self._stored_name):
                errors["name"] = code
            if not errors:
                self._draft.update(user_input)
                self._draft["target"] = target
                self._draft["integration"] = integration
                return await self.async_step_watch_details()
        draft = self._draft
        schema = probatio.Schema(
            {
                probatio.Required(
                    "name", default=draft.get("name", "")
                ): TextSelector(),
                probatio.Optional(
                    "target", default=draft.get("target") or {}
                ): TargetSelector(TargetSelectorConfig()),
                probatio.Optional(
                    "integration", default=draft.get("integration", "")
                ): SelectSelector(
                    SelectSelectorConfig(
                        options=self._integration_options(),
                        custom_value=True,
                        mode=SelectSelectorMode.DROPDOWN,
                    )
                ),
                probatio.Required(
                    "condition", default=draft.get("condition", CONDITION_UNAVAILABLE)
                ): SelectSelector(
                    SelectSelectorConfig(
                        options=list(CONDITIONS),
                        translation_key="condition",
                        mode=SelectSelectorMode.LIST,
                    )
                ),
            }
        )
        return self.async_show_form(
            step_id="add_watch", data_schema=schema, errors=errors
        )

    def _integration_options(self) -> list[SelectOptionDict]:
        platforms = sorted(
            {
                entry.platform
                for entry in er.async_get(self.hass).entities.values()
                if entry.disabled_by is None and entry.platform != DOMAIN
            }
        )
        return [SelectOptionDict(value="", label="—")] + [
            SelectOptionDict(value=p, label=p) for p in platforms
        ]

    def _target_ids(self) -> list[str]:
        """Entities the draft's target covers right now (sorted)."""
        return sorted(
            resolve_entities(
                self.hass,
                self._draft.get("target") or {},
                self._draft.get("integration") or "",
            )
        )

    def _state_selector(self, ids: list[str]) -> StateSelector | SelectSelector:
        """The picked entity's real states, labelled as the UI shows them.

        A door contact stores on/off but the UI says Open/Closed; HA's state
        selector shows the labels and stores the real state.
        """
        if ids:
            return StateSelector(StateSelectorConfig(entity_id=ids[0]))
        return SelectSelector(
            SelectSelectorConfig(options=COMMON_STATES, custom_value=True)
        )

    async def async_step_watch_details(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Thresholds and timing for the chosen condition."""
        condition = self._draft["condition"]
        if condition == CONDITION_HAPPENS_BY:
            return await self.async_step_watch_schedule()
        value_key = _VALUE_FIELDS.get(condition, "value")
        errors: dict[str, str] = {}
        if user_input is not None:
            if value_key in user_input:
                user_input["value"] = str(user_input.pop(value_key))
            if user_input.get("gone_action") == "default":
                user_input["gone_action"] = ""
            # The same checks as the dashboard's editor (watch_edit.py), for
            # the fields this step shows.
            _, found = check_watch({**self._draft, **user_input})
            errors = {
                field: code
                for field, code in found.items()
                if field in ("value", "attribute")
            }
            if errors:
                if "value" in errors:
                    errors[value_key] = errors.pop("value")
            else:
                self._draft.update(user_input)
                return await self.async_step_watch_confirm()
        d = self._draft
        ids = self._target_ids()
        fields: dict[Any, Any] = {}
        if condition in (CONDITION_ABOVE, CONDITION_BELOW):
            fields[probatio.Required(value_key, default=d.get("value", "20"))] = (
                TextSelector()
            )
        elif condition in (CONDITION_STATE_IS, CONDITION_STATE_NOT):
            default_state = d.get("value") or _default_state(ids)
            fields[probatio.Required(value_key, default=default_state)] = (
                self._state_selector(ids)
            )
        elif condition == CONDITION_ATTRIBUTE_IS:
            fields[probatio.Required("attribute", default=d.get("attribute", ""))] = (
                TextSelector()
            )
            fields[probatio.Required("value", default=d.get("value", ""))] = (
                TextSelector()
            )
        elif condition == CONDITION_STALE:
            fields[
                probatio.Required(
                    "stale_hours", default=float(d.get("stale_hours", 24))
                )
            ] = _number(0.25, 720, 0.25, "h")
            fields[
                probatio.Required(
                    "stale_basis", default=d.get("stale_basis", "last_reported")
                )
            ] = SelectSelector(
                SelectSelectorConfig(
                    options=["last_reported", "last_updated", "last_changed"],
                    translation_key="stale_basis",
                )
            )
        if condition == CONDITION_UNAVAILABLE:
            default_minutes = 15
        elif condition == CONDITION_STATE_IS and _door_like(self.hass, ids):
            # "Door left open" with 0 min would alert on every walk-through.
            default_minutes = 10
        else:
            default_minutes = 0
        if condition != CONDITION_STALE:
            fields[
                probatio.Required(
                    "for_minutes", default=float(d.get("for_minutes", default_minutes))
                )
            ] = _number(0, 1440, 1, "min")
        fields[
            probatio.Required("gone_action", default=d.get("gone_action") or "default")
        ] = SelectSelector(
            SelectSelectorConfig(
                options=["default", *GONE_ALL_MODES],
                translation_key="gone_action",
            )
        )
        return self.async_show_form(
            step_id="watch_details",
            data_schema=probatio.Schema(fields),
            errors=errors,
            description_placeholders={"urgency": self._urgency_note()},
        )

    async def async_step_watch_schedule(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """'Must happen by': the time, what has to happen and the grace time."""
        if user_input is not None:
            user_input["deadline"] = str(user_input["deadline"])[:5]
            self._draft.update(user_input)
            if user_input["trigger"] == TRIGGER_EVENT:
                return await self.async_step_watch_event()
            if user_input["trigger"] == TRIGGER_STATE:
                return await self.async_step_watch_state_to()
            self._draft["value"] = ""
            self._draft["event_type"] = ""
            return await self.async_step_watch_confirm()
        d = self._draft
        ids = self._target_ids()
        if ids and all(i.startswith("automation.") for i in ids):
            default_trigger = TRIGGER_AUTOMATION
        elif not ids:
            default_trigger = TRIGGER_EVENT
        else:
            default_trigger = TRIGGER_STATE
        deadline = str(d.get("deadline") or "07:00")[:5]
        fields: dict[Any, Any] = {
            probatio.Required("deadline", default=deadline): _TimeSelectorNoSeconds(
                _TimeNoSecondsConfig(no_second=True)
            ),
            probatio.Required(
                "trigger", default=d.get("trigger") or default_trigger
            ): SelectSelector(
                SelectSelectorConfig(
                    options=[TRIGGER_AUTOMATION, TRIGGER_STATE, TRIGGER_EVENT],
                    translation_key="trigger",
                    mode=SelectSelectorMode.LIST,
                )
            ),
            probatio.Required(
                "for_minutes", default=float(d.get("for_minutes", 10))
            ): _number(0, 1440, 1, "min"),
        }
        return self.async_show_form(
            step_id="watch_schedule",
            data_schema=probatio.Schema(fields),
            description_placeholders={"urgency": self._urgency_note()},
        )

    def _urgency_note(self) -> str:
        """How urgent: WatchFor's, per group, with a link to the home's Alerting.

        QA 0.7.1: WatchFor never used the watch's own choice, so it isn't
        asked; a watch keeps the one it has (sent along as a hint).
        """
        lang = describe.language(self.hass)
        draft = {"id": self._editing or "new", **self._draft}
        group = watch_group(self.hass, WatchSpec.from_dict(stored_watch(draft)))
        url = self._alerting_url()
        return describe.text(
            lang,
            "urgency_safety" if group == GROUP_SAFETY else "urgency_watches",
            link=describe.text(lang, "urgency_link", url=url) if url else "",
        )

    async def async_step_watch_event(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Which custom event has to fire."""
        if user_input is not None:
            self._draft["event_type"] = str(user_input["event_type"]).strip()
            self._draft["value"] = ""
            return await self.async_step_watch_confirm()
        return self.async_show_form(
            step_id="watch_event",
            data_schema=probatio.Schema(
                {
                    probatio.Required(
                        "event_type", default=self._draft.get("event_type") or ""
                    ): TextSelector()
                }
            ),
        )

    async def async_step_watch_state_to(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Optionally: the state it has to reach (empty = any change)."""
        if user_input is not None:
            self._draft["value"] = str(user_input.get("state") or "")
            self._draft["event_type"] = ""
            return await self.async_step_watch_confirm()
        ids = self._target_ids()
        # A suggested value (not a default), so clearing it means "any change".
        key = probatio.Optional(
            "state", description={"suggested_value": self._draft.get("value") or None}
        )
        return self.async_show_form(
            step_id="watch_state_to",
            data_schema=probatio.Schema({key: self._state_selector(ids)}),
        )

    async def async_step_watch_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Show the plain-language rule; save adds it to the home's checks."""
        draft = dict(self._draft)
        draft.setdefault("id", self._editing or uuid.uuid4().hex[:12])
        # As the dashboard's editor keeps it (watch_edit.py).
        stored = stored_watch(draft)
        spec = WatchSpec.from_dict(stored)
        ids = resolve_entities(self.hass, spec.target, spec.integration)
        preview = describe_rule(self.hass, spec, ids)
        if user_input is not None:
            watches = [
                w
                for w in self.config_entry.options.get(CONF_WATCHES) or []
                if w["id"] != spec.id
            ]
            # The reload sends the home's new list of checks.
            return self.async_create_entry(
                data={**self.config_entry.options, CONF_WATCHES: [*watches, stored]}
            )
        # Same step, two texts: the private one adds the 🔒 note.
        return self.async_show_form(
            step_id="watch_confirm_private"
            if watch_has_sensitive(self.hass, spec)
            else "watch_confirm",
            data_schema=probatio.Schema({}),
            description_placeholders={
                "preview": preview,
                "count": describe.plural(
                    describe.language(self.hass), "entity", len(ids)
                ),
            },
            last_step=True,
        )

    async def async_step_watch_confirm_private(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """The confirmation for a watch that includes people or places."""
        return await self.async_step_watch_confirm(user_input)

    # ------------------------------------------------------ manage watches

    async def async_step_manage_watches(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Pick a watch to edit or remove."""
        watches = self.config_entry.options.get(CONF_WATCHES) or []
        if user_input is not None:
            watch = next(w for w in watches if w["id"] == user_input["watch"])
            action = user_input["action"]
            if action == "fix_sensors":
                key = WatchSpec.from_dict(watch).key
                runner = self.config_entry.runtime_data.heartbeats.runners.get(key)
                evaluator = runner.evaluator if runner else None
                missing = (
                    evaluator.missing if isinstance(evaluator, CustomEvaluator) else []
                )
                if not missing:
                    return self.async_abort(reason="nothing_gone")
                self.queue = [(key, e) for e in missing]
                result: ConfigFlowResult = await self.async_step_sensor()
                return result
            if action == "edit":
                self._editing = watch["id"]
                self._draft = dict(watch)
                self._stored_name = str(watch.get("name") or "")
                return await self.async_step_add_watch()
            # Removed: its check leaves the home's list (WatchFor keeps its
            # history).
            return self.async_create_entry(
                data={
                    **self.config_entry.options,
                    CONF_WATCHES: [w for w in watches if w["id"] != watch["id"]],
                }
            )
        return self.async_show_form(
            step_id="manage_watches",
            data_schema=probatio.Schema(
                {
                    probatio.Required("watch"): SelectSelector(
                        SelectSelectorConfig(
                            options=[
                                SelectOptionDict(
                                    value=w["id"],
                                    label=f"{watch_name(self.hass, str(w.get('name')))} — {self._watch_label(w)}",
                                )
                                for w in watches
                            ],
                            mode=SelectSelectorMode.LIST,
                        )
                    ),
                    probatio.Required("action", default="edit"): SelectSelector(
                        SelectSelectorConfig(
                            options=["edit", "fix_sensors", "remove"],
                            translation_key="watch_action",
                            mode=SelectSelectorMode.LIST,
                        )
                    ),
                }
            ),
        )

    def _watch_label(self, watch: Mapping[str, Any]) -> str:
        """The rule of a watch.

        0.5.0: a watch that waits for a sensor, or names gone ones, says so.
        """
        spec = WatchSpec.from_dict(watch)
        lang = describe.language(self.hass)
        heartbeats = self.config_entry.runtime_data.heartbeats
        runner = heartbeats.runners.get(spec.key)
        evaluator = runner.evaluator if runner is not None else None
        if spec.waiting:
            return describe.text(lang, "waiting_for_sensor")
        label = describe_rule(self.hass, spec)
        if isinstance(evaluator, CustomEvaluator) and evaluator.missing:
            label += " · ⚠ " + describe.text(
                lang,
                "reason_missing",
                count=len(evaluator.missing),
                items=describe.join_items(
                    lang, [evaluator.name_of(e) for e in evaluator.missing]
                ),
            )
        return label

    # ------------------------------------------------------------- presets

    async def async_step_presets(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Turn the built-in watches on or off."""
        presets = dict(self.config_entry.options.get(CONF_PRESETS) or {})
        if user_input is not None:
            for key in ALL_PRESETS:
                if key in user_input:
                    presets[key] = bool(user_input[key])
            return self.async_create_entry(
                data={**self.config_entry.options, CONF_PRESETS: presets}
            )
        shown = [
            key
            for key in ALL_PRESETS
            if key != PRESET_ZIGBEE
            or presets.get(key)
            or async_find_coordinators(self.hass)
        ]
        fields: dict[Any, Any] = {
            probatio.Required(key, default=bool(presets.get(key))): BooleanSelector()
            for key in shown
        }
        return self.async_show_form(
            step_id="presets", data_schema=probatio.Schema(fields)
        )

    # ------------------------------------------------------------- devices

    async def async_step_devices(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Device health scope and the Zigbee coordinators to watch."""
        options = self.config_entry.options
        previous = options.get(CONF_DEVICE_INTEGRATIONS_EXCLUDED) or []
        # Before 0.2.2 batteries simply followed the device list.
        battery_previous = options.get(CONF_BATTERY_INTEGRATIONS_EXCLUDED) or []
        selector, ticked, listed = device_integrations_field(self.hass, previous)
        battery_ticked = [d for d in ticked if d not in battery_previous]
        coordinators = async_find_coordinators(self.hass)
        if user_input is not None:
            data = {
                **options,
                **device_scope_options(
                    listed,
                    list(user_input.get(CONF_DEVICE_INTEGRATIONS) or []),
                    list(user_input.get(CONF_BATTERY_INTEGRATIONS) or []),
                    user_input.get(CONF_SCOPE_QUICK, QUICK_KEEP),
                    options,
                ),
                CONF_IGNORE_ORPHANED: bool(user_input.get(CONF_IGNORE_ORPHANED)),
                CONF_IGNORE_MEDIA: bool(
                    user_input.get(CONF_IGNORE_MEDIA, DEFAULT_IGNORE_MEDIA)
                ),
            }
            if coordinators:
                chosen = set(user_input.get(CONF_COORDINATORS) or [])
                data[CONF_COORDINATORS_EXCLUDED] = sorted(
                    c.key for c in coordinators if c.key not in chosen
                )
            return self.async_create_entry(data=data)
        fields: dict[Any, Any] = {
            probatio.Required(CONF_SCOPE_QUICK, default=QUICK_KEEP): SelectSelector(
                SelectSelectorConfig(
                    options=[QUICK_KEEP, QUICK_MQTT, QUICK_NONE, QUICK_ALL],
                    translation_key="device_scope_quick",
                    mode=SelectSelectorMode.DROPDOWN,
                )
            ),
            probatio.Optional(CONF_DEVICE_INTEGRATIONS, default=ticked): selector,
            probatio.Optional(
                CONF_BATTERY_INTEGRATIONS, default=battery_ticked
            ): selector,
            probatio.Required(
                CONF_IGNORE_ORPHANED, default=options.get(CONF_IGNORE_ORPHANED, True)
            ): BooleanSelector(),
            probatio.Required(
                CONF_IGNORE_MEDIA,
                default=options.get(CONF_IGNORE_MEDIA, DEFAULT_IGNORE_MEDIA),
            ): BooleanSelector(),
        }
        if coordinators:
            excluded = set(options.get(CONF_COORDINATORS_EXCLUDED) or [])
            fields[
                probatio.Optional(
                    CONF_COORDINATORS,
                    default=[c.key for c in coordinators if c.key not in excluded],
                )
            ] = SelectSelector(
                SelectSelectorConfig(
                    options=[
                        SelectOptionDict(value=c.key, label=coordinator_label(c))
                        for c in coordinators
                    ],
                    multiple=True,
                    mode=SelectSelectorMode.LIST,
                )
            )
        return self.async_show_form(
            step_id="devices", data_schema=probatio.Schema(fields)
        )

    # ------------------------------------------------------------ monitors

    async def async_step_monitors(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Which WatchFor monitors and hosts appear in Home Assistant."""
        options = self.config_entry.options
        if user_input is not None:
            return self.async_create_entry(
                data={
                    **options,
                    **monitors_options(
                        user_input[CONF_MONITOR_SCOPE],
                        list(user_input.get(CONF_MONITOR_TAGS) or []),
                        user_input[CONF_SHOW_HOSTS],
                    ),
                    CONF_SIDEBAR_DASHBOARD: user_input[CONF_SIDEBAR_DASHBOARD],
                    CONF_MONITORS_VISIBLE_TO: user_input[CONF_MONITORS_VISIBLE_TO],
                }
            )
        scope = options.get(CONF_MONITOR_SCOPE, SCOPE_ALL)
        if not options.get(CONF_SHOW_MONITORS, True):
            scope = SCOPE_NONE
        return self.async_show_form(
            step_id="monitors",
            data_schema=probatio.Schema(
                {
                    probatio.Required(
                        CONF_MONITOR_SCOPE, default=scope
                    ): SelectSelector(
                        SelectSelectorConfig(
                            options=[SCOPE_ALL, SCOPE_TAGS, SCOPE_NONE],
                            translation_key="monitor_scope",
                            mode=SelectSelectorMode.LIST,
                        )
                    ),
                    probatio.Optional(
                        CONF_MONITOR_TAGS,
                        default=options.get(CONF_MONITOR_TAGS) or [TAG_HOME_ASSISTANT],
                    ): TextSelector(TextSelectorConfig(multiple=True)),
                    probatio.Required(
                        CONF_SHOW_HOSTS, default=options.get(CONF_SHOW_HOSTS, True)
                    ): BooleanSelector(),
                    probatio.Required(
                        CONF_SIDEBAR_DASHBOARD,
                        default=options.get(CONF_SIDEBAR_DASHBOARD, True),
                    ): BooleanSelector(),
                    # 0.6.7: the card, the dashboard and Assist for other users.
                    probatio.Required(
                        CONF_MONITORS_VISIBLE_TO,
                        default=options.get(CONF_MONITORS_VISIBLE_TO, VISIBLE_EVERYONE),
                    ): SelectSelector(
                        SelectSelectorConfig(
                            options=[VISIBLE_EVERYONE, VISIBLE_ADMINS],
                            translation_key="monitors_visible_to",
                            mode=SelectSelectorMode.LIST,
                        )
                    ),
                }
            ),
        )

    # ---------------------------------------------------------- AI / MCP

    async def async_step_ai(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Connect AI assistants: Assist tools are built in; MCP client is optional."""
        server = self.config_entry.data.get(CONF_SERVER, DEFAULT_SERVER)
        agents = [
            state.attributes.get("friendly_name") or state.entity_id
            for state in self.hass.states.async_all("conversation")
            if state.entity_id != "conversation.home_assistant"
        ]
        if user_input is not None:
            if not (user_input.get("advanced") or {}).get("prepare_mcp"):
                return self.async_abort(reason="ai_done")
            try:
                client_id = await async_get_client_id(self.hass, server)
                await async_import_client_credential(
                    self.hass,
                    "mcp",
                    ClientCredential(client_id, "", name="WatchFor"),
                )
            except (OAuthUnavailableError, ValueError, RuntimeError) as err:
                return self.async_abort(
                    reason="mcp_failed",
                    description_placeholders={"error": str(err)[:200]},
                )
            return self.async_abort(
                reason="mcp_ready",
                description_placeholders={
                    "mcp_url": f"{server}/api/mcp",
                    # Inside Home Assistant: its own "add integration" (0.6.5).
                    "start_url": "/config/integrations/dashboard/add?domain=mcp",
                },
            )
        # Two texts: with an AI conversation agent the tools already work;
        # without one, say what to add first.
        return self.async_show_form(
            step_id="ai" if agents else "ai_no_agent",
            data_schema=probatio.Schema(
                {
                    probatio.Optional("advanced"): section(
                        probatio.Schema(
                            {
                                probatio.Required(
                                    "prepare_mcp", default=False
                                ): BooleanSelector()
                            }
                        ),
                        {"collapsed": True},
                    )
                }
            ),
            description_placeholders={
                "agents": ", ".join(agents),
                "mcp_url": f"{server}/api/mcp",
            },
        )

    async def async_step_ai_no_agent(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """The AI step when no AI conversation agent is set up yet."""
        return await self.async_step_ai(user_input)

    # ---------------------------------------------------- sensors disappear

    async def async_step_gone(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """What a watch does when its sensors leave Home Assistant."""
        options = self.config_entry.options
        if user_input is not None:
            return self.async_create_entry(data={**options, **user_input})
        o = options.get
        return self.async_show_form(
            step_id="gone",
            description_placeholders={"home_note": self._home_note("home_note_gone")},
            data_schema=probatio.Schema(
                {
                    probatio.Required(
                        CONF_GONE_ALL, default=o(CONF_GONE_ALL, DEFAULT_GONE_ALL)
                    ): SelectSelector(
                        SelectSelectorConfig(
                            options=list(GONE_ALL_MODES),
                            translation_key="gone_all",
                            mode=SelectSelectorMode.LIST,
                        )
                    ),
                    probatio.Required(
                        CONF_GONE_SOME, default=o(CONF_GONE_SOME, DEFAULT_GONE_SOME)
                    ): SelectSelector(
                        SelectSelectorConfig(
                            options=list(GONE_SOME_MODES),
                            translation_key="gone_some",
                            mode=SelectSelectorMode.LIST,
                        )
                    ),
                    probatio.Required(
                        CONF_GONE_NEW_SENSOR,
                        default=o(CONF_GONE_NEW_SENSOR, DEFAULT_GONE_NEW_SENSOR),
                    ): SelectSelector(
                        SelectSelectorConfig(
                            options=[NEW_SENSOR_ASK, NEW_SENSOR_AUTO],
                            translation_key="gone_new_sensor",
                            mode=SelectSelectorMode.LIST,
                        )
                    ),
                    probatio.Required(
                        CONF_NEW_SAFETY_SENSOR,
                        default=o(CONF_NEW_SAFETY_SENSOR, DEFAULT_NEW_SAFETY_SENSOR),
                    ): SelectSelector(
                        SelectSelectorConfig(
                            options=[NEW_SENSOR_AUTO, NEW_SENSOR_ASK],
                            translation_key="new_safety_sensor",
                            mode=SelectSelectorMode.LIST,
                        )
                    ),
                }
            ),
        )

    # ------------------------------------------------------------ advanced

    def _alerting_url(self) -> str:
        """The home's Alerting tab in WatchFor, or nothing without a home."""
        if not has_home(self.config_entry):
            return ""
        # The home on this entry's own server (0.6.5: a custom server was sent
        # to watchfor.io); never a link WatchFor gave for another host (0.6.7).
        url = home_url(
            str(self.config_entry.data.get(CONF_SERVER) or DEFAULT_SERVER),
            self.config_entry.data.get(CONF_HOME),
        )
        return with_query(url, tab="alerting")

    def _home_note(self, key: str) -> str:
        """Where a setting lives now (in a WatchFor home), else nothing."""
        url = self._alerting_url()
        return describe.text(describe.language(self.hass), key, url=url) if url else ""

    async def async_step_advanced(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Intervals, thresholds and what happens on removal."""
        options = self.config_entry.options
        errors: dict[str, str] = {}
        if user_input is not None:
            low = float(user_input[CONF_BATTERY_THRESHOLD])
            critical = float(user_input[CONF_BATTERY_CRITICAL])
            safety = float(user_input[CONF_BATTERY_CRITICAL_SAFETY])
            if critical > low or safety > low:
                errors[CONF_BATTERY_CRITICAL] = "critical_above_low"
            elif safety < critical:
                errors[CONF_BATTERY_CRITICAL_SAFETY] = "safety_below_critical"
            else:
                user_input[CONF_EXTRA_TAGS] = [
                    t.strip().lower()
                    for t in user_input.get(CONF_EXTRA_TAGS) or []
                    if t.strip()
                ]
                return self.async_create_entry(data={**options, **user_input})
        o = options.get
        schema = probatio.Schema(
            {
                probatio.Required(
                    CONF_POLL_INTERVAL,
                    default=o(CONF_POLL_INTERVAL, DEFAULT_POLL_INTERVAL),
                ): _number(MIN_POLL_INTERVAL, 3600, 1, "s"),
                probatio.Required(
                    CONF_RESTART_GRACE_MINUTES,
                    default=o(
                        CONF_RESTART_GRACE_MINUTES, DEFAULT_RESTART_GRACE_MINUTES
                    ),
                ): _number(5, 120, 1, "min"),
                probatio.Required(
                    CONF_UNAVAILABLE_MINUTES,
                    default=o(CONF_UNAVAILABLE_MINUTES, DEFAULT_UNAVAILABLE_MINUTES),
                ): _number(1, 1440, 1, "min"),
                probatio.Required(
                    CONF_INCLUDE_UNKNOWN, default=o(CONF_INCLUDE_UNKNOWN, False)
                ): BooleanSelector(),
                probatio.Required(
                    CONF_BATTERY_THRESHOLD,
                    default=o(CONF_BATTERY_THRESHOLD, DEFAULT_BATTERY_THRESHOLD),
                ): _number(1, 99, 1, "%"),
                probatio.Required(
                    CONF_BATTERY_CRITICAL,
                    default=o(CONF_BATTERY_CRITICAL, DEFAULT_BATTERY_CRITICAL),
                ): _number(1, 99, 1, "%"),
                probatio.Required(
                    CONF_BATTERY_CRITICAL_SAFETY,
                    default=o(
                        CONF_BATTERY_CRITICAL_SAFETY, DEFAULT_BATTERY_CRITICAL_SAFETY
                    ),
                ): _number(1, 99, 1, "%"),
                probatio.Optional(
                    CONF_EXCLUDE_ENTITIES, default=o(CONF_EXCLUDE_ENTITIES) or []
                ): EntitySelector(EntitySelectorConfig(multiple=True)),
                probatio.Optional(
                    CONF_EXCLUDE_DEVICES, default=o(CONF_EXCLUDE_DEVICES) or []
                ): DeviceSelector(DeviceSelectorConfig(multiple=True)),
                probatio.Required(
                    CONF_UPDATE_DAYS, default=o(CONF_UPDATE_DAYS, DEFAULT_UPDATE_DAYS)
                ): _number(1, 365, 1, "d"),
                probatio.Required(
                    CONF_BACKUP_MAX_AGE_HOURS,
                    default=o(CONF_BACKUP_MAX_AGE_HOURS, DEFAULT_BACKUP_MAX_AGE_HOURS),
                ): _number(6, 2160, 1, "h"),
                probatio.Optional(
                    CONF_EXTRA_TAGS, default=o(CONF_EXTRA_TAGS) or []
                ): TextSelector(TextSelectorConfig(multiple=True)),
                probatio.Required(
                    CONF_PRIVATE_MODE, default=o(CONF_PRIVATE_MODE, False)
                ): BooleanSelector(),
                probatio.Required(
                    CONF_REPORT_OK_ITEMS, default=o(CONF_REPORT_OK_ITEMS, True)
                ): BooleanSelector(),
                # 0.6.7: off until an administrator allows it.
                probatio.Required(
                    CONF_ASSIST_ACTIONS, default=o(CONF_ASSIST_ACTIONS, False)
                ): BooleanSelector(),
                probatio.Required(
                    CONF_VOICE_ACKNOWLEDGE, default=o(CONF_VOICE_ACKNOWLEDGE, False)
                ): BooleanSelector(),
                probatio.Required(
                    CONF_REMOVE_MODE, default=o(CONF_REMOVE_MODE, "delete")
                ): SelectSelector(
                    SelectSelectorConfig(
                        options=["delete", "pause", "keep"],
                        translation_key="remove_mode",
                    )
                ),
            }
        )
        return self.async_show_form(
            step_id="advanced",
            data_schema=self.add_suggested_values_to_schema(schema, user_input or {}),
            errors=errors,
            description_placeholders={
                "home_note": self._home_note("home_note_advanced"),
            },
        )
