"""Who sees the organization's WatchFor monitors and incidents (0.6.7).

Everyone, as before, unless an administrator chose "Administrators only"
(Configure › Monitors shown in Home Assistant). Then other users, and voice
without a known speaker, see only the home's health: the watches and their
states, no monitors, hosts, incidents, expiring items or organization.
"""

from __future__ import annotations

from typing import Any

from homeassistant.auth.models import User
from homeassistant.config_entries import ConfigEntry

from .const import CONF_MONITORS_VISIBLE_TO, VISIBLE_ADMINS

# Said to a user (or an AI assistant) who sees only the home's health.
ADMINS_ONLY_NOTE = (
    "Only Home Assistant administrators can see this organization's WatchFor "
    "monitors, hosts and incidents here."
)


def admins_only(entry: ConfigEntry[Any]) -> bool:
    """Whether only administrators see the organization's monitors."""
    return entry.options.get(CONF_MONITORS_VISIBLE_TO) == VISIBLE_ADMINS


def monitors_visible(entry: ConfigEntry[Any], user: User | None) -> bool:
    """Whether ``user`` (None: voice, nobody known) sees the monitors."""
    return not admins_only(entry) or bool(user is not None and user.is_admin)
