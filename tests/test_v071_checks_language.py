"""0.7.1 QA batch 10: check names in WatchFor follow a fast language switch.

Reproduced on stage: Home Assistant switched lt → de → en within seconds;
three reloads overlapped and PUT /checks got a 429. The English signature was
stored while WatchFor kept the German names, so they were never sent again.
Now the signature is stored only once a PUT went through (a 429 or any
failure keeps the old one, and the next try sends the list as it is then),
and an entry's PUTs go one at a time across reloads, each reading the list
when its turn comes: the last language goes out last.
"""

from __future__ import annotations

import asyncio
import time
from typing import Any
from unittest.mock import AsyncMock

from freezegun.api import FrozenDateTimeFactory
from homeassistant.const import EVENT_CORE_CONFIG_UPDATE
from homeassistant.core import HomeAssistant
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed

from custom_components.watchfor import describe
from custom_components.watchfor.api import WatchForRateLimitError
from custom_components.watchfor.const import CONF_HOME
from custom_components.watchfor.home import CHECKS_PUT_ROUNDS, check_defs

from .conftest import MockClient, setup_entry
from .test_home import home_ping  # noqa: F401
from .test_v071_restart import health_entry


def names(defs: list[dict[str, Any]]) -> list[str]:
    """The names of the device checks in a list."""
    return [
        d["name"]
        for d in defs
        if d["key"] in ("devices_offline", "batteries_low", "batteries_critical")
    ]


def low(lang: str) -> str:
    return describe.text(lang, "check_batteries_low")


async def test_a_429_keeps_the_old_signature(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
    freezer: FrozenDateTimeFactory,
) -> None:
    """Busy: nothing stored, the next try sends the list as it is then."""
    entry = await setup_entry(hass, health_entry())
    home = entry.runtime_data.heartbeats.home
    put = mock_client.put_home_checks
    assert low("en") in names(put.await_args.args[1])
    # One attempt: the client never sends an older list again by itself.
    assert put.await_args.kwargs == {"retries": 0}
    english = entry.data[CONF_HOME]["checks_sig"]
    assert english

    hass.config.language = "de"
    put.side_effect = WatchForRateLimitError("busy", retry_after=90)
    await home.async_sync_checks()
    assert low("de") in names(put.await_args.args[1])
    assert entry.data[CONF_HOME]["checks_sig"] == english
    assert home._checks_retry_at is not None
    assert home._checks_retry_at - time.monotonic() >= 89
    count = put.await_count

    # Switched on before the next try: that one sends the current list.
    hass.config.language = "lt"
    put.side_effect = None
    freezer.tick(91)
    async_fire_time_changed(hass)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert put.await_count == count + 1
    assert low("lt") in names(put.await_args.args[1])
    stored = entry.data[CONF_HOME]["checks_sig"]
    assert stored not in ("", english)
    assert home._checks_retry_at is None
    # Stored: the next sync sends nothing.
    await home.async_sync_checks()
    assert put.await_count == count + 1
    await hass.config_entries.async_unload(entry.entry_id)


async def test_overlapping_reloads_send_the_last_language_last(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
) -> None:
    """lt → de → en: a slow PUT of German never lands after the English one."""
    hass.config.language = "lt"
    entry = await setup_entry(hass, health_entry())
    put = mock_client.put_home_checks
    assert low("lt") in names(put.await_args.args[1])
    # WatchFor as it applies them: a slow request goes on at the server
    # even when the run that sent it is unloaded meanwhile.
    sent: list[list[str]] = []
    applied: list[list[str]] = []
    slow = asyncio.Event()

    async def server(listed: list[str]) -> None:
        if len(sent) == 1:
            await slow.wait()
        applied.append(listed)

    async def answer(_: str, defs: list[dict[str, Any]], **__: Any) -> None:
        listed = names(defs)
        sent.append(listed)
        await asyncio.shield(
            hass.async_create_background_task(server(listed), "watchfor server")
        )

    put.side_effect = answer

    def switch(lang: str) -> None:
        hass.config.language = lang
        hass.bus.async_fire(EVENT_CORE_CONFIG_UPDATE)

    # A regression fails here, never hangs (the slow request always ends).
    try:
        async with asyncio.timeout(30):
            switch("de")
            await hass.async_block_till_done()
            runtime = entry.runtime_data
            assert low("de") in sent[0]
            # English while the German list is still on its way.
            switch("en")
            await hass.async_block_till_done()
            assert entry.runtime_data is not runtime
            assert len(sent) == 1
            slow.set()
            await hass.async_block_till_done(wait_background_tasks=True)
            assert [low("en") in s for s in sent] == [False, True]
            # The last one WatchFor applied is English, and so is what is stored.
            assert low("en") in applied[-1]
            stored = entry.data[CONF_HOME]["checks_sig"]
            await entry.runtime_data.heartbeats.home.async_sync_checks()
            assert len(sent) == 2
            assert entry.data[CONF_HOME]["checks_sig"] == stored
    finally:
        slow.set()
    await hass.config_entries.async_unload(entry.entry_id)


async def test_a_list_that_changes_while_it_goes_goes_again(
    hass: HomeAssistant,
    mock_client: MockClient,
    mock_send_ping: AsyncMock,
    home_ping: AsyncMock,  # noqa: F811
) -> None:
    """Read again once it went: the current list goes too (a few times at most)."""
    entry: MockConfigEntry = await setup_entry(hass, health_entry())
    home = entry.runtime_data.heartbeats.home
    put = mock_client.put_home_checks
    # Sent in Dutch, German meanwhile: German goes too, then stays.
    langs = iter(["de"])

    async def switch(*_: Any, **__: Any) -> None:
        hass.config.language = next(langs, hass.config.language)

    put.side_effect = switch
    put.reset_mock()
    hass.config.language = "nl"
    await home.async_sync_checks()
    assert [low("nl") in names(c.args[1]) for c in put.await_args_list] == [
        True,
        False,
    ]
    assert low("de") in names(put.await_args.args[1])
    assert home._checks_retry_at is None
    expected = [d.with_pause() for d in check_defs(hass, entry.options)]
    assert put.await_args.args[1] == expected

    # Changing every time it goes: the rest from the next try.
    put.reset_mock()
    hass.config.language = "nl"
    langs = iter(["lt", "de", "lt"])
    await home.async_sync_checks()
    assert put.await_count == CHECKS_PUT_ROUNDS
    assert home._checks_retry_at is not None
    await hass.config_entries.async_unload(entry.entry_id)
