"""0.6.5: every link lands where it says, inside Home Assistant when it can."""

from __future__ import annotations

from datetime import UTC, datetime
import sys
from types import ModuleType, SimpleNamespace
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir

from custom_components.watchfor.abandoned import async_sync_stuck_issues
from custom_components.watchfor.const import DOMAIN, entry_page_url, with_query
from custom_components.watchfor.repairs import Z2mAvailabilityFlow
from custom_components.watchfor.watches import StuckIntegration
from custom_components.watchfor.z2m import addon_url, local_url

SINCE = datetime(2026, 12, 18, 9, 0, tzinfo=UTC)
TEXTS = ("since 09:00", "1 device", "counted", "moved")


def test_url_helpers() -> None:
    """An entry's own page; a query added to, never glued on."""
    assert entry_page_url("shelly", "01ABC") == (
        "/config/integrations/integration/shelly#config_entry=01ABC"
    )
    assert entry_page_url("a b", "x#y") == (
        "/config/integrations/integration/a%20b#config_entry=x%23y"
    )
    assert with_query("https://w.test/m/1", tab="alerting") == (
        "https://w.test/m/1?tab=alerting"
    )
    assert with_query("https://w.test/m/1?org=a&tab=x", tab="alerting") == (
        "https://w.test/m/1?org=a&tab=alerting"
    )


async def test_a_failing_entry_links_to_itself(hass: HomeAssistant) -> None:
    """entry_down and integration_down open that very entry."""
    one = StuckIntegration("shelly", "Shelly", 1, SINCE, "e_plug", "Plug", ("d1",))
    hub = StuckIntegration("hue", "Philips Hue", 4, SINCE, "e_hub", "", ())
    async_sync_stuck_issues(
        hass, "wf", {one.key: one, hub.key: hub}, {one.key: TEXTS, hub.key: TEXTS}
    )
    registry = ir.async_get(hass)
    found = {
        issue.translation_key: issue.translation_placeholders or {}
        for (domain, _), issue in registry.issues.items()
        if domain == DOMAIN
    }
    assert found["entry_down"]["entry_url"] == (
        "/config/integrations/integration/shelly#config_entry=e_plug"
    )
    assert found["integration_down"]["entry_url"] == (
        "/config/integrations/integration/hue#config_entry=e_hub"
    )


def test_zigbee2mqtt_links(hass: HomeAssistant) -> None:
    """The add-on's own link made local; its page only when it's installed."""
    assert local_url(None) is None
    assert local_url("http://192.168.1.5:8080") == "http://192.168.1.5:8080"
    assert local_url("homeassistant://hassio/ingress/45df7312_zigbee2mqtt") == (
        "/hassio/ingress/45df7312_zigbee2mqtt"
    )
    # No Supervisor (Docker, a standalone Zigbee2MQTT): no link at all.
    assert addon_url(hass) is None


def _fake_hassio(addons: Any) -> ModuleType:
    module = ModuleType("homeassistant.components.hassio")

    def get_addons_info(_: HomeAssistant) -> dict[str, Any]:
        if isinstance(addons, Exception):
            raise addons
        return dict(addons)

    module.get_addons_info = get_addons_info  # type: ignore[attr-defined]
    return module


def test_the_addon_page_only_when_installed(
    hass: HomeAssistant, monkeypatch: Any
) -> None:
    """Supervisor here: the add-on's page if it is installed (edge too)."""
    hass.config.components.add("hassio")
    name = "homeassistant.components.hassio"
    monkeypatch.setitem(sys.modules, name, _fake_hassio({"core_ssh": {}}))
    assert addon_url(hass) is None
    monkeypatch.setitem(
        sys.modules, name, _fake_hassio({"45df7312_zigbee2mqtt_edge": {}})
    )
    assert addon_url(hass) == "/hassio/ingress/45df7312_zigbee2mqtt_edge"
    # Supervisor not ready yet: no link rather than a guess.
    monkeypatch.setitem(sys.modules, name, _fake_hassio(RuntimeError("not ready")))
    assert addon_url(hass) is None
    hass.config.components.remove("hassio")


async def test_in_zigbee2mqtt_without_a_link(hass: HomeAssistant) -> None:
    """No known page: the same words, no dead link."""
    flow = Z2mAvailabilityFlow("wf")
    flow.hass, flow.flow_id, flow.handler, flow.context = hass, "z", DOMAIN, {}
    tip = SimpleNamespace(facts=lambda: {"hours": 25, "sensors": 2, "url": None})
    flow._tip = lambda: tip  # type: ignore[method-assign,assignment,return-value]
    result = await flow.async_step_in_z2m()
    assert result["reason"] == "z2m_in_z2m_no_link"
    assert result["description_placeholders"]["url"] == ""
    tip = SimpleNamespace(facts=lambda: {"hours": 25, "sensors": 2, "url": "/x"})
    result = await flow.async_step_in_z2m()
    assert result["reason"] == "z2m_in_z2m"
    assert result["description_placeholders"]["url"] == "/x"
