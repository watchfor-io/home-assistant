"""Runtime objects kept on the config entry while it is loaded."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from .api import WatchForClient
from .const import ACCESS_HOME_ONLY, ACCESS_READ, ACCESS_WRITE

if TYPE_CHECKING:
    from .coordinator import WatchForCoordinator
    from .extras import DashboardExtras
    from .heartbeats import HeartbeatManager


@dataclass(slots=True)
class WatchForRuntime:
    """Everything one loaded WatchFor organization needs."""

    client: WatchForClient
    coordinator: WatchForCoordinator
    heartbeats: HeartbeatManager
    organization_id: str
    organization_name: str
    # Monitors, incidents, maintenance: a read + write connection only.
    can_write: bool
    org_device_id: str | None = None
    # Dismissed tips and the last resolved incident (the dashboard's extras).
    extras: DashboardExtras | None = None
    # 0.7: "Read + this home only" (``homes:own``): the home and its own
    # monitor may change, nothing else in WatchFor.
    home_only: bool = False

    @property
    def can_change_home(self) -> bool:
        """The home (its checks, watches, test alerts) may change in WatchFor."""
        return self.can_write or self.home_only

    @property
    def access(self) -> str:
        """write, home_only or read (for the card and diagnostics)."""
        if self.can_write:
            return ACCESS_WRITE
        return ACCESS_HOME_ONLY if self.home_only else ACCESS_READ
