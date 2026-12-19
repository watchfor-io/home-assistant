"""0.7.1 QA (a real home): the words of a held check never disagree with the card.

- While Device health is held after a restart its report rows say what the
  card says ("Checking after restart · 0 of 1 device back"), never "1 device
  online" beside a check that isn't judged yet. A watch held by the start
  says the same about its sensors.
- With nothing to wait for (no device was online before) there is no count:
  "Checking after restart", never "0 of 0".
- A threshold sensor that reports "nan" or "inf" is online without a number:
  "no reading since 13:41", never "offline since".
- A sensor seen before that is out of Home Assistant now (deleted, being
  re-added) is "Not in Home Assistant right now" ("sensors_gone" to
  WatchFor), never "not seen yet"; that stays for one never seen.
- Private mode sends none of these words (no summaries at all).
"""

from __future__ import annotations

from datetime import timedelta
import json
from typing import Any
from unittest.mock import AsyncMock

from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.watchfor import describe
from custom_components.watchfor.const import (
    CONF_PRESETS,
    CONF_PRIVATE_MODE,
    CONF_WATCHES,
)
from custom_components.watchfor.home import _Track
from custom_components.watchfor.home_report import STATUS_PROBLEM
from custom_components.watchfor.watches import CustomEvaluator, WatchSpec

from .conftest import (
    FREEZER_ENTITY,
    NOW,
    WATCH_KEY,
    MockClient,
    entry_data,
    entry_options,
    home_data,
    make_config_entry,
    make_home,
    setup_entry,
)
from .home_contract import sender_issues
from .test_home import home_entry_data, home_ping, sent  # noqa: F401
from .test_v050_gone import payload, sent as checks_sent, tick, watch
from .test_v071_restart import (  # noqa: F401
    add_device,
    at,
    before_restart,
    owner,
    remember,
    restart,
    shown,
)

LANGS = ("en", "lt", "de", "nl", "fr", "pl", "es", "pt", "pt-BR")
FREEZER = "sensor.garage_freezer_temperature"
# A server that takes the reason a check is unknown (README §7.1).
PENDING = ["check_pending"]

# The card's words (frontend/src/restart-i18n.ts), capitalised where a line starts.
CARD = {
    "en": (
        "Checking after restart",
        "Checking after restart · 0 of 1 device back",
        "Checking after restart · 9 of 12 devices back",
        "Checking after restart · 0 of 1 sensor back",
    ),
    "lt": (
        "Tikrinama po paleidimo",
        "Tikrinama po paleidimo · grįžo 0 iš 1 prietaiso",
        "Tikrinama po paleidimo · grįžo 9 iš 12 prietaisų",
        "Tikrinama po paleidimo · grįžo 0 iš 1 jutiklio",
    ),
    "de": (
        "Prüfung nach Neustart",
        "Prüfung nach Neustart · 0 von 1 Gerät zurück",
        "Prüfung nach Neustart · 9 von 12 Geräten zurück",
        "Prüfung nach Neustart · 0 von 1 Sensor zurück",
    ),
    "nl": (
        "Controle na herstart",
        "Controle na herstart · 0 van 1 apparaat terug",
        "Controle na herstart · 9 van 12 apparaten terug",
        "Controle na herstart · 0 van 1 sensor terug",
    ),
    "fr": (
        "Vérification après redémarrage",
        "Vérification après redémarrage · 0 appareil sur 1 de retour",
        "Vérification après redémarrage · 9 appareils sur 12 de retour",
        "Vérification après redémarrage · 0 capteur sur 1 de retour",
    ),
    "pl": (
        "Sprawdzanie po restarcie",
        "Sprawdzanie po restarcie · 0 z 1 urządzenia już działa",
        "Sprawdzanie po restarcie · 9 z 12 urządzeń już działa",
        "Sprawdzanie po restarcie · 0 z 1 czujnika już działa",
    ),
    "es": (
        "Comprobando tras el reinicio",
        "Comprobando tras el reinicio · 0 de 1 dispositivo de vuelta",
        "Comprobando tras el reinicio · 9 de 12 dispositivos de vuelta",
        "Comprobando tras el reinicio · 0 de 1 sensor de vuelta",
    ),
    "pt": (
        "A verificar após o reinício",
        "A verificar após o reinício · 0 de 1 dispositivo de volta",
        "A verificar após o reinício · 9 de 12 dispositivos de volta",
        "A verificar após o reinício · 0 de 1 sensor de volta",
    ),
    "pt-BR": (
        "Verificando após o reinício",
        "Verificando após o reinício · 0 de 1 dispositivo de volta",
        "Verificando após o reinício · 9 de 12 dispositivos de volta",
        "Verificando após o reinício · 0 de 1 sensor de volta",
    ),
}


@pytest.mark.parametrize("lang", LANGS)
def test_the_hold_in_the_cards_words(lang: str) -> None:
    """Every language as the card says it; no count without one, never "0 of 0"."""
    none, one, many, sensor = CARD[lang]
    assert describe.checking_back(lang, None, "devices") == none
    assert describe.checking_back(lang, (0, 0), "devices") == none
    assert describe.checking_back(lang, (0, 0), "sensors") == none
    assert describe.checking_back(lang, (0, 1), "devices") == one
    assert describe.checking_back(lang, (9, 12), "devices") == many
    assert describe.checking_back(lang, (0, 1), "sensors") == sensor
    # More back than counted (a device added meanwhile) never reads "13 of 12".
    assert describe.checking_back(lang, (13, 12), "devices") == describe.checking_back(
        lang, (12, 12), "devices"
    )
    assert set(describe._BACK_NOUNS[lang]) == {"devices", "sensors"}


def test_an_unknown_language_reads_english() -> None:
    """Home Assistant in a language WatchFor doesn't speak: English, whole."""
    assert describe.checking_back("sv", (0, 1), "devices") == CARD["en"][1]


def _health_entry(mock_client: MockClient, **options: Any) -> MockConfigEntry:
    for answer in ("get_home", "create_home", "rename_home"):
        getattr(mock_client, answer).side_effect = None
        getattr(mock_client, answer).return_value = make_home(features=PENDING)
    return make_config_entry(
        data=home_entry_data(features=PENDING),
        options=entry_options(
            **{
                CONF_PRESETS: {"alive": True, "device_health": True},
                CONF_WATCHES: [],
                **options,
            }
        ),
    )


async def start(
    hass: HomeAssistant, mock_client: MockClient, *watches: dict[str, Any]
) -> MockConfigEntry:
    """Only these watches, on a server that takes the reasons (test_v050_gone.start)."""
    mock_client.get_home.side_effect = None
    mock_client.get_home.return_value = make_home(features=PENDING)
    return await setup_entry(
        hass,
        make_config_entry(
            data=entry_data(**{"home": home_data(features=PENDING)}),
            options=entry_options(
                presets={
                    "alive": False,
                    "backups": False,
                    "device_health": False,
                    "system_health": False,
                },
                watches=list(watches),
            ),
        ),
    )


def _report_checks(ping: AsyncMock) -> dict[str, dict[str, Any]]:
    """The last report's checks by key (a conforming body)."""
    body, _ = sent(ping)[-1]
    assert sender_issues(body) == []
    return {c["key"]: c for c in json.loads(body)["checks"]}


# ------------------------------------------------------------- device health


async def test_the_held_rows_say_what_the_card_says(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    owner: MockConfigEntry,  # noqa: F811
) -> None:
    """One device online before, not back yet: "0 of 1 device back", never "1 device online"."""
    before_restart(freezer)
    _, entity_id = add_device(hass, owner, "Hallway motion")
    hass.states.async_set(entity_id, "unavailable")
    entry = _health_entry(mock_client)
    remember(hass_storage, entry, [er.async_get(hass).async_get(entity_id).device_id])
    manager = await restart(hass, freezer, entry)
    await at(hass, freezer, NOW + timedelta(seconds=10))
    checks = _report_checks(home_ping)
    devices = checks["devices_offline"]
    assert (devices["status"], devices["pending"]) == ("unknown", "starting")
    assert devices["summary"] == "Checking after restart · 0 of 1 device back"
    # The card says the same.
    card = shown(hass, entry, "device_health")
    assert (card["back"], card["total"], card["back_unit"]) == (0, 1, "devices")
    # The battery rows are held too: no "All batteries fine" beside them.
    for key in ("batteries_low", "batteries_critical"):
        assert checks[key]["status"] == "unknown"
        assert checks[key]["summary"] == "Checking after restart"
    # Back (and a minute over): judged, the count goes.
    hass.states.async_set(entity_id, "off")
    await at(hass, freezer, NOW + timedelta(seconds=70))
    checks = _report_checks(home_ping)
    assert checks["devices_offline"]["status"] == "ok"
    assert checks["devices_offline"]["summary"] == "1 device online"
    assert checks["batteries_low"]["summary"] == "No batteries watched"
    assert "device_health" in manager.released
    await hass.config_entries.async_unload(entry.entry_id)


async def test_a_low_battery_in_the_hold_keeps_the_devices_row_held(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    owner: MockConfigEntry,  # noqa: F811
) -> None:
    """A problem elsewhere doesn't judge the devices: they still say the count."""
    before_restart(freezer)
    device_id, entity_id = add_device(hass, owner, "Hallway motion")
    battery = (
        er.async_get(hass)
        .async_get_or_create(
            "sensor",
            "fake_zigbee",
            "hallway_battery",
            device_id=device_id,
            config_entry=owner,
            original_device_class="battery",
        )
        .entity_id
    )
    hass.states.async_set(entity_id, "unavailable")
    hass.states.async_set(battery, "unavailable")
    entry = _health_entry(mock_client)
    remember(hass_storage, entry, [device_id])
    manager = await restart(hass, freezer, entry)
    runner = manager.runners["device_health"]
    # The battery reports first (a sleepy sensor), and it is low.
    freezer.move_to(NOW + timedelta(seconds=5))
    hass.states.async_set(battery, "15", {"device_class": "battery"})
    hass.states.async_set(entity_id, "unavailable")
    await at(hass, freezer, NOW + timedelta(seconds=20))
    assert runner.result is not None
    assert runner.result.ok is False
    checks = _report_checks(home_ping)
    assert checks["batteries_low"]["status"] == "problem"
    devices = checks["devices_offline"]
    assert devices["status"] == "unknown"
    assert devices["summary"].startswith("Checking after restart · ")
    await hass.config_entries.async_unload(entry.entry_id)


async def test_nothing_to_wait_for_says_no_count(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """A fresh home without devices: "Checking after restart", never "0 of 0"."""
    before_restart(freezer)
    entry = _health_entry(mock_client)
    remember(hass_storage, entry, [])
    manager = await restart(hass, freezer, entry)
    runner = manager.runners["device_health"]
    await at(hass, freezer, NOW + timedelta(seconds=10))
    assert runner.result is not None
    assert (runner.result.ok, runner.result.pending) == (None, "starting")
    assert runner.result.reason == "Checking after restart"
    checks = _report_checks(home_ping)
    assert checks["devices_offline"]["status"] == "unknown"
    assert checks["devices_offline"]["summary"] == "Checking after restart"
    # The card gets the count (0 of 0) and says no number (restart-i18n.ts).
    card = shown(hass, entry, "device_health")
    assert (card["back"], card["total"]) == (0, 0)
    for body, _ in sent(home_ping):
        assert "0 of 0" not in body
    # A minute over: nothing waits, judged.
    await at(hass, freezer, NOW + timedelta(seconds=70))
    assert "device_health" in manager.released
    assert "0 of 0" not in json.dumps(shown(hass, entry, "device_health"))
    await hass.config_entries.async_unload(entry.entry_id)


async def test_private_mode_sends_no_hold_words(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
    owner: MockConfigEntry,  # noqa: F811
) -> None:
    """Private: the held rows carry their status and reason code only, no words, no names."""
    before_restart(freezer)
    _, entity_id = add_device(hass, owner, "Hallway motion")
    hass.states.async_set(entity_id, "unavailable")
    entry = _health_entry(mock_client, **{CONF_PRIVATE_MODE: True})
    remember(hass_storage, entry, [er.async_get(hass).async_get(entity_id).device_id])
    manager = await restart(hass, freezer, entry)
    await at(hass, freezer, NOW + timedelta(seconds=10))
    body, _ = sent(home_ping)[-1]
    assert "Hallway" not in body
    assert "Checking after restart" not in body
    checks = _report_checks(home_ping)
    assert (
        checks["devices_offline"]["status"],
        checks["devices_offline"]["pending"],
    ) == (
        "unknown",
        "starting",
    )
    assert all("summary" not in c for c in checks.values())
    assert manager.home._hold_words("devices_offline") == ""
    await hass.config_entries.async_unload(entry.entry_id)


# -------------------------------------------------------------- held watches


async def test_a_held_watch_says_its_count_in_the_report(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """A problem before the restart, fine now but not back: "0 of 1 sensor back", as the card."""
    before_restart(freezer)
    hass.states.async_set(FREEZER_ENTITY, "unknown")
    entry = make_config_entry(options=entry_options(**{CONF_PRESETS: {"alive": True}}))
    manager = await restart(hass, freezer, entry)
    home = manager.home
    home._tracks[WATCH_KEY] = _Track(status=STATUS_PROBLEM, since=NOW)
    home.observe(manager.runners[WATCH_KEY])
    await at(hass, freezer, NOW + timedelta(seconds=10))
    held = home._latest[WATCH_KEY]
    assert (held.status, held.pending) == ("unknown", "starting")
    assert held.summary == "Checking after restart · 0 of 1 sensor back"
    card = shown(hass, entry, WATCH_KEY)
    assert (card["back"], card["total"], card["back_unit"]) == (0, 1, "sensors")
    # A check no watch owns (the home itself): no count.
    assert home._hold_words("alive") == "Checking after restart"
    await hass.config_entries.async_unload(entry.entry_id)


# ---------------------------------------------------------- no reading (nan)


@pytest.mark.parametrize("raw", ["nan", "inf", "-inf", "NaN", "error"])
async def test_nan_reads_no_reading_never_offline(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
    raw: str,
) -> None:
    """Online without a number: "-2 °C when last seen · no reading since …"; the alarm stands."""
    hass.states.async_set(FREEZER, "-2", {"unit_of_measurement": "°C"})
    entry = await start(
        hass, mock_client, watch(FREEZER, condition="above", value="-10")
    )
    await tick(hass, freezer, 2)
    assert checks_sent(mock_send_ping)[-1]["status"] == "problem"
    hass.states.async_set(FREEZER, raw, {"unit_of_measurement": "°C"})
    await tick(hass, freezer, 2)
    last = checks_sent(mock_send_ping)[-1]
    assert last["status"] == "problem"
    assert "-2 °C when last seen · no reading since " in last["summary"], last
    assert "offline" not in last["summary"]
    # Its row: the threshold, no value now ("unknown"), never "unavailable".
    item = next(i for i in last["items"] if i["id"] == FREEZER)
    assert (item["kind"], item["state"], item["ok"]) == ("threshold", "unknown", False)
    assert "since" in item
    # The card: the alarm, "no reading" beside it.
    row = payload(entry)
    assert row["state"] == "failing"
    assert [(r["entity_id"], r.get("no_reading")) for r in row["alarm_offline"]] == [
        (FREEZER, True)
    ]
    assert "offline" not in row["reason"]
    # A real reading lets it go.
    hass.states.async_set(FREEZER, "-18", {"unit_of_measurement": "°C"})
    await tick(hass, freezer, 6)
    assert checks_sent(mock_send_ping)[-1]["status"] == "ok"
    assert "alarm_offline" not in payload(entry)


@pytest.mark.parametrize("lang", LANGS)
async def test_no_reading_in_every_language(hass: HomeAssistant, lang: str) -> None:
    """Its own words in every language; "offline" is never reused."""
    offline = describe.text(lang, "item_alarm_last", name="F", last="-2", since="S")
    words = describe.text(
        lang, "item_alarm_last_no_reading", name="F", last="-2", since="S"
    )
    held = describe.text(lang, "item_alarm_held_no_reading", name="F", since="S")
    assert words != offline
    assert held != describe.text(lang, "item_alarm_held", name="F", since="S")
    for text in (words, held):
        assert "offline" not in text.lower()
        assert text.endswith(" S")


async def test_no_reading_and_offline_held_together(hass: HomeAssistant) -> None:
    """Two sensors in alarm: one offline, one "nan" — each in its own words."""
    other = "sensor.cellar_freezer_temperature"
    spec = WatchSpec.from_dict(
        watch(FREEZER, other, condition="above", value="-10", name="Freezers")
    )
    attrs = {"unit_of_measurement": "°C"}
    hass.states.async_set(FREEZER, "-2", {**attrs, "friendly_name": "F1"})
    hass.states.async_set(other, "-2", {**attrs, "friendly_name": "F2"})
    evaluator = CustomEvaluator(hass, spec)
    now = NOW
    assert evaluator.evaluate(now).ok is False
    hass.states.async_set(FREEZER, "nan", {**attrs, "friendly_name": "F1"})
    hass.states.async_set(other, "unavailable", {"friendly_name": "F2"})
    result = evaluator.evaluate(now + timedelta(minutes=1))
    assert result.ok is False
    assert "no reading since" in result.reason
    assert "offline since" in result.reason
    assert evaluator.held == sorted([FREEZER, other])
    assert evaluator.no_reading == [FREEZER]
    # Waiting for a sensor: nothing held, nothing without a reading.
    evaluator.spec = WatchSpec.from_dict(
        {**watch(FREEZER, condition="above", value="-10"), "waiting": True}
    )
    evaluator.evaluate(now + timedelta(minutes=2))
    assert (evaluator.held, evaluator.no_reading) == ([], [])


async def test_a_private_sensor_without_a_number_names_nothing(
    hass: HomeAssistant,
) -> None:
    """A sensor that tells where someone is: its row has the outcome only."""
    speed = "sensor.car_speed"
    where = {"latitude": 54.7, "longitude": 25.3, "unit_of_measurement": "km/h"}
    spec = WatchSpec.from_dict(watch(speed, condition="above", value="130"))
    hass.states.async_set(speed, "150", where)
    evaluator = CustomEvaluator(hass, spec)
    assert evaluator.evaluate(NOW).ok is False
    hass.states.async_set(speed, "nan", where)
    result = evaluator.evaluate(NOW + timedelta(minutes=1))
    assert result.ok is False
    assert evaluator.no_reading == [speed]
    item = next(i for i in result.items if not i.ok)
    assert (item.kind, item.id, item.state, item.since) == (
        "threshold",
        None,
        None,
        None,
    )


# ------------------------------------------- out of Home Assistant (QA extra)


async def test_a_deleted_sensor_is_not_in_home_assistant_never_not_seen_yet(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Seen before, deleted now (inside the grace): "Not in Home Assistant right now"."""
    registry = er.async_get(hass)
    leak = registry.async_get_or_create(
        "binary_sensor", "fake", "leak", suggested_object_id="bathroom_leak"
    ).entity_id
    hass.states.async_set(leak, "off", {"friendly_name": "Bathroom leak"})
    entry = await start(hass, mock_client, watch(leak))
    await tick(hass, freezer, 2)
    assert checks_sent(mock_send_ping)[-1]["status"] == "ok"
    registry.async_remove(leak)
    hass.states.async_remove(leak)
    await tick(hass, freezer, 2)
    row = payload(entry)
    assert (row["state"], row["pending"]) == ("unknown", "not_in_ha")
    assert row["reason"] == "Not in Home Assistant right now (1): Bathroom leak"
    last = checks_sent(mock_send_ping)[-1]
    assert (last["status"], last["pending"]) == ("unknown", "sensors_gone")
    # A conforming body (the contract's pending words, README §2.7).
    body = next(
        c.args[2] for c in reversed(mock_send_ping.await_args_list) if c.args[2]
    )
    assert sender_issues(body) == []
    assert last["summary"] == "Not in Home Assistant right now (1): Bathroom leak"


async def test_a_sensor_never_seen_is_still_not_seen_yet(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Never seen (named before it exists): "not seen yet", on the card and to WatchFor."""
    entry = await start(hass, mock_client, watch("binary_sensor.new_leak"))
    await tick(hass, freezer, 2)
    row = payload(entry)
    assert (row["state"], row["pending"]) == ("unknown", "not_seen_yet")
    last = checks_sent(mock_send_ping)[-1]
    assert (last["status"], last["pending"]) == ("unknown", "not_seen_yet")
