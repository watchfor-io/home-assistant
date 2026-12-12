"""An integration whose devices all went offline together: one row and a suggestion."""

from __future__ import annotations

from collections.abc import Callable, Generator
from datetime import timedelta
import json
from typing import Any
from unittest.mock import AsyncMock, patch

from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import ConfigEntryDisabler, ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import (
    device_registry as dr,
    entity_registry as er,
    issue_registry as ir,
)
from homeassistant.setup import async_setup_component
import pytest
from pytest_homeassistant.common import MockConfigEntry
from pytest_homeassistant.components.repairs import (
    process_repair_fix_flow,
    start_repair_fix_flow,
)
from pytest_homeassistant.typing import ClientSessionGenerator, WebSocketGenerator

from custom_components.watchfor.abandoned import (
    async_sync_issues,
    issue_id,
    suggestions,
)
from custom_components.watchfor.const import DOMAIN
from custom_components.watchfor.report import build_report, card_items
from custom_components.watchfor.watches import DeviceHealthEvaluator

from .conftest import NOW, MockClient, entry_options, make_config_entry, setup_entry


@pytest.fixture
def zigbee(
    hass: HomeAssistant,
    device_registry: dr.DeviceRegistry,
    entity_registry: er.EntityRegistry,
) -> Generator[Callable[..., list[str]]]:
    """Devices of an integration (one switch each); returns their entity ids."""
    made: list[MockConfigEntry] = []

    def make(domain: str, count: int) -> list[str]:
        entry = MockConfigEntry(domain=domain, title=domain.upper())
        entry.add_to_hass(hass)
        entry.mock_state(hass, ConfigEntryState.LOADED)
        made.append(entry)
        ids = []
        for n in range(count):
            device = device_registry.async_get_or_create(
                config_entry_id=entry.entry_id,
                identifiers={(domain, f"d{n}")},
                name=f"{domain} device {n}",
            )
            ids.append(
                entity_registry.async_get_or_create(
                    "switch",
                    domain,
                    f"{domain}_{n}",
                    device_id=device.id,
                    config_entry=entry,
                ).entity_id
            )
        return ids

    yield make
    for entry in made:
        entry.mock_state(hass, ConfigEntryState.NOT_LOADED)


def _offline(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    entity_ids: list[str],
    gap: timedelta = timedelta(0),
) -> None:
    for n, entity_id in enumerate(entity_ids):
        freezer.move_to(NOW + gap * n)
        hass.states.async_set(entity_id, "unavailable")


def _evaluate(hass: HomeAssistant, at: timedelta = timedelta(minutes=30)) -> Any:
    evaluator = DeviceHealthEvaluator(
        hass, "device_health", "Device health", {"unavailable_minutes": 10}
    )
    return evaluator, evaluator.evaluate(NOW + at)


async def test_detected_and_grouped(
    hass: HomeAssistant,
    zigbee: Callable[..., list[str]],
    freezer: FrozenDateTimeFactory,
) -> None:
    """23 of 23 ZHA devices offline in the same minutes: one row, one report item."""
    zha = zigbee("zha", 23)
    mqtt = zigbee("mqtt", 4)
    _offline(hass, freezer, zha, timedelta(seconds=20))
    _offline(hass, freezer, mqtt[:1])
    for entity_id in mqtt[1:]:
        hass.states.async_set(entity_id, "on")
    evaluator, result = _evaluate(hass)
    assert list(evaluator.abandoned) == ["zha"]
    info = evaluator.abandoned["zha"]
    assert (info.count, info.since) == (23, NOW)
    # One line for ZHA; the single MQTT device is listed as usual.
    assert result.reason.startswith("Offline devices (1): mqtt device 0 unavailable")
    assert "zha: 23 devices offline (since" in result.reason
    assert result.problems == 2
    report = json.loads(
        build_report(
            source_name="Home",
            version="0.2.2",
            ok=False,
            summary="x",
            items=result.items,
        )
    )
    assert [i["name"] for i in report["items"] if not i["ok"]] == [
        "mqtt device 0",
        "zha",
    ]
    assert report["counts"]["problem"] == 2
    card = card_items(result.items)
    assert len([c for c in card if c.get("group") == "zha"]) == 23
    assert next(c for c in card if c["kind"] == "integration")["value"] == 23


@pytest.mark.parametrize(
    ("total", "offline", "gap"),
    [
        (4, 4, timedelta(0)),  # too few devices
        (10, 7, timedelta(0)),  # under 80 %
        (6, 6, timedelta(minutes=3)),  # spread over 15 minutes
    ],
)
async def test_not_abandoned(
    hass: HomeAssistant,
    zigbee: Callable[..., list[str]],
    total: int,
    offline: int,
    gap: timedelta,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Below the thresholds devices are listed one by one."""
    ids = zigbee("zha", total)
    _offline(hass, freezer, ids[:offline], gap)
    for entity_id in ids[offline:]:
        hass.states.async_set(entity_id, "on")
    evaluator, result = _evaluate(hass, timedelta(minutes=60))
    assert evaluator.abandoned == {}
    assert result.reason.startswith(f"Offline devices ({offline})")


@pytest.fixture
async def home(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    zigbee: Callable[..., list[str]],
    freezer: FrozenDateTimeFactory,
) -> MockConfigEntry:
    """WatchFor set up while every ZHA device has been offline for 30 minutes."""
    freezer.move_to(NOW)
    ids = zigbee("zha", 8)
    _offline(hass, freezer, ids)
    # Offline for 7 hours: long enough to suggest (a short outage never is).
    freezer.move_to(NOW + timedelta(hours=7))
    entry = await setup_entry(hass, make_config_entry(options=entry_options()))
    await entry.runtime_data.heartbeats._evaluate_and_ping(
        entry.runtime_data.heartbeats.runners["device_health"]
    )
    return entry


async def test_suggestion_issue_and_card(
    hass: HomeAssistant, home: MockConfigEntry, issue_registry: ir.IssueRegistry
) -> None:
    """A Repairs issue and the dashboard's admin card; dismissed ones stay quiet."""
    issue = issue_registry.async_get_issue(DOMAIN, issue_id(home.entry_id, "zha"))
    assert issue is not None
    assert issue.is_fixable
    assert issue.translation_key == "abandoned_integration"
    assert issue.translation_placeholders is not None
    assert issue.translation_placeholders["count"] == "8"
    assert issue.translation_placeholders["since"].startswith(" (since ")
    watches = home.runtime_data.heartbeats.watches_payload()
    health = next(w for w in watches if w["id"] == "device_health")
    assert [a["domain"] for a in health["abandoned"]] == ["zha"]
    info = home.runtime_data.heartbeats.runners["device_health"].evaluator.abandoned[
        "zha"
    ]  # type: ignore[union-attr]
    later = NOW + timedelta(hours=7)
    assert suggestions({"abandoned_dismissed": ["zha"]}, {"zha": info}, later) == []
    assert suggestions({}, {"zha": info}, NOW + timedelta(hours=5)) == []
    # Gone (the devices came back): the issue goes too.
    # Without a known time the "(since …)" clause is left out.
    async_sync_issues(hass, home.entry_id, home.options, {"zha": info}, {}, now=later)
    unknown = issue_registry.async_get_issue(DOMAIN, issue_id(home.entry_id, "zha"))
    assert unknown is not None
    assert unknown.translation_placeholders is not None
    assert unknown.translation_placeholders["since"] == ""
    async_sync_issues(hass, home.entry_id, home.options, {}, {}, now=later)
    assert (
        issue_registry.async_get_issue(DOMAIN, issue_id(home.entry_id, "zha")) is None
    )


async def test_fix_flow_stop_watching(
    hass: HomeAssistant,
    home: MockConfigEntry,
    hass_client: ClientSessionGenerator,
    issue_registry: ir.IssueRegistry,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Stop watching: ZHA leaves device health (devices and batteries); reload."""
    assert await async_setup_component(hass, "repairs", {})
    client = await hass_client()
    flow = await start_repair_fix_flow(client, DOMAIN, issue_id(home.entry_id, "zha"))
    assert flow["type"] == "menu"
    assert flow["menu_options"] == ["stop_watching", "keep_watching"]
    with patch.object(hass.config_entries, "async_schedule_reload") as reload:
        result = await process_repair_fix_flow(
            client, flow["flow_id"], {"next_step_id": "stop_watching"}
        )
    assert result["type"] == "create_entry"
    reload.assert_called_once_with(home.entry_id)
    assert "zha" in home.options["device_integrations_excluded"]
    assert "zha" in home.options["battery_integrations_excluded"]
    assert (
        issue_registry.async_get_issue(DOMAIN, issue_id(home.entry_id, "zha")) is None
    )
    assert "device health no longer watches zha" in caplog.text


async def test_fix_flow_keep_watching_is_remembered(
    hass: HomeAssistant,
    home: MockConfigEntry,
    hass_client: ClientSessionGenerator,
    issue_registry: ir.IssueRegistry,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Keep watching: no reload, the issue goes and isn't raised again."""
    assert await async_setup_component(hass, "repairs", {})
    client = await hass_client()
    flow = await start_repair_fix_flow(client, DOMAIN, issue_id(home.entry_id, "zha"))
    with patch.object(hass.config_entries, "async_schedule_reload") as reload:
        await process_repair_fix_flow(
            client, flow["flow_id"], {"next_step_id": "keep_watching"}
        )
    reload.assert_not_called()
    assert home.options["abandoned_dismissed"] == ["zha"]
    assert "keep watching zha" in caplog.text
    heartbeats = home.runtime_data.heartbeats
    await heartbeats._evaluate_and_ping(heartbeats.runners["device_health"])
    assert (
        issue_registry.async_get_issue(DOMAIN, issue_id(home.entry_id, "zha")) is None
    )
    health = next(w for w in heartbeats.watches_payload() if w["id"] == "device_health")
    assert health["abandoned"] == []
    # Still one grouped row in the report: the answer only silences the suggestion.
    assert "zha: 8 devices offline" in (
        heartbeats.runners["device_health"].result.reason or ""
    )


async def test_fix_flow_entry_gone(
    hass: HomeAssistant,
    home: MockConfigEntry,
    hass_client: ClientSessionGenerator,
) -> None:
    """The entry was removed meanwhile: the flow aborts."""
    assert await async_setup_component(hass, "repairs", {})
    client = await hass_client()
    for step in ("stop_watching", "keep_watching"):
        flow = await start_repair_fix_flow(
            client, DOMAIN, issue_id(home.entry_id, "zha")
        )
        with patch.object(hass.config_entries, "async_get_entry", return_value=None):
            result = await process_repair_fix_flow(
                client, flow["flow_id"], {"next_step_id": step}
            )
        assert result["type"] == "abort"


async def test_dashboard_answers(
    hass: HomeAssistant, home: MockConfigEntry, hass_ws_client: WebSocketGenerator
) -> None:
    """The dashboard card's buttons: keep (no reload) and stop (reload)."""
    client = await hass_ws_client(hass)
    with patch.object(hass.config_entries, "async_schedule_reload") as reload:
        await client.send_json_auto_id(
            {"type": "watchfor/settings/set", "changes": {"keep_watching": "zha"}}
        )
        assert (await client.receive_json())["result"]["changed"] == [
            "abandoned_dismissed"
        ]
        reload.assert_not_called()
        await client.send_json_auto_id(
            {"type": "watchfor/settings/set", "changes": {"stop_watching": "zha"}}
        )
        await client.receive_json()
        reload.assert_called_once()
    assert "zha" in home.options["device_integrations_excluded"]


@pytest.mark.parametrize("minutes", [16, 1])
async def test_an_outage_is_not_called_abandoned(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    zigbee: Callable[..., list[str]],
    freezer: FrozenDateTimeFactory,
    issue_registry: ir.IssueRegistry,
    minutes: int,
) -> None:
    """Everything offline for minutes (router, Wi-Fi, power): one neutral row, no suggestion."""
    freezer.move_to(NOW)
    ids = zigbee("esphome", 6)
    _offline(hass, freezer, ids)
    freezer.move_to(NOW + timedelta(minutes=minutes + 1))
    entry = await setup_entry(
        hass, make_config_entry(options=entry_options(unavailable_minutes=minutes))
    )
    heartbeats = entry.runtime_data.heartbeats
    await heartbeats._evaluate_and_ping(heartbeats.runners["device_health"])
    reason = heartbeats.runners["device_health"].result.reason or ""
    assert "esphome: 6 devices offline" in reason
    assert (
        issue_registry.async_get_issue(DOMAIN, issue_id(entry.entry_id, "esphome"))
        is None
    )
    health = next(w for w in heartbeats.watches_payload() if w["id"] == "device_health")
    assert health["abandoned"] == []
    # Six hours later it is suggested.
    freezer.move_to(NOW + timedelta(hours=6, minutes=1))
    await heartbeats._evaluate_and_ping(heartbeats.runners["device_health"])
    assert (
        issue_registry.async_get_issue(DOMAIN, issue_id(entry.entry_id, "esphome"))
        is not None
    )


async def test_issues_go_with_the_entry(
    hass: HomeAssistant, home: MockConfigEntry, issue_registry: ir.IssueRegistry
) -> None:
    """Disabling or removing WatchFor removes its suggestions; a reload keeps them."""
    key = issue_id(home.entry_id, "zha")
    await hass.config_entries.async_reload(home.entry_id)
    await hass.async_block_till_done()
    assert issue_registry.async_get_issue(DOMAIN, key) is not None
    await hass.config_entries.async_set_disabled_by(
        home.entry_id, ConfigEntryDisabler.USER
    )
    await hass.async_block_till_done()
    assert issue_registry.async_get_issue(DOMAIN, key) is None
    ir.async_create_issue(
        hass,
        DOMAIN,
        key,
        is_fixable=True,
        severity=ir.IssueSeverity.WARNING,
        translation_key="abandoned_integration",
    )
    await hass.config_entries.async_remove(home.entry_id)
    await hass.async_block_till_done()
    assert issue_registry.async_get_issue(DOMAIN, key) is None


async def test_answers_are_checked_and_undone(
    hass: HomeAssistant, home: MockConfigEntry, hass_ws_client: WebSocketGenerator
) -> None:
    """Only listed integrations; "keep" refreshes the card at once; and can be undone."""
    client = await hass_ws_client(hass)
    for key in ("stop_watching", "keep_watching"):
        await client.send_json_auto_id(
            {"type": "watchfor/settings/set", "changes": {key: "not_here"}}
        )
        assert (await client.receive_json())["success"] is False
    with patch("custom_components.watchfor.settings.async_dispatcher_send") as refresh:
        await client.send_json_auto_id(
            {"type": "watchfor/settings/set", "changes": {"keep_watching": "zha"}}
        )
        await client.receive_json()
    refresh.assert_called_once()
    await client.send_json_auto_id({"type": "watchfor/settings/get"})
    kept = (await client.receive_json())["result"]["device_health"]["kept"]
    assert kept == [{"domain": "zha", "name": "zha"}]
    await client.send_json_auto_id(
        {"type": "watchfor/settings/set", "changes": {"unkeep": "zha"}}
    )
    await client.receive_json()
    assert home.options["abandoned_dismissed"] == []
