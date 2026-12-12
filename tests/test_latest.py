"""Headline numbers of a monitor's latest check (on demand, per type)."""

from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock, patch

from homeassistant.core import HomeAssistant
import pytest
from pytest_homeassistant.common import MockConfigEntry
from pytest_homeassistant.typing import WebSocketGenerator

from custom_components.watchfor.api import WatchForClient, WatchForConnectionError
from custom_components.watchfor.latest import METRICS, headline_metrics

from .conftest import MockClient

HTTP_PAGE: dict[str, Any] = {
    "id": "mon_web",
    "type": "http",
    # Never sent on: configuration and anything else outside the list.
    "config": {"headers": {"Authorization": "[redacted]"}},
    "ping_url": "https://watchfor.io/p/secret",
    "last_check": {"at": "2026-12-11T11:59:30Z", "duration_ms": 182},
    "latest": {
        "checked_at": "2026-12-11T11:59:30Z",
        "cert_days_left": 52,
        "status_code": 200,
        "ttfb_ms": 95,
        "body": "<html>…",
    },
}


async def test_client_reads_the_monitor_page() -> None:
    """GET /monitors/{id}, the id escaped; anything but an object is empty."""
    client = WatchForClient(AsyncMock(), "key")
    with patch.object(
        WatchForClient, "request", AsyncMock(return_value=HTTP_PAGE)
    ) as request:
        assert await client.get_monitor_detail("a/b") == HTTP_PAGE
    request.assert_awaited_once_with("GET", "/monitors/a%2Fb")
    with patch.object(WatchForClient, "request", AsyncMock(return_value=[])):
        assert await client.get_monitor_detail("x") == {}


def test_every_type_has_at_most_four_known_fields() -> None:
    """35 types; paths only under latest / last_check; never a secret."""
    assert len(METRICS) == 35
    for kind, specs in METRICS.items():
        assert 1 <= len(specs) <= 4, kind
        for spec in specs:
            assert spec[1].startswith(("latest.", "last_check.")), spec
            assert not any(
                word in spec[1] for word in ("ping_url", "token", "config", "target")
            )


def test_values_are_cleaned() -> None:
    """Nulls, wrong types and empties are left out; lists and text are capped."""
    body = {
        "latest": {
            "listed_count": 2,
            "checked_count": 60,
            "listed_on": [f"list{i}" for i in range(9)],
            "timeout_count": True,  # not a number
        }
    }
    assert headline_metrics("blacklist", body) == [
        {"key": "listed", "value": 2, "unit": "count", "of": 60},
        {
            "key": "listed_on",
            "value": [f"list{i}" for i in range(6)] + ["+3"],
            "unit": "list",
        },
    ]
    assert (
        headline_metrics(
            "safe_browsing", {"latest": {"listed": "no", "threat_types": "x"}}
        )
        == []
    )
    assert headline_metrics(
        "ssl", {"latest": {"issuer": "x" * 200, "protocol": {}}}
    ) == [{"key": "issuer", "value": "x" * 80, "unit": "text"}]
    # Empty lists, "no status code" and "0 of 0" say nothing.
    assert headline_metrics(
        "rdap", {"latest": {"nameservers": [], "registrar": "R"}}
    ) == [{"key": "registrar", "value": "R", "unit": "text"}]
    assert headline_metrics(
        "seo", {"latest": {"robots_txt_status": 0, "changed_pages": 1}}
    ) == [{"key": "changed_pages", "value": 1, "unit": "count"}]
    assert (
        headline_metrics(
            "api",
            {
                "latest": {
                    "status_code": 0,
                    "assertions_failed": 0,
                    "assertions_total": 0,
                }
            },
        )
        == []
    )
    assert headline_metrics(
        "api", {"latest": {"assertions_failed": 1, "assertions_total": 3}}
    ) == [{"key": "assertions_failed", "value": 1, "unit": "count", "of": 3}]
    assert headline_metrics("browser", {"latest": "nope"}) == []
    assert headline_metrics("unknown_type", HTTP_PAGE) == []
    # Never more than four, in the web app's order.
    full = {
        "latest": {
            "lcp_ms": 2100,
            "cls": 0.02,
            "tbt_ms": 180,
            "performance_score": 0.91,
        }
    }
    assert [m["key"] for m in headline_metrics("browser", full)] == [
        "lcp",
        "cls",
        "tbt",
        "performance",
    ]
    assert [
        m["key"]
        for m in headline_metrics(
            "cms", {"latest": {"name": "WordPress", "detected": True, "source": "meta"}}
        )
    ] == [
        "cms",
        "cms_detected",
        "match_source",
    ]
    many = {
        "latest": {"connected": True, "login_ok": True, "secure": False},
        "last_check": {"duration_ms": 4},
    }
    assert len(headline_metrics("ftp", many)) == 4


async def test_latest_command(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    mock_client: MockClient,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """On demand, cached a minute, only known monitors, errors as data."""
    mock_client.get_monitor_detail.return_value = HTTP_PAGE
    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": "watchfor/latest", "monitor_id": "mon_web"})
    response = await client.receive_json()
    assert response["success"] is True
    assert response["result"] == {
        "monitor_id": "mon_web",
        "type": "http",
        "checked_at": "2026-12-11T11:59:30Z",
        "metrics": [
            {"key": "response_time", "value": 182, "unit": "ms"},
            {"key": "ssl_certificate", "value": 52, "unit": "d"},
            {"key": "status_code", "value": "200", "unit": "text"},
            {"key": "ttfb", "value": 95, "unit": "ms"},
        ],
    }
    assert "secret" not in str(response["result"])
    # Cached: a second open within the minute costs nothing.
    await client.send_json_auto_id({"type": "watchfor/latest", "monitor_id": "mon_web"})
    assert (await client.receive_json())["result"]["metrics"]
    mock_client.get_monitor_detail.assert_awaited_once_with("mon_web")

    await client.send_json_auto_id({"type": "watchfor/latest", "monitor_id": "nope"})
    assert (await client.receive_json())["error"]["code"] == "not_found"

    mock_client.get_monitor_detail.side_effect = WatchForConnectionError("down")
    await client.send_json_auto_id(
        {
            "type": "watchfor/latest",
            "monitor_id": "mon_api",
            "entry_id": init_integration.entry_id,
        }
    )
    assert (await client.receive_json())["result"] == {
        "monitor_id": "mon_api",
        "error": "unavailable",
    }


@pytest.mark.parametrize("fill", [20])
async def test_latest_shares_the_fetch_budget(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    mock_client: MockClient,
    hass_ws_client: WebSocketGenerator,
    fill: int,
) -> None:
    """With the minute's budget spent it answers rate_limited, without a request."""
    import time  # noqa: PLC0415

    from custom_components.watchfor.history import DATA_BUDGET  # noqa: PLC0415

    hass.data[DATA_BUDGET] = [time.monotonic()] * fill
    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": "watchfor/latest", "monitor_id": "mon_ssl"})
    result = (await client.receive_json())["result"]
    assert result["error"] == "rate_limited"
    assert 0 <= result["retry_after"] <= 60
    mock_client.get_monitor_detail.assert_not_called()


async def test_cache_stays_small(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    mock_client: MockClient,
) -> None:
    """At most 64 monitors are remembered."""
    from custom_components.watchfor.history import DATA_BUDGET  # noqa: PLC0415
    from custom_components.watchfor.latest import (  # noqa: PLC0415
        DATA_LATEST_CACHE,
        LATEST_CACHE_SIZE,
        async_get_latest,
    )

    mock_client.get_monitor_detail.return_value = {
        "type": "dns",
        "latest": {"lookup_ms": 3},
    }
    for n in range(LATEST_CACHE_SIZE + 2):
        hass.data[DATA_BUDGET] = []
        await async_get_latest(hass, init_integration, f"m{n}")
    assert len(hass.data[DATA_LATEST_CACHE]) == LATEST_CACHE_SIZE
