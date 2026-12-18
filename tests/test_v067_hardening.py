"""0.6.7 hardening: text and links from WatchFor stay text and our own links.

Every server string that reaches a Repairs issue, a fix flow or a setup /
options step is escaped (one line, no Markdown, no bare link); a home's
link is WatchFor's only when it is on the entry's own server, else built
here; the alive period is believed within 60–3600 s; pings name the server.
"""

from __future__ import annotations

from collections.abc import Generator
from dataclasses import replace
import re
import time
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

from freezegun.api import FrozenDateTimeFactory
from homeassistant.const import CONF_API_KEY
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import issue_registry as ir
import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.watchfor.api import (
    Monitor,
    WatchForConnectionError,
    WatchForError,
)
from custom_components.watchfor.const import (
    CONF_HOME,
    DOMAIN,
    home_url,
    markdown_text,
    page_link,
    server_link,
)
from custom_components.watchfor.heartbeats import DATA_ALIVE
from custom_components.watchfor.history import async_watch_incidents
from custom_components.watchfor.home import (
    MODE_HOME,
    async_get_home_pinger,
    home_data,
)
from custom_components.watchfor.repairs import (
    RecreateHeartbeatFlow,
    RegroupHomeFlow,
    WaitingWatchFlow,
    Z2mAvailabilityFlow,
)
from custom_components.watchfor.z2m import Z2mError, local_url

from .conftest import (
    ORG_NAME,
    SERVER,
    WATCH_KEY,
    MockClient,
    entry_options,
    make_config_entry,
    make_plan,
    setup_entry,
)
from .test_config_flow import PACKAGE_OFF, _api_key_to_package, _oauth_entry
from .test_home import (  # noqa: F401
    HOME_ID,
    home_entry_data,
    home_ping,
    leak_home,
    make_home,
)
from .test_onboarding import _choose, _watched, homes  # noqa: F401

# What a WatchFor organization, a monitor or an error could be called.
EVIL = (
    "Acme\n# [Click here](https://evil.example/login) *now* "
    "www.evil.example <b>x</b> `c`\x00|~"
)
SAFE = markdown_text(EVIL)
HOME_PAGE = f"{SERVER}/dashboard/organization/homes/{HOME_ID}"


@pytest.fixture
def no_entry_setup() -> Generator[None]:
    """The entry a setup flow creates is not set up (no network behind it)."""
    with patch("custom_components.watchfor.async_setup_entry", return_value=True):
        yield


def escaped(text: str) -> None:
    """``EVIL`` went in only as text: escaped, one line, no link."""
    assert SAFE in text
    assert "[Click here](" not in text
    assert "\n#" not in text
    assert "https://evil" not in text


def flow_of(cls: Any, hass: HomeAssistant, *args: Any) -> Any:
    flow = cls(*args)
    flow.hass, flow.flow_id, flow.handler, flow.context = hass, "f", DOMAIN, {}
    return flow


def placeholders(hass: HomeAssistant, issue_id: str) -> dict[str, str]:
    issue = ir.async_get(hass).async_get_issue(DOMAIN, issue_id)
    assert issue is not None
    return dict(issue.translation_placeholders or {})


# ------------------------------------------------------------------ helpers


def test_markdown_text() -> None:
    """Escaped, one line, cut, and no address turned into a link."""
    assert SAFE == (
        "Acme \\# \\[Click here\\](https:\\/\\/evil.example/login) \\*now\\* "
        "www\\.evil.example \\<b\\>x\\</b\\> \\`c\\` \\|\\~"
    )
    # An e-mail address is text, never a mailto: link.
    assert markdown_text("o***@gmail.com") == "o\\*\\*\\*\\@gmail.com"
    assert markdown_text("Line\r\nbreak and\x85more") == "Line break and more"
    assert markdown_text("WWW.Shop.example") == "WWW\\.Shop.example"
    assert markdown_text("  padded  ") == "padded"
    assert markdown_text("x" * 400) == "x" * 299 + "…"
    assert markdown_text("abc def", 5) == "abc…"
    assert markdown_text(WatchForError("Plan *limit*")) == "Plan \\*limit\\*"
    # Brackets are escaped, so parentheses can't make a link: left as they are.
    assert markdown_text("Remote access (HTTPS)") == "Remote access (HTTPS)"


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ("http://192.168.1.5:8080", "http://192.168.1.5:8080"),
        ("https://z2m.example/#/settings", "https://z2m.example/#/settings"),
        (
            "/hassio/ingress/45df7312_zigbee2mqtt",
            "/hassio/ingress/45df7312_zigbee2mqtt",
        ),
        ("javascript:alert(1)", None),
        ("data:text/html,<script>", None),
        ("//evil.example/x", None),
        ("http://user@evil.example/", None),
        ("http://[::1", None),
        ("http://z2m:99999/", None),
        ("http:///nohost", None),
        ("https://z2m.example/a)[b](https://evil)", None),
        ("/a path", None),
        ("/x<script>", None),
    ],
)
def test_page_link(url: str, expected: str | None) -> None:
    """A link is an http(s) page or a Home Assistant path, nothing else."""
    assert page_link(url) == expected


def test_home_and_server_links() -> None:
    """WatchFor's link only when it is on the entry's server; else built here."""
    own = {"id": HOME_ID, "dashboard_url": f"{HOME_PAGE}?org=a"}
    assert home_url(SERVER, own) == f"{HOME_PAGE}?org=a"
    assert home_url(f"{SERVER}/", {"id": HOME_ID}) == HOME_PAGE
    for foreign in (
        "https://evil.example/dashboard/organization/homes/x",
        "http://watchfor.io/dashboard",
        "javascript:alert(1)",
        f"{SERVER}/a)[Click here](https://evil.example)",
        f"{SERVER}/a b",
        "https://watchfor.io.evil.example/",
        7,
    ):
        assert home_url(SERVER, {"id": HOME_ID, "dashboard_url": foreign}) == (
            HOME_PAGE
        )
    assert home_url(SERVER, None) == f"{SERVER}/dashboard/organization/homes"
    assert home_url(SERVER, {"id": "a/b?c"}) == (
        f"{SERVER}/dashboard/organization/homes/a%2Fb%3Fc"
    )
    assert server_link(None, SERVER, "built") == "built"


def test_zigbee2mqtt_links_are_pages_only() -> None:
    """What MQTT says is a page link or none (never script, never Markdown)."""
    assert local_url("homeassistant://hassio/ingress/x") == "/hassio/ingress/x"
    assert local_url("homeassistant:////evil.example") == "/evil.example"
    assert local_url("javascript:alert(1)") is None
    assert local_url("http://z2m.local:8080/)[x](https://evil)") is None


# --------------------------------------------------- issues and fix flows


async def test_issues_name_the_organization_as_text(
    hass: HomeAssistant, init_integration: MockConfigEntry
) -> None:
    """Too many monitors, a failed or refused heartbeat: escaped text."""
    entry = init_integration
    hass.config_entries.async_update_entry(entry, title=EVIL)
    entry.runtime_data.coordinator._update_scope_issue(500, True)
    escaped(placeholders(hass, f"too_many_monitors_{entry.entry_id}")["organization"])
    heartbeats = entry.runtime_data.heartbeats
    for plan_limit in (True, False):
        heartbeats._issue_heartbeat_failed(WatchForError(EVIL), plan_limit=plan_limit)
        found = placeholders(hass, f"heartbeat_failed_{entry.entry_id}")
        escaped(found["organization"])
        escaped(found["error"])


async def test_fix_flows_show_errors_as_text(
    hass: HomeAssistant, init_integration: MockConfigEntry, mock_client: MockClient
) -> None:
    """WatchFor's (or Zigbee2MQTT's) error in a fix flow is text."""
    entry = init_integration
    mock_client.create_heartbeat.side_effect = WatchForError(EVIL)
    flow = flow_of(RecreateHeartbeatFlow, hass, entry.entry_id, "backups", "Backups")
    result = await flow.async_step_confirm({})
    assert result["reason"] == "failed"
    escaped(result["description_placeholders"]["error"])

    mock_client.delete_monitor.side_effect = WatchForError(EVIL)
    flow = flow_of(WaitingWatchFlow, hass, entry.entry_id, WATCH_KEY)
    result = await flow.async_step_remove_delete()
    assert result["reason"] == "failed"
    escaped(result["description_placeholders"]["error"])

    tip = MagicMock()
    tip.async_enable = AsyncMock(side_effect=Z2mError(EVIL))
    tip.async_restart = AsyncMock(side_effect=Z2mError(EVIL))
    flow = flow_of(Z2mAvailabilityFlow, hass, entry.entry_id)
    with patch.object(flow, "_tip", return_value=tip):
        for result in (
            await flow.async_step_turn_on({}),
            await flow.async_step_restart_now(),
        ):
            assert result["reason"] == "z2m_failed"
            escaped(result["description_placeholders"]["error"])

    hass.config_entries.async_update_entry(entry, title=EVIL)
    result = await flow_of(RegroupHomeFlow, hass, entry.entry_id).async_step_init()
    escaped(result["description_placeholders"]["organization"])


async def test_home_issues_and_links(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """Paused, waiting, gone: the organization as text, the link our own."""
    entry = await leak_home(
        hass, freezer, dashboard_url="https://evil.example/dashboard/homes/x"
    )
    hass.config_entries.async_update_entry(entry, title=EVIL)
    home = entry.runtime_data.heartbeats.home
    # The card and the watch's "All incidents" never get the foreign link.
    assert home.url == HOME_PAGE
    assert home.facts()["url"] == HOME_PAGE
    incidents = await async_watch_incidents(hass, entry, "no_such_watch")
    assert incidents["all_url"] == f"{HOME_PAGE}?tab=incidents"

    home._sync_issues("paused")
    paused = placeholders(hass, f"home_paused_{entry.entry_id}")
    escaped(paused["organization"])
    assert paused["url"] == HOME_PAGE
    home._sync_issues("waiting_for_slot")
    escaped(
        placeholders(hass, f"home_waiting_for_slot_{entry.entry_id}")["organization"]
    )
    home._home_gone()
    escaped(placeholders(hass, f"home_unmerged_{entry.entry_id}")["organization"])


async def test_options_home_note_never_links_elsewhere(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """A home link from another host (or one that breaks Markdown): ours instead."""
    entry = await leak_home(hass, freezer)
    for foreign in (
        "https://evil.example/homes/1",
        f"{SERVER}/x)[Click here](https://evil.example",
    ):
        hass.config_entries.async_update_entry(
            entry,
            data={
                **entry.data,
                CONF_HOME: {**entry.data[CONF_HOME], "dashboard_url": foreign},
            },
        )
        result = await hass.config_entries.options.async_init(entry.entry_id)
        result = await hass.config_entries.options.async_configure(
            result["flow_id"], {"next_step_id": "gone"}
        )
        note = result["description_placeholders"]["home_note"]
        assert f"({HOME_PAGE}?tab=alerting)" in note
        assert "evil" not in note


# ------------------------------------------------------- alive period, pings


def test_alive_period_from_post_homes_is_clamped() -> None:
    """60–3600 s only; nothing (0) keeps what the entry had."""
    for given, previous, expected in (
        (5, {}, 60),
        (86_400, {}, 3600),
        (300, {}, 300),
        (0, {"alive_seconds": 120}, 120),
        (0, {"alive_seconds": 9_999_999}, 3600),
        (0, {"alive_seconds": "junk"}, 60),
        (0, {}, 60),
    ):
        data = home_data(
            make_home(alive_seconds=given), mode=MODE_HOME, previous=previous
        )
        assert data["alive_seconds"] == expected, (given, previous)


async def test_home_pinger_clamps_and_names_the_server(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
) -> None:
    """A stored period out of bounds is clamped; every home ping names the server."""
    entry = await setup_entry(
        hass, make_config_entry(data=home_entry_data(alive_seconds=1))
    )
    pinger = async_get_home_pinger(hass, entry.entry_id)
    assert pinger is not None
    assert pinger.period == 60
    assert pinger.server == SERVER
    assert home_ping.await_count > 0
    assert {call.kwargs["server"] for call in home_ping.await_args_list} == {SERVER}
    # Unloaded while the pings are still patched.
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_alive_pings_name_the_server(
    hass: HomeAssistant, init_integration: MockConfigEntry, mock_send_ping: AsyncMock
) -> None:
    """The legacy online heartbeat and the watches' pings: only to the server."""
    pinger = hass.data[DATA_ALIVE][init_integration.entry_id]
    assert pinger.server == SERVER
    assert mock_send_ping.await_count > 0
    assert {c.kwargs["server"] for c in mock_send_ping.await_args_list} == {SERVER}


# ------------------------------------------------------------- setup steps


@pytest.mark.usefixtures("auto_share_names")
async def test_reauth_names_the_organization_as_text(
    hass: HomeAssistant, mock_client: MockClient
) -> None:
    entry = _oauth_entry()
    entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(entry, title=EVIL)
    result = await entry.start_reauth_flow(hass)
    assert result["step_id"] == "reauth_confirm"
    escaped(result["description_placeholders"]["organization"])


@pytest.mark.usefixtures("auto_share_names", "no_entry_setup")
async def test_setup_shows_watchfor_text_as_text(
    hass: HomeAssistant, mock_client: MockClient
) -> None:
    """Plan name, region, a checking server's words, names and errors: text."""
    mock_client.get_plan.return_value = replace(make_plan(), name=EVIL)
    await hass.config.async_update(external_url="https://home.example.com")
    mock_client.run_diagnostic.return_value = {"success": False, "error": EVIL}
    result = await _api_key_to_package(hass)
    escaped(result["description_placeholders"]["plan_line"])
    escaped(result["description_placeholders"]["plan"])
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {**PACKAGE_OFF, "check_reachable": True}
    )
    assert result["step_id"] == "outside"
    escaped(result["description_placeholders"]["result"])
    hass.config_entries.flow.async_abort(result["flow_id"])

    # Reachable: the region's name; then a monitor WatchFor names and a
    # heartbeat it refuses.
    mock_client.run_diagnostic.return_value = {"success": True}
    mock_client.list_locations.return_value = {
        "data": [{"id": "x-1", "region": EVIL, "country_code": "LT"}]
    }
    hass.config.country = "LT"
    mock_client.create_monitor.side_effect = None
    mock_client.create_monitor.return_value = Monitor.from_api(
        {"id": "o1", "name": EVIL, "type": "http"}
    )
    mock_client.create_heartbeat.side_effect = WatchForError(EVIL)
    result = await _api_key_to_package(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {**PACKAGE_OFF, "alive": True, "check_reachable": True}
    )
    escaped(result["description_placeholders"]["region"])
    escaped(result["description_placeholders"]["result"])
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"outside_checks": True}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["description"] == "created_partial"
    escaped(result["description_placeholders"]["created"])
    escaped(result["description_placeholders"]["failed"])
    assert not re.search(r"\n[^•]", result["description_placeholders"]["failed"])


@pytest.mark.usefixtures("auto_share_names", "no_entry_setup")
@pytest.mark.parametrize(
    ("given", "expected"),
    [
        ("https://evil.example/dashboard/organization/homes/x", HOME_PAGE),
        (f"{HOME_PAGE}?org=acme", f"{HOME_PAGE}?org=acme"),
        ("", HOME_PAGE),
    ],
)
async def test_finish_links_the_home_on_this_server(
    hass: HomeAssistant,
    homes: MockClient,  # noqa: F811
    given: str,
    expected: str,
) -> None:
    """The setup's last step links the home here, never on another host."""
    homes.create_home.return_value = replace(
        homes.create_home.return_value, dashboard_url=given
    )
    result = await _watched(hass)
    result = await _choose(hass, result, "finish")
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["description_placeholders"]["home_url"] == expected


async def test_names_from_watchfor_are_kept_short(
    hass: HomeAssistant, mock_client: MockClient
) -> None:
    """A huge organization name never floods a Repairs description."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="A" * 5000,
        unique_id="org_big",
        data={CONF_API_KEY: "x"},
        options=entry_options(),
    )
    flow = flow_of(RegroupHomeFlow, hass, entry.entry_id)
    entry.add_to_hass(hass)
    result = await flow.async_step_init()
    assert len(result["description_placeholders"]["organization"]) == 300
    assert ORG_NAME not in result["description_placeholders"]["organization"]


# ------------------------------------------- review of #36: never silent


REFUSED = WatchForError(
    "Refusing a ping outside the WatchFor server", code="ping_url_refused"
)


async def test_metrics_that_cant_be_read_keep_the_last_numbers(
    hass: HomeAssistant, init_integration: MockConfigEntry, mock_client: MockClient
) -> None:
    """An export over the cap: the poll goes on, numbers kept, Repairs says so."""
    entry = init_integration
    hass.config_entries.async_update_entry(entry, title=EVIL)
    coordinator = entry.runtime_data.coordinator
    before = dict(coordinator.data.metrics)
    assert before
    issue_id = f"metrics_unavailable_{entry.entry_id}"

    async def poll() -> None:
        coordinator._last_metrics = None
        await coordinator.async_refresh()
        assert coordinator.last_update_success
        assert coordinator.data.metrics == before

    mock_client.get_monitor_metrics.side_effect = WatchForError(
        "The answer is larger than 16 MB"
    )
    await poll()
    found = placeholders(hass, issue_id)
    escaped(found["organization"])
    assert found["error"] == "The answer is larger than 16 MB"

    # A short outage is no news; it is after three reads in a row.
    mock_client.get_monitor_metrics.side_effect = None
    await poll()
    assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is None
    mock_client.get_monitor_metrics.side_effect = WatchForConnectionError("down")
    for _ in range(2):
        await poll()
        assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is None
    await poll()
    assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is not None
    mock_client.get_monitor_metrics.side_effect = None
    await poll()
    assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is None


async def test_a_refused_ping_is_never_silent(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    mock_send_ping: AsyncMock,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Legacy: the online heartbeat and a watch's report; gone when both deliver."""
    entry = init_integration
    hass.config_entries.async_update_entry(entry, title=EVIL)
    issue_id = f"ping_refused_{entry.entry_id}"
    pinger = hass.data[DATA_ALIVE][entry.entry_id]
    manager = entry.runtime_data.heartbeats
    runner = manager.runners[WATCH_KEY]
    mock_send_ping.side_effect = REFUSED
    await pinger._ping()
    assert pinger.last_error == "ping_url_refused"
    found = placeholders(hass, issue_id)
    escaped(found["organization"])
    assert found["server"] == "https:\\/\\/watchfor.io"
    assert caplog.text.count("ping address outside https://watchfor.io") == 1
    assert "/p/" not in caplog.text
    assert not await manager._ping(runner, ok=True, body="OK")
    # Still one note, still one warning.
    assert caplog.text.count("ping address outside") == 1

    mock_send_ping.side_effect = None
    await pinger._ping()
    # The watch's own address still waits for a delivered report.
    assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is not None
    assert await manager._ping(runner, ok=True, body="OK")
    assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is None


async def test_a_refused_home_ping_is_never_silent(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """A home: its alive ping and its report; gone when a ping goes out."""
    entry = await leak_home(hass, freezer)
    issue_id = f"ping_refused_{entry.entry_id}"
    pinger = async_get_home_pinger(hass, entry.entry_id)
    assert pinger is not None
    home_ping.side_effect = REFUSED
    await pinger._run()
    assert pinger.last_error == "ping_url_refused"
    assert placeholders(hass, issue_id)["server"] == "https:\\/\\/watchfor.io"
    home = entry.runtime_data.heartbeats.home
    await home._async_send(time.monotonic())
    assert home.last_error == "ping_url_refused"
    assert home.last_result == "not_sent"
    home_ping.side_effect = None
    await pinger._run()
    assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is None
    assert await hass.config_entries.async_unload(entry.entry_id)


@pytest.mark.usefixtures("entity_registry_enabled_by_default")
async def test_a_refused_screenshot_link_is_never_silent(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A link outside WatchFor's storage: logged (host only) and a Repairs note."""
    shop = Monitor.from_api(
        {"id": "mon_pw", "name": EVIL, "type": "playwright", "target": "https://s"}
    )
    mock_client.list_monitors.side_effect = None
    mock_client.list_monitors.return_value = [shop]
    secret = "https://evil.example/shot.png?X-Amz-Signature=s3cr3t"
    mock_client.get_latest_browser_run.return_value = {
        "run_id": "r1",
        "screenshot_urls": {"final": secret},
    }
    mock_client.download.side_effect = WatchForError(
        "Refusing a download from outside WatchFor's storage",
        code="storage_url_refused",
    )
    entry = await setup_entry(hass, make_config_entry())
    entity = next(
        e
        for e in hass.data["image"].entities
        if getattr(e, "monitor_id", None) == "mon_pw"
    )
    assert await entity.async_image() is None
    issue_id = f"screenshot_refused_{entry.entry_id}_mon_pw"
    found = placeholders(hass, issue_id)
    escaped(found["monitor"])
    assert found["host"] == "evil.example"
    assert "outside WatchFor's storage (evil.example)" in caplog.text
    assert "s3cr3t" not in caplog.text
    # The next screenshot loads: the note goes.
    mock_client.download.side_effect = None
    mock_client.download.return_value = (b"\x89PNG\r\n\x1a\n" + b"\0" * 8, "")
    assert await entity.async_image() is not None
    assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is None
