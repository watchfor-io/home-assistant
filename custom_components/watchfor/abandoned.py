"""'Looks like you stopped using <integration>': a Repairs issue and the dashboard card.

Device health groups an integration whose devices went offline together (see
``DeviceHealthEvaluator``). This module turns that into a suggestion with
three answers: stop watching it (our scope only — WatchFor never deletes or
disables another integration), open it in Home Assistant, or keep watching
(remembered).
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import issue_registry as ir

from .const import (
    CONF_ABANDON_DISMISSED,
    CONF_BATTERY_INTEGRATIONS_EXCLUDED,
    CONF_DEVICE_INTEGRATIONS_EXCLUDED,
    DOMAIN,
)
from .watches import AbandonedIntegration

ISSUE_PREFIX = "abandoned_integration"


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


def suggestions(
    options: Mapping[str, Any], found: Mapping[str, AbandonedIntegration]
) -> list[AbandonedIntegration]:
    """What to suggest: found now, and not dismissed before."""
    dismissed = set(options.get(CONF_ABANDON_DISMISSED) or [])
    return [info for domain, info in sorted(found.items()) if domain not in dismissed]


@callback
def async_sync_issues(
    hass: HomeAssistant,
    entry_id: str,
    options: Mapping[str, Any],
    found: Mapping[str, AbandonedIntegration],
    lang_since: dict[str, str],
) -> None:
    """Raise an issue for each suggestion; remove the ones that went away."""
    wanted = {info.domain: info for info in suggestions(options, found)}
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
                "since": lang_since.get(domain, ""),
                "domain": domain,
            },
            data={"entry_id": entry_id, "domain": domain, "name": info.name},
        )
