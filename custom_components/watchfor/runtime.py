"""Runtime objects kept on the config entry while it is loaded."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from .api import WatchForClient

if TYPE_CHECKING:
    from .coordinator import WatchForCoordinator
    from .heartbeats import HeartbeatManager


@dataclass(slots=True)
class WatchForRuntime:
    """Everything one loaded WatchFor organization needs."""

    client: WatchForClient
    coordinator: WatchForCoordinator
    heartbeats: HeartbeatManager
    organization_id: str
    organization_name: str
    can_write: bool
    org_device_id: str | None = None
