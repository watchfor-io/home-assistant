"""0.6.1 setup: a busy WatchFor never means "no homes"; a paused home says so."""

from __future__ import annotations

from collections.abc import Generator
from unittest.mock import AsyncMock, patch

from homeassistant.core import HomeAssistant
import pytest

from custom_components.watchfor.api import WatchForError, WatchForRateLimitError
from custom_components.watchfor.const import CONF_HOME

from .conftest import MockClient
from .test_home import make_home

pytestmark = pytest.mark.usefixtures("auto_share_names")


@pytest.fixture(autouse=True)
def mock_setup_entry() -> Generator[AsyncMock]:
    """Do not set up the entry the flow creates."""
    with patch(
        "custom_components.watchfor.async_setup_entry", return_value=None
    ) as setup:
        yield setup


# ------------------------------------------------- setup: 429, paused (P2)


async def test_setup_busy_never_falls_back_to_monitors(
    hass: HomeAssistant, mock_client: MockClient
) -> None:
    """POST /homes 429 in setup: the same form says "busy"; nothing made."""
    from homeassistant.data_entry_flow import FlowResultType  # noqa: PLC0415

    from .test_onboarding import PACKAGE, _watched  # noqa: PLC0415

    mock_client.homes_available.side_effect = WatchForRateLimitError("slow")
    mock_client.create_home.side_effect = WatchForRateLimitError("slow")
    result = await _watched(hass)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "package"
    assert result["errors"] == {"base": "homes_busy"}
    assert (
        "whole home is one monitor" in result["description_placeholders"]["plan_line"]
    )
    mock_client.create_heartbeat.assert_not_awaited()
    # Submitted again once WatchFor answers: the home.
    mock_client.create_home.side_effect = None
    mock_client.create_home.return_value = make_home(created=True)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], PACKAGE)
    assert result["step_id"] == "watched"


async def test_setup_over_a_paused_home_says_so(
    hass: HomeAssistant, mock_client: MockClient
) -> None:
    """Resume refused: "paused" in the setup, and the finish text says it."""
    from homeassistant.data_entry_flow import FlowResultType  # noqa: PLC0415

    from .test_onboarding import _choose, _watched  # noqa: PLC0415

    mock_client.homes_available.return_value = True
    mock_client.create_home.side_effect = None
    mock_client.create_home.return_value = make_home(state="paused")
    mock_client.resume_home.side_effect = WatchForError("no", status=400)
    result = await _watched(hass)
    headline = result["description_placeholders"]["headline"]
    assert "**paused**" in headline
    assert "now reports" not in headline
    result = await _choose(hass, result, "finish")
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["description"] == "created_home_paused"
    assert result["data"][CONF_HOME]["state"] == "paused"


async def test_setup_resumes_and_says_it_reports(
    hass: HomeAssistant, mock_client: MockClient
) -> None:
    """Resumed: the usual headline."""
    from .test_onboarding import _watched  # noqa: PLC0415

    mock_client.homes_available.return_value = True
    mock_client.create_home.side_effect = None
    mock_client.create_home.return_value = make_home(state="paused")
    mock_client.resume_home.side_effect = None
    mock_client.resume_home.return_value = make_home(state="waiting_first_report")
    result = await _watched(hass)
    assert "now reports" in result["description_placeholders"]["headline"]
