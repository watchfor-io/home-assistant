"""The shipped blueprints are valid, pinned and careful with WatchFor's text."""

from __future__ import annotations

import json
from pathlib import Path
import re
import shutil

from homeassistant.components.blueprint import models, schemas
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.setup import async_setup_component
from homeassistant.util import yaml as yaml_util
import pytest
from pytest_homeassistant.common import async_mock_service

SOURCE = Path(__file__).resolve().parents[1] / "blueprints" / "automation" / "watchfor"


@pytest.mark.parametrize("path", sorted(SOURCE.glob("*.yaml")), ids=lambda p: p.name)
def test_blueprint_is_valid(path: Path) -> None:
    """Each file loads as an automation blueprint for HA 2026.12."""
    blueprint = models.Blueprint(
        yaml_util.load_yaml(str(path)),
        expected_domain="automation",
        schema=schemas.BLUEPRINT_SCHEMA,
    )
    assert blueprint.metadata["homeassistant"]["min_version"] == "2026.12.0"


@pytest.fixture
def install_flash(hass: HomeAssistant) -> None:
    """Put the blueprint where Home Assistant looks for it."""
    target = Path(hass.config.path("blueprints", "automation", "watchfor"))
    target.mkdir(parents=True, exist_ok=True)
    shutil.copy(SOURCE / "flash_lights.yaml", target / "flash_lights.yaml")


@pytest.mark.usefixtures("install_flash")
async def test_two_rooms_flash_at_once_keep_their_own_snapshot(
    hass: HomeAssistant,
) -> None:
    """Kitchen and bedroom automations from one blueprint never share a scene."""
    created = async_mock_service(hass, "scene", "create")
    restored = async_mock_service(hass, "scene", "turn_on")
    deleted = async_mock_service(hass, "scene", "delete")
    async_mock_service(hass, "light", "turn_on")
    async_mock_service(hass, "light", "turn_off")
    assert await async_setup_component(
        hass,
        "automation",
        {
            "automation": [
                {
                    "id": room,
                    "alias": f"Flash {room}",
                    "use_blueprint": {
                        "path": "watchfor/flash_lights.yaml",
                        "input": {
                            "lights": [f"light.{room}"],
                            "severity": "any",
                            "flashes": 1,
                        },
                    },
                }
                for room in ("kitchen", "bedroom")
            ]
        },
    )
    await hass.async_block_till_done()
    hass.bus.async_fire(
        "watchfor_incident",
        {"type": "incident_opened", "severity": "critical", "monitor_name": "Freezer"},
    )
    await hass.async_block_till_done()
    # Two delays per flash: let them pass.
    for _ in range(3):
        await hass.async_block_till_done(wait_background_tasks=True)
    scenes = {call.data["scene_id"]: call.data["snapshot_entities"] for call in created}
    assert scenes == {
        "watchfor_flash_flash_kitchen": ["light.kitchen"],
        "watchfor_flash_flash_bedroom": ["light.bedroom"],
    }

    def targets(calls: list[ServiceCall]) -> set[str]:
        return {e for call in calls for e in call.data["entity_id"]}

    expected = {
        "scene.watchfor_flash_flash_kitchen",
        "scene.watchfor_flash_flash_bedroom",
    }
    assert targets(restored) == expected
    assert targets(deleted) == expected


MANIFEST = SOURCE.parents[2] / "custom_components" / "watchfor" / "manifest.json"


@pytest.mark.parametrize("path", sorted(SOURCE.glob("*.yaml")), ids=lambda p: p.name)
def test_source_url_is_the_release_tag(path: Path) -> None:
    """0.6.7: re-importing fetches the release this file came with, never main."""
    version = json.loads(MANIFEST.read_text())["version"]
    metadata = yaml_util.load_yaml(str(path))["blueprint"]
    assert metadata["source_url"] == (
        "https://github.com/watchfor-io/home-assistant/blob/"
        f"v{version}/blueprints/automation/watchfor/{path.name}"
    ), "bump the blueprints' source_url with the version"


@pytest.mark.parametrize("path", sorted(SOURCE.glob("*.yaml")), ids=lambda p: p.name)
def test_no_raw_check_output_is_spoken_or_sent(path: Path) -> None:
    """0.6.7: a check's raw text (detected, message) never reaches a person."""
    text = path.read_text()
    assert "event.detected" not in text
    assert "event.message" not in text
    assert "data.detected" not in text


def test_iphone_critical_alerts_are_opt_in() -> None:
    """0.6.7: the person turns critical alerts on; the default is off."""
    inputs = yaml_util.load_yaml(str(SOURCE / "notify_phone.yaml"))["blueprint"][
        "input"
    ]
    assert inputs["critical_alert"]["default"] is False


def test_readme_imports_are_the_release_tag() -> None:
    """0.6.7: the README's import buttons fetch this release, never main."""
    from urllib.parse import parse_qs, unquote, urlsplit  # noqa: PLC0415

    version = json.loads(MANIFEST.read_text())["version"]
    readme = (Path(__file__).parents[1] / "README.md").read_text()
    urls = [
        unquote(parse_qs(urlsplit(link).query)["blueprint_url"][0])
        for link in re.findall(
            r"https://my\.home-assistant\.io/redirect/blueprint_import/\?[^)\s]+",
            readme,
        )
    ]
    assert len(urls) == len(list(SOURCE.glob("*.yaml"))), (
        "one import button per blueprint"
    )
    for url in urls:
        assert url.startswith(
            f"https://raw.githubusercontent.com/watchfor-io/home-assistant/v{version}/blueprints/"
        ), url
    # Nowhere in what ships or documents an import: a blueprint from main.
    for text in (readme, *(p.read_text() for p in SOURCE.glob("*.yaml"))):
        assert "/main/blueprints" not in text
        assert "%2Fmain%2Fblueprints" not in text


@pytest.fixture
def install_both(hass: HomeAssistant) -> None:
    """Flash and announce, where Home Assistant looks for them."""
    target = Path(hass.config.path("blueprints", "automation", "watchfor"))
    target.mkdir(parents=True, exist_ok=True)
    for name in ("flash_lights.yaml", "announce_incidents.yaml"):
        shutil.copy(SOURCE / name, target / name)


@pytest.mark.usefixtures("install_both")
async def test_sensors_gone_is_a_to_do_not_an_alarm(hass: HomeAssistant) -> None:
    """0.7: an incident the integration marks ``cause: sensors_gone`` is skipped."""
    flashed = async_mock_service(hass, "scene", "create")
    for domain, service in (
        ("scene", "turn_on"),
        ("scene", "delete"),
        ("light", "turn_on"),
        ("light", "turn_off"),
    ):
        async_mock_service(hass, domain, service)
    spoken = async_mock_service(hass, "tts", "speak")
    assert await async_setup_component(
        hass,
        "automation",
        {
            "automation": [
                {
                    "id": "flash",
                    "alias": "Flash",
                    "use_blueprint": {
                        "path": "watchfor/flash_lights.yaml",
                        "input": {
                            "lights": ["light.kitchen"],
                            "severity": "any",
                            "flashes": 1,
                        },
                    },
                },
                {
                    "id": "announce",
                    "alias": "Announce",
                    "use_blueprint": {
                        "path": "watchfor/announce_incidents.yaml",
                        "input": {
                            "speakers": ["media_player.kitchen"],
                            "tts_engine": "tts.home_assistant_cloud",
                            # Quiet hours a second long: never now.
                            "quiet_start": "03:00:00",
                            "quiet_end": "03:00:01",
                        },
                    },
                },
            ]
        },
    )
    await hass.async_block_till_done()
    base = {"type": "incident_opened", "severity": "critical", "monitor_name": "Home"}

    async def fire(data: dict[str, object]) -> None:
        hass.bus.async_fire("watchfor_incident", data)
        for _ in range(3):
            await hass.async_block_till_done(wait_background_tasks=True)

    await fire(
        {**base, "title": "Home: Water leak: sensors gone", "cause": "sensors_gone"}
    )
    assert (len(flashed), len(spoken)) == (0, 0)
    await fire({**base, "title": "Home: Water leak"})
    assert (len(flashed), len(spoken)) == (1, 1)


@pytest.mark.usefixtures("install_both")
async def test_a_homes_check_is_named_never_the_whole_home(
    hass: HomeAssistant,
) -> None:
    """QA: "Test Home: Freezer too warm", and "… is OK again" for that check.

    The check is Home Assistant's own name for it (event ``check``); an
    incident without one (any other monitor) says the monitor as before.
    """
    spoken = async_mock_service(hass, "tts", "speak")
    assert await async_setup_component(
        hass,
        "automation",
        {
            "automation": [
                {
                    "id": "announce",
                    "alias": "Announce",
                    "use_blueprint": {
                        "path": "watchfor/announce_incidents.yaml",
                        "input": {
                            "speakers": ["media_player.kitchen"],
                            "tts_engine": "tts.home_assistant_cloud",
                            "announce_resolved": True,
                            "quiet_start": "03:00:00",
                            "quiet_end": "03:00:01",
                        },
                    },
                },
            ]
        },
    )
    await hass.async_block_till_done()
    base = {"severity": "critical", "monitor_name": "Test Home"}

    async def fire(data: dict[str, object]) -> str:
        hass.bus.async_fire("watchfor_incident", data)
        for _ in range(3):
            await hass.async_block_till_done(wait_background_tasks=True)
        return str(spoken[-1].data["message"])

    opened = {**base, "type": "incident_opened", "check": "Freezer too warm\n"}
    assert (
        await fire(opened)
        == "WatchFor alert: Test Home: Freezer too warm has a problem."
    )
    resolved = {**opened, "type": "incident_resolved"}
    assert await fire(resolved) == "WatchFor: Test Home: Freezer too warm is OK again."
    other = {
        "severity": "critical",
        "monitor_name": "Website",
        "type": "incident_opened",
    }
    assert await fire(other) == "WatchFor alert: Website has a problem."
