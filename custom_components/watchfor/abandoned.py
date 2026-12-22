"""'If you no longer use <integration>…': a Repairs issue and the dashboard card.

Also "<integration> isn't running": an integration that ran lately and keeps
failing to start (``StuckIntegration``), at once when device health counts
its devices as offline. A move (ZHA to Zigbee2MQTT) leaves the old one
behind; disabling or deleting it, or stopping watching it, closes the alert.

Device health groups an integration whose devices went offline together (see
``DeviceHealthEvaluator``) at once — that wording is neutral. Only after the
devices stayed offline for ``ABANDON_SUGGEST_AFTER`` does this module suggest
to stop watching it: a router, Wi-Fi or power outage must never invite
switching monitoring off while it lasts. Answers: stop watching it (WatchFor's
scope only — it never deletes or disables another integration), open it in
Home Assistant, or keep watching (remembered, and undoable in the settings).
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime, timedelta
from typing import Any, Final

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import issue_registry as ir

from .const import (
    CONF_ABANDON_DISMISSED,
    CONF_BATTERY_INTEGRATIONS_EXCLUDED,
    CONF_DEVICE_INTEGRATIONS_EXCLUDED,
    DOMAIN,
    entry_page_url,
)
from .matter import MATTER_DOMAIN, SERVER_APPS
from .watches import AbandonedIntegration, StuckIntegration

ISSUE_PREFIX = "abandoned_integration"
STUCK_ISSUE_PREFIX = "integration_down"
# A real outage is short; a removed or replaced integration stays offline.
ABANDON_SUGGEST_AFTER: Final = timedelta(hours=6)


def issue_id(entry_id: str, domain: str) -> str:
    """One issue per WatchFor entry and integration."""
    return f"{ISSUE_PREFIX}_{entry_id}_{domain}"


def stop_watching(options: Mapping[str, Any], domain: str) -> dict[str, Any]:
    """Options without the integration in device health (offline and batteries)."""
    result = dict(options)
    for key in (CONF_DEVICE_INTEGRATIONS_EXCLUDED, CONF_BATTERY_INTEGRATIONS_EXCLUDED):
        result[key] = sorted({*(options.get(key) or []), domain})
    return result


def keep_watching(options: Mapping[str, Any], domain: str) -> dict[str, Any]:
    """Options that remember not to suggest this integration again."""
    return {
        **options,
        CONF_ABANDON_DISMISSED: sorted(
            {*(options.get(CONF_ABANDON_DISMISSED) or []), domain}
        ),
    }


def unkeep(options: Mapping[str, Any], domain: str) -> dict[str, Any]:
    """Options that may suggest this integration again (undo "keep watching")."""
    return {
        **options,
        CONF_ABANDON_DISMISSED: [
            d for d in options.get(CONF_ABANDON_DISMISSED) or [] if d != domain
        ],
    }


def suggestions(
    options: Mapping[str, Any],
    found: Mapping[str, AbandonedIntegration],
    now: datetime,
) -> list[AbandonedIntegration]:
    """What to suggest: offline long enough, and not dismissed before."""
    dismissed = set(options.get(CONF_ABANDON_DISMISSED) or [])
    return [
        info
        for domain, info in sorted(found.items())
        if domain not in dismissed and now - info.since >= ABANDON_SUGGEST_AFTER
    ]


@callback
def async_delete_issues(hass: HomeAssistant, entry_id: str) -> None:
    """Remove this entry's suggestions (entry removed or disabled)."""
    prefixes = (f"{ISSUE_PREFIX}_{entry_id}_", f"{STUCK_ISSUE_PREFIX}_{entry_id}_")
    for domain_key, existing in list(ir.async_get(hass).issues):
        if domain_key == DOMAIN and existing.startswith(prefixes):
            ir.async_delete_issue(hass, DOMAIN, existing)


@callback
def async_sync_stuck_issues(
    hass: HomeAssistant,
    entry_id: str,
    stuck: Mapping[str, StuckIntegration],
    texts: Mapping[str, tuple[str, str, str, str]],
) -> None:
    """One issue per integration (or entry) that ran lately and keeps failing.

    Gone by itself when it runs again, is disabled, deleted or left out of
    device health. ``stuck`` and ``texts`` are keyed by the issue
    (``StuckIntegration.key``); ``texts``: "since 14:02", "12 devices" and
    "WatchFor counts its 12 devices as offline" and "If you moved these 12
    devices to another integration" (singular or plural) in Home
    Assistant's language. An entry of an integration with several (one
    per device) gets its own issue, and "Stop watching" leaves out only its
    devices.
    """
    registry = ir.async_get(hass)
    prefix = f"{STUCK_ISSUE_PREFIX}_{entry_id}_"
    for (domain_key, existing), _ in list(registry.issues.items()):
        if domain_key == DOMAIN and existing.startswith(prefix):
            if existing.removeprefix(prefix) not in stuck:
                ir.async_delete_issue(hass, DOMAIN, existing)
    for key, info in stuck.items():
        since, devices, counted, moved = texts[key]
        name = f"{info.name} · {info.label}" if info.label else info.name
        data: dict[str, Any] = {
            "entry_id": entry_id,
            "domain": info.domain,
            "name": name,
        }
        if info.label:
            data["devices"] = list(info.device_ids)
        ir.async_create_issue(
            hass,
            DOMAIN,
            f"{prefix}{key}",
            is_fixable=True,
            is_persistent=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key=_issue_key(info),
            translation_placeholders={
                "name": name,
                "integration": info.name,
                "devices": devices,
                "counted": counted,
                "moved": moved,
                "since": since,
                "domain": info.domain,
                # 0.6.5: that very entry, not the integration's list.
                "entry_url": entry_page_url(info.domain, info.entry_id),
            },
            data=data,
        )


def _issue_key(info: StuckIntegration) -> str:
    """Which issue: an entry, an integration, or (0.7.4) a server that's away.

    Matter and Z-Wave JS can't reach their server: an outage to fix ("check
    that the Matter Server app or server is running"), never "if you moved
    them to another integration".
    """
    if info.label:
        return "entry_down"
    if info.domain in SERVER_APPS:
        return "matter_down" if info.domain == MATTER_DOMAIN else "zwave_down"
    return "integration_down"


@callback
def async_sync_issues(
    hass: HomeAssistant,
    entry_id: str,
    options: Mapping[str, Any],
    found: Mapping[str, AbandonedIntegration],
    lang_since: dict[str, str],
    *,
    now: datetime,
) -> None:
    """Raise an issue for each suggestion; remove the ones that went away."""
    wanted = {info.domain: info for info in suggestions(options, found, now)}
    registry = ir.async_get(hass)
    prefix = f"{ISSUE_PREFIX}_{entry_id}_"
    for (domain_key, existing), _ in list(registry.issues.items()):
        if domain_key == DOMAIN and existing.startswith(prefix):
            if existing.removeprefix(prefix) not in wanted:
                ir.async_delete_issue(hass, DOMAIN, existing)
    for domain, info in wanted.items():
        ir.async_create_issue(
            hass,
            DOMAIN,
            issue_id(entry_id, domain),
            is_fixable=True,
            is_persistent=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key="abandoned_integration",
            translation_placeholders={
                "name": info.name,
                "count": str(info.count),
                # A trailing " (since 14:02)", or nothing when the time is unknown.
                "since": f" ({lang_since[domain]})" if lang_since.get(domain) else "",
                "domain": domain,
            },
            data={"entry_id": entry_id, "domain": domain, "name": info.name},
        )
