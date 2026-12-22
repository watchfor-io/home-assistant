"""Plain-language texts: rule previews and fail reasons, in the system language.

English, Lithuanian, German, Dutch, French, Polish, Spanish and Portuguese
(Portugal ``pt`` and Brazil ``pt-BR``); any other language gets English.

These strings are built at runtime from the user's own choices, so they
cannot live in strings.json. They are short on purpose: a fail reason is
the first thing a person reads in the alert.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from datetime import datetime
from typing import Any, Final

from homeassistant.core import HomeAssistant, State
from homeassistant.helpers import (
    area_registry as ar,
    device_registry as dr,
    entity_registry as er,
    floor_registry as fr,
    label_registry as lr,
)
from homeassistant.helpers.translation import async_translate_state
from homeassistant.util import dt as dt_util

from .api.models import Incident

MAX_LISTED: Final = 5
# A binary sensor only ever stores on/off. People naturally type or pick the
# word the UI shows ("open", "wet", "detected"), so those words mean on/off.
BINARY_STATE_WORDS: Final = {
    "open": "on",
    "opened": "on",
    "opening": "on",
    "closed": "off",
    "wet": "on",
    "dry": "off",
    "detected": "on",
    "clear": "off",
    "occupied": "on",
    "not_occupied": "off",
    "unlocked": "on",
    "locked": "off",
    "home": "on",
    "away": "off",
    "not_home": "off",
    "problem": "on",
    "ok": "off",
    "true": "on",
    "false": "off",
}


def normalize_state_value(domain: str, value: str) -> str:
    """Map a UI word to the stored state for binary sensors ("open" → "on")."""
    value = value.strip()
    if domain != "binary_sensor":
        return value
    return BINARY_STATE_WORDS.get(value.casefold(), value)


_TEXTS: Final[dict[str, dict[str, str]]] = {
    "en": {
        "preview_prefix": "Alert me if {who} {what}",
        "preview_for": " for {minutes} min",
        "preview_happens_by": "Alert me if {who} has not {happened} by {time} every day",
        "happened_state": "changed",
        "happened_state_to": "become “{value}”",
        "happened_automation": "run",
        "happened_event": "fired",
        "who_single": "{name}",
        "who_any": "any of {count} entities{where}",
        "who_any_where": " in {places}",
        "who_any_kind": "any {kind}{where}",
        "who_nothing": "any of the selected entities (none match yet)",
        "event_name": "“{event}”",
        "preview_none_by": "Alert me if {who} has {happened} by {time} every day",
        "who_none": "none of the {count} entities{where}",
        "happened_none_state": "changed",
        "happened_none_state_to": "become “{value}”",
        "happened_none_automation": "run",
        "cond_below": "drops below {value}{unit}",
        "cond_above": "goes above {value}{unit}",
        "cond_state_is": "is {value}",
        "cond_state_not": "is not {value}",
        "cond_unavailable": "is unavailable or unknown",
        "cond_stale": "has not reported for {hours} h",
        "cond_attribute_is": "has {attribute} = “{value}”",
        "since": "since {time}",
        "and_more": "and {count} more",
        "reason_missing": "No longer in Home Assistant ({count}): {items}",
        "waiting_for_sensor": "Waiting for a sensor: pair one and pick it in this watch",
        "item_cant_report": "{name}: can't report ({since})",
        "sensors_offline": "{items} offline",
        "item_alarm_last": "{name}: {last} when last seen · offline {since}",
        "item_alarm_held": "{name}: alarm when last seen · offline {since}",
        "say_no_incidents": "no open incidents",
        "say_watches_ok": "all Home Assistant watches OK",
        # 0.7.1 QA: online, no number ("nan", "inf"): never "offline".
        "item_alarm_last_no_reading": "{name}: {last} when last seen · no reading {since}",
        "item_alarm_held_no_reading": "{name}: alarm when last seen · no reading {since}",
        # 0.7.1: smoke, CO and gas say what was detected (Home Assistant says just "Detected").
        "detected_smoke": "smoke detected",
        "detected_carbon_monoxide": "CO detected",
        "detected_gas": "gas detected",
        "not_seen_yet": "Not in Home Assistant right now ({count}): {items}",
        "nothing_to_check": "Nothing to check",
        "note_turned_off": "Turned off ({count}): {items}",
        "note_integration_down": "{integration} isn't running ({count} can't report)",
        "integration_stuck": "{integration} isn't running ({count} can't report). Moved them to another integration? Disable or delete {integration} in Settings › Devices & services",
        "entry_stuck": "{integration} · {entry} hasn't started {since} ({count} can't report). Removed it? Delete this entry in Settings › Devices & services",
        "note_integration_off": "{integration} is turned off ({count} can't report)",
        "cant_report_now": "Can't report right now ({count}): {items}",
        "waiting_notice": "The watch now waits for a sensor (its WatchFor monitor is paused, history kept). Pick a sensor in Repairs.",
        "gone_one": "{name} was removed from Home Assistant (deleted, renamed or re-paired). WatchFor stopped checking it.",
        "gone_many": "{count} sensors were removed from Home Assistant: {items}. WatchFor stopped checking them.",
        "unprotected_leak": "Nothing is watching for water leaks there now.",
        "unprotected_smoke": "Nothing is watching for smoke, gas or CO there now.",
        "nothing_checked": "This watch checks nothing until you replace it.",
        "target_empty": "{places}: no sensors left for this watch.",
        "fix_in_repairs": "Fix it in Home Assistant: {url}",
        # Home Assistant's own page, as a link in a notification (0.6.5).
        "repairs_link_label": "Settings › Repairs",
        "another_integration": "another integration",
        "suggest_same": "Looks like you re-paired {name}: use {candidate} ({entity_id})?",
        "suggest_maybe": "Maybe {candidate} ({entity_id}) took its place?",
        "gone_notification_title": "WatchFor: sensors removed from Home Assistant",
        "new_sensor_taken": "A matching sensor showed up and the watch uses it now: {items}",
        "item_value": "{name}: {value}{unit}",
        "item_state": "{name}: {value}",
        "item_unavailable": "{name}: unavailable ({since})",
        "item_offline": "{name}: offline",
        "item_stale": "{name}: silent since {time}",
        "item_attribute": "{name}: {attribute} = “{value}”",
        "item_matched": "{name}: matches the rule",
        "ok_entities": "{count} watched, all OK",
        "battery_item": "{name}: {value} %",
        "battery_item_low": "{name}: battery low",
        "devices_ok": "{devices} online, no low batteries",
        "backup_failed": "Automatic backup failed: {reason}",
        "backup_failed_noreason": "Automatic backup failed",
        "backup_old": "No successful automatic backup since {time}",
        "backup_never": "No successful automatic backup yet",
        "backup_not_setup": "Automatic backups are not set up in Home Assistant",
        "backup_ok": "Last successful backup {time}",
        "updates_pending": "Updates waiting for more than {days}: {items}",
        "update_item": "{name} {version}",
        "repairs_open": "Open repairs ({count}): {items}",
        "integrations_failing": "Integrations not loading: {items}",
        "integration_item": "{name} ({state})",
        "state_setup_error": "failed to set up",
        "state_setup_retry": "retrying",
        "state_migration_error": "migration failed",
        "state_reauth": "needs re-authentication",
        "checking_after_start": "Checking: Home Assistant just started. System health is judged from {time}, so a restart can't raise a false alarm",
        "checking_ha_starting": "Checking: Home Assistant is still starting. System health is judged 5 minutes after it has started",
        "checking_devices_after_start": "Checking: Home Assistant just started and devices are still reporting back. Device health is judged from {time}",
        "checking_devices_back": "Checking: Home Assistant just restarted. Devices back: {back} of {total}. Device health is judged once all are back, at {time} at the latest",
        # 0.7.1 QA: a hold after a restart as the card says it; no count when there is nothing to wait for.
        "checking_restart": "Checking after restart",
        "checking_back": "Checking after restart · {back} of {total} {noun} back",
        "system_ok": "No pending updates, repairs or failing integrations",
        "outside_not_public": "Home Assistant isn't reachable from the internet — that's normal and safe. Home Assistant reports to WatchFor by itself: a heartbeat tells WatchFor within minutes if Home Assistant, the power or the internet stops.",
        "rule_run_failed": "Problem reported",
        "rule_gone": "{name}: sensors gone",
        "outside_http_name": "Remote access (HTTPS)",
        "outside_ssl_name": "Remote access certificate",
        "check_devices_offline": "Devices offline",
        "check_batteries_low": "Low batteries",
        "check_batteries_critical": "Critical batteries",
        "devices_online": "{devices} online",
        "batteries_ok": "All batteries fine ({count})",
        "batteries_none": "No batteries watched",
        "batteries_none_critical": "No battery critical",
        "home_ok": "{home} · all checks OK ({count})",
        "home_problems": "{home} · problems ({count}): {names}",
        "schedule_missed": "Did not happen by {time}",
        "schedule_happened": "Happened {time}",
        "schedule_expected": "Expected by {time}",
        "watched_safety": "Safety: {items}",
        "watched_devices": "Devices: {devices}, {batteries}",
        "watched_system": "System: {items}",
        "watched_watches": "My watches: {count}",
        "watched_nothing": "nothing yet",
        "watched_backups": "backups",
        "watched_updates": "updates and repairs",
        "watched_zigbee": "Zigbee",
        "home_test_ok": "Test alert sent: {channels}",
        "home_test_failed": "The test alert did not go out: {error}",
        "home_test_none": "Nobody would get it: no notification channel is set up for this home yet. Pick “Get alerts by email” below.",
        "home_nobody": "**Nobody would be told yet.** Pick “Get alerts by email” below, and alerts go to your account email.",
        "home_nobody_watchfor": "**Nobody would be told yet.** Choose who hears of problems in WatchFor, on the home's Alerting tab.",
        "home_nobody_key": "**Nobody would be told yet.** Pick Telegram or the WatchFor app below, or choose who hears of problems in WatchFor, on the home's Alerting tab.",
        "route_email_failed": "Email alerts aren't set up: {error}",
        "route_telegram_failed": "Telegram isn't set up: {error}",
        "route_app_failed": "The WatchFor app isn't set up: {error}",
        "home_route_email": "Alerts go to {to}.",
        "home_route_telegram": "Telegram is connected: alerts go there too.",
        "home_route_pending": "Telegram not connected yet. You can do it later in WatchFor.",
        "new_safety_sensor_added": "A new sensor joined a Safety watch by itself: {items}",
        "home_note_advanced": "In a WatchFor home, how long Home Assistant may be silent before an alert is set in WatchFor › Home › Alerting ([open it]({url})).",
        "home_note_gone": "In a WatchFor home, how loud an alert about removed sensors is gets set in WatchFor › Home › Alerting ([open it]({url})). “Home Assistant notification only” still works here.",
        "urgency_safety": "**How urgent:** set in WatchFor › Home › Alerting{link}. Safety alerts are critical unless you change that there.",
        "urgency_watches": "**How urgent:** set in WatchFor › Home › Alerting{link}. Your own watches send warnings unless you change that there.",
        "urgency_link": " ([open it]({url}))",
        "home_link_invalid": "WatchFor answered with a link Home Assistant doesn't open. Try again, or set this up in WatchFor.",
        "app_qr": "\n2. Or scan this code with your phone:\n\n![QR code: the WatchFor app on Google Play]({url})",
        "plan_line_home": "**Plan:** {plan}. The whole home is one monitor in WatchFor: everything ticked below reports through it.",
        "plan_line_no_home": "**Plan:** {plan}. WatchFor Homes isn't available for your organization yet: everything ticked below is checked in Home Assistant.",
        "home_headline": "**{home}** now reports to WatchFor as one home.",
        "home_headline_paused": "**{home}** is in WatchFor, but the home is **paused** there: no alerts go out until you resume it in WatchFor › Homes.",
        "home_headline_waiting": "**{home}** is in WatchFor and waits for a free home slot on your plan. Free one or upgrade: it starts by itself.",
        "recorder_stopped": "Home Assistant stopped saving history — restart it to resume (history, logbook and Energy have gaps meanwhile)",
        "recorder_not_recording": "Not recording",
        "restarts_hint": "Check the power supply or storage",
        "restarts_hint_sd": "Check the power supply or SD card",
        "restart_unexpected_log": "started again after an unexpected stop (a power cut or a crash?)",
        "reboot_required": "Reboot required to apply settings",
        "zwave_stuck": "{integration} offline {since} ({count} can't report) — check that the Z-Wave JS app or server and the Z-Wave stick are running",
        "legacy_title": "Your old WatchFor monitors",
        "dashboard_tip_title": "Add your WatchFor dashboard",
        "dashboard_tip": "Open [Settings › Dashboards]({path}), press **Add dashboard**, pick **WatchFor** and press **Create**. It builds itself from your home and your WatchFor monitors, with what needs attention at the top.",
        "key_scopes_write": "Choose the scope **Read + write** so Home Assistant can set up this home in WatchFor and acknowledge incidents.",
        "key_scopes_choice": "Choose its access:\n- **Read + write** (recommended): this home, your monitors, incidents and maintenance.\n- **Read + this home only**: Home Assistant changes this home and nothing else in WatchFor.\n- **Read only**: your monitors in Home Assistant, no home in WatchFor.",
        "access_write": "Read + write",
        "access_home_only": "Read + this home only",
        "access_read": "Read only",
        "preset_alive": "Home Assistant online",
        "preset_backups": "Backups",
        "preset_device_health": "Device health",
        "preset_system_health": "System health",
        "preset_zigbee": "Zigbee coordinator",
        "zigbee_offline": "{name} offline ({since})",
        "zigbee_unavailable": "{name}: no status from Zigbee2MQTT ({since}) — check that Zigbee2MQTT and the MQTT broker are running",
        "zigbee_mqtt_not_loaded": "{name}: the MQTT integration isn't running",
        "zigbee_no_entity": "{name}: its Connection state sensor is missing or disabled",
        "zigbee_not_loaded": "ZHA isn't running — is the Zigbee radio plugged in? ({since})",
        "zigbee_repair": "ZHA reports a problem (Settings › Repairs)",
        "zigbee_none": "No Zigbee coordinator found in Home Assistant",
        "zigbee_none_selected": "No Zigbee coordinator selected in this watch",
        "zigbee_waiting": "Waiting for the Zigbee coordinator to start",
        "zigbee_not_run": "{names} hasn't run since Home Assistant started",
        "zigbee_ok": "Online: {names}",
        "zigbee_grace": "{name} offline — waiting {minutes} min before alerting",
        "grace_offline": "offline",
        "zigbee_found": "Zigbee coordinator: {names}",
        "devices_skipped": "While {name} is offline, devices not checked: {count}",
        "coordinator_down_devices": "{name} offline ({since}), devices unreachable: {count}",
        "integration_devices_offline": "{name}: {count} devices offline ({since})",
        "integration_devices": "{name} · {devices}",
        "integration_not_loaded": "not loaded",
        "logbook_opened": "incident opened",
        "logbook_acknowledged": "incident acknowledged",
        "logbook_resolved": "incident resolved",
        "severity_critical": "critical",
        "severity_warning": "warning",
        "monitor": "monitor",
        "outside_ask": "Home Assistant has an internet address ({url}). If you want, WatchFor's checking servers can test it once from outside — tick the box below.",
        "outside_reachable": "{url} answers from the internet (checked just now by a WatchFor checking server). We can also check it from {region} every 5 minutes.",
        "outside_unreachable": "{url} is set as the external address, but a WatchFor checking server couldn't reach it ({detail}). The heartbeat still covers outages.",
    },
    "lt": {
        "preview_prefix": "Įspėti, jei {who} {what}",
        "preview_for": " ilgiau nei {minutes} min.",
        "preview_happens_by": "Įspėti, jei {who} kasdien iki {time} {happened}",
        "happened_state": "nepasikeis",
        "happened_state_to": "nepasikeis į „{value}“",
        "happened_automation": "nesuveiks",
        "happened_event": "neįvyks",
        "who_single": "{name}",
        "who_any": "bent vienas iš {count} subjektų{where}",
        "who_any_where": " ({places})",
        "who_any_kind": "{kind}{where}",
        "who_nothing": "pasirinkti subjektai (kol kas nė vieno)",
        "event_name": "„{event}“",
        "preview_none_by": "Įspėti, jei kasdien iki {time} {who} {happened}",
        "who_none": "nė vienas iš {count} subjektų{where}",
        "happened_none_state": "nepasikeis",
        "happened_none_state_to": "nepasikeis į „{value}“",
        "happened_none_automation": "nesuveiks",
        "cond_below": "nukris žemiau {value}{unit}",
        "cond_above": "pakils virš {value}{unit}",
        "cond_state_is": "bus būsenos „{value}“",
        "cond_state_not": "nebus būsenos „{value}“",
        "cond_unavailable": "praras ryšį (būsena nepasiekiama ar nežinoma)",
        "cond_stale": "nepraneš ilgiau nei {hours} val.",
        "cond_attribute_is": "turės {attribute} = „{value}“",
        "since": "nuo {time}",
        "and_more": "ir dar {count}",
        "reason_missing": "Nebėra Home Assistant ({count}): {items}",
        "waiting_for_sensor": "Laukiama jutiklio: susiekite jį ir pasirinkite šioje patikroje",
        "item_cant_report": "{name}: negali pranešti ({since})",
        "sensors_offline": "{items}: nėra ryšio",
        "item_alarm_last": "{name}: paskutinį kartą {last} · nėra ryšio {since}",
        "item_alarm_held": "{name}: paskutinį kartą aliarmas · nėra ryšio {since}",
        "say_no_incidents": "atvirų incidentų nėra",
        "say_watches_ok": "visos Home Assistant patikros tvarkoje",
        # 0.7.1 QA: online, no number ("nan", "inf"): never "offline".
        "item_alarm_last_no_reading": "{name}: paskutinį kartą {last} · nėra rodmens {since}",
        "item_alarm_held_no_reading": "{name}: paskutinį kartą aliarmas · nėra rodmens {since}",
        # 0.7.1: smoke, CO and gas say what was detected (Home Assistant says just "Detected").
        "detected_smoke": "aptikti dūmai",
        "detected_carbon_monoxide": "aptiktas CO",
        "detected_gas": "aptiktos dujos",
        "not_seen_yet": "Šiuo metu nėra Home Assistant ({count}): {items}",
        "nothing_to_check": "Nėra ką tikrinti",
        "note_turned_off": "Išjungti ({count}): {items}",
        "note_integration_down": "{integration} neveikia ({count} negali pranešti)",
        "integration_stuck": "{integration} neveikia ({count} negali pranešti). Perkėlėte juos į kitą integraciją? Išjunkite arba ištrinkite {integration} skiltyje Nustatymai › Įrenginiai ir paslaugos",
        "entry_stuck": "{integration} · {entry} nepasileidžia {since} ({count} negali pranešti). Pašalinote jį? Ištrinkite šį įrašą skiltyje Nustatymai › Įrenginiai ir paslaugos",
        "note_integration_off": "{integration} išjungta ({count} negali pranešti)",
        "cant_report_now": "Šiuo metu negali pranešti ({count}): {items}",
        "waiting_notice": "Patikra dabar laukia jutiklio (jos WatchFor monitorius pristabdytas, istorija išsaugota). Jutiklį pasirinkite skiltyje „Remontai“.",
        "gone_one": "{name} pašalintas iš Home Assistant (ištrintas, pervadintas arba iš naujo susietas). WatchFor jo nebetikrina.",
        "gone_many": "Iš Home Assistant pašalinta jutiklių: {count} ({items}). WatchFor jų nebetikrina.",
        "unprotected_leak": "Dabar ten niekas nestebi vandens nuotėkio.",
        "unprotected_smoke": "Dabar ten niekas nestebi dūmų, dujų ar CO.",
        "nothing_checked": "Ši patikra nieko netikrina, kol to nesutvarkysite.",
        "target_empty": "{places}: šiai patikrai neliko jutiklių.",
        "fix_in_repairs": "Sutvarkykite Home Assistant skiltyje „Remontai“: {url}",
        # Home Assistant's own page, as a link in a notification (0.6.5).
        "repairs_link_label": "Nustatymai › Remontai",
        "another_integration": "kitą integraciją",
        "suggest_same": "Atrodo, {name} susiejote iš naujo: naudoti {candidate} ({entity_id})?",
        "suggest_maybe": "Gal jo vietą užėmė {candidate} ({entity_id})?",
        "gone_notification_title": "WatchFor: jutikliai pašalinti iš Home Assistant",
        "new_sensor_taken": "Atsirado tinkamas jutiklis, patikra jį jau naudoja: {items}",
        "item_value": "{name}: {value}{unit}",
        "item_state": "{name}: {value}",
        "item_unavailable": "{name}: nėra ryšio ({since})",
        "item_offline": "{name}: neprisijungęs",
        "item_stale": "{name}: tyli nuo {time}",
        "item_attribute": "{name}: {attribute} = „{value}“",
        "item_matched": "{name}: atitinka taisyklę",
        "ok_entities": "Stebima: {count}, viskas tvarkoje",
        "battery_item": "{name}: {value} %",
        "battery_item_low": "{name}: senka baterija",
        "devices_ok": "Prisijungę: {devices}, baterijos geros",
        "backup_failed": "Automatinė atsarginė kopija nepavyko: {reason}",
        "backup_failed_noreason": "Automatinė atsarginė kopija nepavyko",
        "backup_old": "Nėra sėkmingos automatinės kopijos nuo {time}",
        "backup_never": "Dar nėra nė vienos sėkmingos automatinės kopijos",
        "backup_not_setup": "Home Assistant automatinės atsarginės kopijos neįjungtos",
        "backup_ok": "Paskutinė sėkminga kopija {time}",
        "updates_pending": "Atnaujinimai laukia ilgiau nei {days}: {items}",
        "update_item": "{name} {version}",
        "repairs_open": "Atviri remontai ({count}): {items}",
        "integrations_failing": "Neįsikrauna integracijos: {items}",
        "integration_item": "{name} ({state})",
        "state_setup_error": "nepavyko paleisti",
        "state_setup_retry": "bandoma iš naujo",
        "state_migration_error": "nepavyko migruoti",
        "state_reauth": "reikia prisijungti iš naujo",
        "checking_after_start": "Tikrinama: Home Assistant ką tik paleistas. Sistemos būklė vertinama nuo {time}, kad paleidimas iš naujo nesukeltų netikro aliarmo",
        "checking_ha_starting": "Tikrinama: Home Assistant dar paleidžiamas. Sistemos būklė vertinama praėjus 5 minutėms po paleidimo",
        "checking_devices_after_start": "Tikrinama: Home Assistant ką tik paleistas, prietaisai dar jungiasi. Prietaisų būklė vertinama nuo {time}",
        "checking_devices_back": "Tikrinama: Home Assistant ką tik paleistas iš naujo. Grįžo prietaisų: {back} iš {total}. Prietaisų būklė bus įvertinta, kai grįš visi, vėliausiai {time}",
        # 0.7.1 QA: a hold after a restart as the card says it; no count when there is nothing to wait for.
        "checking_restart": "Tikrinama po paleidimo",
        "checking_back": "Tikrinama po paleidimo · grįžo {back} iš {total} {noun}",
        "system_ok": "Nėra laukiančių atnaujinimų, remontų ar neveikiančių integracijų",
        "outside_not_public": "Home Assistant nepasiekiamas iš interneto – tai normalu ir saugu. Home Assistant pats praneša WatchFor: gyvybės signalas per kelias minutes praneš, jei sustos Home Assistant, dings elektra ar internetas.",
        "outside_ask": "Home Assistant turi interneto adresą ({url}). Jei norite, WatchFor tikrinimo serveriai gali jį vieną kartą patikrinti iš išorės – pažymėkite langelį žemiau.",
        "outside_reachable": "{url} atsako iš interneto (ką tik patikrino WatchFor tikrinimo serveris). Galime jį tikrinti iš regiono „{region}“ kas 5 minutes.",
        "outside_unreachable": "{url} nurodytas kaip išorinis adresas, bet WatchFor tikrinimo serveris jo nepasiekė ({detail}). Gedimus vis tiek aprėpia gyvybės signalas.",
        "rule_run_failed": "Pranešta apie problemą",
        "rule_gone": "{name}: jutikliai dingo",
        "outside_http_name": "Nuotolinė prieiga (HTTPS)",
        "outside_ssl_name": "Nuotolinės prieigos sertifikatas",
        "check_devices_offline": "Neprisijungę prietaisai",
        "check_batteries_low": "Senkančios baterijos",
        "check_batteries_critical": "Kritiškai išsikrovusios baterijos",
        "devices_online": "Prisijungę: {devices}",
        "batteries_ok": "Visos baterijos geros ({count})",
        "batteries_none": "Baterijos nestebimos",
        "batteries_none_critical": "Kritiškai išsikrovusių baterijų nėra",
        "home_ok": "{home} · visi patikrinimai tvarkoje ({count})",
        "home_problems": "{home} · problemos ({count}): {names}",
        "schedule_missed": "Neįvyko iki {time}",
        "schedule_happened": "Įvyko {time}",
        "schedule_expected": "Laukiama iki {time}",
        "watched_safety": "Saugumas: {items}",
        "watched_devices": "Prietaisai: {devices}, {batteries}",
        "watched_system": "Sistema: {items}",
        "watched_watches": "Mano patikros: {count}",
        "watched_nothing": "kol kas nieko",
        "watched_backups": "atsarginės kopijos",
        "watched_updates": "atnaujinimai ir taisymai",
        "watched_zigbee": "Zigbee",
        "home_test_ok": "Bandomasis įspėjimas išsiųstas: {channels}",
        "home_test_failed": "Bandomasis įspėjimas neišsiųstas: {error}",
        "home_test_none": "Jo niekas negautų: šiems namams dar nenustatytas joks pranešimų kanalas. Žemiau pasirinkite „Gauti įspėjimus el. paštu“.",
        "home_nobody": "**Kol kas niekas nebūtų informuotas.** Žemiau pasirinkite „Gauti įspėjimus el. paštu“, ir įspėjimai keliaus į jūsų paskyros el. paštą.",
        "home_nobody_watchfor": "**Kol kas niekas nebūtų informuotas.** WatchFor namų skirtuke „Įspėjimai“ pasirinkite, kas sužinos apie problemas.",
        "home_nobody_key": "**Kol kas niekas nebūtų informuotas.** Žemiau pasirinkite Telegram arba WatchFor programėlę, arba WatchFor namų skirtuke „Įspėjimai“ pasirinkite, kas sužinos apie problemas.",
        "route_email_failed": "Įspėjimai el. paštu nenustatyti: {error}",
        "route_telegram_failed": "Telegram nenustatytas: {error}",
        "route_app_failed": "WatchFor programėlė nenustatyta: {error}",
        "home_route_email": "Įspėjimai keliauja į {to}.",
        "home_route_telegram": "Telegram prijungtas: įspėjimai keliauja ir ten.",
        "home_route_pending": "Telegram dar neprijungtas. Tai galite padaryti vėliau WatchFor.",
        "new_safety_sensor_added": "Naujas jutiklis pats prisijungė prie saugumo patikros: {items}",
        "home_note_advanced": "WatchFor namuose tai, kiek laiko Home Assistant gali tylėti iki įspėjimo, nustatoma WatchFor › Namai › Įspėjimai ([atverti]({url})).",
        "home_note_gone": "WatchFor namuose tai, kaip garsiai įspėjama apie pašalintus jutiklius, nustatoma WatchFor › Namai › Įspėjimai ([atverti]({url})). „Tik Home Assistant pranešimas“ čia veikia ir toliau.",
        "urgency_safety": "**Skubumas:** nustatomas WatchFor › Namai › Įspėjimai{link}. Saugumo įspėjimai yra kritiniai, nebent tai ten pakeisite.",
        "urgency_watches": "**Skubumas:** nustatomas WatchFor › Namai › Įspėjimai{link}. Jūsų stebėjimai siunčia perspėjimus, nebent tai ten pakeisite.",
        "urgency_link": " ([atverti]({url}))",
        "home_link_invalid": "WatchFor atsakė nuoroda, kurios Home Assistant neatveria. Bandykite dar kartą arba nustatykite tai WatchFor.",
        "app_qr": "\n2. Arba nuskenuokite šį kodą telefonu:\n\n![QR kodas: WatchFor programėlė Google Play]({url})",
        "plan_line_home": "**Planas:** {plan}. Visi namai WatchFor yra vienas monitorius: viskas, kas pažymėta žemiau, praneša per jį.",
        "plan_line_no_home": "**Planas:** {plan}. Funkcija WatchFor Homes jūsų organizacijai dar neprieinama: viskas, kas pažymėta žemiau, tikrinama Home Assistant.",
        "home_headline": "**{home}** dabar praneša WatchFor kaip vieni namai.",
        "home_headline_paused": "**{home}** yra WatchFor, bet namai ten **pristabdyti**: įspėjimai nesiunčiami, kol jų neatnaujinsite WatchFor › Namai.",
        "home_headline_waiting": "**{home}** yra WatchFor ir laukia laisvos namų vietos jūsų plane. Atlaisvinkite vietą arba pakeiskite planą: namai pradės veikti patys.",
        "recorder_stopped": "Home Assistant nustojo saugoti istoriją – paleiskite jį iš naujo, kad tęstų (istorijoje, žurnale ir Energijoje iki tol bus spragų)",
        "recorder_not_recording": "Neįrašo",
        "restarts_hint": "Patikrinkite maitinimą arba laikmeną",
        "restarts_hint_sd": "Patikrinkite maitinimą arba SD kortelę",
        "restart_unexpected_log": "vėl pasileido po netikėto sustojimo (dingo elektra ar strigo?)",
        "reboot_required": "Reikia perkrauti sistemą, kad įsigaliotų nustatymai",
        "zwave_stuck": "{integration} neveikia {since} ({count} negali pranešti) – patikrinkite, ar veikia Z-Wave JS programa ar serveris ir Z-Wave adapteris",
        "legacy_title": "Jūsų seni WatchFor monitoriai",
        "dashboard_tip_title": "Pridėkite WatchFor skydelį",
        "dashboard_tip": "Atidarykite [Nustatymai › Prietaisų skydeliai]({path}), spauskite **Pridėti prietaisų skydelį**, pasirinkite **WatchFor** ir spauskite **Sukurti**. Jis susikuria pats iš jūsų namų ir WatchFor monitorių, o tai, kam reikia dėmesio, rodo viršuje.",
        "key_scopes_write": "Pasirinkite teises **Skaityti + rašyti**, kad Home Assistant galėtų sukurti šiuos namus WatchFor ir perimti incidentus.",
        "key_scopes_choice": "Pasirinkite rakto teises:\n- **Skaityti + rašyti** (rekomenduojama): šie namai, jūsų monitoriai, incidentai ir priežiūra.\n- **Skaityti + tik šie namai**: Home Assistant keičia tik šiuos namus ir nieko daugiau WatchFor.\n- **Tik skaityti**: jūsų monitoriai Home Assistant, be namų WatchFor.",
        "access_write": "Skaityti + rašyti",
        "access_home_only": "Skaityti + tik šie namai",
        "access_read": "Tik skaityti",
        "preset_alive": "Home Assistant veikia",
        "preset_backups": "Atsarginės kopijos",
        "preset_device_health": "Prietaisų būklė",
        "preset_system_health": "Sistemos būklė",
        "preset_zigbee": "Zigbee koordinatorius",
        "zigbee_offline": "{name} – nėra ryšio ({since})",
        "zigbee_unavailable": "{name}: Zigbee2MQTT nepraneša būsenos ({since}) – patikrinkite, ar veikia Zigbee2MQTT ir MQTT brokeris",
        "zigbee_mqtt_not_loaded": "{name}: neveikia MQTT integracija",
        "zigbee_no_entity": "{name}: nėra jutiklio „Connection state“ (pašalintas ar išjungtas)",
        "zigbee_not_loaded": "ZHA neveikia – ar prijungtas Zigbee radijas? ({since})",
        "zigbee_repair": "ZHA praneša apie problemą (Nustatymai › Remontai)",
        "zigbee_none": "Home Assistant nerastas Zigbee koordinatorius",
        "zigbee_none_selected": "Šiame stebėjime nepasirinktas nė vienas Zigbee koordinatorius",
        "zigbee_waiting": "Laukiama, kol pasileis Zigbee koordinatorius",
        "zigbee_not_run": "{names} neveikė nuo Home Assistant paleidimo",
        "zigbee_ok": "Veikia: {names}",
        "zigbee_grace": "{name} – nėra ryšio, prieš įspėjant laukiama {minutes} min.",
        "grace_offline": "nėra ryšio",
        "zigbee_found": "Zigbee koordinatorius: {names}",
        "devices_skipped": "Kol {name} neveikia, netikrinami prietaisai: {count}",
        "coordinator_down_devices": "{name} neveikia ({since}), nepasiekiami prietaisai: {count}",
        "integration_devices_offline": "{name}: atsijungę prietaisai: {count} ({since})",
        "integration_devices": "{name} · {devices}",
        "integration_not_loaded": "neįkelta",
        "logbook_opened": "atidarytas incidentas",
        "logbook_acknowledged": "incidentas perimtas",
        "logbook_resolved": "incidentas išspręstas",
        "severity_critical": "kritinis",
        "severity_warning": "perspėjimas",
        "monitor": "monitorius",
    },
    "de": {
        "preview_prefix": "Alarmiere mich, wenn {who} {what}",
        "preview_for": " und mindestens {minutes} Min. so bleibt",
        "preview_happens_by": "Alarmiere mich, wenn {who} bis {time} Uhr {happened} (täglich geprüft)",
        "happened_state": "den Zustand nicht gewechselt hat",
        "happened_state_to": "den Zustand „{value}“ nicht erreicht hat",
        "happened_automation": "nicht ausgeführt wurde",
        "happened_event": "nicht ausgelöst wurde",
        "who_single": "{name}",
        "who_any": "eine der {count} Entitäten{where}",
        "who_any_where": " ({places})",
        "who_any_kind": "{kind}{where}",
        "who_nothing": "eine der ausgewählten Entitäten (noch passt keine)",
        "event_name": "das Ereignis „{event}“",
        "preview_none_by": "Alarmiere mich, wenn {who} bis {time} Uhr {happened} (täglich geprüft)",
        "who_none": "keine der {count} Entitäten{where}",
        "happened_none_state": "den Zustand gewechselt hat",
        "happened_none_state_to": "den Zustand „{value}“ erreicht hat",
        "happened_none_automation": "ausgeführt wurde",
        "cond_below": "unter {value}{unit} fällt",
        "cond_above": "über {value}{unit} steigt",
        "cond_state_is": "„{value}“ ist",
        "cond_state_not": "nicht „{value}“ ist",
        "cond_unavailable": "nicht verfügbar oder unbekannt ist",
        "cond_stale": "seit {hours} Std. nichts gemeldet hat",
        "cond_attribute_is": "das Attribut {attribute} = „{value}“ hat",
        "since": "seit {time}",
        "and_more": "und {count} weitere",
        "reason_missing": "Nicht mehr in Home Assistant ({count}): {items}",
        "waiting_for_sensor": "Wartet auf einen Sensor: kopple einen und wähle ihn in diesem Wächter",
        "item_cant_report": "{name}: kann nichts melden ({since})",
        "sensors_offline": "{items} offline",
        "item_alarm_last": "{name}: zuletzt {last} · offline {since}",
        "item_alarm_held": "{name}: zuletzt Alarm · offline {since}",
        "say_no_incidents": "keine offenen Vorfälle",
        "say_watches_ok": "alle Home-Assistant-Wächter in Ordnung",
        # 0.7.1 QA: online, no number ("nan", "inf"): never "offline".
        "item_alarm_last_no_reading": "{name}: zuletzt {last} · kein Messwert {since}",
        "item_alarm_held_no_reading": "{name}: zuletzt Alarm · kein Messwert {since}",
        # 0.7.1: smoke, CO and gas say what was detected (Home Assistant says just "Detected").
        "detected_smoke": "Rauch erkannt",
        "detected_carbon_monoxide": "CO erkannt",
        "detected_gas": "Gas erkannt",
        "not_seen_yet": "Gerade nicht in Home Assistant ({count}): {items}",
        "nothing_to_check": "Nichts zu prüfen",
        "note_turned_off": "Deaktiviert ({count}): {items}",
        "note_integration_down": "{integration} läuft nicht ({count} ohne Verbindung)",
        "integration_stuck": "{integration} läuft nicht ({count} ohne Verbindung). In eine andere Integration umgezogen? Deaktiviere oder lösche {integration} unter Einstellungen › Geräte & Dienste",
        "entry_stuck": "{integration} · {entry} startet {since} nicht ({count} ohne Verbindung). Entfernt? Lösche diesen Eintrag unter Einstellungen › Geräte & Dienste",
        "note_integration_off": "{integration} ist ausgeschaltet ({count} ohne Verbindung)",
        "cant_report_now": "Gerade ohne Verbindung ({count}): {items}",
        "waiting_notice": "Der Wächter wartet jetzt auf einen Sensor (sein WatchFor-Monitor ist pausiert, der Verlauf bleibt). Wähle unter Reparaturen einen Sensor.",
        "gone_one": "{name} wurde aus Home Assistant entfernt (gelöscht, umbenannt oder neu gekoppelt). WatchFor prüft den Sensor nicht mehr.",
        "gone_many": "{count} Sensoren wurden aus Home Assistant entfernt: {items}. WatchFor prüft sie nicht mehr.",
        "unprotected_leak": "Dort achtet jetzt nichts mehr auf Wasserlecks.",
        "unprotected_smoke": "Dort achtet jetzt nichts mehr auf Rauch, Gas oder CO.",
        "nothing_checked": "Dieser Wächter prüft nichts, bis du das behebst.",
        "target_empty": "{places}: Für diesen Wächter ist kein Sensor mehr übrig.",
        "fix_in_repairs": "In Home Assistant beheben: {url}",
        # Home Assistant's own page, as a link in a notification (0.6.5).
        "repairs_link_label": "Einstellungen › Reparaturen",
        "another_integration": "einer anderen Integration",
        "suggest_same": "Sieht aus, als hättest du {name} neu gekoppelt: {candidate} ({entity_id}) verwenden?",
        "suggest_maybe": "Hat vielleicht {candidate} ({entity_id}) seinen Platz eingenommen?",
        "gone_notification_title": "WatchFor: Sensoren aus Home Assistant entfernt",
        "new_sensor_taken": "Ein passender Sensor ist aufgetaucht, der Wächter verwendet ihn jetzt: {items}",
        "item_value": "{name}: {value}{unit}",
        "item_state": "{name}: {value}",
        "item_unavailable": "{name}: nicht verfügbar ({since})",
        "item_offline": "{name}: offline",
        "item_stale": "{name}: ohne Meldung seit {time}",
        "item_attribute": "{name}: {attribute} = „{value}“",
        "item_matched": "{name}: entspricht der Regel",
        "ok_entities": "{count} überwacht, alle OK",
        "battery_item": "{name}: {value} %",
        "battery_item_low": "{name}: Batterie schwach",
        "devices_ok": "{devices} online, keine schwachen Batterien",
        "backup_failed": "Automatisches Backup fehlgeschlagen: {reason}",
        "backup_failed_noreason": "Automatisches Backup fehlgeschlagen",
        "backup_old": "Kein erfolgreiches automatisches Backup seit {time}",
        "backup_never": "Noch kein erfolgreiches automatisches Backup",
        "backup_not_setup": "Automatische Backups sind in Home Assistant nicht eingerichtet",
        "backup_ok": "Letztes erfolgreiches Backup: {time}",
        "updates_pending": "Updates warten seit mehr als {days}: {items}",
        "update_item": "{name} {version}",
        "repairs_open": "Offene Reparaturen ({count}): {items}",
        "integrations_failing": "Integrationen nicht geladen: {items}",
        "integration_item": "{name} ({state})",
        "state_setup_error": "Einrichtungsfehler",
        "state_setup_retry": "Einrichtungsfehler, wird erneut versucht",
        "state_migration_error": "Migrationsfehler",
        "state_reauth": "erneute Anmeldung nötig",
        "checking_after_start": "Wird geprüft: Home Assistant wurde gerade gestartet. Der Systemzustand wird ab {time} bewertet, damit ein Neustart keinen Fehlalarm auslöst",
        "checking_ha_starting": "Wird geprüft: Home Assistant startet noch. Der Systemzustand wird 5 Minuten nach dem Start bewertet",
        "checking_devices_after_start": "Wird geprüft: Home Assistant wurde gerade gestartet, Geräte melden sich noch zurück. Der Gerätezustand wird ab {time} bewertet",
        "checking_devices_back": "Wird geprüft: Home Assistant wurde gerade neu gestartet. Geräte zurück: {back} von {total}. Der Gerätezustand wird bewertet, sobald alle zurück sind, spätestens um {time}",
        # 0.7.1 QA: a hold after a restart as the card says it; no count when there is nothing to wait for.
        "checking_restart": "Prüfung nach Neustart",
        "checking_back": "Prüfung nach Neustart · {back} von {total} {noun} zurück",
        "system_ok": "Keine wartenden Updates, offenen Reparaturen oder fehlerhaften Integrationen",
        "outside_not_public": "Home Assistant ist aus dem Internet nicht erreichbar – das ist normal und sicher. Home Assistant meldet sich selbst bei WatchFor: Ein Heartbeat sagt WatchFor innerhalb von Minuten Bescheid, wenn Home Assistant, der Strom oder das Internet ausfällt.",
        "rule_run_failed": "Problem gemeldet",
        "rule_gone": "{name}: Sensoren verschwunden",
        "outside_http_name": "Fernzugriff (HTTPS)",
        "outside_ssl_name": "Zertifikat für Fernzugriff",
        "check_devices_offline": "Geräte offline",
        "check_batteries_low": "Schwache Batterien",
        "check_batteries_critical": "Kritische Batterien",
        "devices_online": "{devices} online",
        "batteries_ok": "Alle Batterien in Ordnung ({count})",
        "batteries_none": "Keine Batterien überwacht",
        "batteries_none_critical": "Keine Batterie kritisch",
        "home_ok": "{home} · alle Prüfungen OK ({count})",
        "home_problems": "{home} · Probleme ({count}): {names}",
        "schedule_missed": "Bis {time} nicht passiert",
        "schedule_happened": "Passiert {time}",
        "schedule_expected": "Erwartet bis {time}",
        "watched_safety": "Sicherheit: {items}",
        "watched_devices": "Geräte: {devices}, {batteries}",
        "watched_system": "System: {items}",
        "watched_watches": "Meine Wächter: {count}",
        "watched_nothing": "noch nichts",
        "watched_backups": "Backups",
        "watched_updates": "Updates und Reparaturen",
        "watched_zigbee": "Zigbee",
        "home_test_ok": "Testalarm gesendet: {channels}",
        "home_test_failed": "Der Testalarm wurde nicht gesendet: {error}",
        "home_test_none": "Niemand würde ihn bekommen: Für dieses Zuhause ist noch kein Benachrichtigungskanal eingerichtet. Wähle unten „Alarme per E-Mail“.",
        "home_nobody": "**Noch würde niemand benachrichtigt.** Wähle unten „Alarme per E-Mail“, dann gehen Alarme an die E-Mail-Adresse deines Kontos.",
        "home_nobody_watchfor": "**Noch würde niemand benachrichtigt.** Lege in WatchFor im Tab „Alarme“ des Zuhauses fest, wer von Problemen erfährt.",
        "home_nobody_key": "**Noch würde niemand benachrichtigt.** Wähle unten Telegram oder die WatchFor-App, oder lege in WatchFor im Tab „Alarme“ des Zuhauses fest, wer von Problemen erfährt.",
        "route_email_failed": "E-Mail-Alarme sind nicht eingerichtet: {error}",
        "route_telegram_failed": "Telegram ist nicht eingerichtet: {error}",
        "route_app_failed": "Die WatchFor-App ist nicht eingerichtet: {error}",
        "home_route_email": "Alarme gehen an {to}.",
        "home_route_telegram": "Telegram ist verbunden: Alarme gehen auch dorthin.",
        "home_route_pending": "Telegram ist noch nicht verbunden. Du kannst das später in WatchFor nachholen.",
        "new_safety_sensor_added": "Ein neuer Sensor ist von selbst einem Sicherheitswächter beigetreten: {items}",
        "home_note_advanced": "In einem WatchFor-Zuhause wird unter WatchFor › Zuhause › Alarme eingestellt, wie lange Home Assistant still sein darf, bevor ein Alarm kommt ([öffnen]({url})).",
        "home_note_gone": "In einem WatchFor-Zuhause wird unter WatchFor › Zuhause › Alarme eingestellt, wie laut ein Alarm über entfernte Sensoren ist ([öffnen]({url})). „Nur Home-Assistant-Benachrichtigung“ funktioniert hier weiterhin.",
        "urgency_safety": "**Dringlichkeit:** wird unter WatchFor › Zuhause › Alarme eingestellt{link}. Sicherheitsalarme sind kritisch, außer du änderst das dort.",
        "urgency_watches": "**Dringlichkeit:** wird unter WatchFor › Zuhause › Alarme eingestellt{link}. Deine eigenen Überwachungen senden Warnungen, außer du änderst das dort.",
        "urgency_link": " ([öffnen]({url}))",
        "home_link_invalid": "WatchFor hat mit einem Link geantwortet, den Home Assistant nicht öffnet. Versuche es noch einmal oder richte es in WatchFor ein.",
        "app_qr": "\n2. Oder diesen Code mit dem Handy scannen:\n\n![QR-Code: die WatchFor-App bei Google Play]({url})",
        "plan_line_home": "**Tarif:** {plan}. Das ganze Zuhause ist in WatchFor ein Monitor: alles, was unten angehakt ist, meldet sich darüber.",
        "plan_line_no_home": "**Tarif:** {plan}. WatchFor Homes ist für deine Organisation noch nicht verfügbar: alles, was unten angehakt ist, wird in Home Assistant geprüft.",
        "home_headline": "**{home}** meldet sich jetzt als ein Zuhause bei WatchFor.",
        "home_headline_paused": "**{home}** ist in WatchFor, aber das Zuhause ist dort **pausiert**: Es gehen keine Alarme raus, bis du es unter WatchFor › Zuhause fortsetzt.",
        "home_headline_waiting": "**{home}** ist in WatchFor und wartet auf einen freien Platz für ein Zuhause in deinem Tarif. Gib einen frei oder wechsle den Tarif: Es startet von selbst.",
        "recorder_stopped": "Home Assistant speichert keinen Verlauf mehr – starte es neu, damit es weitergeht (Verlauf, Logbuch und Energie haben bis dahin Lücken)",
        "recorder_not_recording": "Zeichnet nicht auf",
        "restarts_hint": "Prüfe die Stromversorgung oder den Speicher",
        "restarts_hint_sd": "Prüfe die Stromversorgung oder die SD-Karte",
        "restart_unexpected_log": "nach einem unerwarteten Stopp wieder gestartet (Stromausfall oder Absturz?)",
        "reboot_required": "Neustart nötig, damit Einstellungen wirken",
        "zwave_stuck": "{integration} offline {since} ({count} können nichts melden) – prüfe, ob die Z-Wave-JS-App bzw. der Server und der Z-Wave-Stick laufen",
        "legacy_title": "Deine alten WatchFor-Monitore",
        "dashboard_tip_title": "Füge dein WatchFor-Dashboard hinzu",
        "dashboard_tip": "Öffne [Einstellungen › Dashboards]({path}), tippe auf **Dashboard hinzufügen**, wähle **WatchFor** und dann **Erstellen**. Es baut sich aus deinem Zuhause und deinen WatchFor-Monitoren selbst auf, mit dem, was Aufmerksamkeit braucht, ganz oben.",
        "key_scopes_write": "Wähle den Bereich **Lesen + Schreiben**, damit Home Assistant dieses Zuhause in WatchFor einrichten und Vorfälle quittieren kann.",
        "key_scopes_choice": "Wähle den Zugriff:\n- **Lesen + Schreiben** (empfohlen): dieses Zuhause, deine Monitore, Vorfälle und Wartung.\n- **Lesen + nur dieses Zuhause**: Home Assistant ändert dieses Zuhause und sonst nichts in WatchFor.\n- **Nur lesen**: deine Monitore in Home Assistant, kein Zuhause in WatchFor.",
        "access_write": "Lesen + Schreiben",
        "access_home_only": "Lesen + nur dieses Zuhause",
        "access_read": "Nur lesen",
        "preset_alive": "Home Assistant online",
        "preset_backups": "Backups",
        "preset_device_health": "Gerätezustand",
        "preset_system_health": "Systemzustand",
        "preset_zigbee": "Zigbee-Koordinator",
        "zigbee_offline": "{name} offline ({since})",
        "zigbee_unavailable": "{name}: kein Status von Zigbee2MQTT ({since}) – prüfe, ob Zigbee2MQTT und der MQTT-Broker laufen",
        "zigbee_mqtt_not_loaded": "{name}: Die MQTT-Integration läuft nicht",
        "zigbee_no_entity": "{name}: Der Sensor „Connection state“ fehlt oder ist deaktiviert",
        "zigbee_not_loaded": "ZHA läuft nicht – ist der Zigbee-Adapter eingesteckt? ({since})",
        "zigbee_repair": "ZHA meldet ein Problem (Einstellungen › Reparaturen)",
        "zigbee_none": "Kein Zigbee-Koordinator in Home Assistant gefunden",
        "zigbee_none_selected": "In dieser Überwachung ist kein Zigbee-Koordinator ausgewählt",
        "zigbee_waiting": "Warten auf den Start des Zigbee-Koordinators",
        "zigbee_not_run": "{names} lief seit dem Start von Home Assistant nicht",
        "zigbee_ok": "Online: {names}",
        "zigbee_grace": "{name} offline — {minutes} Min. Wartezeit vor dem Alarm",
        "grace_offline": "offline",
        "zigbee_found": "Zigbee-Koordinator: {names}",
        "devices_skipped": "Solange {name} offline ist, nicht geprüfte Geräte: {count}",
        "coordinator_down_devices": "{name} offline ({since}), nicht erreichbare Geräte: {count}",
        "integration_devices_offline": "{name}: {count} Geräte offline ({since})",
        "integration_devices": "{name} · {devices}",
        "integration_not_loaded": "nicht geladen",
        "logbook_opened": "Vorfall eröffnet",
        "logbook_acknowledged": "Vorfall quittiert",
        "logbook_resolved": "Vorfall gelöst",
        "severity_critical": "kritisch",
        "severity_warning": "Warnung",
        "monitor": "Monitor",
        "outside_ask": "Home Assistant hat eine Internetadresse ({url}). Wenn du möchtest, können die Prüfserver von WatchFor sie einmalig von außen testen – hake dazu das Kästchen unten an.",
        "outside_reachable": "{url} antwortet aus dem Internet (gerade eben von einem WatchFor-Prüfserver geprüft). Wir können die Adresse auch alle 5 Minuten von {region} aus prüfen.",
        "outside_unreachable": "{url} ist als externe Adresse eingetragen, aber ein WatchFor-Prüfserver konnte sie nicht erreichen ({detail}). Ausfälle deckt trotzdem der Heartbeat ab.",
    },
    "nl": {
        "preview_prefix": "Waarschuw me als {who} {what}",
        "preview_for": " en minstens {minutes} min zo blijft",
        "preview_happens_by": "Waarschuw me elke dag als {who} om {time} nog niet {happened}",
        "happened_state": "van status is veranderd",
        "happened_state_to": "‘{value}’ is geworden",
        "happened_automation": "is uitgevoerd",
        "happened_event": "is afgevuurd",
        "who_single": "{name}",
        "who_any": "een van de {count} entiteiten{where}",
        "who_any_where": " in {places}",
        "who_any_kind": "een {kind}{where}",
        "who_nothing": "een van de gekozen entiteiten (nog geen enkele gevonden)",
        "event_name": "de gebeurtenis ‘{event}’",
        "preview_none_by": "Waarschuw me elke dag als om {time} nog {who} {happened}",
        "who_none": "geen van de {count} entiteiten{where}",
        "happened_none_state": "van status is veranderd",
        "happened_none_state_to": "‘{value}’ is geworden",
        "happened_none_automation": "is uitgevoerd",
        "cond_below": "onder {value}{unit} daalt",
        "cond_above": "boven {value}{unit} stijgt",
        "cond_state_is": "‘{value}’ is",
        "cond_state_not": "niet ‘{value}’ is",
        "cond_unavailable": "niet beschikbaar of onbekend is",
        "cond_stale": "al {hours} uur niets heeft gemeld",
        "cond_attribute_is": "{attribute} = ‘{value}’ heeft",
        "since": "sinds {time}",
        "and_more": "en nog {count}",
        "reason_missing": "Niet meer in Home Assistant ({count}): {items}",
        "waiting_for_sensor": "Wacht op een sensor: koppel er een en kies hem in deze bewaking",
        "item_cant_report": "{name}: kan niets melden ({since})",
        "sensors_offline": "{items} offline",
        "item_alarm_last": "{name}: laatst gezien {last} · offline {since}",
        "item_alarm_held": "{name}: laatst gezien alarm · offline {since}",
        "say_no_incidents": "geen open incidenten",
        "say_watches_ok": "alle Home Assistant-bewakingen in orde",
        # 0.7.1 QA: online, no number ("nan", "inf"): never "offline".
        "item_alarm_last_no_reading": "{name}: laatst gezien {last} · geen meetwaarde {since}",
        "item_alarm_held_no_reading": "{name}: laatst gezien alarm · geen meetwaarde {since}",
        # 0.7.1: smoke, CO and gas say what was detected (Home Assistant says just "Detected").
        "detected_smoke": "rook gedetecteerd",
        "detected_carbon_monoxide": "CO gedetecteerd",
        "detected_gas": "gas gedetecteerd",
        "not_seen_yet": "Nu niet in Home Assistant ({count}): {items}",
        "nothing_to_check": "Niets te controleren",
        "note_turned_off": "Uitgeschakeld ({count}): {items}",
        "note_integration_down": "{integration} draait niet ({count} zonder verbinding)",
        "integration_stuck": "{integration} draait niet ({count} zonder verbinding). Naar een andere integratie verhuisd? Schakel {integration} uit of verwijder het via Instellingen › Apparaten & diensten",
        "entry_stuck": "{integration} · {entry} start {since} niet ({count} zonder verbinding). Verwijderd? Verwijder deze vermelding via Instellingen › Apparaten & diensten",
        "note_integration_off": "{integration} staat uit ({count} zonder verbinding)",
        "cant_report_now": "Nu zonder verbinding ({count}): {items}",
        "waiting_notice": "De bewaking wacht nu op een sensor (de WatchFor-monitor is gepauzeerd, de geschiedenis blijft). Kies een sensor bij Reparaties.",
        "gone_one": "{name} is uit Home Assistant verwijderd (gewist, hernoemd of opnieuw gekoppeld). WatchFor controleert de sensor niet meer.",
        "gone_many": "{count} sensoren zijn uit Home Assistant verwijderd: {items}. WatchFor controleert ze niet meer.",
        "unprotected_leak": "Daar let nu niets meer op waterlekken.",
        "unprotected_smoke": "Daar let nu niets meer op rook, gas of CO.",
        "nothing_checked": "Deze bewaking controleert niets tot je dit oplost.",
        "target_empty": "{places}: er is geen sensor meer over voor deze bewaking.",
        "fix_in_repairs": "Los het op in Home Assistant: {url}",
        # Home Assistant's own page, as a link in a notification (0.6.5).
        "repairs_link_label": "Instellingen › Reparaties",
        "another_integration": "een andere integratie",
        "suggest_same": "Het lijkt erop dat je {name} opnieuw hebt gekoppeld: {candidate} ({entity_id}) gebruiken?",
        "suggest_maybe": "Heeft {candidate} ({entity_id}) misschien zijn plaats ingenomen?",
        "gone_notification_title": "WatchFor: sensoren uit Home Assistant verwijderd",
        "new_sensor_taken": "Er is een passende sensor verschenen en de bewaking gebruikt hem nu: {items}",
        "item_value": "{name}: {value}{unit}",
        "item_state": "{name}: {value}",
        "item_unavailable": "{name}: niet beschikbaar ({since})",
        "item_offline": "{name}: offline",
        "item_stale": "{name}: stil sinds {time}",
        "item_attribute": "{name}: {attribute} = ‘{value}’",
        "item_matched": "{name}: voldoet aan de regel",
        "ok_entities": "{count} bewaakt, alles in orde",
        "battery_item": "{name}: {value}%",
        "battery_item_low": "{name}: batterij bijna leeg",
        "devices_ok": "{devices} online, geen bijna lege batterijen",
        "backup_failed": "Automatische back-up mislukt: {reason}",
        "backup_failed_noreason": "Automatische back-up mislukt",
        "backup_old": "Geen geslaagde automatische back-up sinds {time}",
        "backup_never": "Nog geen geslaagde automatische back-up",
        "backup_not_setup": "Automatische back-ups zijn niet ingesteld in Home Assistant",
        "backup_ok": "Laatste geslaagde back-up: {time}",
        "updates_pending": "Updates wachten al langer dan {days}: {items}",
        "update_item": "{name} {version}",
        "repairs_open": "Openstaande reparaties ({count}): {items}",
        "integrations_failing": "Integraties die niet laden: {items}",
        "integration_item": "{name} ({state})",
        "state_setup_error": "instellen mislukt",
        "state_setup_retry": "wordt opnieuw geprobeerd",
        "state_migration_error": "migratiefout",
        "state_reauth": "opnieuw aanmelden nodig",
        "checking_after_start": "Bezig met controleren: Home Assistant is net gestart. De systeemstatus wordt beoordeeld vanaf {time}, zodat een herstart geen vals alarm geeft",
        "checking_ha_starting": "Bezig met controleren: Home Assistant start nog. De systeemstatus wordt 5 minuten na het starten beoordeeld",
        "checking_devices_after_start": "Bezig met controleren: Home Assistant is net gestart en apparaten melden zich nog. De apparaatstatus wordt beoordeeld vanaf {time}",
        "checking_devices_back": "Bezig met controleren: Home Assistant is net opnieuw gestart. Apparaten terug: {back} van {total}. De apparaatstatus wordt beoordeeld zodra ze allemaal terug zijn, uiterlijk om {time}",
        # 0.7.1 QA: a hold after a restart as the card says it; no count when there is nothing to wait for.
        "checking_restart": "Controle na herstart",
        "checking_back": "Controle na herstart · {back} van {total} {noun} terug",
        "system_ok": "Geen wachtende updates, reparaties of falende integraties",
        "outside_not_public": "Home Assistant is niet bereikbaar vanaf het internet — dat is normaal en veilig. Home Assistant meldt zich zelf bij WatchFor: een heartbeat laat WatchFor binnen enkele minuten weten dat Home Assistant, de stroom of het internet is uitgevallen.",
        "rule_run_failed": "Probleem gemeld",
        "rule_gone": "{name}: sensoren verdwenen",
        "outside_http_name": "Externe toegang (HTTPS)",
        "outside_ssl_name": "Certificaat externe toegang",
        "check_devices_offline": "Apparaten offline",
        "check_batteries_low": "Lege batterijen",
        "check_batteries_critical": "Kritieke batterijen",
        "devices_online": "{devices} online",
        "batteries_ok": "Alle batterijen in orde ({count})",
        "batteries_none": "Geen batterijen bewaakt",
        "batteries_none_critical": "Geen batterij kritiek",
        "home_ok": "{home} · alle controles OK ({count})",
        "home_problems": "{home} · problemen ({count}): {names}",
        "schedule_missed": "Niet gebeurd vóór {time}",
        "schedule_happened": "Gebeurd {time}",
        "schedule_expected": "Verwacht vóór {time}",
        "watched_safety": "Veiligheid: {items}",
        "watched_devices": "Apparaten: {devices}, {batteries}",
        "watched_system": "Systeem: {items}",
        "watched_watches": "Mijn bewakingen: {count}",
        "watched_nothing": "nog niets",
        "watched_backups": "back-ups",
        "watched_updates": "updates en reparaties",
        "watched_zigbee": "Zigbee",
        "home_test_ok": "Testmelding verstuurd: {channels}",
        "home_test_failed": "De testmelding is niet verstuurd: {error}",
        "home_test_none": "Niemand zou hem krijgen: voor dit huis is nog geen meldingskanaal ingesteld. Kies hieronder ‘Meldingen per e-mail’.",
        "home_nobody": "**Nog niemand zou het horen.** Kies hieronder ‘Meldingen per e-mail’ en meldingen gaan naar het e-mailadres van je account.",
        "home_nobody_watchfor": "**Nog niemand zou het horen.** Kies in WatchFor, op het tabblad Alarmering van het huis, wie het hoort bij problemen.",
        "home_nobody_key": "**Nog niemand zou het horen.** Kies hieronder Telegram of de WatchFor-app, of kies in WatchFor, op het tabblad Alarmering van het huis, wie het hoort bij problemen.",
        "route_email_failed": "Meldingen per e-mail zijn niet ingesteld: {error}",
        "route_telegram_failed": "Telegram is niet ingesteld: {error}",
        "route_app_failed": "De WatchFor-app is niet ingesteld: {error}",
        "home_route_email": "Meldingen gaan naar {to}.",
        "home_route_telegram": "Telegram is gekoppeld: meldingen gaan daar ook heen.",
        "home_route_pending": "Telegram is nog niet gekoppeld. Dat kan later in WatchFor.",
        "new_safety_sensor_added": "Een nieuwe sensor is vanzelf aan een veiligheidsbewaking toegevoegd: {items}",
        "home_note_advanced": "In een WatchFor-huis stel je in WatchFor › Huis › Meldingen in hoe lang Home Assistant stil mag zijn voor een melding ([openen]({url})).",
        "home_note_gone": "In een WatchFor-huis stel je in WatchFor › Huis › Meldingen in hoe luid een melding over verwijderde sensoren is ([openen]({url})). ‘Alleen een Home Assistant-melding’ werkt hier nog steeds.",
        "urgency_safety": "**Hoe dringend:** ingesteld in WatchFor › Huis › Meldingen{link}. Veiligheidsmeldingen zijn kritiek, tenzij je dat daar wijzigt.",
        "urgency_watches": "**Hoe dringend:** ingesteld in WatchFor › Huis › Meldingen{link}. Je eigen bewakingen sturen waarschuwingen, tenzij je dat daar wijzigt.",
        "urgency_link": " ([openen]({url}))",
        "home_link_invalid": "WatchFor antwoordde met een link die Home Assistant niet opent. Probeer het opnieuw of stel dit in WatchFor in.",
        "app_qr": "\n2. Of scan deze code met je telefoon:\n\n![QR-code: de WatchFor-app in Google Play]({url})",
        "plan_line_home": "**Abonnement:** {plan}. Het hele huis is in WatchFor één monitor: alles wat hieronder is aangevinkt, meldt via die monitor.",
        "plan_line_no_home": "**Abonnement:** {plan}. WatchFor Homes is nog niet beschikbaar voor je organisatie: alles wat hieronder is aangevinkt, wordt in Home Assistant gecontroleerd.",
        "home_headline": "**{home}** meldt zich nu als één huis bij WatchFor.",
        "home_headline_paused": "**{home}** staat in WatchFor, maar het huis is daar **gepauzeerd**: er gaan geen meldingen uit tot je het hervat in WatchFor › Huizen.",
        "home_headline_waiting": "**{home}** staat in WatchFor en wacht op een vrije plek voor een huis in je abonnement. Maak er een vrij of kies een groter abonnement: het start vanzelf.",
        "recorder_stopped": "Home Assistant slaat geen geschiedenis meer op – herstart het om verder te gaan (geschiedenis, logboek en Energie hebben tot dan gaten)",
        "recorder_not_recording": "Neemt niet op",
        "restarts_hint": "Controleer de stroomvoorziening of de opslag",
        "restarts_hint_sd": "Controleer de stroomvoorziening of de SD-kaart",
        "restart_unexpected_log": "opnieuw gestart na een onverwachte stop (stroomstoring of crash?)",
        "reboot_required": "Herstart nodig om instellingen toe te passen",
        "zwave_stuck": "{integration} offline {since} ({count} kunnen niets melden) – controleer of de Z-Wave JS-app of -server en de Z-Wave-stick draaien",
        "legacy_title": "Je oude WatchFor-monitors",
        "dashboard_tip_title": "Voeg je WatchFor-dashboard toe",
        "dashboard_tip": "Open [Instellingen › Dashboards]({path}), kies **Dashboard toevoegen**, dan **WatchFor** en **Maak aan**. Het bouwt zichzelf op uit je huis en je WatchFor-monitors, met wat aandacht nodig heeft bovenaan.",
        "key_scopes_write": "Kies het bereik **Lezen + schrijven**, zodat Home Assistant dit huis in WatchFor kan instellen en incidenten kan bevestigen.",
        "key_scopes_choice": "Kies de toegang:\n- **Lezen + schrijven** (aanbevolen): dit huis, je monitors, incidenten en onderhoud.\n- **Lezen + alleen dit huis**: Home Assistant wijzigt dit huis en verder niets in WatchFor.\n- **Alleen lezen**: je monitors in Home Assistant, geen huis in WatchFor.",
        "access_write": "Lezen + schrijven",
        "access_home_only": "Lezen + alleen dit huis",
        "access_read": "Alleen lezen",
        "preset_alive": "Home Assistant online",
        "preset_backups": "Back-ups",
        "preset_device_health": "Apparaatstatus",
        "preset_system_health": "Systeemstatus",
        "preset_zigbee": "Zigbee-coördinator",
        "zigbee_offline": "{name} offline ({since})",
        "zigbee_unavailable": "{name}: geen status van Zigbee2MQTT ({since}) — controleer of Zigbee2MQTT en de MQTT-broker draaien",
        "zigbee_mqtt_not_loaded": "{name}: de MQTT-integratie draait niet",
        "zigbee_no_entity": "{name}: de sensor ‘Connection state’ ontbreekt of is uitgeschakeld",
        "zigbee_not_loaded": "ZHA draait niet — is de Zigbee-adapter aangesloten? ({since})",
        "zigbee_repair": "ZHA meldt een probleem (Instellingen › Reparaties)",
        "zigbee_none": "Geen Zigbee-coördinator gevonden in Home Assistant",
        "zigbee_none_selected": "Geen Zigbee-coördinator gekozen in deze controle",
        "zigbee_waiting": "Wachten tot de Zigbee-coördinator is gestart",
        "zigbee_not_run": "{names} heeft sinds de start van Home Assistant niet gedraaid",
        "zigbee_ok": "Online: {names}",
        "zigbee_grace": "{name} offline — {minutes} min wachten voor een melding",
        "grace_offline": "offline",
        "zigbee_found": "Zigbee-coördinator: {names}",
        "devices_skipped": "Zolang {name} offline is, worden apparaten overgeslagen: {count}",
        "coordinator_down_devices": "{name} offline ({since}), onbereikbare apparaten: {count}",
        "integration_devices_offline": "{name}: {count} apparaten offline ({since})",
        "integration_devices": "{name} · {devices}",
        "integration_not_loaded": "niet geladen",
        "logbook_opened": "incident geopend",
        "logbook_acknowledged": "incident bevestigd",
        "logbook_resolved": "incident opgelost",
        "severity_critical": "kritiek",
        "severity_warning": "waarschuwing",
        "monitor": "monitor",
        "outside_ask": "Home Assistant heeft een internetadres ({url}). Als je wilt, kunnen de controleservers van WatchFor het één keer van buitenaf testen — vink het vakje hieronder aan.",
        "outside_reachable": "{url} antwoordt vanaf het internet (zojuist gecontroleerd door een controleserver van WatchFor). We kunnen het ook elke 5 minuten controleren vanuit {region}.",
        "outside_unreachable": "{url} is ingesteld als extern adres, maar een controleserver van WatchFor kon het niet bereiken ({detail}). De heartbeat dekt storingen nog steeds af.",
    },
    "fr": {
        "preview_prefix": "M'alerter si {who} {what}",
        "preview_for": " pendant {minutes} min",
        "preview_happens_by": "M'alerter si {who} n'a pas {happened} avant {time} chaque jour",
        "happened_state": "changé d'état",
        "happened_state_to": "atteint l'état « {value} »",
        "happened_automation": "démarré",
        "happened_event": "été déclenché",
        "who_single": "{name}",
        "who_any": "l'une des {count} entités{where}",
        "who_any_where": " ({places})",
        "who_any_kind": "{kind}{where}",
        "who_nothing": "l'une des entités choisies (aucune pour l'instant)",
        "event_name": "l'événement « {event} »",
        "preview_none_by": "M'alerter si {who} n'a {happened} avant {time} chaque jour",
        "who_none": "aucune des {count} entités{where}",
        "happened_none_state": "changé d'état",
        "happened_none_state_to": "atteint l'état « {value} »",
        "happened_none_automation": "démarré",
        "cond_below": "passe sous {value}{unit}",
        "cond_above": "dépasse {value}{unit}",
        "cond_state_is": "est à l'état « {value} »",
        "cond_state_not": "n'est pas à l'état « {value} »",
        "cond_unavailable": "est indisponible ou dans un état inconnu",
        "cond_stale": "n'a rien signalé depuis {hours} h",
        "cond_attribute_is": "a l'attribut {attribute} = « {value} »",
        "since": "depuis {time}",
        "and_more": "et {count} de plus",
        "reason_missing": "Plus dans Home Assistant ({count}) : {items}",
        "waiting_for_sensor": "En attente d'un capteur : appairez-en un et choisissez-le dans cette surveillance",
        "item_cant_report": "{name} : ne peut pas communiquer ({since})",
        "sensors_offline": "{items} hors ligne",
        "item_alarm_last": "{name} : {last} au dernier relevé · hors ligne {since}",
        "item_alarm_held": "{name} : alarme au dernier relevé · hors ligne {since}",
        "say_no_incidents": "aucun incident ouvert",
        "say_watches_ok": "toutes les surveillances Home Assistant sont OK",
        # 0.7.1 QA: online, no number ("nan", "inf"): never "offline".
        "item_alarm_last_no_reading": "{name} : {last} au dernier relevé · aucune mesure {since}",
        "item_alarm_held_no_reading": "{name} : alarme au dernier relevé · aucune mesure {since}",
        # 0.7.1: smoke, CO and gas say what was detected (Home Assistant says just "Detected").
        "detected_smoke": "fumée détectée",
        "detected_carbon_monoxide": "CO détecté",
        "detected_gas": "gaz détecté",
        "not_seen_yet": "Absents de Home Assistant pour l'instant ({count}) : {items}",
        "nothing_to_check": "Rien à vérifier",
        "note_turned_off": "Désactivés ({count}) : {items}",
        "note_integration_down": "{integration} ne fonctionne pas ({count} sans connexion)",
        "integration_stuck": "{integration} ne fonctionne pas ({count} sans connexion). Déplacés vers une autre intégration ? Désactivez ou supprimez {integration} dans Paramètres › Appareils et services",
        "entry_stuck": "{integration} · {entry} ne démarre plus {since} ({count} sans connexion). Retiré ? Supprimez cette entrée dans Paramètres › Appareils et services",
        "note_integration_off": "{integration} est désactivée ({count} sans connexion)",
        "cant_report_now": "Sans connexion pour l'instant ({count}) : {items}",
        "waiting_notice": "La surveillance attend maintenant un capteur (son moniteur WatchFor est en pause, l'historique est conservé). Choisissez un capteur dans Corrections.",
        "gone_one": "{name} a été retiré de Home Assistant (supprimé, renommé ou réappairé). WatchFor a cessé de le vérifier.",
        "gone_many": "{count} capteurs ont été retirés de Home Assistant : {items}. WatchFor a cessé de les vérifier.",
        "unprotected_leak": "Plus rien n'y surveille les fuites d'eau.",
        "unprotected_smoke": "Plus rien n'y surveille la fumée, le gaz ou le CO.",
        "nothing_checked": "Cette surveillance ne vérifie rien tant que ce n'est pas corrigé.",
        "target_empty": "{places} : plus aucun capteur pour cette surveillance.",
        "fix_in_repairs": "À corriger dans Home Assistant : {url}",
        # Home Assistant's own page, as a link in a notification (0.6.5).
        "repairs_link_label": "Paramètres › Réparations",
        "another_integration": "une autre intégration",
        "suggest_same": "Il semble que vous ayez réappairé {name} : utiliser {candidate} ({entity_id}) ?",
        "suggest_maybe": "{candidate} ({entity_id}) a-t-il pris sa place ?",
        "gone_notification_title": "WatchFor : capteurs retirés de Home Assistant",
        "new_sensor_taken": "Un capteur correspondant est apparu et la surveillance l'utilise désormais : {items}",
        "item_value": "{name} : {value}{unit}",
        "item_state": "{name} : {value}",
        "item_unavailable": "{name} : indisponible ({since})",
        "item_offline": "{name} : hors ligne",
        "item_stale": "{name} : aucun signe de vie depuis {time}",
        "item_attribute": "{name} : {attribute} = « {value} »",
        "item_matched": "{name} : correspond à la règle",
        "ok_entities": "Entités surveillées : {count}, tout va bien",
        "battery_item": "{name} : {value} %",
        "battery_item_low": "{name} : batterie faible",
        "devices_ok": "{devices} en ligne, aucune batterie faible",
        "backup_failed": "Échec de la sauvegarde automatique : {reason}",
        "backup_failed_noreason": "Échec de la sauvegarde automatique",
        "backup_old": "Aucune sauvegarde automatique réussie depuis {time}",
        "backup_never": "Aucune sauvegarde automatique réussie pour l'instant",
        "backup_not_setup": "Les sauvegardes automatiques ne sont pas configurées dans Home Assistant",
        "backup_ok": "Dernière sauvegarde réussie : {time}",
        "updates_pending": "Mises à jour en attente depuis plus de {days} : {items}",
        "update_item": "{name} {version}",
        "repairs_open": "Corrections en attente ({count}) : {items}",
        "integrations_failing": "Intégrations qui ne se chargent pas : {items}",
        "integration_item": "{name} ({state})",
        "state_setup_error": "échec de la configuration",
        "state_setup_retry": "nouvel essai en cours",
        "state_migration_error": "erreur de migration",
        "state_reauth": "reconnexion nécessaire",
        "checking_after_start": "Vérification : Home Assistant vient de démarrer. L'état du système est évalué à partir de {time}, pour qu'un redémarrage ne déclenche pas de fausse alerte",
        "checking_ha_starting": "Vérification : Home Assistant démarre encore. L'état du système est évalué 5 minutes après son démarrage",
        "checking_devices_after_start": "Vérification : Home Assistant vient de démarrer et les appareils se reconnectent. L'état des appareils est évalué à partir de {time}",
        "checking_devices_back": "Vérification : Home Assistant vient de redémarrer. Appareils de retour : {back} sur {total}. L'état des appareils est évalué dès qu'ils sont tous de retour, au plus tard à {time}",
        # 0.7.1 QA: a hold after a restart as the card says it; no count when there is nothing to wait for.
        "checking_restart": "Vérification après redémarrage",
        "checking_back": "Vérification après redémarrage · {back} {noun} sur {total} de retour",
        "system_ok": "Aucune mise à jour en attente, aucune correction ni intégration en échec",
        "outside_not_public": "Home Assistant n'est pas accessible depuis Internet — c'est normal et sûr. Home Assistant donne lui-même de ses nouvelles à WatchFor : un signal de vie (heartbeat) prévient WatchFor en quelques minutes si Home Assistant s'arrête ou si le courant ou Internet est coupé.",
        "rule_run_failed": "Problème signalé",
        "rule_gone": "{name} : capteurs disparus",
        "outside_http_name": "Accès à distance (HTTPS)",
        "outside_ssl_name": "Certificat de l'accès à distance",
        "check_devices_offline": "Appareils hors ligne",
        "check_batteries_low": "Piles faibles",
        "check_batteries_critical": "Piles critiques",
        "devices_online": "{devices} en ligne",
        "batteries_ok": "Toutes les piles vont bien ({count})",
        "batteries_none": "Aucune pile surveillée",
        "batteries_none_critical": "Aucune pile critique",
        "home_ok": "{home} · toutes les vérifications OK ({count})",
        "home_problems": "{home} · problèmes ({count}) : {names}",
        "schedule_missed": "Pas arrivé avant {time}",
        "schedule_happened": "Arrivé {time}",
        "schedule_expected": "Attendu avant {time}",
        "watched_safety": "Sécurité : {items}",
        "watched_devices": "Appareils : {devices}, {batteries}",
        "watched_system": "Système : {items}",
        "watched_watches": "Mes surveillances : {count}",
        "watched_nothing": "rien pour l’instant",
        "watched_backups": "sauvegardes",
        "watched_updates": "mises à jour et réparations",
        "watched_zigbee": "Zigbee",
        "home_test_ok": "Alerte de test envoyée : {channels}",
        "home_test_failed": "L’alerte de test n’est pas partie : {error}",
        "home_test_none": "Personne ne la recevrait : aucun canal de notification n’est encore configuré pour cette maison. Choisissez « Recevoir les alertes par e-mail » ci-dessous.",
        "home_nobody": "**Personne ne serait prévenu pour l’instant.** Choisissez « Recevoir les alertes par e-mail » ci-dessous et les alertes iront à l’adresse e-mail de votre compte.",
        "home_nobody_watchfor": "**Personne ne serait encore prévenu.** Choisissez qui est prévenu dans WatchFor, dans l’onglet Alertes du domicile.",
        "home_nobody_key": "**Personne ne serait encore prévenu.** Choisissez Telegram ou l’app WatchFor ci-dessous, ou choisissez qui est prévenu dans WatchFor, dans l’onglet Alertes du domicile.",
        "route_email_failed": "Les alertes par e-mail ne sont pas configurées : {error}",
        "route_telegram_failed": "Telegram n’est pas configuré : {error}",
        "route_app_failed": "L’app WatchFor n’est pas configurée : {error}",
        "home_route_email": "Les alertes vont à {to}.",
        "home_route_telegram": "Telegram est connecté : les alertes y vont aussi.",
        "home_route_pending": "Telegram n’est pas encore connecté. Vous pourrez le faire plus tard dans WatchFor.",
        "new_safety_sensor_added": "Un nouveau capteur a rejoint de lui-même une surveillance de sécurité : {items}",
        "home_note_advanced": "Dans une maison WatchFor, la durée de silence de Home Assistant avant une alerte se règle dans WatchFor › Maison › Alertes ([l’ouvrir]({url})).",
        "home_note_gone": "Dans une maison WatchFor, l’intensité d’une alerte sur des capteurs retirés se règle dans WatchFor › Maison › Alertes ([l’ouvrir]({url})). « Notification Home Assistant uniquement » fonctionne toujours ici.",
        "urgency_safety": "**Niveau d’urgence :** réglé dans WatchFor › Maison › Alertes{link}. Les alertes de sécurité sont critiques, sauf si vous le changez là-bas.",
        "urgency_watches": "**Niveau d’urgence :** réglé dans WatchFor › Maison › Alertes{link}. Vos propres surveillances envoient des avertissements, sauf si vous le changez là-bas.",
        "urgency_link": " ([l’ouvrir]({url}))",
        "home_link_invalid": "WatchFor a répondu avec un lien que Home Assistant n’ouvre pas. Réessayez, ou configurez-le dans WatchFor.",
        "app_qr": "\n2. Ou scannez ce code avec votre téléphone :\n\n![Code QR : l’app WatchFor sur Google Play]({url})",
        "plan_line_home": "**Offre :** {plan}. Toute la maison est un seul moniteur dans WatchFor : tout ce qui est coché ci-dessous passe par lui.",
        "plan_line_no_home": "**Offre :** {plan}. WatchFor Homes n’est pas encore disponible pour votre organisation : tout ce qui est coché ci-dessous est vérifié dans Home Assistant.",
        "home_headline": "**{home}** se signale maintenant à WatchFor comme une seule maison.",
        "home_headline_paused": "**{home}** est dans WatchFor, mais la maison y est **en pause** : aucune alerte ne part tant que vous ne la reprenez pas dans WatchFor › Maisons.",
        "home_headline_waiting": "**{home}** est dans WatchFor et attend une place de maison libre dans votre offre. Libérez-en une ou changez d’offre : elle démarre toute seule.",
        "recorder_stopped": "Home Assistant n’enregistre plus l’historique – redémarrez-le pour reprendre (historique, journal et Énergie ont des trous en attendant)",
        "recorder_not_recording": "N’enregistre pas",
        "restarts_hint": "Vérifiez l’alimentation ou le stockage",
        "restarts_hint_sd": "Vérifiez l’alimentation ou la carte SD",
        "restart_unexpected_log": "a redémarré après un arrêt inattendu (coupure de courant ou plantage ?)",
        "reboot_required": "Redémarrage requis pour appliquer des réglages",
        "zwave_stuck": "{integration} hors ligne {since} ({count} ne peuvent rien signaler) – vérifiez que l’app ou le serveur Z-Wave JS et la clé Z-Wave fonctionnent",
        "legacy_title": "Vos anciens moniteurs WatchFor",
        "dashboard_tip_title": "Ajoutez votre tableau de bord WatchFor",
        "dashboard_tip": "Ouvrez [Paramètres › Tableaux de bord]({path}), cliquez sur **Ajouter un tableau de bord**, choisissez **WatchFor** puis **Créer**. Il se construit tout seul à partir de votre maison et de vos moniteurs WatchFor, avec ce qui demande votre attention en haut.",
        "key_scopes_write": "Choisissez la portée **Lecture + écriture** pour que Home Assistant puisse configurer cette maison dans WatchFor et accuser réception des incidents.",
        "key_scopes_choice": "Choisissez son accès :\n- **Lecture + écriture** (recommandé) : cette maison, vos moniteurs, les incidents et la maintenance.\n- **Lecture + cette maison seulement** : Home Assistant modifie cette maison et rien d’autre dans WatchFor.\n- **Lecture seule** : vos moniteurs dans Home Assistant, pas de maison dans WatchFor.",
        "access_write": "Lecture + écriture",
        "access_home_only": "Lecture + cette maison seulement",
        "access_read": "Lecture seule",
        "preset_alive": "Home Assistant en ligne",
        "preset_backups": "Sauvegardes",
        "preset_device_health": "Santé des appareils",
        "preset_system_health": "Santé du système",
        "preset_zigbee": "Coordinateur Zigbee",
        "zigbee_offline": "{name} hors ligne ({since})",
        "zigbee_unavailable": "{name} : aucun statut de Zigbee2MQTT ({since}) — vérifiez que Zigbee2MQTT et le broker MQTT fonctionnent",
        "zigbee_mqtt_not_loaded": "{name} : l'intégration MQTT ne fonctionne pas",
        "zigbee_no_entity": "{name} : son capteur « Connection state » est absent ou désactivé",
        "zigbee_not_loaded": "ZHA ne fonctionne pas — la clé Zigbee est-elle branchée ? ({since})",
        "zigbee_repair": "ZHA signale un problème (Paramètres › Corrections)",
        "zigbee_none": "Aucun coordinateur Zigbee trouvé dans Home Assistant",
        "zigbee_none_selected": "Aucun coordinateur Zigbee choisi dans cette surveillance",
        "zigbee_waiting": "En attente du démarrage du coordinateur Zigbee",
        "zigbee_not_run": "{names} n'a pas tourné depuis le démarrage de Home Assistant",
        "zigbee_ok": "En ligne : {names}",
        "zigbee_grace": "{name} hors ligne — {minutes} min d'attente avant l'alerte",
        "grace_offline": "hors ligne",
        "zigbee_found": "Coordinateur Zigbee : {names}",
        "devices_skipped": "Tant que {name} est hors ligne, appareils non vérifiés : {count}",
        "coordinator_down_devices": "{name} hors ligne ({since}), appareils injoignables : {count}",
        "integration_devices_offline": "{name} : {count} appareils hors ligne ({since})",
        "integration_devices": "{name} · {devices}",
        "integration_not_loaded": "non chargée",
        "logbook_opened": "incident ouvert",
        "logbook_acknowledged": "incident acquitté",
        "logbook_resolved": "incident résolu",
        "severity_critical": "critique",
        "severity_warning": "avertissement",
        "monitor": "moniteur",
        "outside_ask": "Home Assistant a une adresse Internet ({url}). Si vous le souhaitez, les sondes de WatchFor peuvent la tester une fois depuis l'extérieur — cochez la case ci-dessous.",
        "outside_reachable": "{url} répond depuis Internet (vérifié à l'instant par une sonde WatchFor). Nous pouvons aussi la vérifier depuis {region} toutes les 5 minutes.",
        "outside_unreachable": "{url} est définie comme adresse externe, mais une sonde WatchFor n'a pas pu la joindre ({detail}). Le signal de vie couvre quand même les pannes.",
    },
    "pl": {
        "preview_prefix": "Powiadom mnie, jeśli {who} {what}",
        "preview_for": " przez {minutes} min",
        "preview_happens_by": "Powiadom mnie, jeśli do {time} {who} nie {happened} (codziennie)",
        "happened_state": "zmieni stanu",
        "happened_state_to": "przejdzie w stan „{value}”",
        "happened_automation": "uruchomi się",
        "happened_event": "wystąpi",
        "who_single": "encja „{name}”",
        "who_any": "któraś z {count} encji{where}",
        "who_any_where": " ({places})",
        "who_any_kind": "{kind}{where}",
        "who_nothing": "któraś z wybranych encji (na razie żadna nie pasuje)",
        "event_name": "zdarzenie „{event}”",
        "preview_none_by": "Powiadom mnie, jeśli do {time} {who} nie {happened} (codziennie)",
        "who_none": "żadna z {count} encji{where}",
        "happened_none_state": "zmieni stanu",
        "happened_none_state_to": "przejdzie w stan „{value}”",
        "happened_none_automation": "uruchomi się",
        "cond_below": "będzie poniżej {value}{unit}",
        "cond_above": "będzie powyżej {value}{unit}",
        "cond_state_is": "będzie w stanie „{value}”",
        "cond_state_not": "nie będzie w stanie „{value}”",
        "cond_unavailable": "będzie w stanie „niedostępny” lub „nieznany”",
        "cond_stale": "nie wyśle danych przez {hours} godz.",
        "cond_attribute_is": "będzie mieć atrybut {attribute} = „{value}”",
        "since": "od {time}",
        "and_more": "i jeszcze {count}",
        "reason_missing": "Nie ma już w Home Assistant ({count}): {items}",
        "waiting_for_sensor": "Czeka na czujnik: sparuj nowy i wybierz go w tej obserwacji",
        "item_cant_report": "{name}: nie może się zgłaszać ({since})",
        "sensors_offline": "{items}: brak połączenia",
        "item_alarm_last": "{name}: ostatnio {last} · brak połączenia {since}",
        "item_alarm_held": "{name}: ostatnio alarm · brak połączenia {since}",
        "say_no_incidents": "brak otwartych incydentów",
        "say_watches_ok": "wszystkie obserwacje Home Assistant w porządku",
        # 0.7.1 QA: online, no number ("nan", "inf"): never "offline".
        "item_alarm_last_no_reading": "{name}: ostatnio {last} · brak odczytu {since}",
        "item_alarm_held_no_reading": "{name}: ostatnio alarm · brak odczytu {since}",
        # 0.7.1: smoke, CO and gas say what was detected (Home Assistant says just "Detected").
        "detected_smoke": "wykryto dym",
        "detected_carbon_monoxide": "wykryto CO",
        "detected_gas": "wykryto gaz",
        "not_seen_yet": "Chwilowo nie ma w Home Assistant ({count}): {items}",
        "nothing_to_check": "Nie ma czego sprawdzać",
        "note_turned_off": "Wyłączone ({count}): {items}",
        "note_integration_down": "{integration} nie działa (bez połączenia: {count})",
        "integration_stuck": "{integration} nie działa (bez połączenia: {count}). Przeniesione do innej integracji? Wyłącz lub usuń {integration} w Ustawienia › Urządzenia oraz usługi",
        "entry_stuck": "{integration} · {entry} nie uruchamia się {since} (bez połączenia: {count}). Usunięte? Usuń ten wpis w Ustawienia › Urządzenia oraz usługi",
        "note_integration_off": "{integration} jest wyłączona (bez połączenia: {count})",
        "cant_report_now": "Teraz bez połączenia ({count}): {items}",
        "waiting_notice": "Obserwacja czeka teraz na czujnik (jej monitor w WatchFor jest wstrzymany, historia zostaje). Wybierz czujnik w Problemach.",
        "gone_one": "Czujnik {name} zniknął z Home Assistant (usunięty, przemianowany lub ponownie sparowany). WatchFor przestał go sprawdzać.",
        "gone_many": "Z Home Assistant zniknęły czujniki (liczba: {count}): {items}. WatchFor przestał je sprawdzać.",
        "unprotected_leak": "Nic tam teraz nie pilnuje wycieków wody.",
        "unprotected_smoke": "Nic tam teraz nie pilnuje dymu, gazu ani CO.",
        "nothing_checked": "Ta obserwacja niczego nie sprawdza, dopóki tego nie naprawisz.",
        "target_empty": "{places}: dla tej obserwacji nie został żaden czujnik.",
        "fix_in_repairs": "Napraw to w Home Assistant: {url}",
        # Home Assistant's own page, as a link in a notification (0.6.5).
        "repairs_link_label": "Ustawienia › Naprawy",
        "another_integration": "innej integracji",
        "suggest_same": "Wygląda na to, że czujnik {name} został ponownie sparowany: użyć {candidate} ({entity_id})?",
        "suggest_maybe": "Może jego miejsce zajął {candidate} ({entity_id})?",
        "gone_notification_title": "WatchFor: czujniki zniknęły z Home Assistant",
        "new_sensor_taken": "Pojawił się pasujący czujnik i obserwacja już go używa: {items}",
        "item_value": "{name}: {value}{unit}",
        "item_state": "{name}: {value}",
        "item_unavailable": "{name}: niedostępny ({since})",
        "item_offline": "{name}: offline",
        "item_stale": "{name}: brak danych od {time}",
        "item_attribute": "{name}: {attribute} = „{value}”",
        "item_matched": "{name}: spełnia regułę",
        "ok_entities": "Obserwowane: {count}, wszystko OK",
        "battery_item": "{name}: {value}%",
        "battery_item_low": "{name}: słaba bateria",
        "devices_ok": "{devices} online, brak słabych baterii",
        "backup_failed": "Automatyczna kopia zapasowa nie powiodła się: {reason}",
        "backup_failed_noreason": "Automatyczna kopia zapasowa nie powiodła się",
        "backup_old": "Brak udanej automatycznej kopii zapasowej od {time}",
        "backup_never": "Nie ma jeszcze żadnej udanej automatycznej kopii zapasowej",
        "backup_not_setup": "Automatyczne kopie zapasowe nie są skonfigurowane w Home Assistant",
        "backup_ok": "Ostatnia udana kopia zapasowa: {time}",
        "updates_pending": "Aktualizacje czekające dłużej niż {days}: {items}",
        "update_item": "{name} {version}",
        "repairs_open": "Problemy do naprawy ({count}): {items}",
        "integrations_failing": "Integracje, które się nie wczytują: {items}",
        "integration_item": "{name} ({state})",
        "state_setup_error": "błąd konfiguracji",
        "state_setup_retry": "ponawianie konfiguracji",
        "state_migration_error": "błąd migracji",
        "state_reauth": "wymaga ponownego logowania",
        "checking_after_start": "Sprawdzanie: Home Assistant właśnie się uruchomił. Stan systemu jest oceniany od {time}, aby restart nie wywołał fałszywego alarmu",
        "checking_ha_starting": "Sprawdzanie: Home Assistant wciąż się uruchamia. Stan systemu jest oceniany 5 minut po uruchomieniu",
        "checking_devices_after_start": "Sprawdzanie: Home Assistant właśnie się uruchomił, urządzenia jeszcze się zgłaszają. Stan urządzeń jest oceniany od {time}",
        "checking_devices_back": "Sprawdzanie: Home Assistant właśnie się zrestartował. Urządzenia z powrotem: {back} z {total}. Stan urządzeń zostanie oceniony, gdy wrócą wszystkie, najpóźniej o {time}",
        # 0.7.1 QA: a hold after a restart as the card says it; no count when there is nothing to wait for.
        "checking_restart": "Sprawdzanie po restarcie",
        "checking_back": "Sprawdzanie po restarcie · {back} z {total} {noun} już działa",
        "system_ok": "Brak oczekujących aktualizacji, problemów do naprawy i niedziałających integracji",
        "outside_not_public": "Home Assistant nie jest osiągalny z internetu – to normalne i bezpieczne. Home Assistant sam zgłasza się do WatchFor: dzięki sygnałowi życia (heartbeat) WatchFor w ciągu kilku minut wykryje, że Home Assistant przestał działać albo zabrakło prądu lub internetu.",
        "rule_run_failed": "Zgłoszono problem",
        "rule_gone": "{name}: czujniki zniknęły",
        "outside_http_name": "Dostęp zdalny (HTTPS)",
        "outside_ssl_name": "Certyfikat dostępu zdalnego",
        "check_devices_offline": "Urządzenia offline",
        "check_batteries_low": "Słabe baterie",
        "check_batteries_critical": "Krytyczne baterie",
        "devices_online": "Online: {devices}",
        "batteries_ok": "Wszystkie baterie w porządku ({count})",
        "batteries_none": "Żadne baterie nie są monitorowane",
        "batteries_none_critical": "Żadna bateria nie jest krytyczna",
        "home_ok": "{home} · wszystkie kontrole OK ({count})",
        "home_problems": "{home} · problemy ({count}): {names}",
        "schedule_missed": "Nie nastąpiło do {time}",
        "schedule_happened": "Nastąpiło {time}",
        "schedule_expected": "Oczekiwane do {time}",
        "watched_safety": "Bezpieczeństwo: {items}",
        "watched_devices": "Urządzenia: {devices}, {batteries}",
        "watched_system": "System: {items}",
        "watched_watches": "Moje obserwacje: {count}",
        "watched_nothing": "na razie nic",
        "watched_backups": "kopie zapasowe",
        "watched_updates": "aktualizacje i naprawy",
        "watched_zigbee": "Zigbee",
        "home_test_ok": "Wysłano alert testowy: {channels}",
        "home_test_failed": "Alert testowy nie został wysłany: {error}",
        "home_test_none": "Nikt by go nie dostał: dla tego domu nie ustawiono jeszcze żadnego kanału powiadomień. Wybierz poniżej „Alerty e-mailem”.",
        "home_nobody": "**Na razie nikt nie zostałby powiadomiony.** Wybierz poniżej „Alerty e-mailem”, a alerty trafią na adres e-mail Twojego konta.",
        "home_nobody_watchfor": "**Na razie nikt nie zostałby powiadomiony.** Wybierz w WatchFor, na karcie Alerty domu, kto ma dostawać powiadomienia.",
        "home_nobody_key": "**Na razie nikt nie zostałby powiadomiony.** Wybierz poniżej Telegram lub aplikację WatchFor albo wybierz w WatchFor, na karcie Alerty domu, kto ma dostawać powiadomienia.",
        "route_email_failed": "Powiadomienia e-mail nie są skonfigurowane: {error}",
        "route_telegram_failed": "Telegram nie jest skonfigurowany: {error}",
        "route_app_failed": "Aplikacja WatchFor nie jest skonfigurowana: {error}",
        "home_route_email": "Alerty trafiają na {to}.",
        "home_route_telegram": "Telegram jest połączony: alerty trafiają też tam.",
        "home_route_pending": "Telegram nie jest jeszcze połączony. Możesz to zrobić później w WatchFor.",
        "new_safety_sensor_added": "Nowy czujnik sam dołączył do obserwacji bezpieczeństwa: {items}",
        "home_note_advanced": "W domu WatchFor to, jak długo Home Assistant może milczeć przed alertem, ustawia się w WatchFor › Dom › Alerty ([otwórz]({url})).",
        "home_note_gone": "W domu WatchFor to, jak głośny jest alert o usuniętych czujnikach, ustawia się w WatchFor › Dom › Alerty ([otwórz]({url})). „Tylko powiadomienie Home Assistant” nadal działa tutaj.",
        "urgency_safety": "**Jak pilne:** ustawiane w WatchFor › Dom › Alerty{link}. Alerty bezpieczeństwa są krytyczne, chyba że zmienisz to tam.",
        "urgency_watches": "**Jak pilne:** ustawiane w WatchFor › Dom › Alerty{link}. Twoje obserwacje wysyłają ostrzeżenia, chyba że zmienisz to tam.",
        "urgency_link": " ([otwórz]({url}))",
        "home_link_invalid": "WatchFor odpowiedział linkiem, którego Home Assistant nie otwiera. Spróbuj ponownie albo ustaw to w WatchFor.",
        "app_qr": "\n2. Albo zeskanuj ten kod telefonem:\n\n![Kod QR: aplikacja WatchFor w Google Play]({url})",
        "plan_line_home": "**Plan:** {plan}. Cały dom to w WatchFor jeden monitor: wszystko, co zaznaczysz poniżej, raportuje przez niego.",
        "plan_line_no_home": "**Plan:** {plan}. WatchFor Homes nie jest jeszcze dostępne dla Twojej organizacji: wszystko, co zaznaczysz poniżej, jest sprawdzane w Home Assistant.",
        "home_headline": "**{home}** zgłasza się teraz do WatchFor jako jeden dom.",
        "home_headline_paused": "**{home}** jest w WatchFor, ale dom jest tam **wstrzymany**: żadne alerty nie wychodzą, dopóki go nie wznowisz w WatchFor › Domy.",
        "home_headline_waiting": "**{home}** jest w WatchFor i czeka na wolne miejsce na dom w Twoim planie. Zwolnij je lub zmień plan: dom ruszy sam.",
        "recorder_stopped": "Home Assistant przestał zapisywać historię – uruchom go ponownie, aby wznowić (historia, dziennik i Energia mają do tego czasu luki)",
        "recorder_not_recording": "Nie zapisuje",
        "restarts_hint": "Sprawdź zasilanie lub pamięć masową",
        "restarts_hint_sd": "Sprawdź zasilanie lub kartę SD",
        "restart_unexpected_log": "uruchomił się ponownie po nieoczekiwanym zatrzymaniu (zanik prądu lub awaria?)",
        "reboot_required": "Wymagany restart, aby zastosować ustawienia",
        "zwave_stuck": "{integration} offline {since} ({count} nie mogą raportować) – sprawdź, czy działa aplikacja lub serwer Z-Wave JS i stick Z-Wave",
        "legacy_title": "Twoje stare monitory WatchFor",
        "dashboard_tip_title": "Dodaj panel WatchFor",
        "dashboard_tip": "Otwórz [Ustawienia › Panele]({path}), kliknij **Dodaj panel**, wybierz **WatchFor** i kliknij **Utwórz**. Zbuduje się sam z twojego domu i monitorów WatchFor, a to, co wymaga uwagi, pokaże na górze.",
        "key_scopes_write": "Wybierz zakres **Odczyt + zapis**, aby Home Assistant mógł skonfigurować ten dom w WatchFor i potwierdzać incydenty.",
        "key_scopes_choice": "Wybierz dostęp:\n- **Odczyt + zapis** (zalecane): ten dom, Twoje monitory, incydenty i konserwacja.\n- **Odczyt + tylko ten dom**: Home Assistant zmienia ten dom i nic więcej w WatchFor.\n- **Tylko odczyt**: Twoje monitory w Home Assistant, bez domu w WatchFor.",
        "access_write": "Odczyt + zapis",
        "access_home_only": "Odczyt + tylko ten dom",
        "access_read": "Tylko odczyt",
        "preset_alive": "Home Assistant online",
        "preset_backups": "Kopie zapasowe",
        "preset_device_health": "Kondycja urządzeń",
        "preset_system_health": "Kondycja systemu",
        "preset_zigbee": "Koordynator Zigbee",
        "zigbee_offline": "{name} offline ({since})",
        "zigbee_unavailable": "{name}: brak stanu z Zigbee2MQTT ({since}) – sprawdź, czy działają Zigbee2MQTT i broker MQTT",
        "zigbee_mqtt_not_loaded": "{name}: integracja MQTT nie działa",
        "zigbee_no_entity": "{name}: brak czujnika „Connection state” (usunięty lub wyłączony)",
        "zigbee_not_loaded": "ZHA nie działa – czy adapter Zigbee jest podłączony? ({since})",
        "zigbee_repair": "ZHA zgłasza problem (Ustawienia › Problemy)",
        "zigbee_none": "Nie znaleziono koordynatora Zigbee w Home Assistant",
        "zigbee_none_selected": "W tym monitorowaniu nie wybrano koordynatora Zigbee",
        "zigbee_waiting": "Oczekiwanie na uruchomienie koordynatora Zigbee",
        "zigbee_not_run": "{names} nie działał od uruchomienia Home Assistant",
        "zigbee_ok": "Online: {names}",
        "zigbee_grace": "{name} offline — {minutes} min oczekiwania przed alarmem",
        "grace_offline": "offline",
        "zigbee_found": "Koordynator Zigbee: {names}",
        "devices_skipped": "Gdy {name} jest offline, pominięte urządzenia: {count}",
        "coordinator_down_devices": "{name} offline ({since}), nieosiągalne urządzenia: {count}",
        "integration_devices_offline": "{name} – urządzenia offline: {count} ({since})",
        "integration_devices": "{name} · {devices}",
        "integration_not_loaded": "nie wczytano",
        "logbook_opened": "otwarto incydent",
        "logbook_acknowledged": "potwierdzono incydent",
        "logbook_resolved": "rozwiązano incydent",
        "severity_critical": "krytyczny",
        "severity_warning": "ostrzeżenie",
        "monitor": "monitor",
        "outside_ask": "Home Assistant ma adres internetowy ({url}). Jeśli chcesz, serwery sprawdzające WatchFor mogą raz przetestować go z zewnątrz – zaznacz pole poniżej.",
        "outside_reachable": "{url} odpowiada z internetu (przed chwilą zweryfikował to serwer sprawdzający WatchFor). Możemy też sprawdzać go co 5 minut z regionu {region}.",
        "outside_unreachable": "{url} jest ustawiony jako adres zewnętrzny, ale serwer sprawdzający WatchFor nie mógł się z nim połączyć ({detail}). Awarie i tak wykryje sygnał życia.",
    },
    "es": {
        "preview_prefix": "Avísame si {who} {what}",
        "preview_for": " durante {minutes} min",
        "preview_happens_by": "Avísame si {who} no {happened} antes de la hora límite diaria ({time})",
        "happened_state": "ha cambiado",
        "happened_state_to": "ha cambiado a «{value}»",
        "happened_automation": "se ha ejecutado",
        "happened_event": "se ha disparado",
        "who_single": "{name}",
        "who_any": "alguna de las {count} entidades{where}",
        "who_any_where": " en {places}",
        "who_any_kind": "{kind}{where}",
        "who_nothing": "alguna de las entidades elegidas (aún no hay ninguna)",
        "event_name": "«{event}»",
        "preview_none_by": "Avísame si {who} {happened} antes de la hora límite diaria ({time})",
        "who_none": "ninguna de las {count} entidades{where}",
        "happened_none_state": "ha cambiado",
        "happened_none_state_to": "ha cambiado a «{value}»",
        "happened_none_automation": "se ha ejecutado",
        "cond_below": "baja de {value}{unit}",
        "cond_above": "supera {value}{unit}",
        "cond_state_is": "está en estado «{value}»",
        "cond_state_not": "no está en estado «{value}»",
        "cond_unavailable": "no está disponible o su estado es desconocido",
        "cond_stale": "lleva más de {hours} h sin informar",
        "cond_attribute_is": "tiene {attribute} = «{value}»",
        "since": "desde {time}",
        "and_more": "y {count} más",
        "reason_missing": "Ya no están en Home Assistant ({count}): {items}",
        "waiting_for_sensor": "Esperando a un sensor: empareja uno y elígelo en esta vigilancia",
        "item_cant_report": "{name}: no puede informar ({since})",
        "sensors_offline": "{items} sin conexión",
        "item_alarm_last": "{name}: {last} la última vez · sin conexión {since}",
        "item_alarm_held": "{name}: alarma la última vez · sin conexión {since}",
        "say_no_incidents": "ningún incidente abierto",
        "say_watches_ok": "todas las vigilancias de Home Assistant bien",
        # 0.7.1 QA: online, no number ("nan", "inf"): never "offline".
        "item_alarm_last_no_reading": "{name}: {last} la última vez · sin lectura {since}",
        "item_alarm_held_no_reading": "{name}: alarma la última vez · sin lectura {since}",
        # 0.7.1: smoke, CO and gas say what was detected (Home Assistant says just "Detected").
        "detected_smoke": "humo detectado",
        "detected_carbon_monoxide": "CO detectado",
        "detected_gas": "gas detectado",
        "not_seen_yet": "Ahora no están en Home Assistant ({count}): {items}",
        "nothing_to_check": "Nada que comprobar",
        "note_turned_off": "Desactivados ({count}): {items}",
        "note_integration_down": "{integration} no está funcionando ({count} sin conexión)",
        "integration_stuck": "{integration} no está funcionando ({count} sin conexión). ¿Los has movido a otra integración? Desactiva o elimina {integration} en Ajustes › Dispositivos y servicios",
        "entry_stuck": "{integration} · {entry} no se inicia {since} ({count} sin conexión). ¿Lo has quitado? Elimina esta entrada en Ajustes › Dispositivos y servicios",
        "note_integration_off": "{integration} está desactivada ({count} sin conexión)",
        "cant_report_now": "Sin conexión ahora mismo ({count}): {items}",
        "waiting_notice": "La vigilancia espera ahora un sensor (su monitor de WatchFor está en pausa y conserva el historial). Elige un sensor en Reparaciones.",
        "gone_one": "{name} ha desaparecido de Home Assistant (eliminado, renombrado o vuelto a emparejar). WatchFor ha dejado de comprobarlo.",
        "gone_many": "Han desaparecido {count} sensores de Home Assistant: {items}. WatchFor ha dejado de comprobarlos.",
        "unprotected_leak": "Ahora nada vigila allí las fugas de agua.",
        "unprotected_smoke": "Ahora nada vigila allí el humo, el gas ni el CO.",
        "nothing_checked": "Esta vigilancia no comprueba nada hasta que lo arregles.",
        "target_empty": "{places}: no queda ningún sensor para esta vigilancia.",
        "fix_in_repairs": "Arréglalo en Home Assistant: {url}",
        # Home Assistant's own page, as a link in a notification (0.6.5).
        "repairs_link_label": "Configuración › Reparaciones",
        "another_integration": "otra integración",
        "suggest_same": "Parece que has vuelto a emparejar {name}: ¿usar {candidate} ({entity_id})?",
        "suggest_maybe": "¿Quizá {candidate} ({entity_id}) ha ocupado su lugar?",
        "gone_notification_title": "WatchFor: han desaparecido sensores de Home Assistant",
        "new_sensor_taken": "Ha aparecido un sensor que coincide y la vigilancia ya lo usa: {items}",
        "item_value": "{name}: {value}{unit}",
        "item_state": "{name}: {value}",
        "item_unavailable": "{name}: no disponible ({since})",
        "item_offline": "{name}: desconectado",
        "item_stale": "{name}: sin informar desde {time}",
        "item_attribute": "{name}: {attribute} = «{value}»",
        "item_matched": "{name}: cumple la regla",
        "ok_entities": "Entidades vigiladas: {count}, todo bien",
        "battery_item": "{name}: {value} %",
        "battery_item_low": "{name}: batería baja",
        "devices_ok": "{devices} en línea, ninguna batería baja",
        "backup_failed": "La copia de seguridad automática ha fallado: {reason}",
        "backup_failed_noreason": "La copia de seguridad automática ha fallado",
        "backup_old": "Ninguna copia de seguridad automática correcta desde {time}",
        "backup_never": "Aún no hay ninguna copia de seguridad automática correcta",
        "backup_not_setup": "Las copias de seguridad automáticas no están configuradas en Home Assistant",
        "backup_ok": "Última copia de seguridad correcta: {time}",
        "updates_pending": "Actualizaciones pendientes desde hace más de {days}: {items}",
        "update_item": "{name} {version}",
        "repairs_open": "Reparaciones pendientes ({count}): {items}",
        "integrations_failing": "Integraciones que no se cargan: {items}",
        "integration_item": "{name} ({state})",
        "state_setup_error": "no se pudo configurar",
        "state_setup_retry": "reintentando",
        "state_migration_error": "error de migración",
        "state_reauth": "requiere volver a iniciar sesión",
        "checking_after_start": "Comprobando: Home Assistant acaba de iniciarse. El estado del sistema se evalúa desde las {time}, para que un reinicio no dé una falsa alarma",
        "checking_ha_starting": "Comprobando: Home Assistant aún se está iniciando. El estado del sistema se evalúa 5 minutos después de iniciarse",
        "checking_devices_after_start": "Comprobando: Home Assistant acaba de iniciarse y los dispositivos aún se están reconectando. El estado de los dispositivos se evalúa desde las {time}",
        "checking_devices_back": "Comprobando: Home Assistant acaba de reiniciarse. Dispositivos de vuelta: {back} de {total}. El estado de los dispositivos se evalúa en cuanto vuelvan todos, a más tardar a las {time}",
        # 0.7.1 QA: a hold after a restart as the card says it; no count when there is nothing to wait for.
        "checking_restart": "Comprobando tras el reinicio",
        "checking_back": "Comprobando tras el reinicio · {back} de {total} {noun} de vuelta",
        "system_ok": "Sin actualizaciones pendientes, reparaciones ni integraciones con fallos",
        "outside_not_public": "Home Assistant no es accesible desde internet, y eso es normal y seguro. Home Assistant informa a WatchFor por su cuenta: un latido avisa a WatchFor en pocos minutos si Home Assistant deja de funcionar, se va la luz o se cae internet.",
        "rule_run_failed": "Problema notificado",
        "rule_gone": "{name}: sensores desaparecidos",
        "outside_http_name": "Acceso remoto (HTTPS)",
        "outside_ssl_name": "Certificado del acceso remoto",
        "check_devices_offline": "Dispositivos sin conexión",
        "check_batteries_low": "Baterías bajas",
        "check_batteries_critical": "Baterías críticas",
        "devices_online": "{devices} en línea",
        "batteries_ok": "Todas las baterías bien ({count})",
        "batteries_none": "Ninguna batería vigilada",
        "batteries_none_critical": "Ninguna batería crítica",
        "home_ok": "{home} · todas las comprobaciones OK ({count})",
        "home_problems": "{home} · problemas ({count}): {names}",
        "schedule_missed": "No ocurrió antes de las {time}",
        "schedule_happened": "Ocurrió {time}",
        "schedule_expected": "Esperado antes de las {time}",
        "watched_safety": "Seguridad: {items}",
        "watched_devices": "Dispositivos: {devices}, {batteries}",
        "watched_system": "Sistema: {items}",
        "watched_watches": "Mis vigilancias: {count}",
        "watched_nothing": "nada por ahora",
        "watched_backups": "copias de seguridad",
        "watched_updates": "actualizaciones y reparaciones",
        "watched_zigbee": "Zigbee",
        "home_test_ok": "Alerta de prueba enviada: {channels}",
        "home_test_failed": "La alerta de prueba no se envió: {error}",
        "home_test_none": "Nadie la recibiría: esta casa aún no tiene ningún canal de notificación. Elige «Recibir alertas por correo» abajo.",
        "home_nobody": "**Por ahora nadie se enteraría.** Elige «Recibir alertas por correo» abajo y las alertas irán al correo de tu cuenta.",
        "home_nobody_watchfor": "**Todavía no se avisaría a nadie.** Elige quién recibe los avisos en WatchFor, en la pestaña Alertas de la casa.",
        "home_nobody_key": "**Todavía no se avisaría a nadie.** Elige Telegram o la app de WatchFor abajo, o elige quién recibe los avisos en WatchFor, en la pestaña Alertas de la casa.",
        "route_email_failed": "Los avisos por correo no están configurados: {error}",
        "route_telegram_failed": "Telegram no está configurado: {error}",
        "route_app_failed": "La app de WatchFor no está configurada: {error}",
        "home_route_email": "Las alertas van a {to}.",
        "home_route_telegram": "Telegram está conectado: las alertas también van allí.",
        "home_route_pending": "Telegram aún no está conectado. Puedes hacerlo más tarde en WatchFor.",
        "new_safety_sensor_added": "Un sensor nuevo se unió solo a una vigilancia de seguridad: {items}",
        "home_note_advanced": "En una casa de WatchFor, cuánto tiempo puede estar callado Home Assistant antes de una alerta se ajusta en WatchFor › Casa › Alertas ([abrir]({url})).",
        "home_note_gone": "En una casa de WatchFor, cuán fuerte es una alerta sobre sensores eliminados se ajusta en WatchFor › Casa › Alertas ([abrir]({url})). «Solo notificación de Home Assistant» sigue funcionando aquí.",
        "urgency_safety": "**Urgencia:** se ajusta en WatchFor › Casa › Alertas{link}. Los avisos de seguridad son críticos, salvo que lo cambies allí.",
        "urgency_watches": "**Urgencia:** se ajusta en WatchFor › Casa › Alertas{link}. Tus propias vigilancias envían advertencias, salvo que lo cambies allí.",
        "urgency_link": " ([abrir]({url}))",
        "home_link_invalid": "WatchFor respondió con un enlace que Home Assistant no abre. Inténtalo de nuevo o configúralo en WatchFor.",
        "app_qr": "\n2. O escanea este código con el teléfono:\n\n![Código QR: la app de WatchFor en Google Play]({url})",
        "plan_line_home": "**Plan:** {plan}. Toda la casa es un solo monitor en WatchFor: todo lo marcado abajo informa a través de él.",
        "plan_line_no_home": "**Plan:** {plan}. WatchFor Homes aún no está disponible para tu organización: todo lo marcado abajo se comprueba en Home Assistant.",
        "home_headline": "**{home}** ahora informa a WatchFor como una sola casa.",
        "home_headline_paused": "**{home}** está en WatchFor, pero la casa está **en pausa** allí: no sale ninguna alerta hasta que la reanudes en WatchFor › Casas.",
        "home_headline_waiting": "**{home}** está en WatchFor y espera un hueco libre para una casa en tu plan. Libera uno o cambia de plan: empieza sola.",
        "recorder_stopped": "Home Assistant dejó de guardar el historial: reinícialo para continuar (historial, registro y Energía tienen huecos mientras tanto)",
        "recorder_not_recording": "No registra",
        "restarts_hint": "Revisa la alimentación o el almacenamiento",
        "restarts_hint_sd": "Revisa la alimentación o la tarjeta SD",
        "restart_unexpected_log": "volvió a arrancar tras una parada inesperada (¿corte de luz o fallo?)",
        "reboot_required": "Hay que reiniciar para aplicar ajustes",
        "zwave_stuck": "{integration} sin conexión {since} ({count} no pueden informar): comprueba que la app o el servidor de Z-Wave JS y el stick Z-Wave estén en marcha",
        "legacy_title": "Tus monitores antiguos de WatchFor",
        "dashboard_tip_title": "Añade tu panel de WatchFor",
        "dashboard_tip": "Abre [Configuración › Paneles de control]({path}), pulsa **Añadir panel de control**, elige **WatchFor** y pulsa **Crear**. Se crea solo a partir de tu casa y tus monitores de WatchFor, con lo que necesita atención arriba.",
        "key_scopes_write": "Elige el alcance **Lectura + escritura** para que Home Assistant pueda configurar esta casa en WatchFor y reconocer incidentes.",
        "key_scopes_choice": "Elige su acceso:\n- **Lectura + escritura** (recomendado): esta casa, tus monitores, incidentes y mantenimiento.\n- **Lectura + solo esta casa**: Home Assistant cambia esta casa y nada más en WatchFor.\n- **Solo lectura**: tus monitores en Home Assistant, sin casa en WatchFor.",
        "access_write": "Lectura + escritura",
        "access_home_only": "Lectura + solo esta casa",
        "access_read": "Solo lectura",
        "preset_alive": "Home Assistant en línea",
        "preset_backups": "Copias de seguridad",
        "preset_device_health": "Salud de dispositivos",
        "preset_system_health": "Salud del sistema",
        "preset_zigbee": "Coordinador Zigbee",
        "zigbee_offline": "{name} sin conexión ({since})",
        "zigbee_unavailable": "{name}: Zigbee2MQTT no informa de su estado ({since}); comprueba que Zigbee2MQTT y el bróker MQTT están funcionando",
        "zigbee_mqtt_not_loaded": "{name}: la integración MQTT no está funcionando",
        "zigbee_no_entity": "{name}: falta su sensor «Connection state» o está deshabilitado",
        "zigbee_not_loaded": "ZHA no está funcionando. ¿Está conectada la radio Zigbee? ({since})",
        "zigbee_repair": "ZHA informa de un problema (Configuración › Reparaciones)",
        "zigbee_none": "No se ha encontrado ningún coordinador Zigbee en Home Assistant",
        "zigbee_none_selected": "Ningún coordinador Zigbee elegido en esta vigilancia",
        "zigbee_waiting": "Esperando a que arranque el coordinador Zigbee",
        "zigbee_not_run": "{names} no se ha ejecutado desde que arrancó Home Assistant",
        "zigbee_ok": "En línea: {names}",
        "zigbee_grace": "{name} sin conexión — esperando {minutes} min antes de avisar",
        "grace_offline": "sin conexión",
        "zigbee_found": "Coordinador Zigbee: {names}",
        "devices_skipped": "Mientras {name} esté sin conexión, dispositivos sin comprobar: {count}",
        "coordinator_down_devices": "{name} sin conexión ({since}), dispositivos inaccesibles: {count}",
        "integration_devices_offline": "{name}: {count} dispositivos sin conexión ({since})",
        "integration_devices": "{name} · {devices}",
        "integration_not_loaded": "no cargada",
        "logbook_opened": "incidente abierto",
        "logbook_acknowledged": "incidente reconocido",
        "logbook_resolved": "incidente resuelto",
        "severity_critical": "crítico",
        "severity_warning": "advertencia",
        "monitor": "monitor",
        "outside_ask": "Home Assistant tiene una dirección de internet ({url}). Si quieres, las sondas de WatchFor pueden probarla una vez desde fuera: marca la casilla de abajo.",
        "outside_reachable": "{url} responde desde internet (lo acaba de comprobar una sonda de WatchFor). También podemos comprobarla desde {region} cada 5 minutos.",
        "outside_unreachable": "{url} está configurada como dirección externa, pero una sonda de WatchFor no ha podido acceder a ella ({detail}). El latido sigue cubriendo las caídas.",
    },
    "pt": {
        "preview_prefix": "Alertar se {who} {what}",
        "preview_for": " durante {minutes} min",
        "preview_happens_by": "Alertar se {who} não {happened} até às {time}, todos os dias",
        "happened_state": "mudar de estado",
        "happened_state_to": "passar a «{value}»",
        "happened_automation": "for executada",
        "happened_event": "ocorrer",
        "who_single": "{name}",
        "who_any": "qualquer uma de {count} entidades{where}",
        "who_any_where": " ({places})",
        "who_any_kind": "{kind}{where}",
        "who_nothing": "qualquer entidade selecionada (ainda nenhuma corresponde)",
        "event_name": "o evento «{event}»",
        "preview_none_by": "Alertar se {who} {happened} até às {time}, todos os dias",
        "who_none": "nenhuma das {count} entidades{where}",
        "happened_none_state": "mudar de estado",
        "happened_none_state_to": "passar a «{value}»",
        "happened_none_automation": "for executada",
        "cond_below": "descer abaixo de {value}{unit}",
        "cond_above": "subir acima de {value}{unit}",
        "cond_state_is": "estiver «{value}»",
        "cond_state_not": "não estiver «{value}»",
        "cond_unavailable": "ficar indisponível ou em estado desconhecido",
        "cond_stale": "não enviar dados durante {hours} h",
        "cond_attribute_is": "tiver {attribute} = «{value}»",
        "since": "desde {time}",
        "and_more": "e mais {count}",
        "reason_missing": "Já não existem no Home Assistant ({count}): {items}",
        "waiting_for_sensor": "A aguardar um sensor: emparelhe um e escolha-o nesta monitorização",
        "item_cant_report": "{name}: não consegue comunicar ({since})",
        "sensors_offline": "{items} sem ligação",
        "item_alarm_last": "{name}: {last} da última vez · sem ligação {since}",
        "item_alarm_held": "{name}: alarme da última vez · sem ligação {since}",
        "say_no_incidents": "nenhum incidente aberto",
        "say_watches_ok": "todas as monitorizações do Home Assistant OK",
        # 0.7.1 QA: online, no number ("nan", "inf"): never "offline".
        "item_alarm_last_no_reading": "{name}: {last} da última vez · sem leitura {since}",
        "item_alarm_held_no_reading": "{name}: alarme da última vez · sem leitura {since}",
        # 0.7.1: smoke, CO and gas say what was detected (Home Assistant says just "Detected").
        "detected_smoke": "fumo detetado",
        "detected_carbon_monoxide": "CO detetado",
        "detected_gas": "gás detetado",
        "not_seen_yet": "Neste momento não estão no Home Assistant ({count}): {items}",
        "nothing_to_check": "Nada para verificar",
        "note_turned_off": "Desativados ({count}): {items}",
        "note_integration_down": "{integration} não está a funcionar ({count} sem ligação)",
        "integration_stuck": "{integration} não está a funcionar ({count} sem ligação). Moveu-os para outra integração? Desative ou elimine {integration} em Definições › Dispositivos e serviços",
        "entry_stuck": "{integration} · {entry} não arranca {since} ({count} sem ligação). Removeu-o? Elimine esta entrada em Definições › Dispositivos e serviços",
        "note_integration_off": "{integration} está desligada ({count} sem ligação)",
        "cant_report_now": "Sem ligação de momento ({count}): {items}",
        "waiting_notice": "A monitorização aguarda agora um sensor (o monitor do WatchFor está em pausa, com o histórico guardado). Escolha um sensor em Correções.",
        "gone_one": "{name} foi removido do Home Assistant (eliminado, mudou de nome ou foi emparelhado de novo). O WatchFor deixou de o verificar.",
        "gone_many": "{count} sensores foram removidos do Home Assistant: {items}. O WatchFor deixou de os verificar.",
        "unprotected_leak": "Agora nada vigia fugas de água nesse local.",
        "unprotected_smoke": "Agora nada vigia fumo, gás ou CO nesse local.",
        "nothing_checked": "Esta monitorização não verifica nada até isto ser corrigido.",
        "target_empty": "{places}: já não há sensores para esta monitorização.",
        "fix_in_repairs": "Corrija isto no Home Assistant: {url}",
        # Home Assistant's own page, as a link in a notification (0.6.5).
        "repairs_link_label": "Definições › Reparações",
        "another_integration": "outra integração",
        "suggest_same": "Parece que emparelhou {name} de novo: usar {candidate} ({entity_id})?",
        "suggest_maybe": "Talvez {candidate} ({entity_id}) tenha ficado no lugar dele?",
        "gone_notification_title": "WatchFor: sensores removidos do Home Assistant",
        "new_sensor_taken": "Apareceu um sensor correspondente e a monitorização já o usa: {items}",
        "item_value": "{name}: {value}{unit}",
        "item_state": "{name}: {value}",
        "item_unavailable": "{name}: indisponível ({since})",
        "item_offline": "{name}: offline",
        "item_stale": "{name}: sem dados desde {time}",
        "item_attribute": "{name}: {attribute} = «{value}»",
        "item_matched": "{name}: corresponde à regra",
        "ok_entities": "Monitorizadas: {count}, tudo OK",
        "battery_item": "{name}: {value} %",
        "battery_item_low": "{name}: bateria fraca",
        "devices_ok": "{devices} online, sem baterias fracas",
        "backup_failed": "A cópia de segurança automática falhou: {reason}",
        "backup_failed_noreason": "A cópia de segurança automática falhou",
        "backup_old": "Nenhuma cópia de segurança automática bem-sucedida desde {time}",
        "backup_never": "Ainda não há nenhuma cópia de segurança automática bem-sucedida",
        "backup_not_setup": "As cópias de segurança automáticas não estão configuradas no Home Assistant",
        "backup_ok": "Última cópia de segurança bem-sucedida: {time}",
        "updates_pending": "Atualizações à espera há mais de {days}: {items}",
        "update_item": "{name} {version}",
        "repairs_open": "Correções pendentes ({count}): {items}",
        "integrations_failing": "Integrações que não carregam: {items}",
        "integration_item": "{name} ({state})",
        "state_setup_error": "erro ao inicializar",
        "state_setup_retry": "a tentar novamente",
        "state_migration_error": "erro de migração",
        "state_reauth": "requer nova autenticação",
        "checking_after_start": "A verificar: o Home Assistant acabou de arrancar. O estado do sistema é avaliado a partir das {time}, para que um reinício não dê um falso alarme",
        "checking_ha_starting": "A verificar: o Home Assistant ainda está a arrancar. O estado do sistema é avaliado 5 minutos depois de arrancar",
        "checking_devices_after_start": "A verificar: o Home Assistant acabou de arrancar e os dispositivos ainda estão a reconectar. O estado dos dispositivos é avaliado a partir das {time}",
        "checking_devices_back": "A verificar: o Home Assistant acabou de reiniciar. Dispositivos de volta: {back} de {total}. O estado dos dispositivos é avaliado assim que voltarem todos, o mais tardar às {time}",
        # 0.7.1 QA: a hold after a restart as the card says it; no count when there is nothing to wait for.
        "checking_restart": "A verificar após o reinício",
        "checking_back": "A verificar após o reinício · {back} de {total} {noun} de volta",
        "system_ok": "Sem atualizações nem correções pendentes, nem integrações com falhas",
        "outside_not_public": "O Home Assistant não está acessível a partir da internet — isso é normal e seguro. O Home Assistant reporta ao WatchFor por si próprio: um sinal de vida avisa o WatchFor em poucos minutos se o Home Assistant parar ou se faltar a luz ou a internet.",
        "rule_run_failed": "Problema reportado",
        "rule_gone": "{name}: sensores desaparecidos",
        "outside_http_name": "Acesso remoto (HTTPS)",
        "outside_ssl_name": "Certificado do acesso remoto",
        "check_devices_offline": "Dispositivos offline",
        "check_batteries_low": "Baterias fracas",
        "check_batteries_critical": "Baterias críticas",
        "devices_online": "{devices} online",
        "batteries_ok": "Todas as baterias bem ({count})",
        "batteries_none": "Nenhuma bateria vigiada",
        "batteries_none_critical": "Nenhuma bateria crítica",
        "home_ok": "{home} · todas as verificações OK ({count})",
        "home_problems": "{home} · problemas ({count}): {names}",
        "schedule_missed": "Não aconteceu até às {time}",
        "schedule_happened": "Aconteceu {time}",
        "schedule_expected": "Esperado até às {time}",
        "watched_safety": "Segurança: {items}",
        "watched_devices": "Dispositivos: {devices}, {batteries}",
        "watched_system": "Sistema: {items}",
        "watched_watches": "As minhas monitorizações: {count}",
        "watched_nothing": "nada por agora",
        "watched_backups": "cópias de segurança",
        "watched_updates": "atualizações e reparações",
        "watched_zigbee": "Zigbee",
        "home_test_ok": "Alerta de teste enviado: {channels}",
        "home_test_failed": "O alerta de teste não foi enviado: {error}",
        "home_test_none": "Ninguém o receberia: esta casa ainda não tem nenhum canal de notificação. Escolha «Receber alertas por email» abaixo.",
        "home_nobody": "**Por agora ninguém seria avisado.** Escolha «Receber alertas por email» abaixo e os alertas vão para o email da sua conta.",
        "home_nobody_watchfor": "**Ainda ninguém seria avisado.** Escolha quem recebe os alertas no WatchFor, no separador Alertas da casa.",
        "home_nobody_key": "**Ainda ninguém seria avisado.** Escolha o Telegram ou a app WatchFor abaixo, ou escolha quem recebe os alertas no WatchFor, no separador Alertas da casa.",
        "route_email_failed": "Os alertas por e-mail não estão configurados: {error}",
        "route_telegram_failed": "O Telegram não está configurado: {error}",
        "route_app_failed": "A app WatchFor não está configurada: {error}",
        "home_route_email": "Os alertas vão para {to}.",
        "home_route_telegram": "O Telegram está ligado: os alertas também vão para lá.",
        "home_route_pending": "O Telegram ainda não está ligado. Pode fazê-lo mais tarde no WatchFor.",
        "new_safety_sensor_added": "Um sensor novo juntou-se sozinho a uma monitorização de segurança: {items}",
        "home_note_advanced": "Numa casa WatchFor, quanto tempo o Home Assistant pode ficar calado antes de um alerta define-se em WatchFor › Casa › Alertas ([abrir]({url})).",
        "home_note_gone": "Numa casa WatchFor, o quão forte é um alerta sobre sensores removidos define-se em WatchFor › Casa › Alertas ([abrir]({url})). «Só notificação do Home Assistant» continua a funcionar aqui.",
        "urgency_safety": "**Urgência:** define-se em WatchFor › Casa › Alertas{link}. Os alertas de segurança são críticos, a menos que o altere lá.",
        "urgency_watches": "**Urgência:** define-se em WatchFor › Casa › Alertas{link}. As suas verificações enviam avisos, a menos que o altere lá.",
        "urgency_link": " ([abrir]({url}))",
        "home_link_invalid": "O WatchFor respondeu com uma ligação que o Home Assistant não abre. Tente novamente ou configure isto no WatchFor.",
        "app_qr": "\n2. Ou leia este código com o telemóvel:\n\n![Código QR: a app WatchFor no Google Play]({url})",
        "plan_line_home": "**Plano:** {plan}. A casa inteira é um só monitor no WatchFor: tudo o que está assinalado abaixo comunica através dele.",
        "plan_line_no_home": "**Plano:** {plan}. O WatchFor Homes ainda não está disponível para a sua organização: tudo o que está assinalado abaixo é verificado no Home Assistant.",
        "home_headline": "**{home}** passa a informar o WatchFor como uma só casa.",
        "home_headline_paused": "**{home}** está no WatchFor, mas a casa está **em pausa** lá: não sai nenhum alerta até a retomar em WatchFor › Casas.",
        "home_headline_waiting": "**{home}** está no WatchFor e aguarda um lugar livre para uma casa no seu plano. Liberte um ou mude de plano: começa sozinha.",
        "recorder_stopped": "O Home Assistant deixou de guardar o histórico – reinicie-o para retomar (histórico, registo e Energia ficam com falhas entretanto)",
        "recorder_not_recording": "Não está a gravar",
        "restarts_hint": "Verifique a alimentação ou o armazenamento",
        "restarts_hint_sd": "Verifique a alimentação ou o cartão SD",
        "restart_unexpected_log": "voltou a arrancar após uma paragem inesperada (falha de energia ou falha do sistema?)",
        "reboot_required": "É preciso reiniciar para aplicar definições",
        "zwave_stuck": "{integration} offline {since} ({count} não conseguem comunicar) – verifique se a app ou o servidor Z-Wave JS e a pen Z-Wave estão a funcionar",
        "legacy_title": "Os seus monitores antigos do WatchFor",
        "dashboard_tip_title": "Adicione o seu painel WatchFor",
        "dashboard_tip": "Abra [Configuração › Painéis]({path}), carregue em **Adicionar painel**, escolha **WatchFor** e carregue em **Criar**. Cria-se sozinho a partir da sua casa e dos seus monitores WatchFor, com o que precisa de atenção no topo.",
        "key_scopes_write": "Escolha o âmbito **Leitura + escrita** para que o Home Assistant possa configurar esta casa no WatchFor e assumir incidentes.",
        "key_scopes_choice": "Escolha o acesso:\n- **Leitura + escrita** (recomendado): esta casa, os seus monitores, incidentes e manutenção.\n- **Leitura + só esta casa**: o Home Assistant altera esta casa e mais nada no WatchFor.\n- **Só leitura**: os seus monitores no Home Assistant, sem casa no WatchFor.",
        "access_write": "Leitura + escrita",
        "access_home_only": "Leitura + só esta casa",
        "access_read": "Só leitura",
        "preset_alive": "Home Assistant online",
        "preset_backups": "Cópias de segurança",
        "preset_device_health": "Saúde dos dispositivos",
        "preset_system_health": "Saúde do sistema",
        "preset_zigbee": "Coordenador Zigbee",
        "zigbee_offline": "{name} offline ({since})",
        "zigbee_unavailable": "{name}: sem estado do Zigbee2MQTT ({since}) — verifique se o Zigbee2MQTT e o broker MQTT estão a funcionar",
        "zigbee_mqtt_not_loaded": "{name}: a integração MQTT não está a funcionar",
        "zigbee_no_entity": "{name}: o sensor «Connection state» não existe ou está desativado",
        "zigbee_not_loaded": "O ZHA não está a funcionar — o rádio Zigbee está ligado? ({since})",
        "zigbee_repair": "O ZHA reporta um problema (Configuração › Correções)",
        "zigbee_none": "Nenhum coordenador Zigbee encontrado no Home Assistant",
        "zigbee_none_selected": "Nenhum coordenador Zigbee escolhido nesta verificação",
        "zigbee_waiting": "A aguardar o arranque do coordenador Zigbee",
        "zigbee_not_run": "{names} não correu desde o arranque do Home Assistant",
        "zigbee_ok": "Online: {names}",
        "zigbee_grace": "{name} offline — a aguardar {minutes} min antes de alertar",
        "grace_offline": "offline",
        "zigbee_found": "Coordenador Zigbee: {names}",
        "devices_skipped": "Enquanto {name} estiver offline, dispositivos não verificados: {count}",
        "coordinator_down_devices": "{name} offline ({since}), dispositivos inacessíveis: {count}",
        "integration_devices_offline": "{name}: {count} dispositivos offline ({since})",
        "integration_devices": "{name} · {devices}",
        "integration_not_loaded": "não carregada",
        "logbook_opened": "incidente aberto",
        "logbook_acknowledged": "incidente assumido",
        "logbook_resolved": "incidente resolvido",
        "severity_critical": "crítico",
        "severity_warning": "aviso",
        "monitor": "monitor",
        "outside_ask": "O Home Assistant tem um endereço de internet ({url}). Se quiser, os servidores de verificação do WatchFor podem testá-lo uma vez a partir do exterior — assinale a caixa abaixo.",
        "outside_reachable": "{url} responde a partir da internet (verificado agora mesmo por um servidor de verificação do WatchFor). Também o podemos verificar a partir de {region} a cada 5 minutos.",
        "outside_unreachable": "{url} está definido como endereço externo, mas um servidor de verificação do WatchFor não o conseguiu contactar ({detail}). O sinal de vida continua a cobrir as falhas.",
    },
    "pt-BR": {
        "preview_prefix": "Alertar se {who} {what}",
        "preview_for": " por {minutes} min",
        "preview_happens_by": "Alertar se {who} não {happened} até {time}, todos os dias",
        "happened_state": "mudar de estado",
        "happened_state_to": "passar para “{value}”",
        "happened_automation": "for executada",
        "happened_event": "for disparado",
        "who_single": "{name}",
        "who_any": "qualquer uma das {count} entidades{where}",
        "who_any_where": " ({places})",
        "who_any_kind": "{kind}{where}",
        "who_nothing": "qualquer entidade selecionada (nenhuma por enquanto)",
        "event_name": "o evento “{event}”",
        "preview_none_by": "Alertar se {who} {happened} até {time}, todos os dias",
        "who_none": "nenhuma das {count} entidades{where}",
        "happened_none_state": "mudar de estado",
        "happened_none_state_to": "passar para “{value}”",
        "happened_none_automation": "for executada",
        "cond_below": "cair abaixo de {value}{unit}",
        "cond_above": "passar de {value}{unit}",
        "cond_state_is": "estiver “{value}”",
        "cond_state_not": "não estiver “{value}”",
        "cond_unavailable": "ficar indisponível ou em estado desconhecido",
        "cond_stale": "não enviar dados por {hours} h",
        "cond_attribute_is": "tiver {attribute} = “{value}”",
        "since": "desde {time}",
        "and_more": "e mais {count}",
        "reason_missing": "Não existem mais no Home Assistant ({count}): {items}",
        "waiting_for_sensor": "Aguardando um sensor: pareie um e escolha-o nesta verificação",
        "item_cant_report": "{name}: não consegue se comunicar ({since})",
        "sensors_offline": "{items} sem conexão",
        "item_alarm_last": "{name}: {last} da última vez · sem conexão {since}",
        "item_alarm_held": "{name}: alarme da última vez · sem conexão {since}",
        "say_no_incidents": "nenhum incidente aberto",
        "say_watches_ok": "todas as verificações do Home Assistant OK",
        # 0.7.1 QA: online, no number ("nan", "inf"): never "offline".
        "item_alarm_last_no_reading": "{name}: {last} da última vez · sem leitura {since}",
        "item_alarm_held_no_reading": "{name}: alarme da última vez · sem leitura {since}",
        # 0.7.1: smoke, CO and gas say what was detected (Home Assistant says just "Detected").
        "detected_smoke": "fumaça detectada",
        "detected_carbon_monoxide": "CO detectado",
        "detected_gas": "gás detectado",
        "not_seen_yet": "Fora do Home Assistant no momento ({count}): {items}",
        "nothing_to_check": "Nada para verificar",
        "note_turned_off": "Desativados ({count}): {items}",
        "note_integration_down": "{integration} não está em execução ({count} sem conexão)",
        "integration_stuck": "{integration} não está em execução ({count} sem conexão). Moveu-os para outra integração? Desative ou exclua {integration} em Configurações › Dispositivos e serviços",
        "entry_stuck": "{integration} · {entry} não inicia {since} ({count} sem conexão). Removeu? Exclua esta entrada em Configurações › Dispositivos e serviços",
        "note_integration_off": "{integration} está desligada ({count} sem conexão)",
        "cant_report_now": "Sem conexão no momento ({count}): {items}",
        "waiting_notice": "A verificação agora aguarda um sensor (o monitor do WatchFor está pausado, com o histórico mantido). Escolha um sensor em Reparos.",
        "gone_one": "{name} foi removido do Home Assistant (excluído, renomeado ou pareado de novo). O WatchFor parou de monitorá-lo.",
        "gone_many": "{count} sensores foram removidos do Home Assistant: {items}. O WatchFor parou de monitorá-los.",
        "unprotected_leak": "Agora nada está vigiando vazamentos de água ali.",
        "unprotected_smoke": "Agora nada está vigiando fumaça, gás ou CO ali.",
        "nothing_checked": "Esta verificação não monitora nada até você corrigir isso.",
        "target_empty": "{places}: não restou nenhum sensor para esta verificação.",
        "fix_in_repairs": "Corrija isso no Home Assistant: {url}",
        # Home Assistant's own page, as a link in a notification (0.6.5).
        "repairs_link_label": "Configurações › Reparos",
        "another_integration": "outra integração",
        "suggest_same": "Parece que você pareou {name} de novo: usar {candidate} ({entity_id})?",
        "suggest_maybe": "Será que {candidate} ({entity_id}) ficou no lugar dele?",
        "gone_notification_title": "WatchFor: sensores removidos do Home Assistant",
        "new_sensor_taken": "Apareceu um sensor correspondente e a verificação passou a usá-lo: {items}",
        "item_value": "{name}: {value}{unit}",
        "item_state": "{name}: {value}",
        "item_unavailable": "{name}: indisponível ({since})",
        "item_offline": "{name}: offline",
        "item_stale": "{name}: sem dados desde {time}",
        "item_attribute": "{name}: {attribute} = “{value}”",
        "item_matched": "{name}: corresponde à regra",
        "ok_entities": "Entidades monitoradas: {count}, tudo OK",
        "battery_item": "{name}: {value}%",
        "battery_item_low": "{name}: bateria fraca",
        "devices_ok": "{devices} online, nenhuma bateria fraca",
        "backup_failed": "Falha no backup automático: {reason}",
        "backup_failed_noreason": "Falha no backup automático",
        "backup_old": "Nenhum backup automático bem-sucedido desde {time}",
        "backup_never": "Ainda não há backup automático bem-sucedido",
        "backup_not_setup": "Os backups automáticos não estão configurados no Home Assistant",
        "backup_ok": "Último backup bem-sucedido: {time}",
        "updates_pending": "Atualizações pendentes há mais de {days}: {items}",
        "update_item": "{name} {version}",
        "repairs_open": "Reparos em aberto ({count}): {items}",
        "integrations_failing": "Integrações que não carregam: {items}",
        "integration_item": "{name} ({state})",
        "state_setup_error": "falha na configuração",
        "state_setup_retry": "tentando novamente",
        "state_migration_error": "falha na migração",
        "state_reauth": "requer nova autenticação",
        "checking_after_start": "Verificando: o Home Assistant acabou de iniciar. O estado do sistema é avaliado a partir das {time}, para que um reinício não gere um alarme falso",
        "checking_ha_starting": "Verificando: o Home Assistant ainda está iniciando. O estado do sistema é avaliado 5 minutos depois de iniciar",
        "checking_devices_after_start": "Verificando: o Home Assistant acabou de iniciar e os dispositivos ainda estão reconectando. O estado dos dispositivos é avaliado a partir das {time}",
        "checking_devices_back": "Verificando: o Home Assistant acabou de reiniciar. Dispositivos de volta: {back} de {total}. O estado dos dispositivos é avaliado assim que todos voltarem, no máximo às {time}",
        # 0.7.1 QA: a hold after a restart as the card says it; no count when there is nothing to wait for.
        "checking_restart": "Verificando após o reinício",
        "checking_back": "Verificando após o reinício · {back} de {total} {noun} de volta",
        "system_ok": "Nenhuma atualização pendente, reparo em aberto ou integração com falha",
        "outside_not_public": "O Home Assistant não pode ser acessado pela internet — isso é normal e seguro. O Home Assistant se reporta sozinho ao WatchFor: um heartbeat (sinal de vida) avisa o WatchFor em poucos minutos se o Home Assistant, a energia ou a internet cair.",
        "rule_run_failed": "Problema informado",
        "rule_gone": "{name}: sensores sumiram",
        "outside_http_name": "Acesso remoto (HTTPS)",
        "outside_ssl_name": "Certificado do acesso remoto",
        "check_devices_offline": "Dispositivos offline",
        "check_batteries_low": "Baterias fracas",
        "check_batteries_critical": "Baterias críticas",
        "devices_online": "{devices} online",
        "batteries_ok": "Todas as baterias OK ({count})",
        "batteries_none": "Nenhuma bateria monitorada",
        "batteries_none_critical": "Nenhuma bateria crítica",
        "home_ok": "{home} · todas as verificações OK ({count})",
        "home_problems": "{home} · problemas ({count}): {names}",
        "schedule_missed": "Não aconteceu até {time}",
        "schedule_happened": "Aconteceu {time}",
        "schedule_expected": "Esperado até {time}",
        "watched_safety": "Segurança: {items}",
        "watched_devices": "Dispositivos: {devices}, {batteries}",
        "watched_system": "Sistema: {items}",
        "watched_watches": "Minhas verificações: {count}",
        "watched_nothing": "nada por enquanto",
        "watched_backups": "backups",
        "watched_updates": "atualizações e reparos",
        "watched_zigbee": "Zigbee",
        "home_test_ok": "Alerta de teste enviado: {channels}",
        "home_test_failed": "O alerta de teste não foi enviado: {error}",
        "home_test_none": "Ninguém o receberia: esta casa ainda não tem nenhum canal de notificação. Escolha “Receber alertas por e-mail” abaixo.",
        "home_nobody": "**Por enquanto ninguém seria avisado.** Escolha “Receber alertas por e-mail” abaixo e os alertas vão para o e-mail da sua conta.",
        "home_nobody_watchfor": "**Ninguém seria avisado ainda.** Escolha quem recebe os alertas no WatchFor, na aba Alertas da casa.",
        "home_nobody_key": "**Ninguém seria avisado ainda.** Escolha o Telegram ou o app WatchFor abaixo, ou escolha quem recebe os alertas no WatchFor, na aba Alertas da casa.",
        "route_email_failed": "Os alertas por e-mail não estão configurados: {error}",
        "route_telegram_failed": "O Telegram não está configurado: {error}",
        "route_app_failed": "O app WatchFor não está configurado: {error}",
        "home_route_email": "Os alertas vão para {to}.",
        "home_route_telegram": "O Telegram está conectado: os alertas também vão para lá.",
        "home_route_pending": "O Telegram ainda não está conectado. Você pode fazer isso depois no WatchFor.",
        "new_safety_sensor_added": "Um sensor novo entrou sozinho em uma verificação de segurança: {items}",
        "home_note_advanced": "Numa casa do WatchFor, quanto tempo o Home Assistant pode ficar em silêncio antes de um alerta é definido em WatchFor › Casa › Alertas ([abrir]({url})).",
        "home_note_gone": "Numa casa do WatchFor, o quão forte é um alerta sobre sensores removidos é definido em WatchFor › Casa › Alertas ([abrir]({url})). “Só notificação do Home Assistant” continua funcionando aqui.",
        "urgency_safety": "**Urgência:** definida em WatchFor › Casa › Alertas{link}. Alertas de segurança são críticos, a menos que você mude isso lá.",
        "urgency_watches": "**Urgência:** definida em WatchFor › Casa › Alertas{link}. Suas verificações enviam avisos, a menos que você mude isso lá.",
        "urgency_link": " ([abrir]({url}))",
        "home_link_invalid": "O WatchFor respondeu com um link que o Home Assistant não abre. Tente de novo ou configure isso no WatchFor.",
        "app_qr": "\n2. Ou escaneie este código com o celular:\n\n![Código QR: o app WatchFor no Google Play]({url})",
        "plan_line_home": "**Plano:** {plan}. A casa inteira é um só monitor no WatchFor: tudo o que está marcado abaixo informa por meio dele.",
        "plan_line_no_home": "**Plano:** {plan}. O WatchFor Homes ainda não está disponível para sua organização: tudo o que está marcado abaixo é verificado no Home Assistant.",
        "home_headline": "**{home}** agora informa o WatchFor como uma casa só.",
        "home_headline_paused": "**{home}** está no WatchFor, mas a casa está **pausada** lá: nenhum alerta sai até você retomá-la em WatchFor › Casas.",
        "home_headline_waiting": "**{home}** está no WatchFor e aguarda uma vaga livre para uma casa no seu plano. Libere uma ou mude de plano: ela começa sozinha.",
        "recorder_stopped": "O Home Assistant parou de salvar o histórico – reinicie-o para retomar (histórico, registro e Energia ficam com falhas enquanto isso)",
        "recorder_not_recording": "Não está gravando",
        "restarts_hint": "Verifique a alimentação ou o armazenamento",
        "restarts_hint_sd": "Verifique a alimentação ou o cartão SD",
        "restart_unexpected_log": "reiniciou depois de uma parada inesperada (queda de energia ou travamento?)",
        "reboot_required": "É preciso reiniciar para aplicar configurações",
        "zwave_stuck": "{integration} offline {since} ({count} não conseguem informar) – verifique se o app ou o servidor Z-Wave JS e o stick Z-Wave estão funcionando",
        "legacy_title": "Seus monitores antigos do WatchFor",
        "dashboard_tip_title": "Adicione seu dashboard do WatchFor",
        "dashboard_tip": "Abra [Configurações › Dashboards]({path}), clique em **Adicionar dashboard**, escolha **WatchFor** e clique em **Criar**. Ele se monta sozinho a partir da sua casa e dos seus monitores do WatchFor, com o que precisa de atenção no topo.",
        "key_scopes_write": "Escolha o escopo **Leitura + gravação** para que o Home Assistant possa configurar esta casa no WatchFor e reconhecer incidentes.",
        "key_scopes_choice": "Escolha o acesso:\n- **Leitura + gravação** (recomendado): esta casa, seus monitores, incidentes e manutenção.\n- **Leitura + só esta casa**: o Home Assistant altera esta casa e nada mais no WatchFor.\n- **Somente leitura**: seus monitores no Home Assistant, sem casa no WatchFor.",
        "access_write": "Leitura + gravação",
        "access_home_only": "Leitura + só esta casa",
        "access_read": "Somente leitura",
        "preset_alive": "Home Assistant online",
        "preset_backups": "Backups",
        "preset_device_health": "Saúde dos dispositivos",
        "preset_system_health": "Saúde do sistema",
        "preset_zigbee": "Coordenador Zigbee",
        "zigbee_offline": "{name} offline ({since})",
        "zigbee_unavailable": "{name}: sem status do Zigbee2MQTT ({since}) — verifique se o Zigbee2MQTT e o broker MQTT estão em execução",
        "zigbee_mqtt_not_loaded": "{name}: a integração MQTT não está em execução",
        "zigbee_no_entity": "{name}: o sensor “Connection state” está ausente ou desabilitado",
        "zigbee_not_loaded": "O ZHA não está em execução — o rádio Zigbee está conectado? ({since})",
        "zigbee_repair": "O ZHA informa um problema (Configurações › Reparos)",
        "zigbee_none": "Nenhum coordenador Zigbee encontrado no Home Assistant",
        "zigbee_none_selected": "Nenhum coordenador Zigbee escolhido nesta verificação",
        "zigbee_waiting": "Aguardando o coordenador Zigbee iniciar",
        "zigbee_not_run": "{names} não rodou desde que o Home Assistant iniciou",
        "zigbee_ok": "Online: {names}",
        "zigbee_grace": "{name} offline — aguardando {minutes} min antes de alertar",
        "grace_offline": "offline",
        "zigbee_found": "Coordenador Zigbee: {names}",
        "devices_skipped": "Enquanto {name} estiver offline, dispositivos não verificados: {count}",
        "coordinator_down_devices": "{name} offline ({since}), dispositivos inacessíveis: {count}",
        "integration_devices_offline": "{name}: {count} dispositivos offline ({since})",
        "integration_devices": "{name} · {devices}",
        "integration_not_loaded": "não carregada",
        "logbook_opened": "incidente aberto",
        "logbook_acknowledged": "incidente reconhecido",
        "logbook_resolved": "incidente resolvido",
        "severity_critical": "crítico",
        "severity_warning": "aviso",
        "monitor": "monitor",
        "outside_ask": "O Home Assistant tem um endereço de internet ({url}). Se você quiser, os servidores de monitoramento do WatchFor podem testá-lo uma vez de fora — marque a caixa abaixo.",
        "outside_reachable": "{url} responde pela internet (verificado agora há pouco por um servidor de monitoramento do WatchFor). Também podemos verificá-lo a partir de {region} a cada 5 minutos.",
        "outside_unreachable": "{url} está definido como endereço externo, mas um servidor de monitoramento do WatchFor não conseguiu acessá-lo ({detail}). O heartbeat continua cobrindo as quedas.",
    },
}

_KIND_NAMES: Final[dict[str, dict[str, str]]] = {
    "en": {
        "battery": "battery",
        "temperature": "temperature sensor",
        "moisture": "leak sensor",
        "door": "door",
        "window": "window",
        "garage_door": "garage door",
        "smoke": "smoke alarm",
        "gas": "gas detector",
        "carbon_monoxide": "CO detector",
        "humidity": "humidity sensor",
        "motion": "motion sensor",
        "power": "power sensor",
    },
    "lt": {
        # Lithuanian needs the gender of "any" to agree with the noun.
        "battery": "bet kuri baterija",
        "temperature": "bet kuris temperatūros jutiklis",
        "moisture": "bet kuris nuotėkio jutiklis",
        "door": "bet kurios durys",
        "window": "bet kuris langas",
        "garage_door": "bet kurie garažo vartai",
        "smoke": "bet kuris dūmų detektorius",
        "gas": "bet kuris dujų detektorius",
        "carbon_monoxide": "bet kuris CO detektorius",
        "humidity": "bet kuris drėgmės jutiklis",
        "motion": "bet kuris judesio jutiklis",
        "power": "bet kuris galios jutiklis",
    },
    "de": {
        "battery": "eine Batterie",
        "temperature": "ein Temperatursensor",
        "moisture": "ein Wassermelder",
        "door": "eine Tür",
        "window": "ein Fenster",
        "garage_door": "ein Garagentor",
        "smoke": "ein Rauchmelder",
        "gas": "ein Gasmelder",
        "carbon_monoxide": "ein CO-Melder",
        "humidity": "ein Feuchtigkeitssensor",
        "motion": "ein Bewegungsmelder",
        "power": "ein Leistungssensor",
    },
    "nl": {
        "battery": "batterij",
        "temperature": "temperatuursensor",
        "moisture": "lekkagesensor",
        "door": "deur",
        "window": "raam",
        "garage_door": "garagedeur",
        "smoke": "rookmelder",
        "gas": "gasmelder",
        "carbon_monoxide": "CO-melder",
        "humidity": "vochtigheidssensor",
        "motion": "bewegingssensor",
        "power": "vermogenssensor",
    },
    "fr": {
        "battery": "une batterie",
        "temperature": "un capteur de température",
        "moisture": "un détecteur de fuite",
        "door": "une porte",
        "window": "une fenêtre",
        "garage_door": "une porte de garage",
        "smoke": "un détecteur de fumée",
        "gas": "un détecteur de gaz",
        "carbon_monoxide": "un détecteur de CO",
        "humidity": "un capteur d'humidité",
        "motion": "un détecteur de mouvement",
        "power": "un capteur de puissance",
    },
    "pl": {
        "battery": "któraś bateria",
        "temperature": "któryś czujnik temperatury",
        "moisture": "któryś czujnik zalania",
        "door": "któryś czujnik drzwi",
        "window": "któryś czujnik okna",
        "garage_door": "któryś czujnik bramy garażowej",
        "smoke": "któryś czujnik dymu",
        "gas": "któryś czujnik gazu",
        "carbon_monoxide": "któryś czujnik czadu",
        "humidity": "któryś czujnik wilgotności",
        "motion": "któryś czujnik ruchu",
        "power": "któryś czujnik mocy",
    },
    "es": {
        "battery": "alguna batería",
        "temperature": "algún sensor de temperatura",
        "moisture": "algún sensor de fugas",
        "door": "alguna puerta",
        "window": "alguna ventana",
        "garage_door": "alguna puerta de garaje",
        "smoke": "algún detector de humo",
        "gas": "algún detector de gas",
        "carbon_monoxide": "algún detector de CO",
        "humidity": "algún sensor de humedad",
        "motion": "algún sensor de movimiento",
        "power": "algún sensor de potencia",
    },
    "pt": {
        "battery": "qualquer bateria",
        "temperature": "qualquer sensor de temperatura",
        "moisture": "qualquer sensor de fugas",
        "door": "qualquer porta",
        "window": "qualquer janela",
        "garage_door": "qualquer porta de garagem",
        "smoke": "qualquer detetor de fumo",
        "gas": "qualquer detetor de gás",
        "carbon_monoxide": "qualquer detetor de CO",
        "humidity": "qualquer sensor de humidade",
        "motion": "qualquer sensor de movimento",
        "power": "qualquer sensor de potência",
    },
    "pt-BR": {
        "battery": "qualquer bateria",
        "temperature": "qualquer sensor de temperatura",
        "moisture": "qualquer sensor de vazamento",
        "door": "qualquer porta",
        "window": "qualquer janela",
        "garage_door": "qualquer porta de garagem",
        "smoke": "qualquer alarme de fumaça",
        "gas": "qualquer detector de gás",
        "carbon_monoxide": "qualquer detector de CO",
        "humidity": "qualquer sensor de umidade",
        "motion": "qualquer sensor de movimento",
        "power": "qualquer sensor de potência",
    },
}


BRAND: Final = "WatchFor"


def with_brand(name: str) -> str:
    """'WatchFor · <name>', unless the name already says WatchFor.

    An organization or monitor called "WatchFor …" must not read
    "WatchFor WatchFor …".
    """
    name = name.strip() or BRAND
    if BRAND.casefold() in name.casefold():
        return name
    return f"{BRAND} · {name}"


def language(hass: HomeAssistant) -> str:
    """Return the language used for runtime texts ("de-CH" → "de", else "en").

    Brazilian Portuguese ("pt-BR") and Portugal's Portuguese ("pt") are two
    languages in Home Assistant, so they stay apart.
    """
    lang = (hass.config.language or "en").lower()
    if lang == "pt-br":
        return "pt-BR"
    base = lang.split("-")[0]
    return base if base in _TEXTS else "en"


def text(lang: str, key: str, **kwargs: Any) -> str:
    """Return one formatted text in ``lang`` (English fallback)."""
    template = _TEXTS.get(lang, _TEXTS["en"]).get(key) or _TEXTS["en"][key]
    return template.format(**kwargs)


_PLURALS: Final[dict[str, dict[str, dict[str, str]]]] = {
    # CLDR plural categories per language (see plural_category).
    "en": {
        "restarts_unexpected": {
            "one": "Home Assistant restarted unexpectedly {n} time in the last 24 hours — check the power supply or storage",
            "other": "Home Assistant restarted unexpectedly {n} times in the last 24 hours — check the power supply or storage",
        },
        "restarts_unexpected_sd": {
            "one": "Home Assistant restarted unexpectedly {n} time in the last 24 hours — check the power supply or SD card",
            "other": "Home Assistant restarted unexpectedly {n} times in the last 24 hours — check the power supply or SD card",
        },
        "restarts_item": {
            "one": "Restarted unexpectedly {n} time in the last 24 hours",
            "other": "Restarted unexpectedly {n} times in the last 24 hours",
        },
        "legacy_removed": {
            "=1": "Your old WatchFor monitor was replaced by this home.",
            "one": "Your {n} old WatchFor monitor was replaced by this home.",
            "other": "Your {n} old WatchFor monitors were replaced by this home.",
        },
        "legacy_paused": {
            "=1": "Your old WatchFor monitor is paused until this home gets a slot.",
            "one": "Your {n} old WatchFor monitor is paused until this home gets a slot.",
            "other": "Your {n} old WatchFor monitors are paused until this home gets a slot.",
        },
        "entity": {"one": "{n} entity", "other": "{n} entities"},
        "device": {"one": "{n} device", "other": "{n} devices"},
        "counted_integration": {
            "=1": "WatchFor counts its device as offline",
            "one": "WatchFor counts its {n} device as offline",
            "other": "WatchFor counts its {n} devices as offline",
        },
        "counted_entry": {
            "=1": "WatchFor counts its device as offline",
            "one": "WatchFor counts its {n} device as offline",
            "other": "WatchFor counts its {n} devices as offline",
        },
        "moved_devices": {
            "=1": "If you moved this device to another integration",
            "one": "If you moved these {n} devices to another integration",
            "other": "If you moved these {n} devices to another integration",
        },
        "more_items": {
            "one": "+{n} more",
            "other": "+{n} more",
        },
        "battery_device": {
            "one": "{n} battery-powered device",
            "other": "{n} battery-powered devices",
        },
        # 0.7.1, Assist: the status in words (never a bare zero).
        "say_all_up": {
            "=1": "your monitor is up",
            "one": "{n} monitor is up",
            "other": "all {n} monitors are up",
        },
        "say_down": {
            "one": "{n} monitor down",
            "other": "{n} monitors down",
        },
        "say_slow": {
            "one": "{n} monitor slow",
            "other": "{n} monitors slow",
        },
        "say_incidents": {
            "one": "{n} open incident",
            "other": "{n} open incidents",
        },
        "say_watches_failing": {
            "one": "{n} Home Assistant watch needs attention",
            "other": "{n} Home Assistant watches need attention",
        },
        "kind_leak": {"one": "{n} leak sensor", "other": "{n} leak sensors"},
        "kind_smoke": {
            "one": "{n} smoke, gas or CO alarm",
            "other": "{n} smoke, gas or CO alarms",
        },
        "kind_doors": {
            "one": "{n} door/window sensor",
            "other": "{n} door/window sensors",
        },
        "kind_garage": {"one": "{n} garage door", "other": "{n} garage doors"},
        "checks_problem": {
            "one": "{n} check reports a problem",
            "other": "{n} checks report a problem",
        },
        "day": {"one": "{n} day", "other": "{n} days"},
    },
    "lt": {
        "restarts_unexpected": {
            "one": "Home Assistant per paskutines 24 valandas netikėtai persikrovė {n} kartą – patikrinkite maitinimą arba laikmeną",
            "few": "Home Assistant per paskutines 24 valandas netikėtai persikrovė {n} kartus – patikrinkite maitinimą arba laikmeną",
            "other": "Home Assistant per paskutines 24 valandas netikėtai persikrovė {n} kartų – patikrinkite maitinimą arba laikmeną",
        },
        "restarts_unexpected_sd": {
            "one": "Home Assistant per paskutines 24 valandas netikėtai persikrovė {n} kartą – patikrinkite maitinimą arba SD kortelę",
            "few": "Home Assistant per paskutines 24 valandas netikėtai persikrovė {n} kartus – patikrinkite maitinimą arba SD kortelę",
            "other": "Home Assistant per paskutines 24 valandas netikėtai persikrovė {n} kartų – patikrinkite maitinimą arba SD kortelę",
        },
        "restarts_item": {
            "one": "Per paskutines 24 valandas netikėtai persikrovė {n} kartą",
            "few": "Per paskutines 24 valandas netikėtai persikrovė {n} kartus",
            "other": "Per paskutines 24 valandas netikėtai persikrovė {n} kartų",
        },
        "legacy_removed": {
            "=1": "Jūsų senąjį WatchFor monitorių pakeitė šie namai.",
            "one": "Jūsų {n} senąjį WatchFor monitorių pakeitė šie namai.",
            "few": "Jūsų {n} senuosius WatchFor monitorius pakeitė šie namai.",
            "other": "Jūsų {n} senųjų WatchFor monitorių pakeitė šie namai.",
        },
        "legacy_paused": {
            "=1": "Jūsų senasis WatchFor monitorius pristabdytas, kol šie namai gaus vietą.",
            "one": "Jūsų {n} senasis WatchFor monitorius pristabdytas, kol šie namai gaus vietą.",
            "few": "Jūsų {n} senieji WatchFor monitoriai pristabdyti, kol šie namai gaus vietą.",
            "other": "Jūsų {n} senųjų WatchFor monitorių pristabdyta, kol šie namai gaus vietą.",
        },
        "entity": {
            "one": "{n} subjektas",
            "few": "{n} subjektai",
            "other": "{n} subjektų",
        },
        "device": {
            "one": "{n} prietaisas",
            "few": "{n} prietaisai",
            "other": "{n} prietaisų",
        },
        "counted_integration": {
            "=1": "WatchFor laiko jo įrenginį neprisijungusiu",
            "one": "WatchFor laiko jo {n} įrenginį neprisijungusiu",
            "few": "WatchFor laiko jo {n} įrenginius neprisijungusiais",
            "other": "WatchFor laiko jo {n} įrenginių neprisijungusiais",
        },
        "counted_entry": {
            "=1": "WatchFor laiko jo įrenginį neprisijungusiu",
            "one": "WatchFor laiko jo {n} įrenginį neprisijungusiu",
            "few": "WatchFor laiko jo {n} įrenginius neprisijungusiais",
            "other": "WatchFor laiko jo {n} įrenginių neprisijungusiais",
        },
        "moved_devices": {
            "=1": "Jei šį įrenginį perkėlėte į kitą integraciją",
            "one": "Jei {n} įrenginį perkėlėte į kitą integraciją",
            "few": "Jei {n} įrenginius perkėlėte į kitą integraciją",
            "other": "Jei {n} įrenginių perkėlėte į kitą integraciją",
        },
        "more_items": {
            "one": "dar +{n}",
            "few": "dar +{n}",
            "other": "dar +{n}",
        },
        "battery_device": {
            "one": "{n} prietaisas su baterija",
            "few": "{n} prietaisai su baterijomis",
            "other": "{n} prietaisų su baterijomis",
        },
        # 0.7.1, Assist: the status in words (never a bare zero).
        "say_all_up": {
            "=1": "monitorius veikia",
            "one": "visi {n} monitoriai veikia",
            "few": "visi {n} monitoriai veikia",
            "other": "visi {n} monitorių veikia",
        },
        "say_down": {
            "one": "{n} monitorius neveikia",
            "few": "{n} monitoriai neveikia",
            "other": "{n} monitorių neveikia",
        },
        "say_slow": {
            "one": "{n} monitorius lėtas",
            "few": "{n} monitoriai lėti",
            "other": "{n} monitorių lėti",
        },
        "say_incidents": {
            "one": "{n} atviras incidentas",
            "few": "{n} atviri incidentai",
            "other": "{n} atvirų incidentų",
        },
        "say_watches_failing": {
            "one": "{n} Home Assistant patikrai reikia dėmesio",
            "few": "{n} Home Assistant patikroms reikia dėmesio",
            "other": "{n} Home Assistant patikrų reikia dėmesio",
        },
        "kind_leak": {
            "one": "{n} nuotėkio jutiklis",
            "few": "{n} nuotėkio jutikliai",
            "other": "{n} nuotėkio jutiklių",
        },
        "kind_smoke": {
            "one": "{n} dūmų, dujų ar CO aliarmas",
            "few": "{n} dūmų, dujų ar CO aliarmai",
            "other": "{n} dūmų, dujų ar CO aliarmų",
        },
        "kind_doors": {
            "one": "{n} durų/lango jutiklis",
            "few": "{n} durų/langų jutikliai",
            "other": "{n} durų/langų jutiklių",
        },
        "kind_garage": {
            "one": "{n} garažo vartai",
            "few": "{n} garažo vartai",
            "other": "{n} garažo vartų",
        },
        "checks_problem": {
            "one": "{n} patikra praneša apie problemą",
            "few": "{n} patikros praneša apie problemą",
            "other": "{n} patikrų praneša apie problemą",
        },
        "day": {"one": "{n} dieną", "few": "{n} dienas", "other": "{n} dienų"},
    },
    "de": {
        "restarts_unexpected": {
            "one": "Home Assistant ist in den letzten 24 Stunden {n}-mal unerwartet neu gestartet – prüfe die Stromversorgung oder den Speicher",
            "other": "Home Assistant ist in den letzten 24 Stunden {n}-mal unerwartet neu gestartet – prüfe die Stromversorgung oder den Speicher",
        },
        "restarts_unexpected_sd": {
            "one": "Home Assistant ist in den letzten 24 Stunden {n}-mal unerwartet neu gestartet – prüfe die Stromversorgung oder die SD-Karte",
            "other": "Home Assistant ist in den letzten 24 Stunden {n}-mal unerwartet neu gestartet – prüfe die Stromversorgung oder die SD-Karte",
        },
        "restarts_item": {
            "one": "In den letzten 24 Stunden {n}-mal unerwartet neu gestartet",
            "other": "In den letzten 24 Stunden {n}-mal unerwartet neu gestartet",
        },
        "legacy_removed": {
            "=1": "Dein alter WatchFor-Monitor wurde durch dieses Zuhause ersetzt.",
            "one": "Dein {n} alter WatchFor-Monitor wurde durch dieses Zuhause ersetzt.",
            "other": "Deine {n} alten WatchFor-Monitore wurden durch dieses Zuhause ersetzt.",
        },
        "legacy_paused": {
            "=1": "Dein alter WatchFor-Monitor ist pausiert, bis dieses Zuhause einen Platz bekommt.",
            "one": "Dein {n} alter WatchFor-Monitor ist pausiert, bis dieses Zuhause einen Platz bekommt.",
            "other": "Deine {n} alten WatchFor-Monitore sind pausiert, bis dieses Zuhause einen Platz bekommt.",
        },
        "entity": {"one": "{n} Entität", "other": "{n} Entitäten"},
        "device": {"one": "{n} Gerät", "other": "{n} Geräte"},
        "counted_integration": {
            "=1": "zählt WatchFor sein Gerät als offline",
            "one": "zählt WatchFor sein {n} Gerät als offline",
            "other": "zählt WatchFor seine {n} Geräte als offline",
        },
        "counted_entry": {
            "=1": "zählt WatchFor sein Gerät als offline",
            "one": "zählt WatchFor sein {n} Gerät als offline",
            "other": "zählt WatchFor seine {n} Geräte als offline",
        },
        "moved_devices": {
            "=1": "Wenn du dieses Gerät in eine andere Integration umgezogen hast",
            "one": "Wenn du dieses {n} Gerät in eine andere Integration umgezogen hast",
            "other": "Wenn du diese {n} Geräte in eine andere Integration umgezogen hast",
        },
        "more_items": {
            "one": "+{n} weiteres",
            "other": "+{n} weitere",
        },
        "battery_device": {
            "one": "{n} batteriebetriebenes Gerät",
            "other": "{n} batteriebetriebene Geräte",
        },
        # 0.7.1, Assist: the status in words (never a bare zero).
        "say_all_up": {
            "=1": "der Monitor läuft",
            "one": "{n} Monitor läuft",
            "other": "alle {n} Monitore laufen",
        },
        "say_down": {
            "one": "{n} Monitor ausgefallen",
            "other": "{n} Monitore ausgefallen",
        },
        "say_slow": {
            "one": "{n} Monitor langsam",
            "other": "{n} Monitore langsam",
        },
        "say_incidents": {
            "one": "{n} offener Vorfall",
            "other": "{n} offene Vorfälle",
        },
        "say_watches_failing": {
            "one": "{n} Home-Assistant-Wächter braucht Aufmerksamkeit",
            "other": "{n} Home-Assistant-Wächter brauchen Aufmerksamkeit",
        },
        "kind_leak": {"one": "{n} Wassermelder", "other": "{n} Wassermelder"},
        "kind_smoke": {
            "one": "{n} Rauch-, Gas- oder CO-Melder",
            "other": "{n} Rauch-, Gas- oder CO-Melder",
        },
        "kind_doors": {
            "one": "{n} Tür-/Fenstersensor",
            "other": "{n} Tür-/Fenstersensoren",
        },
        "kind_garage": {"one": "{n} Garagentor", "other": "{n} Garagentore"},
        "checks_problem": {
            "one": "{n} Prüfung meldet ein Problem",
            "other": "{n} Prüfungen melden ein Problem",
        },
        "day": {"one": "{n} Tag", "other": "{n} Tagen"},
    },
    "nl": {
        "restarts_unexpected": {
            "one": "Home Assistant is in de afgelopen 24 uur {n} keer onverwacht herstart – controleer de stroomvoorziening of de opslag",
            "other": "Home Assistant is in de afgelopen 24 uur {n} keer onverwacht herstart – controleer de stroomvoorziening of de opslag",
        },
        "restarts_unexpected_sd": {
            "one": "Home Assistant is in de afgelopen 24 uur {n} keer onverwacht herstart – controleer de stroomvoorziening of de SD-kaart",
            "other": "Home Assistant is in de afgelopen 24 uur {n} keer onverwacht herstart – controleer de stroomvoorziening of de SD-kaart",
        },
        "restarts_item": {
            "one": "In de afgelopen 24 uur {n} keer onverwacht herstart",
            "other": "In de afgelopen 24 uur {n} keer onverwacht herstart",
        },
        "legacy_removed": {
            "=1": "Je oude WatchFor-monitor is vervangen door dit huis.",
            "one": "Je {n} oude WatchFor-monitor is vervangen door dit huis.",
            "other": "Je {n} oude WatchFor-monitors zijn vervangen door dit huis.",
        },
        "legacy_paused": {
            "=1": "Je oude WatchFor-monitor is gepauzeerd tot dit huis een plek krijgt.",
            "one": "Je {n} oude WatchFor-monitor is gepauzeerd tot dit huis een plek krijgt.",
            "other": "Je {n} oude WatchFor-monitors zijn gepauzeerd tot dit huis een plek krijgt.",
        },
        "entity": {"one": "{n} entiteit", "other": "{n} entiteiten"},
        "device": {"one": "{n} apparaat", "other": "{n} apparaten"},
        "counted_integration": {
            "=1": "telt WatchFor het apparaat ervan als offline",
            "one": "telt WatchFor het {n} apparaat ervan als offline",
            "other": "telt WatchFor de {n} apparaten ervan als offline",
        },
        "counted_entry": {
            "=1": "telt WatchFor het apparaat ervan als offline",
            "one": "telt WatchFor het {n} apparaat ervan als offline",
            "other": "telt WatchFor de {n} apparaten ervan als offline",
        },
        "moved_devices": {
            "=1": "Heb je dit apparaat naar een andere integratie verhuisd",
            "one": "Heb je dit {n} apparaat naar een andere integratie verhuisd",
            "other": "Heb je deze {n} apparaten naar een andere integratie verhuisd",
        },
        "more_items": {
            "one": "+{n} meer",
            "other": "+{n} meer",
        },
        "battery_device": {
            "one": "{n} apparaat op batterij",
            "other": "{n} apparaten op batterij",
        },
        # 0.7.1, Assist: the status in words (never a bare zero).
        "say_all_up": {
            "=1": "de monitor is up",
            "one": "{n} monitor is up",
            "other": "alle {n} monitors zijn up",
        },
        "say_down": {
            "one": "{n} monitor down",
            "other": "{n} monitors down",
        },
        "say_slow": {
            "one": "{n} monitor traag",
            "other": "{n} monitors traag",
        },
        "say_incidents": {
            "one": "{n} open incident",
            "other": "{n} open incidenten",
        },
        "say_watches_failing": {
            "one": "{n} Home Assistant-bewaking vraagt aandacht",
            "other": "{n} Home Assistant-bewakingen vragen aandacht",
        },
        "kind_leak": {"one": "{n} lekkagesensor", "other": "{n} lekkagesensoren"},
        "kind_smoke": {
            "one": "{n} rook-, gas- of CO-melder",
            "other": "{n} rook-, gas- of CO-melders",
        },
        "kind_doors": {
            "one": "{n} deur-/raamsensor",
            "other": "{n} deur-/raamsensoren",
        },
        "kind_garage": {"one": "{n} garagedeur", "other": "{n} garagedeuren"},
        "checks_problem": {
            "one": "{n} controle meldt een probleem",
            "other": "{n} controles melden een probleem",
        },
        "day": {"one": "{n} dag", "other": "{n} dagen"},
    },
    "fr": {
        "restarts_unexpected": {
            "one": "Home Assistant a redémarré de façon inattendue {n} fois au cours des dernières 24 heures – vérifiez l’alimentation ou le stockage",
            "other": "Home Assistant a redémarré de façon inattendue {n} fois au cours des dernières 24 heures – vérifiez l’alimentation ou le stockage",
        },
        "restarts_unexpected_sd": {
            "one": "Home Assistant a redémarré de façon inattendue {n} fois au cours des dernières 24 heures – vérifiez l’alimentation ou la carte SD",
            "other": "Home Assistant a redémarré de façon inattendue {n} fois au cours des dernières 24 heures – vérifiez l’alimentation ou la carte SD",
        },
        "restarts_item": {
            "one": "Redémarré de façon inattendue {n} fois au cours des dernières 24 heures",
            "other": "Redémarré de façon inattendue {n} fois au cours des dernières 24 heures",
        },
        "legacy_removed": {
            "=1": "Votre ancien moniteur WatchFor a été remplacé par cette maison.",
            "one": "Votre {n} ancien moniteur WatchFor a été remplacé par cette maison.",
            "other": "Vos {n} anciens moniteurs WatchFor ont été remplacés par cette maison.",
        },
        "legacy_paused": {
            "=1": "Votre ancien moniteur WatchFor est en pause jusqu’à ce que cette maison ait une place.",
            "one": "Votre {n} ancien moniteur WatchFor est en pause jusqu’à ce que cette maison ait une place.",
            "other": "Vos {n} anciens moniteurs WatchFor sont en pause jusqu’à ce que cette maison ait une place.",
        },
        "entity": {"one": "{n} entité", "other": "{n} entités"},
        "device": {"one": "{n} appareil", "other": "{n} appareils"},
        "counted_integration": {
            "=1": "WatchFor compte donc son appareil comme hors ligne",
            "one": "WatchFor compte donc ses {n} appareils comme hors ligne",
            "other": "WatchFor compte donc ses {n} appareils comme hors ligne",
        },
        "counted_entry": {
            "=1": "WatchFor compte donc son appareil comme hors ligne",
            "one": "WatchFor compte donc ses {n} appareils comme hors ligne",
            "other": "WatchFor compte donc ses {n} appareils comme hors ligne",
        },
        "moved_devices": {
            "=1": "Si vous avez déplacé cet appareil vers une autre intégration",
            "one": "Si vous avez déplacé ces {n} appareils vers une autre intégration",
            "other": "Si vous avez déplacé ces {n} appareils vers une autre intégration",
        },
        "more_items": {
            "one": "+{n} autre",
            "other": "+{n} autres",
        },
        "battery_device": {
            "one": "{n} appareil sur batterie",
            "other": "{n} appareils sur batterie",
        },
        # 0.7.1, Assist: the status in words (never a bare zero).
        "say_all_up": {
            "=1": "le moniteur fonctionne",
            "one": "{n} moniteur fonctionne",
            "other": "les {n} moniteurs fonctionnent",
        },
        "say_down": {
            "one": "{n} moniteur en panne",
            "other": "{n} moniteurs en panne",
        },
        "say_slow": {
            "one": "{n} moniteur lent",
            "other": "{n} moniteurs lents",
        },
        "say_incidents": {
            "one": "{n} incident ouvert",
            "other": "{n} incidents ouverts",
        },
        "say_watches_failing": {
            "one": "{n} surveillance Home Assistant demande de l'attention",
            "other": "{n} surveillances Home Assistant demandent de l'attention",
        },
        "kind_leak": {"one": "{n} capteur de fuite", "other": "{n} capteurs de fuite"},
        "kind_smoke": {
            "one": "{n} détecteur de fumée, gaz ou CO",
            "other": "{n} détecteurs de fumée, gaz ou CO",
        },
        "kind_doors": {
            "one": "{n} capteur de porte/fenêtre",
            "other": "{n} capteurs de porte/fenêtre",
        },
        "kind_garage": {"one": "{n} porte de garage", "other": "{n} portes de garage"},
        "checks_problem": {
            "one": "{n} vérification signale un problème",
            "other": "{n} vérifications signalent un problème",
        },
        "day": {"one": "{n} jour", "other": "{n} jours"},
    },
    "pl": {
        "restarts_unexpected": {
            "one": "Home Assistant w ciągu ostatnich 24 godzin nieoczekiwanie uruchomił się ponownie {n} raz – sprawdź zasilanie lub pamięć masową",
            "few": "Home Assistant w ciągu ostatnich 24 godzin nieoczekiwanie uruchomił się ponownie {n} razy – sprawdź zasilanie lub pamięć masową",
            "many": "Home Assistant w ciągu ostatnich 24 godzin nieoczekiwanie uruchomił się ponownie {n} razy – sprawdź zasilanie lub pamięć masową",
        },
        "restarts_unexpected_sd": {
            "one": "Home Assistant w ciągu ostatnich 24 godzin nieoczekiwanie uruchomił się ponownie {n} raz – sprawdź zasilanie lub kartę SD",
            "few": "Home Assistant w ciągu ostatnich 24 godzin nieoczekiwanie uruchomił się ponownie {n} razy – sprawdź zasilanie lub kartę SD",
            "many": "Home Assistant w ciągu ostatnich 24 godzin nieoczekiwanie uruchomił się ponownie {n} razy – sprawdź zasilanie lub kartę SD",
        },
        "restarts_item": {
            "one": "W ciągu ostatnich 24 godzin nieoczekiwanie uruchomiony ponownie {n} raz",
            "few": "W ciągu ostatnich 24 godzin nieoczekiwanie uruchomiony ponownie {n} razy",
            "many": "W ciągu ostatnich 24 godzin nieoczekiwanie uruchomiony ponownie {n} razy",
        },
        "legacy_removed": {
            "=1": "Twój stary monitor WatchFor został zastąpiony przez ten dom.",
            "one": "Twój {n} stary monitor WatchFor został zastąpiony przez ten dom.",
            "few": "Twoje {n} stare monitory WatchFor zostały zastąpione przez ten dom.",
            "many": "Twoich {n} starych monitorów WatchFor zostało zastąpionych przez ten dom.",
        },
        "legacy_paused": {
            "=1": "Twój stary monitor WatchFor jest wstrzymany, dopóki ten dom nie dostanie miejsca.",
            "one": "Twój {n} stary monitor WatchFor jest wstrzymany, dopóki ten dom nie dostanie miejsca.",
            "few": "Twoje {n} stare monitory WatchFor są wstrzymane, dopóki ten dom nie dostanie miejsca.",
            "many": "Twoich {n} starych monitorów WatchFor jest wstrzymanych, dopóki ten dom nie dostanie miejsca.",
        },
        "entity": {"one": "{n} encję", "few": "{n} encje", "many": "{n} encji"},
        "device": {
            "one": "{n} urządzenie",
            "few": "{n} urządzenia",
            "many": "{n} urządzeń",
        },
        "counted_integration": {
            "=1": "WatchFor liczy jej urządzenie jako offline",
            "one": "WatchFor liczy jej {n} urządzenie jako offline",
            "few": "WatchFor liczy jej {n} urządzenia jako offline",
            "many": "WatchFor liczy jej {n} urządzeń jako offline",
        },
        "counted_entry": {
            "=1": "WatchFor liczy jego urządzenie jako offline",
            "one": "WatchFor liczy jego {n} urządzenie jako offline",
            "few": "WatchFor liczy jego {n} urządzenia jako offline",
            "many": "WatchFor liczy jego {n} urządzeń jako offline",
        },
        "moved_devices": {
            "=1": "Jeśli to urządzenie zostało przeniesione do innej integracji",
            "one": "Jeśli {n} urządzenie zostało przeniesione do innej integracji",
            "few": "Jeśli te {n} urządzenia zostały przeniesione do innej integracji",
            "many": "Jeśli tych {n} urządzeń zostało przeniesionych do innej integracji",
        },
        "more_items": {
            "one": "+{n} więcej",
            "few": "+{n} więcej",
            "many": "+{n} więcej",
        },
        "battery_device": {
            "one": "{n} urządzenie na baterie",
            "few": "{n} urządzenia na baterie",
            "many": "{n} urządzeń na baterie",
        },
        # 0.7.1, Assist: the status in words (never a bare zero).
        "say_all_up": {
            "=1": "monitor działa",
            "one": "wszystkie {n} monitory działają",
            "few": "wszystkie {n} monitory działają",
            "many": "wszystkie {n} monitorów działa",
        },
        "say_down": {
            "one": "{n} monitor nie działa",
            "few": "{n} monitory nie działają",
            "many": "{n} monitorów nie działa",
        },
        "say_slow": {
            "one": "{n} monitor wolny",
            "few": "{n} monitory wolne",
            "many": "{n} monitorów wolnych",
        },
        "say_incidents": {
            "one": "{n} otwarty incydent",
            "few": "{n} otwarte incydenty",
            "many": "{n} otwartych incydentów",
        },
        "say_watches_failing": {
            "one": "{n} obserwacja Home Assistant wymaga uwagi",
            "few": "{n} obserwacje Home Assistant wymagają uwagi",
            "many": "{n} obserwacji Home Assistant wymaga uwagi",
        },
        "kind_leak": {
            "one": "{n} czujnik zalania",
            "few": "{n} czujniki zalania",
            "many": "{n} czujników zalania",
        },
        "kind_smoke": {
            "one": "{n} czujnik dymu, gazu lub CO",
            "few": "{n} czujniki dymu, gazu lub CO",
            "many": "{n} czujników dymu, gazu lub CO",
        },
        "kind_doors": {
            "one": "{n} czujnik drzwi/okna",
            "few": "{n} czujniki drzwi/okien",
            "many": "{n} czujników drzwi/okien",
        },
        "kind_garage": {
            "one": "{n} brama garażowa",
            "few": "{n} bramy garażowe",
            "many": "{n} bram garażowych",
        },
        "checks_problem": {
            "one": "{n} sprawdzenie zgłasza problem",
            "few": "{n} sprawdzenia zgłaszają problem",
            "many": "{n} sprawdzeń zgłasza problem",
        },
        "day": {"one": "{n} dzień", "few": "{n} dni", "many": "{n} dni"},
    },
    "es": {
        "restarts_unexpected": {
            "one": "Home Assistant se reinició inesperadamente {n} vez en las últimas 24 horas: revisa la alimentación o el almacenamiento",
            "other": "Home Assistant se reinició inesperadamente {n} veces en las últimas 24 horas: revisa la alimentación o el almacenamiento",
        },
        "restarts_unexpected_sd": {
            "one": "Home Assistant se reinició inesperadamente {n} vez en las últimas 24 horas: revisa la alimentación o la tarjeta SD",
            "other": "Home Assistant se reinició inesperadamente {n} veces en las últimas 24 horas: revisa la alimentación o la tarjeta SD",
        },
        "restarts_item": {
            "one": "Reiniciado inesperadamente {n} vez en las últimas 24 horas",
            "other": "Reiniciado inesperadamente {n} veces en las últimas 24 horas",
        },
        "legacy_removed": {
            "=1": "Esta casa ha sustituido a tu monitor antiguo de WatchFor.",
            "one": "Esta casa ha sustituido a tu {n} monitor antiguo de WatchFor.",
            "other": "Esta casa ha sustituido a tus {n} monitores antiguos de WatchFor.",
        },
        "legacy_paused": {
            "=1": "Tu monitor antiguo de WatchFor está en pausa hasta que esta casa tenga un hueco.",
            "one": "Tu {n} monitor antiguo de WatchFor está en pausa hasta que esta casa tenga un hueco.",
            "other": "Tus {n} monitores antiguos de WatchFor están en pausa hasta que esta casa tenga un hueco.",
        },
        "entity": {"one": "{n} entidad", "other": "{n} entidades"},
        "device": {"one": "{n} dispositivo", "other": "{n} dispositivos"},
        "counted_integration": {
            "=1": "WatchFor cuenta su dispositivo como desconectado",
            "one": "WatchFor cuenta su {n} dispositivo como desconectado",
            "other": "WatchFor cuenta sus {n} dispositivos como desconectados",
        },
        "counted_entry": {
            "=1": "WatchFor cuenta su dispositivo como desconectado",
            "one": "WatchFor cuenta su {n} dispositivo como desconectado",
            "other": "WatchFor cuenta sus {n} dispositivos como desconectados",
        },
        "moved_devices": {
            "=1": "Si has movido este dispositivo a otra integración",
            "one": "Si has movido este {n} dispositivo a otra integración",
            "other": "Si has movido estos {n} dispositivos a otra integración",
        },
        "more_items": {
            "one": "+{n} más",
            "other": "+{n} más",
        },
        "battery_device": {
            "one": "{n} dispositivo con batería",
            "other": "{n} dispositivos con batería",
        },
        # 0.7.1, Assist: the status in words (never a bare zero).
        "say_all_up": {
            "=1": "el monitor funciona",
            "one": "{n} monitor funciona",
            "other": "los {n} monitores funcionan",
        },
        "say_down": {
            "one": "{n} monitor caído",
            "other": "{n} monitores caídos",
        },
        "say_slow": {
            "one": "{n} monitor lento",
            "other": "{n} monitores lentos",
        },
        "say_incidents": {
            "one": "{n} incidente abierto",
            "other": "{n} incidentes abiertos",
        },
        "say_watches_failing": {
            "one": "{n} vigilancia de Home Assistant necesita atención",
            "other": "{n} vigilancias de Home Assistant necesitan atención",
        },
        "kind_leak": {"one": "{n} sensor de fuga", "other": "{n} sensores de fuga"},
        "kind_smoke": {
            "one": "{n} detector de humo, gas o CO",
            "other": "{n} detectores de humo, gas o CO",
        },
        "kind_doors": {
            "one": "{n} sensor de puerta/ventana",
            "other": "{n} sensores de puerta/ventana",
        },
        "kind_garage": {
            "one": "{n} puerta de garaje",
            "other": "{n} puertas de garaje",
        },
        "checks_problem": {
            "one": "{n} comprobación indica un problema",
            "other": "{n} comprobaciones indican un problema",
        },
        "day": {"one": "{n} día", "other": "{n} días"},
    },
    "pt": {
        "restarts_unexpected": {
            "one": "O Home Assistant reiniciou inesperadamente {n} vez nas últimas 24 horas – verifique a alimentação ou o armazenamento",
            "other": "O Home Assistant reiniciou inesperadamente {n} vezes nas últimas 24 horas – verifique a alimentação ou o armazenamento",
        },
        "restarts_unexpected_sd": {
            "one": "O Home Assistant reiniciou inesperadamente {n} vez nas últimas 24 horas – verifique a alimentação ou o cartão SD",
            "other": "O Home Assistant reiniciou inesperadamente {n} vezes nas últimas 24 horas – verifique a alimentação ou o cartão SD",
        },
        "restarts_item": {
            "one": "Reiniciou inesperadamente {n} vez nas últimas 24 horas",
            "other": "Reiniciou inesperadamente {n} vezes nas últimas 24 horas",
        },
        "legacy_removed": {
            "=1": "O seu monitor antigo do WatchFor foi substituído por esta casa.",
            "one": "O seu {n} monitor antigo do WatchFor foi substituído por esta casa.",
            "other": "Os seus {n} monitores antigos do WatchFor foram substituídos por esta casa.",
        },
        "legacy_paused": {
            "=1": "O seu monitor antigo do WatchFor está em pausa até esta casa ter um lugar.",
            "one": "O seu {n} monitor antigo do WatchFor está em pausa até esta casa ter um lugar.",
            "other": "Os seus {n} monitores antigos do WatchFor estão em pausa até esta casa ter um lugar.",
        },
        "entity": {"one": "{n} entidade", "other": "{n} entidades"},
        "device": {"one": "{n} dispositivo", "other": "{n} dispositivos"},
        "counted_integration": {
            "=1": "o WatchFor conta o seu dispositivo como offline",
            "one": "o WatchFor conta o seu {n} dispositivo como offline",
            "other": "o WatchFor conta os seus {n} dispositivos como offline",
        },
        "counted_entry": {
            "=1": "o WatchFor conta o seu dispositivo como offline",
            "one": "o WatchFor conta o seu {n} dispositivo como offline",
            "other": "o WatchFor conta os seus {n} dispositivos como offline",
        },
        "moved_devices": {
            "=1": "Se moveu este dispositivo para outra integração",
            "one": "Se moveu este {n} dispositivo para outra integração",
            "other": "Se moveu estes {n} dispositivos para outra integração",
        },
        "more_items": {
            "one": "+{n} mais",
            "other": "+{n} mais",
        },
        "battery_device": {
            "one": "{n} dispositivo a bateria",
            "other": "{n} dispositivos a bateria",
        },
        # 0.7.1, Assist: the status in words (never a bare zero).
        "say_all_up": {
            "=1": "o monitor funciona",
            "one": "{n} monitor funciona",
            "other": "os {n} monitores funcionam",
        },
        "say_down": {
            "one": "{n} monitor em baixo",
            "other": "{n} monitores em baixo",
        },
        "say_slow": {
            "one": "{n} monitor lento",
            "other": "{n} monitores lentos",
        },
        "say_incidents": {
            "one": "{n} incidente aberto",
            "other": "{n} incidentes abertos",
        },
        "say_watches_failing": {
            "one": "{n} monitorização do Home Assistant precisa de atenção",
            "other": "{n} monitorizações do Home Assistant precisam de atenção",
        },
        "kind_leak": {"one": "{n} sensor de fuga", "other": "{n} sensores de fuga"},
        "kind_smoke": {
            "one": "{n} detetor de fumo, gás ou CO",
            "other": "{n} detetores de fumo, gás ou CO",
        },
        "kind_doors": {
            "one": "{n} sensor de porta/janela",
            "other": "{n} sensores de porta/janela",
        },
        "kind_garage": {
            "one": "{n} portão de garagem",
            "other": "{n} portões de garagem",
        },
        "checks_problem": {
            "one": "{n} verificação indica um problema",
            "other": "{n} verificações indicam um problema",
        },
        "day": {"one": "{n} dia", "other": "{n} dias"},
    },
    "pt-BR": {
        "restarts_unexpected": {
            "one": "O Home Assistant reiniciou inesperadamente {n} vez nas últimas 24 horas – verifique a alimentação ou o armazenamento",
            "other": "O Home Assistant reiniciou inesperadamente {n} vezes nas últimas 24 horas – verifique a alimentação ou o armazenamento",
        },
        "restarts_unexpected_sd": {
            "one": "O Home Assistant reiniciou inesperadamente {n} vez nas últimas 24 horas – verifique a alimentação ou o cartão SD",
            "other": "O Home Assistant reiniciou inesperadamente {n} vezes nas últimas 24 horas – verifique a alimentação ou o cartão SD",
        },
        "restarts_item": {
            "one": "Reiniciou inesperadamente {n} vez nas últimas 24 horas",
            "other": "Reiniciou inesperadamente {n} vezes nas últimas 24 horas",
        },
        "legacy_removed": {
            "=1": "Seu monitor antigo do WatchFor foi substituído por esta casa.",
            "one": "Seu {n} monitor antigo do WatchFor foi substituído por esta casa.",
            "other": "Seus {n} monitores antigos do WatchFor foram substituídos por esta casa.",
        },
        "legacy_paused": {
            "=1": "Seu monitor antigo do WatchFor está pausado até esta casa ganhar uma vaga.",
            "one": "Seu {n} monitor antigo do WatchFor está pausado até esta casa ganhar uma vaga.",
            "other": "Seus {n} monitores antigos do WatchFor estão pausados até esta casa ganhar uma vaga.",
        },
        "entity": {"one": "{n}", "other": "{n}"},
        "device": {"one": "{n} dispositivo", "other": "{n} dispositivos"},
        "counted_integration": {
            "=1": "o WatchFor conta o dispositivo dela como offline",
            "one": "o WatchFor conta os {n} dispositivos dela como offline",
            "other": "o WatchFor conta os {n} dispositivos dela como offline",
        },
        "counted_entry": {
            "=1": "o WatchFor conta o dispositivo dele como offline",
            "one": "o WatchFor conta os {n} dispositivos dele como offline",
            "other": "o WatchFor conta os {n} dispositivos dele como offline",
        },
        "moved_devices": {
            "=1": "Se você moveu esse dispositivo para outra integração",
            "one": "Se você moveu esses {n} dispositivos para outra integração",
            "other": "Se você moveu esses {n} dispositivos para outra integração",
        },
        "more_items": {
            "one": "+{n} mais",
            "other": "+{n} mais",
        },
        "battery_device": {
            "one": "dispositivos com bateria: {n}",
            "other": "dispositivos com bateria: {n}",
        },
        # 0.7.1, Assist: the status in words (never a bare zero).
        "say_all_up": {
            "=1": "o monitor está funcionando",
            "one": "{n} monitor está funcionando",
            "other": "os {n} monitores estão funcionando",
        },
        "say_down": {
            "one": "{n} monitor fora do ar",
            "other": "{n} monitores fora do ar",
        },
        "say_slow": {
            "one": "{n} monitor lento",
            "other": "{n} monitores lentos",
        },
        "say_incidents": {
            "one": "{n} incidente aberto",
            "other": "{n} incidentes abertos",
        },
        "say_watches_failing": {
            "one": "{n} verificação do Home Assistant precisa de atenção",
            "other": "{n} verificações do Home Assistant precisam de atenção",
        },
        "kind_leak": {
            "one": "{n} sensor de vazamento",
            "other": "{n} sensores de vazamento",
        },
        "kind_smoke": {
            "one": "{n} detector de fumaça, gás ou CO",
            "other": "{n} detectores de fumaça, gás ou CO",
        },
        "kind_doors": {
            "one": "{n} sensor de porta/janela",
            "other": "{n} sensores de porta/janela",
        },
        "kind_garage": {
            "one": "{n} portão de garagem",
            "other": "{n} portões de garagem",
        },
        "checks_problem": {
            "one": "{n} verificação indica um problema",
            "other": "{n} verificações indicam um problema",
        },
        "day": {"one": "{n} dia", "other": "{n} dias"},
    },
}


def plural_category(lang: str, n: int) -> str:
    """CLDR plural category of a whole number, as Home Assistant's frontend uses.

    one/other (en, de, nl, es, pt); 0 and 1 are "one" (fr, pt-BR); Lithuanian
    one/few/other; Polish one/few/many.
    """
    if lang in ("fr", "pt-BR"):
        return "one" if n in (0, 1) else "other"
    last, last_two = n % 10, n % 100
    if lang == "lt":
        if last == 1 and last_two != 11:
            return "one"
        return "few" if last >= 2 and not 12 <= last_two <= 19 else "other"
    if lang == "pl":
        if n == 1:
            return "one"
        return "few" if 2 <= last <= 4 and not 12 <= last_two <= 14 else "many"
    return "one" if n == 1 else "other"


def plural(lang: str, key: str, n: int) -> str:
    """'1 entity' / '3 entities', in the language's plural forms."""
    if lang not in _PLURALS:
        lang = "en"
    forms = _PLURALS[lang][key]
    # "=1": exactly one, worded without the number ("its device"), as ICU's
    # =1; the categories cover the rest (Lithuanian "one" is also 21, 31 …).
    form = forms.get(f"={n}") or forms.get(plural_category(lang, n)) or forms["other"]
    return form.format(n=n)


# 0.7.1 QA: what a hold after a restart waits for, as the card names it
# ("9 of 12 devices back"; restart-i18n.ts): by the count of all of them (in
# French by how many are back). A missing form falls back to "other".
_BACK_NOUNS: Final[dict[str, dict[str, dict[str, str]]]] = {
    "en": {
        "devices": {"one": "device", "other": "devices"},
        "sensors": {"one": "sensor", "other": "sensors"},
    },
    "lt": {
        "devices": {"one": "prietaiso", "other": "prietaisų"},
        "sensors": {"one": "jutiklio", "other": "jutiklių"},
    },
    "de": {
        "devices": {"one": "Gerät", "other": "Geräten"},
        "sensors": {"one": "Sensor", "other": "Sensoren"},
    },
    "nl": {
        "devices": {"one": "apparaat", "other": "apparaten"},
        "sensors": {"one": "sensor", "other": "sensoren"},
    },
    "fr": {
        "devices": {"one": "appareil", "other": "appareils"},
        "sensors": {"one": "capteur", "other": "capteurs"},
    },
    "pl": {
        "devices": {"one": "urządzenia", "other": "urządzeń"},
        "sensors": {"one": "czujnika", "other": "czujników"},
    },
    "es": {
        "devices": {"one": "dispositivo", "other": "dispositivos"},
        "sensors": {"one": "sensor", "other": "sensores"},
    },
    "pt": {
        "devices": {"one": "dispositivo", "other": "dispositivos"},
        "sensors": {"one": "sensor", "other": "sensores"},
    },
    "pt-BR": {
        "devices": {"one": "dispositivo", "other": "dispositivos"},
        "sensors": {"one": "sensor", "other": "sensores"},
    },
}


def checking_back(lang: str, back: tuple[int, int] | None, unit: str) -> str:
    """A hold after a restart in the card's words: "Checking after restart · 9 of 12 devices back".

    ``back`` is (back, of); without a count, or with nothing to wait for,
    just "Checking after restart" (never "0 of 0").
    """
    if back is None or back[1] <= 0:
        return text(lang, "checking_restart")
    total = back[1]
    count = max(0, min(back[0], total))
    if lang not in _BACK_NOUNS:
        lang = "en"
    forms = _BACK_NOUNS[lang]["sensors" if unit == "sensors" else "devices"]
    category = plural_category(lang, count if lang == "fr" else total)
    noun = forms.get(category) or forms["other"]
    return text(lang, "checking_back", back=count, total=total, noun=noun)


RUN_FAILED_RULE: Final = "Run Failed"


def incident_title(
    lang: str, incident: Incident, *, monitor: bool = True, rule: str | None = None
) -> str:
    """'<monitor>: <what>', with WatchFor's cron wording made human.

    A heartbeat created by Home Assistant fails through ``/fail`` with the
    reason in the ping body; WatchFor calls that rule "Run Failed", which
    reads like a broken cron job. Home Assistant says "Problem reported".
    """
    # 0.7 QA: a home's check as Home Assistant names it now (``rule``), never
    # WatchFor's rule name in the language of the day it was made.
    what = rule or incident.rule_name or incident.message or "Incident"
    if not rule and incident.rule_name == RUN_FAILED_RULE:
        what = text(lang, "rule_run_failed")
    if incident.monitor_name and monitor:
        return f"{incident.monitor_name}: {what}"
    return what


def kind_name(lang: str, device_class: str | None) -> str | None:
    """Return a human name for a device class, if we have one."""
    if device_class is None:
        return None
    return _KIND_NAMES.get(lang, _KIND_NAMES["en"]).get(device_class)


def format_time(value: datetime | None, now: datetime | None = None) -> str:
    """Format a timestamp in local time: ``14:02`` today, else ``Dec 9 14:02``."""
    if value is None:
        return "?"
    local = dt_util.as_local(value)
    today = dt_util.as_local(now or dt_util.utcnow()).date()
    if local.date() == today:
        return local.strftime("%H:%M")
    return local.strftime("%Y-%m-%d %H:%M")


# A watch's problem summary: its sensors, then "+N more" past this length.
SUMMARY_BUDGET: Final = 160


def join_problems(lang: str, items: list[str], budget: int = SUMMARY_BUDGET) -> str:
    """'Bathroom leak sensor: wet · Kitchen leak sensor: wet · +2 more'.

    As many as fit in ``budget`` characters (always the first one).
    """
    shown: list[str] = []
    used = 0
    for item in items:
        width = len(item) + (3 if shown else 0)
        if shown and used + width > budget:
            break
        shown.append(item)
        used += width
    if rest := len(items) - len(shown):
        shown.append(plural(lang, "more_items", rest))
    return " · ".join(shown)


def lower_state(label: str) -> str:
    """A state as a word in a sentence: "Wet" → "wet"; "UV", "OK" stay."""
    if label[:2].isupper():
        return label
    return label[:1].lower() + label[1:]


def join_items(lang: str, items: list[str], limit: int = MAX_LISTED) -> str:
    """Join up to ``limit`` items and say how many more there are."""
    shown = items[:limit]
    result = ", ".join(shown)
    if len(items) > limit:
        result = f"{result} {text(lang, 'and_more', count=len(items) - limit)}"
    return result


def format_number(value: float) -> str:
    """Format a threshold without a trailing ``.0``."""
    return str(int(value)) if float(value).is_integer() else f"{value:g}"


def describe_target(
    hass: HomeAssistant,
    lang: str,
    target: Mapping[str, Any],
    entity_ids: Iterable[str],
    *,
    integration: str | None = None,
) -> str:
    """Describe who is watched: one entity by name, else 'any of N … in Garage'."""
    ids = sorted(entity_ids)
    if len(ids) == 1:
        return text(lang, "who_single", name=entity_name(hass, ids[0]))
    where = _where(hass, lang, target, integration)
    if not ids:
        return text(lang, "who_nothing")
    classes = {_device_class(hass, entity_id) for entity_id in ids}
    if len(classes) == 1 and (kind := kind_name(lang, classes.pop())):
        return text(lang, "who_any_kind", kind=kind, where=where)
    return text(lang, "who_any", count=len(ids), where=where)


def describe_none_of(
    hass: HomeAssistant,
    lang: str,
    target: Mapping[str, Any],
    count: int,
    *,
    integration: str | None = None,
) -> str:
    """'none of the 3 entities in Garage': the subject of a daily deadline.

    Any one of them changing (or running) by the deadline is enough, so the
    alert means none of them did.
    """
    return text(
        lang, "who_none", count=count, where=_where(hass, lang, target, integration)
    )


def _where(
    hass: HomeAssistant,
    lang: str,
    target: Mapping[str, Any],
    integration: str | None,
) -> str:
    places = _place_names(hass, target)
    if integration:
        places.append(integration)
    return text(lang, "who_any_where", places=", ".join(places)) if places else ""


def _place_names(hass: HomeAssistant, target: Mapping[str, Any]) -> list[str]:
    names: list[str] = []
    areas = ar.async_get(hass)
    floors = fr.async_get(hass)
    labels = lr.async_get(hass)
    devices = dr.async_get(hass)
    for area_id in _as_list(target.get("area_id")):
        if area := areas.async_get_area(area_id):
            names.append(area.name)
    for floor_id in _as_list(target.get("floor_id")):
        if floor := floors.async_get_floor(floor_id):
            names.append(floor.name)
    for label_id in _as_list(target.get("label_id")):
        if label := labels.async_get_label(label_id):
            names.append(label.name)
    for device_id in _as_list(target.get("device_id")):
        if device := devices.async_get(device_id):
            names.append(device.name_by_user or device.name or device_id)
    return names


def _as_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return [value]
    return [str(item) for item in value]


def _device_class(hass: HomeAssistant, entity_id: str) -> str | None:
    if state := hass.states.get(entity_id):
        value = state.attributes.get("device_class")
        return str(value) if value else None
    if entry := er.async_get(hass).async_get(entity_id):
        return entry.device_class or entry.original_device_class
    return None


def state_label(hass: HomeAssistant, state: State) -> str:
    """Return the state as people see it in the UI (e.g. "Wet" for a leak)."""
    return translate_state(hass, reading_of(hass, state))


def reading_of(hass: HomeAssistant, state: State) -> dict[str, str]:
    """A state with what translates it (0.7.1): kept with a held alarm, worded later.

    The word is made when it is shown, in Home Assistant's language then (a
    language switch never leaves an old-language word behind).
    """
    entry = er.async_get(hass).async_get(state.entity_id)
    device_class = state.attributes.get("device_class")
    return {
        "kind": "state",
        "state": state.state,
        "domain": state.domain,
        "platform": (entry.platform if entry else None) or "",
        "translation_key": (entry.translation_key if entry else None) or "",
        "device_class": str(device_class) if device_class else "",
    }


def translate_state(hass: HomeAssistant, reading: Mapping[str, str]) -> str:
    """A kept state in Home Assistant's language now ("Wet"; raw when not loaded)."""
    state = reading.get("state", "")
    try:
        return async_translate_state(
            hass,
            state,
            reading.get("domain", ""),
            reading.get("platform") or None,
            reading.get("translation_key") or None,
            reading.get("device_class") or None,
        )
    except Exception:  # noqa: BLE001 - translations not loaded: raw state
        return state


# Binary sensors whose "on" Home Assistant words as a bare "Detected": we say what.
DETECTED_CLASSES: Final = frozenset({"smoke", "carbon_monoxide", "gas"})


def reading_word(hass: HomeAssistant, reading: Mapping[str, str]) -> str:
    """A held alarm's reading in a word, in Home Assistant's language now.

    "wet", "open", "-2 °C", "smoke detected" (smoke, CO and gas say what was
    detected); "" when nothing was kept (an alarm kept before 0.7.1).
    """
    state = reading.get("state", "")
    kind = reading.get("kind", "")
    if not state or not kind:
        return ""
    if kind == "number":
        unit = reading.get("unit", "")
        return f"{state} {unit}" if unit else state
    if kind != "state":
        return state
    device_class = reading.get("device_class", "")
    if (
        reading.get("domain") == "binary_sensor"
        and state == "on"
        and device_class in DETECTED_CLASSES
    ):
        return text(language(hass), f"detected_{device_class}")
    return lower_state(translate_state(hass, reading))


def value_label(hass: HomeAssistant, entity_ids: Iterable[str], value: str) -> str:
    """Translate a wanted state ("on") the way the UI shows it ("Wet")."""
    ids = list(entity_ids)
    if not ids:
        return value
    labels: list[str] = []
    for raw in [v.strip() for v in value.split(",") if v.strip()]:
        seen: set[str] = set()
        for entity_id in ids[:20]:
            state = hass.states.get(entity_id)
            if state is None:
                continue
            stored = normalize_state_value(state.domain, raw)
            fake = State(entity_id, stored, state.attributes)
            seen.add(state_label(hass, fake))
        label = seen.pop() if len(seen) == 1 else raw
        if label not in labels:
            labels.append(label)
    return ", ".join(labels) or value


def entity_name(hass: HomeAssistant, entity_id: str) -> str:
    """Return the friendly name a person knows the entity by."""
    if state := hass.states.get(entity_id):
        name = state.attributes.get("friendly_name")
        if name:
            return str(name)
    if entry := er.async_get(hass).async_get(entity_id):
        return entry.name or entry.original_name or entity_id
    return entity_id


# ------------------------------------------------------------- host (0.7)

# Host resources: the check, its items and its summaries (host.py).
_HOST_TEXTS: Final[dict[str, dict[str, str]]] = {
    "en": {
        "host_check_name": "Home Assistant host resources",
        "host_device": "Home Assistant host",
        "host_item_host_cpu": "CPU",
        "host_item_host_memory": "Memory",
        "host_item_host_disk": "Disk",
        "host_item_host_database": "Database",
        "host_paused": "Switched off in Home Assistant",
        "host_permission": "Home Assistant can't read CPU, memory and disk: access refused",
        "host_error": "Can't read CPU, memory and disk right now",
        "host_first": "Not read yet",
        "host_disk_full": "Disk {pct} full — over your {limit} limit ({free} free)",
        "host_disk_low": "Disk {pct} full — under your {min} free minimum ({free} free)",
        "host_db_big": "Database {size}, over {limit}",
        "host_cpu_high": "CPU at {pct} or more",
        "host_cpu_high_for": "CPU at {pct} or more for {time}",
        "host_mem_high": "Memory at {pct} or more",
        "host_mem_high_for": "Memory at {pct} or more for {time}",
        "host_ok": "CPU, memory and disk within limits",
        "host_ok_db": "CPU, memory, disk and database within limits",
    },
    "lt": {
        "host_check_name": "Home Assistant kompiuterio ištekliai",
        "host_device": "Home Assistant kompiuteris",
        "host_item_host_cpu": "Procesorius",
        "host_item_host_memory": "Atmintis",
        "host_item_host_disk": "Diskas",
        "host_item_host_database": "Duomenų bazė",
        "host_paused": "Išjungta Home Assistant",
        "host_permission": "Home Assistant negali nuskaityti procesoriaus, atminties ir disko: prieiga atmesta",
        "host_error": "Šiuo metu nepavyksta nuskaityti procesoriaus, atminties ir disko",
        "host_first": "Dar nenuskaityta",
        "host_disk_full": "Diskas užpildytas {pct} — viršija jūsų ribą {limit} (laisva {free})",
        "host_disk_low": "Diskas užpildytas {pct} — mažiau nei jūsų minimumas {min} laisvos vietos (laisva {free})",
        "host_db_big": "Duomenų bazė {size}, viršija {limit}",
        "host_cpu_high": "Procesorius {pct} ar daugiau",
        "host_cpu_high_for": "Procesorius {pct} ar daugiau jau {time}",
        "host_mem_high": "Atmintis {pct} ar daugiau",
        "host_mem_high_for": "Atmintis {pct} ar daugiau jau {time}",
        "host_ok": "Procesorius, atmintis ir diskas neviršija ribų",
        "host_ok_db": "Procesorius, atmintis, diskas ir duomenų bazė neviršija ribų",
    },
    "de": {
        "host_check_name": "Ressourcen des Home Assistant-Hosts",
        "host_device": "Home Assistant-Host",
        "host_item_host_cpu": "CPU",
        "host_item_host_memory": "Arbeitsspeicher",
        "host_item_host_disk": "Datenträger",
        "host_item_host_database": "Datenbank",
        "host_paused": "In Home Assistant ausgeschaltet",
        "host_permission": "Home Assistant kann CPU, Arbeitsspeicher und Datenträger nicht lesen: Zugriff verweigert",
        "host_error": "CPU, Arbeitsspeicher und Datenträger gerade nicht lesbar",
        "host_first": "Noch nicht gelesen",
        "host_disk_full": "Datenträger zu {pct} voll — über deiner Grenze von {limit} ({free} frei)",
        "host_disk_low": "Datenträger zu {pct} voll — unter deinem Minimum von {min} frei ({free} frei)",
        "host_db_big": "Datenbank {size}, über {limit}",
        "host_cpu_high": "CPU bei {pct} oder mehr",
        "host_cpu_high_for": "CPU seit {time} bei {pct} oder mehr",
        "host_mem_high": "Arbeitsspeicher bei {pct} oder mehr",
        "host_mem_high_for": "Arbeitsspeicher seit {time} bei {pct} oder mehr",
        "host_ok": "CPU, Arbeitsspeicher und Datenträger im Rahmen",
        "host_ok_db": "CPU, Arbeitsspeicher, Datenträger und Datenbank im Rahmen",
    },
    "nl": {
        "host_check_name": "Bronnen van de Home Assistant-host",
        "host_device": "Home Assistant-host",
        "host_item_host_cpu": "CPU",
        "host_item_host_memory": "Geheugen",
        "host_item_host_disk": "Schijf",
        "host_item_host_database": "Database",
        "host_paused": "Uitgezet in Home Assistant",
        "host_permission": "Home Assistant kan CPU, geheugen en schijf niet lezen: toegang geweigerd",
        "host_error": "CPU, geheugen en schijf zijn nu niet te lezen",
        "host_first": "Nog niet gelezen",
        "host_disk_full": "Schijf {pct} vol — boven je grens van {limit} ({free} vrij)",
        "host_disk_low": "Schijf {pct} vol — onder je minimum van {min} vrij ({free} vrij)",
        "host_db_big": "Database {size}, boven {limit}",
        "host_cpu_high": "CPU op {pct} of meer",
        "host_cpu_high_for": "CPU al {time} op {pct} of meer",
        "host_mem_high": "Geheugen op {pct} of meer",
        "host_mem_high_for": "Geheugen al {time} op {pct} of meer",
        "host_ok": "CPU, geheugen en schijf binnen de grenzen",
        "host_ok_db": "CPU, geheugen, schijf en database binnen de grenzen",
    },
    "fr": {
        "host_check_name": "Ressources de l'hôte Home Assistant",
        "host_device": "Hôte Home Assistant",
        "host_item_host_cpu": "Processeur",
        "host_item_host_memory": "Mémoire",
        "host_item_host_disk": "Disque",
        "host_item_host_database": "Base de données",
        "host_paused": "Désactivé dans Home Assistant",
        "host_permission": "Home Assistant ne peut pas lire le processeur, la mémoire et le disque : accès refusé",
        "host_error": "Impossible de lire le processeur, la mémoire et le disque pour le moment",
        "host_first": "Pas encore lu",
        "host_disk_full": "Disque plein à {pct} — au-delà de votre limite de {limit} ({free} libres)",
        "host_disk_low": "Disque plein à {pct} — sous votre minimum de {min} libres ({free} libres)",
        "host_db_big": "Base de données {size}, au-delà de {limit}",
        "host_cpu_high": "Processeur à {pct} ou plus",
        "host_cpu_high_for": "Processeur à {pct} ou plus depuis {time}",
        "host_mem_high": "Mémoire à {pct} ou plus",
        "host_mem_high_for": "Mémoire à {pct} ou plus depuis {time}",
        "host_ok": "Processeur, mémoire et disque dans les limites",
        "host_ok_db": "Processeur, mémoire, disque et base de données dans les limites",
    },
    "pl": {
        "host_check_name": "Zasoby hosta Home Assistant",
        "host_device": "Host Home Assistant",
        "host_item_host_cpu": "Procesor",
        "host_item_host_memory": "Pamięć",
        "host_item_host_disk": "Dysk",
        "host_item_host_database": "Baza danych",
        "host_paused": "Wyłączone w Home Assistant",
        "host_permission": "Home Assistant nie może odczytać procesora, pamięci i dysku: odmowa dostępu",
        "host_error": "Nie można teraz odczytać procesora, pamięci i dysku",
        "host_first": "Jeszcze nie odczytano",
        "host_disk_full": "Dysk zajęty w {pct} — ponad Twój limit {limit} (wolne {free})",
        "host_disk_low": "Dysk zajęty w {pct} — poniżej Twojego minimum {min} wolnego miejsca (wolne {free})",
        "host_db_big": "Baza danych {size}, ponad {limit}",
        "host_cpu_high": "Procesor na {pct} lub więcej",
        "host_cpu_high_for": "Procesor na {pct} lub więcej od {time}",
        "host_mem_high": "Pamięć na {pct} lub więcej",
        "host_mem_high_for": "Pamięć na {pct} lub więcej od {time}",
        "host_ok": "Procesor, pamięć i dysk w granicach",
        "host_ok_db": "Procesor, pamięć, dysk i baza danych w granicach",
    },
    "es": {
        "host_check_name": "Recursos del host de Home Assistant",
        "host_device": "Host de Home Assistant",
        "host_item_host_cpu": "CPU",
        "host_item_host_memory": "Memoria",
        "host_item_host_disk": "Disco",
        "host_item_host_database": "Base de datos",
        "host_paused": "Desactivado en Home Assistant",
        "host_permission": "Home Assistant no puede leer CPU, memoria y disco: acceso denegado",
        "host_error": "No se pueden leer CPU, memoria y disco ahora",
        "host_first": "Aún sin leer",
        "host_disk_full": "Disco al {pct} — por encima de tu límite del {limit} ({free} libres)",
        "host_disk_low": "Disco al {pct} — por debajo de tu mínimo de {min} libres ({free} libres)",
        "host_db_big": "Base de datos de {size}, por encima de {limit}",
        "host_cpu_high": "CPU al {pct} o más",
        "host_cpu_high_for": "CPU al {pct} o más durante {time}",
        "host_mem_high": "Memoria al {pct} o más",
        "host_mem_high_for": "Memoria al {pct} o más durante {time}",
        "host_ok": "CPU, memoria y disco dentro de los límites",
        "host_ok_db": "CPU, memoria, disco y base de datos dentro de los límites",
    },
    "pt": {
        "host_check_name": "Recursos do anfitrião do Home Assistant",
        "host_device": "Anfitrião do Home Assistant",
        "host_item_host_cpu": "CPU",
        "host_item_host_memory": "Memória",
        "host_item_host_disk": "Disco",
        "host_item_host_database": "Base de dados",
        "host_paused": "Desligado no Home Assistant",
        "host_permission": "O Home Assistant não consegue ler CPU, memória e disco: acesso recusado",
        "host_error": "Não é possível ler CPU, memória e disco neste momento",
        "host_first": "Ainda não lido",
        "host_disk_full": "Disco a {pct} — acima do seu limite de {limit} ({free} livres)",
        "host_disk_low": "Disco a {pct} — abaixo do seu mínimo de {min} livres ({free} livres)",
        "host_db_big": "Base de dados com {size}, acima de {limit}",
        "host_cpu_high": "CPU a {pct} ou mais",
        "host_cpu_high_for": "CPU a {pct} ou mais há {time}",
        "host_mem_high": "Memória a {pct} ou mais",
        "host_mem_high_for": "Memória a {pct} ou mais há {time}",
        "host_ok": "CPU, memória e disco dentro dos limites",
        "host_ok_db": "CPU, memória, disco e base de dados dentro dos limites",
    },
    "pt-BR": {
        "host_check_name": "Recursos do host do Home Assistant",
        "host_device": "Host do Home Assistant",
        "host_item_host_cpu": "CPU",
        "host_item_host_memory": "Memória",
        "host_item_host_disk": "Disco",
        "host_item_host_database": "Banco de dados",
        "host_paused": "Desligado no Home Assistant",
        "host_permission": "O Home Assistant não consegue ler CPU, memória e disco: acesso negado",
        "host_error": "Não dá para ler CPU, memória e disco agora",
        "host_first": "Ainda não lido",
        "host_disk_full": "Disco em {pct} — acima do seu limite de {limit} ({free} livres)",
        "host_disk_low": "Disco em {pct} — abaixo do seu mínimo de {min} livres ({free} livres)",
        "host_db_big": "Banco de dados com {size}, acima de {limit}",
        "host_cpu_high": "CPU em {pct} ou mais",
        "host_cpu_high_for": "CPU em {pct} ou mais há {time}",
        "host_mem_high": "Memória em {pct} ou mais",
        "host_mem_high_for": "Memória em {pct} ou mais há {time}",
        "host_ok": "CPU, memória e disco dentro dos limites",
        "host_ok_db": "CPU, memória, disco e banco de dados dentro dos limites",
    },
}
for _lang, _texts in _HOST_TEXTS.items():
    _TEXTS[_lang].update(_texts)

# A decimal comma everywhere but English ("2,4 GB").
DECIMAL_COMMA: Final = frozenset({"lt", "de", "nl", "fr", "pl", "es", "pt", "pt-BR"})

# 0.7.2, System health: error-log spikes and apps (add-ons) that should run.
# Home Assistant 2026 calls add-ons "apps" (Settings › Apps), in its words.
_SYSTEM_TEXTS: Final[dict[str, dict[str, str]]] = {
    "en": {
        "errors_spike": "{name} logged {errors} in the last hour ({usual}) — check its logs",
        "errors_usual": "usually about {n}",
        "errors_usual_none": "usually none",
        "errors_hint": "Usually about {n} — check its logs, or choose Ignore if this is its new normal",
        "errors_hint_none": "Usually none — check its logs, or choose Ignore if this is its new normal",
        "errors_setup": "Integration setup",
        "addon_stopped": "The {name} app is stopped (it should start at boot) — start it in Settings › Apps",
        "addon_stopped_unnamed": "An app is stopped (it should start at boot) — start it in Settings › Apps",
        "addon_unnamed": "An app",
        "addon_state_stopped": "Stopped",
        "addon_state_error": "Stopped with an error",
        "addon_hint": "It should start at boot — start it in Settings › Apps",
    },
    "lt": {
        "errors_spike": "{name} per paskutinę valandą užregistravo {errors} ({usual}) – patikrinkite žurnalą",
        "errors_usual": "paprastai apie {n}",
        "errors_usual_none": "paprastai nė vienos",
        "errors_hint": "Paprastai apie {n} – patikrinkite žurnalą arba pasirinkite „Ignoruoti“, jei dabar tai įprasta",
        "errors_hint_none": "Paprastai nė vienos – patikrinkite žurnalą arba pasirinkite „Ignoruoti“, jei dabar tai įprasta",
        "errors_setup": "Integracijų paleidimas",
        "addon_stopped": "Programėlė „{name}“ sustabdyta (ji turėtų pasileisti kartu su sistema) – paleiskite ją skiltyje Nustatymai › Programėlės",
        "addon_stopped_unnamed": "Viena programėlė sustabdyta (ji turėtų pasileisti kartu su sistema) – paleiskite ją skiltyje Nustatymai › Programėlės",
        "addon_unnamed": "Programėlė",
        "addon_state_stopped": "Sustabdyta",
        "addon_state_error": "Sustojo dėl klaidos",
        "addon_hint": "Ji turėtų pasileisti kartu su sistema – paleiskite ją skiltyje Nustatymai › Programėlės",
    },
    "de": {
        "errors_spike": "{name} hat in der letzten Stunde {errors} protokolliert ({usual}) – prüfe die Protokolle",
        "errors_usual": "sonst etwa {n}",
        "errors_usual_none": "sonst keine",
        "errors_hint": "Sonst etwa {n} – prüfe die Protokolle oder wähle Ignorieren, wenn das jetzt normal ist",
        "errors_hint_none": "Sonst keine – prüfe die Protokolle oder wähle Ignorieren, wenn das jetzt normal ist",
        "errors_setup": "Einrichtung von Integrationen",
        "addon_stopped": "Die App {name} ist gestoppt (sie sollte beim Systemstart starten) – starte sie unter Einstellungen › Apps",
        "addon_stopped_unnamed": "Eine App ist gestoppt (sie sollte beim Systemstart starten) – starte sie unter Einstellungen › Apps",
        "addon_unnamed": "Eine App",
        "addon_state_stopped": "Gestoppt",
        "addon_state_error": "Mit Fehler gestoppt",
        "addon_hint": "Sollte beim Systemstart starten – starte sie unter Einstellungen › Apps",
    },
    "nl": {
        "errors_spike": "{name} registreerde het afgelopen uur {errors} ({usual}) – bekijk de logboeken",
        "errors_usual": "normaal ongeveer {n}",
        "errors_usual_none": "normaal geen",
        "errors_hint": "Normaal ongeveer {n} – bekijk de logboeken, of kies Negeren als dit nu normaal is",
        "errors_hint_none": "Normaal geen – bekijk de logboeken, of kies Negeren als dit nu normaal is",
        "errors_setup": "Integraties instellen",
        "addon_stopped": "De app {name} is gestopt (hij hoort bij het opstarten te starten) – start hem via Instellingen › Apps",
        "addon_stopped_unnamed": "Een app is gestopt (hij hoort bij het opstarten te starten) – start hem via Instellingen › Apps",
        "addon_unnamed": "Een app",
        "addon_state_stopped": "Gestopt",
        "addon_state_error": "Gestopt met een fout",
        "addon_hint": "Hoort bij het opstarten te starten – start hem via Instellingen › Apps",
    },
    "fr": {
        "errors_spike": "{name} a enregistré {errors} au cours de la dernière heure ({usual}) – consultez ses journaux",
        "errors_usual": "habituellement environ {n}",
        "errors_usual_none": "habituellement aucune",
        "errors_hint": "Habituellement environ {n} – consultez ses journaux, ou choisissez Ignorer si c’est désormais normal",
        "errors_hint_none": "Habituellement aucune – consultez ses journaux, ou choisissez Ignorer si c’est désormais normal",
        "errors_setup": "Configuration des intégrations",
        "addon_stopped": "L’application {name} est arrêtée (elle devrait démarrer avec le système) – démarrez-la dans Paramètres › Applications",
        "addon_stopped_unnamed": "Une application est arrêtée (elle devrait démarrer avec le système) – démarrez-la dans Paramètres › Applications",
        "addon_unnamed": "Une application",
        "addon_state_stopped": "Arrêtée",
        "addon_state_error": "Arrêtée sur une erreur",
        "addon_hint": "Elle devrait démarrer avec le système – démarrez-la dans Paramètres › Applications",
    },
    "pl": {
        "errors_spike": "{name}: {errors} w ostatniej godzinie ({usual}) – sprawdź logi",
        "errors_usual": "zwykle około {n}",
        "errors_usual_none": "zwykle żadnych",
        "errors_hint": "Zwykle około {n} – sprawdź logi albo wybierz Ignoruj, jeśli to teraz norma",
        "errors_hint_none": "Zwykle żadnych – sprawdź logi albo wybierz Ignoruj, jeśli to teraz norma",
        "errors_setup": "Konfiguracja integracji",
        "addon_stopped": "Aplikacja {name} jest zatrzymana (powinna uruchamiać się przy starcie systemu) – uruchom ją w Ustawienia › Aplikacje",
        "addon_stopped_unnamed": "Jedna z aplikacji jest zatrzymana (powinna uruchamiać się przy starcie systemu) – uruchom ją w Ustawienia › Aplikacje",
        "addon_unnamed": "Aplikacja",
        "addon_state_stopped": "Zatrzymana",
        "addon_state_error": "Zatrzymana z błędem",
        "addon_hint": "Powinna uruchamiać się przy starcie systemu – uruchom ją w Ustawienia › Aplikacje",
    },
    "es": {
        "errors_spike": "{name} registró {errors} en la última hora ({usual}): revisa sus registros",
        "errors_usual": "normalmente unos {n}",
        "errors_usual_none": "normalmente ninguno",
        "errors_hint": "Normalmente unos {n}: revisa sus registros o elige Ignorar si ahora es lo normal",
        "errors_hint_none": "Normalmente ninguno: revisa sus registros o elige Ignorar si ahora es lo normal",
        "errors_setup": "Configuración de integraciones",
        "addon_stopped": "La aplicación {name} está detenida (debería iniciarse con el sistema): iníciala en Configuración › Aplicaciones",
        "addon_stopped_unnamed": "Una aplicación está detenida (debería iniciarse con el sistema): iníciala en Configuración › Aplicaciones",
        "addon_unnamed": "Una aplicación",
        "addon_state_stopped": "Detenida",
        "addon_state_error": "Detenida por un error",
        "addon_hint": "Debería iniciarse con el sistema: iníciala en Configuración › Aplicaciones",
    },
    "pt": {
        "errors_spike": "{name} registou {errors} na última hora ({usual}) – verifique os registos",
        "errors_usual": "normalmente cerca de {n}",
        "errors_usual_none": "normalmente nenhum",
        "errors_hint": "Normalmente cerca de {n} – verifique os registos ou escolha Ignorar se isto passou a ser normal",
        "errors_hint_none": "Normalmente nenhum – verifique os registos ou escolha Ignorar se isto passou a ser normal",
        "errors_setup": "Configuração de integrações",
        "addon_stopped": "O aplicativo {name} está parado (devia iniciar com o sistema) – inicie-o em Configurações › Aplicativos",
        "addon_stopped_unnamed": "Um aplicativo está parado (devia iniciar com o sistema) – inicie-o em Configurações › Aplicativos",
        "addon_unnamed": "Um aplicativo",
        "addon_state_stopped": "Parado",
        "addon_state_error": "Parado com um erro",
        "addon_hint": "Devia iniciar com o sistema – inicie-o em Configurações › Aplicativos",
    },
    "pt-BR": {
        "errors_spike": "{name} registrou {errors} na última hora ({usual}) – verifique os logs",
        "errors_usual": "normalmente cerca de {n}",
        "errors_usual_none": "normalmente nenhum",
        "errors_hint": "Normalmente cerca de {n} – verifique os logs ou escolha Ignorar se isso agora for normal",
        "errors_hint_none": "Normalmente nenhum – verifique os logs ou escolha Ignorar se isso agora for normal",
        "errors_setup": "Configuração de integrações",
        "addon_stopped": "O aplicativo {name} está parado (deveria iniciar com o sistema) – inicie-o em Configurações › Aplicativos",
        "addon_stopped_unnamed": "Um aplicativo está parado (deveria iniciar com o sistema) – inicie-o em Configurações › Aplicativos",
        "addon_unnamed": "Um aplicativo",
        "addon_state_stopped": "Parado",
        "addon_state_error": "Parado com um erro",
        "addon_hint": "Deveria iniciar com o sistema – inicie-o em Configurações › Aplicativos",
    },
}
for _lang, _texts in _SYSTEM_TEXTS.items():
    _TEXTS[_lang].update(_texts)

# "312 errors" as the sentence uses it (Lithuanian: accusative), and the row's
# state ("312 errors in the last hour", short enough for WatchFor's 40).
_SYSTEM_PLURALS: Final[dict[str, dict[str, dict[str, str]]]] = {
    "en": {
        "errors_logged": {"one": "{n} error", "other": "{n} errors"},
        "errors_in_hour": {
            "one": "{n} error in the last hour",
            "other": "{n} errors in the last hour",
        },
    },
    "lt": {
        "errors_logged": {
            "one": "{n} klaidą",
            "few": "{n} klaidas",
            "other": "{n} klaidų",
        },
        "errors_in_hour": {
            "one": "{n} klaida per paskutinę valandą",
            "few": "{n} klaidos per paskutinę valandą",
            "other": "{n} klaidų per paskutinę valandą",
        },
    },
    "de": {
        "errors_logged": {"one": "{n} Fehler", "other": "{n} Fehler"},
        "errors_in_hour": {
            "one": "{n} Fehler in der letzten Stunde",
            "other": "{n} Fehler in der letzten Stunde",
        },
    },
    "nl": {
        "errors_logged": {"one": "{n} fout", "other": "{n} fouten"},
        "errors_in_hour": {
            "one": "{n} fout in het afgelopen uur",
            "other": "{n} fouten in het afgelopen uur",
        },
    },
    "fr": {
        "errors_logged": {"one": "{n} erreur", "other": "{n} erreurs"},
        "errors_in_hour": {
            "one": "{n} erreur dans la dernière heure",
            "other": "{n} erreurs dans la dernière heure",
        },
    },
    "pl": {
        "errors_logged": {"one": "{n} błąd", "few": "{n} błędy", "many": "{n} błędów"},
        "errors_in_hour": {
            "one": "{n} błąd w ostatniej godzinie",
            "few": "{n} błędy w ostatniej godzinie",
            "many": "{n} błędów w ostatniej godzinie",
        },
    },
    "es": {
        "errors_logged": {"one": "{n} error", "other": "{n} errores"},
        "errors_in_hour": {
            "one": "{n} error en la última hora",
            "other": "{n} errores en la última hora",
        },
    },
    "pt": {
        "errors_logged": {"one": "{n} erro", "other": "{n} erros"},
        "errors_in_hour": {
            "one": "{n} erro na última hora",
            "other": "{n} erros na última hora",
        },
    },
    "pt-BR": {
        "errors_logged": {"one": "{n} erro", "other": "{n} erros"},
        "errors_in_hour": {
            "one": "{n} erro na última hora",
            "other": "{n} erros na última hora",
        },
    },
}
for _lang, _forms in _SYSTEM_PLURALS.items():
    _PLURALS[_lang].update(_forms)

# 0.7.2 QA: why an automatic backup failed, in words (Home Assistant's
# backup event says a code: "upload_failed"). Codes it doesn't know, and its
# "unknown_error" or "backup_manager_error", say no more than "failed".
_BACKUP_REASON_TEXTS: Final[dict[str, dict[str, str]]] = {
    "en": {
        "backup_reason_upload_failed": "upload to a backup location failed",
        "backup_reason_backup_agent_unreachable": "a backup location couldn't be reached",
        "backup_reason_backup_agent_error": "a backup location reported an error",
        "backup_reason_backup_reader_writer_error": "the backup couldn't be written",
        "backup_reason_multiple_errors": "several errors",
    },
    "lt": {
        "backup_reason_upload_failed": "nepavyko įkelti į atsarginių kopijų vietą",
        "backup_reason_backup_agent_unreachable": "nepavyko pasiekti atsarginių kopijų vietos",
        "backup_reason_backup_agent_error": "atsarginių kopijų vieta grąžino klaidą",
        "backup_reason_backup_reader_writer_error": "nepavyko įrašyti kopijos",
        "backup_reason_multiple_errors": "kelios klaidos",
    },
    "de": {
        "backup_reason_upload_failed": "Hochladen an einen Sicherungsort fehlgeschlagen",
        "backup_reason_backup_agent_unreachable": "ein Sicherungsort war nicht erreichbar",
        "backup_reason_backup_agent_error": "ein Sicherungsort meldete einen Fehler",
        "backup_reason_backup_reader_writer_error": "das Backup konnte nicht geschrieben werden",
        "backup_reason_multiple_errors": "mehrere Fehler",
    },
    "nl": {
        "backup_reason_upload_failed": "uploaden naar een back-uplocatie mislukt",
        "backup_reason_backup_agent_unreachable": "een back-uplocatie was niet bereikbaar",
        "backup_reason_backup_agent_error": "een back-uplocatie gaf een fout",
        "backup_reason_backup_reader_writer_error": "de back-up kon niet worden geschreven",
        "backup_reason_multiple_errors": "meerdere fouten",
    },
    "fr": {
        "backup_reason_upload_failed": "l'envoi vers un emplacement de sauvegarde a échoué",
        "backup_reason_backup_agent_unreachable": "un emplacement de sauvegarde était injoignable",
        "backup_reason_backup_agent_error": "un emplacement de sauvegarde a signalé une erreur",
        "backup_reason_backup_reader_writer_error": "la sauvegarde n'a pas pu être écrite",
        "backup_reason_multiple_errors": "plusieurs erreurs",
    },
    "pl": {
        "backup_reason_upload_failed": "przesyłanie do lokalizacji kopii nie powiodło się",
        "backup_reason_backup_agent_unreachable": "lokalizacja kopii była nieosiągalna",
        "backup_reason_backup_agent_error": "lokalizacja kopii zgłosiła błąd",
        "backup_reason_backup_reader_writer_error": "nie udało się zapisać kopii",
        "backup_reason_multiple_errors": "kilka błędów",
    },
    "es": {
        "backup_reason_upload_failed": "falló la subida a una ubicación de copias",
        "backup_reason_backup_agent_unreachable": "no se pudo acceder a una ubicación de copias",
        "backup_reason_backup_agent_error": "una ubicación de copias devolvió un error",
        "backup_reason_backup_reader_writer_error": "no se pudo escribir la copia",
        "backup_reason_multiple_errors": "varios errores",
    },
    "pt": {
        "backup_reason_upload_failed": "falhou o envio para um local de cópias",
        "backup_reason_backup_agent_unreachable": "não foi possível aceder a um local de cópias",
        "backup_reason_backup_agent_error": "um local de cópias devolveu um erro",
        "backup_reason_backup_reader_writer_error": "não foi possível gravar a cópia",
        "backup_reason_multiple_errors": "vários erros",
    },
    "pt-BR": {
        "backup_reason_upload_failed": "falhou o envio para um local de backup",
        "backup_reason_backup_agent_unreachable": "não foi possível acessar um local de backup",
        "backup_reason_backup_agent_error": "um local de backup retornou um erro",
        "backup_reason_backup_reader_writer_error": "não foi possível gravar o backup",
        "backup_reason_multiple_errors": "vários erros",
    },
}
for _lang, _texts in _BACKUP_REASON_TEXTS.items():
    _TEXTS[_lang].update(_texts)
BACKUP_REASONS: Final = tuple(
    k.removeprefix("backup_reason_") for k in _BACKUP_REASON_TEXTS["en"]
)

# 0.7.2 review: an OK watch some of whose sensors aren't judged right now
# (can't report, or behind a coordinator that can't speak): how many of all.
_OK_OF_TEXTS: Final[dict[str, dict[str, str]]] = {
    "en": {"ok_entities_of": "{count} of {total} watched, all OK"},
    "lt": {"ok_entities_of": "Stebima: {count} iš {total}, viskas tvarkoje"},
    "de": {"ok_entities_of": "{count} von {total} überwacht, alle OK"},
    "nl": {"ok_entities_of": "{count} van {total} bewaakt, alles in orde"},
    "fr": {"ok_entities_of": "Entités surveillées : {count} sur {total}, tout va bien"},
    "pl": {"ok_entities_of": "Obserwowane: {count} z {total}, wszystko OK"},
    "es": {"ok_entities_of": "Entidades vigiladas: {count} de {total}, todo bien"},
    "pt": {"ok_entities_of": "Monitorizadas: {count} de {total}, tudo OK"},
    "pt-BR": {"ok_entities_of": "Entidades monitoradas: {count} de {total}, tudo OK"},
}
for _lang, _texts in _OK_OF_TEXTS.items():
    _TEXTS[_lang].update(_texts)

# 0.7.2: a watch whose sensors a Zigbee coordinator that can't speak hides
# ("Zigbee2MQTT Bridge offline: sensor not checked"): never "sensors gone".
_ZIGBEE_HOLD_TEXTS: Final[dict[str, dict[str, str]]] = {
    "en": {"zigbee_not_checked": "{name} offline: {what}"},
    "lt": {"zigbee_not_checked": "{name} – nėra ryšio: {what}"},
    "de": {"zigbee_not_checked": "{name} offline: {what}"},
    "nl": {"zigbee_not_checked": "{name} offline: {what}"},
    "fr": {"zigbee_not_checked": "{name} hors ligne : {what}"},
    "pl": {"zigbee_not_checked": "{name} offline: {what}"},
    "es": {"zigbee_not_checked": "{name} sin conexión: {what}"},
    "pt": {"zigbee_not_checked": "{name} offline: {what}"},
    "pt-BR": {"zigbee_not_checked": "{name} offline: {what}"},
}
for _lang, _texts in _ZIGBEE_HOLD_TEXTS.items():
    _TEXTS[_lang].update(_texts)

_ZIGBEE_HOLD_PLURALS: Final[dict[str, dict[str, dict[str, str]]]] = {
    "en": {
        "sensors_not_checked": {
            "=1": "sensor not checked",
            "one": "{n} sensor not checked",
            "other": "{n} sensors not checked",
        },
    },
    "lt": {
        "sensors_not_checked": {
            "=1": "jutiklis netikrinamas",
            "one": "{n} jutiklis netikrinamas",
            "few": "{n} jutikliai netikrinami",
            "other": "{n} jutiklių netikrinama",
        },
    },
    "de": {
        "sensors_not_checked": {
            "=1": "Sensor nicht geprüft",
            "one": "{n} Sensor nicht geprüft",
            "other": "{n} Sensoren nicht geprüft",
        },
    },
    "nl": {
        "sensors_not_checked": {
            "=1": "sensor niet gecontroleerd",
            "one": "{n} sensor niet gecontroleerd",
            "other": "{n} sensoren niet gecontroleerd",
        },
    },
    "fr": {
        "sensors_not_checked": {
            "=1": "capteur non vérifié",
            "one": "{n} capteur non vérifié",
            "other": "{n} capteurs non vérifiés",
        },
    },
    "pl": {
        "sensors_not_checked": {
            "=1": "czujnik niesprawdzany",
            "one": "{n} czujnik niesprawdzany",
            "few": "{n} czujniki niesprawdzane",
            "many": "{n} czujników niesprawdzanych",
        },
    },
    "es": {
        "sensors_not_checked": {
            "=1": "sensor sin comprobar",
            "one": "{n} sensor sin comprobar",
            "other": "{n} sensores sin comprobar",
        },
    },
    "pt": {
        "sensors_not_checked": {
            "=1": "sensor não verificado",
            "one": "{n} sensor não verificado",
            "other": "{n} sensores não verificados",
        },
    },
    "pt-BR": {
        "sensors_not_checked": {
            "=1": "sensor não verificado",
            "one": "{n} sensor não verificado",
            "other": "{n} sensores não verificados",
        },
    },
}
for _lang, _forms in _ZIGBEE_HOLD_PLURALS.items():
    _PLURALS[_lang].update(_forms)


# 0.7.4: Matter and Thread in Device health (matter.py). A Matter Server
# that can't be reached reads like Z-Wave JS's (an outage, never a move);
# either with its app running again says Home Assistant tries again within 10
# minutes (its retries wait up to 10 minutes after a long outage). Many
# Matter devices offline together say where to look.
_MATTER_TEXTS: Final[dict[str, dict[str, str]]] = {
    "en": {
        "matter_stuck": "{integration} offline {since} ({count} can't report) — check that the Matter Server app or server is running",
        "matter_retrying": "{integration} offline {since} ({count} can't report) — the Matter Server app runs again; Home Assistant retries within 10 min, or reload {integration} in Settings › Devices & services",
        "zwave_retrying": "{integration} offline {since} ({count} can't report) — the Z-Wave JS app runs again; Home Assistant retries within 10 min (if it still can't, check the Z-Wave stick), or reload {integration} in Settings › Devices & services",
        "thread_devices_offline": "Thread devices offline {since} ({count} can't report) — check your Thread border router or Home Assistant's IPv6 network",
        "matter_network_down": "Matter devices offline {since} ({count} can't report) — the Matter Server runs but reaches none: check Home Assistant's network (Matter needs IPv6)",
    },
    "lt": {
        "matter_stuck": "{integration} neveikia {since} ({count} negali pranešti) – patikrinkite, ar veikia Matter Server programa ar serveris",
        "matter_retrying": "{integration} neveikia {since} ({count} negali pranešti) – Matter Server programa vėl veikia; Home Assistant bandys iš naujo per 10 min., arba iš naujo įkelkite {integration} skiltyje Nustatymai › Įrenginiai ir paslaugos",
        "zwave_retrying": "{integration} neveikia {since} ({count} negali pranešti) – Z-Wave JS programa vėl veikia; Home Assistant bandys iš naujo per 10 min. (jei vis tiek nepavyks, patikrinkite Z-Wave adapterį), arba iš naujo įkelkite {integration} skiltyje Nustatymai › Įrenginiai ir paslaugos",
        "thread_devices_offline": "Thread prietaisai neveikia {since} ({count} negali pranešti) – patikrinkite Thread maršrutizatorių (border router) arba Home Assistant IPv6 tinklą",
        "matter_network_down": "Matter prietaisai neveikia {since} ({count} negali pranešti) – Matter Server veikia, bet nepasiekia nė vieno: patikrinkite Home Assistant tinklą (Matter reikia IPv6)",
    },
    "de": {
        "matter_stuck": "{integration} offline {since} ({count} können nichts melden) – prüfe, ob die Matter-Server-App bzw. der Server läuft",
        "matter_retrying": "{integration} offline {since} ({count} können nichts melden) – die Matter-Server-App läuft wieder; Home Assistant versucht es innerhalb von 10 Min. erneut, oder lade {integration} unter Einstellungen › Geräte & Dienste neu",
        "zwave_retrying": "{integration} offline {since} ({count} können nichts melden) – die Z-Wave-JS-App läuft wieder; Home Assistant versucht es innerhalb von 10 Min. erneut (klappt es nicht, prüfe den Z-Wave-Stick), oder lade {integration} unter Einstellungen › Geräte & Dienste neu",
        "thread_devices_offline": "Thread-Geräte offline {since} ({count} können nichts melden) – prüfe deinen Thread-Border-Router oder das IPv6-Netzwerk von Home Assistant",
        "matter_network_down": "Matter-Geräte offline {since} ({count} können nichts melden) – der Matter-Server läuft, erreicht aber keines: prüfe das Netzwerk von Home Assistant (Matter braucht IPv6)",
    },
    "nl": {
        "matter_stuck": "{integration} offline {since} ({count} kunnen niets melden) – controleer of de Matter Server-app of -server draait",
        "matter_retrying": "{integration} offline {since} ({count} kunnen niets melden) – de Matter Server-app draait weer; Home Assistant probeert het binnen 10 min opnieuw, of herlaad {integration} via Instellingen › Apparaten & diensten",
        "zwave_retrying": "{integration} offline {since} ({count} kunnen niets melden) – de Z-Wave JS-app draait weer; Home Assistant probeert het binnen 10 min opnieuw (lukt dat niet, controleer dan de Z-Wave-stick), of herlaad {integration} via Instellingen › Apparaten & diensten",
        "thread_devices_offline": "Thread-apparaten offline {since} ({count} kunnen niets melden) – controleer je Thread-borderrouter of het IPv6-netwerk van Home Assistant",
        "matter_network_down": "Matter-apparaten offline {since} ({count} kunnen niets melden) – de Matter Server draait maar bereikt er geen: controleer het netwerk van Home Assistant (Matter heeft IPv6 nodig)",
    },
    "fr": {
        "matter_stuck": "{integration} hors ligne {since} ({count} ne peuvent rien signaler) – vérifiez que l’app ou le serveur Matter Server fonctionne",
        "matter_retrying": "{integration} hors ligne {since} ({count} ne peuvent rien signaler) – l’app Matter Server fonctionne à nouveau ; Home Assistant réessaie dans les 10 min, ou rechargez {integration} dans Paramètres › Appareils et services",
        "zwave_retrying": "{integration} hors ligne {since} ({count} ne peuvent rien signaler) – l’app Z-Wave JS fonctionne à nouveau ; Home Assistant réessaie dans les 10 min (sinon, vérifiez la clé Z-Wave), ou rechargez {integration} dans Paramètres › Appareils et services",
        "thread_devices_offline": "Appareils Thread hors ligne {since} ({count} ne peuvent rien signaler) – vérifiez votre routeur de bordure Thread ou le réseau IPv6 de Home Assistant",
        "matter_network_down": "Appareils Matter hors ligne {since} ({count} ne peuvent rien signaler) – le Matter Server fonctionne mais n’en joint aucun : vérifiez le réseau de Home Assistant (Matter a besoin d’IPv6)",
    },
    "pl": {
        "matter_stuck": "{integration} offline {since} ({count} nie mogą raportować) – sprawdź, czy działa aplikacja lub serwer Matter Server",
        "matter_retrying": "{integration} offline {since} ({count} nie mogą raportować) – aplikacja Matter Server znów działa; Home Assistant spróbuje ponownie w ciągu 10 min albo przeładuj {integration} w Ustawienia › Urządzenia oraz usługi",
        "zwave_retrying": "{integration} offline {since} ({count} nie mogą raportować) – aplikacja Z-Wave JS znów działa; Home Assistant spróbuje ponownie w ciągu 10 min (jeśli nadal nie, sprawdź stick Z-Wave) albo przeładuj {integration} w Ustawienia › Urządzenia oraz usługi",
        "thread_devices_offline": "Urządzenia Thread offline {since} ({count} nie mogą raportować) – sprawdź router brzegowy Thread lub sieć IPv6 Home Assistanta",
        "matter_network_down": "Urządzenia Matter offline {since} ({count} nie mogą raportować) – Matter Server działa, ale nie dociera do żadnego: sprawdź sieć Home Assistanta (Matter wymaga IPv6)",
    },
    "es": {
        "matter_stuck": "{integration} sin conexión {since} ({count} no pueden informar): comprueba que la app o el servidor Matter Server esté en marcha",
        "matter_retrying": "{integration} sin conexión {since} ({count} no pueden informar): la app Matter Server vuelve a funcionar; Home Assistant lo reintenta en 10 min como mucho, o recarga {integration} en Ajustes › Dispositivos y servicios",
        "zwave_retrying": "{integration} sin conexión {since} ({count} no pueden informar): la app Z-Wave JS vuelve a funcionar; Home Assistant lo reintenta en 10 min como mucho (si sigue sin poder, comprueba el stick Z-Wave), o recarga {integration} en Ajustes › Dispositivos y servicios",
        "thread_devices_offline": "Dispositivos Thread sin conexión {since} ({count} no pueden informar): comprueba tu router de borde Thread o la red IPv6 de Home Assistant",
        "matter_network_down": "Dispositivos Matter sin conexión {since} ({count} no pueden informar): Matter Server funciona pero no llega a ninguno; comprueba la red de Home Assistant (Matter necesita IPv6)",
    },
    "pt": {
        "matter_stuck": "{integration} offline {since} ({count} não conseguem comunicar) – verifique se a app ou o servidor Matter Server está a funcionar",
        "matter_retrying": "{integration} offline {since} ({count} não conseguem comunicar) – a app Matter Server voltou a funcionar; o Home Assistant tenta de novo dentro de 10 min, ou recarregue {integration} em Definições › Dispositivos e serviços",
        "zwave_retrying": "{integration} offline {since} ({count} não conseguem comunicar) – a app Z-Wave JS voltou a funcionar; o Home Assistant tenta de novo dentro de 10 min (se continuar sem conseguir, verifique a pen Z-Wave), ou recarregue {integration} em Definições › Dispositivos e serviços",
        "thread_devices_offline": "Dispositivos Thread offline {since} ({count} não conseguem comunicar) – verifique o seu router de fronteira Thread ou a rede IPv6 do Home Assistant",
        "matter_network_down": "Dispositivos Matter offline {since} ({count} não conseguem comunicar) – o Matter Server funciona mas não chega a nenhum: verifique a rede do Home Assistant (o Matter precisa de IPv6)",
    },
    "pt-BR": {
        "matter_stuck": "{integration} offline {since} ({count} não conseguem informar) – verifique se o app ou o servidor Matter Server está funcionando",
        "matter_retrying": "{integration} offline {since} ({count} não conseguem informar) – o app Matter Server voltou a funcionar; o Home Assistant tenta de novo em até 10 min, ou recarregue {integration} em Configurações › Dispositivos e serviços",
        "zwave_retrying": "{integration} offline {since} ({count} não conseguem informar) – o app Z-Wave JS voltou a funcionar; o Home Assistant tenta de novo em até 10 min (se continuar sem conseguir, verifique o stick Z-Wave), ou recarregue {integration} em Configurações › Dispositivos e serviços",
        "thread_devices_offline": "Dispositivos Thread offline {since} ({count} não conseguem informar) – verifique seu roteador de borda Thread ou a rede IPv6 do Home Assistant",
        "matter_network_down": "Dispositivos Matter offline {since} ({count} não conseguem informar) – o Matter Server funciona mas não alcança nenhum: verifique a rede do Home Assistant (o Matter precisa de IPv6)",
    },
}
for _lang, _texts in _MATTER_TEXTS.items():
    _TEXTS[_lang].update(_texts)


# 0.7.4: an app that should start at boot, stopped, not reported yet: how the
# card's grey "checking" line says it ("Checking Paradox Alarm Interface — not
# started yet, waiting 12 min").
_APP_GRACE_TEXTS: Final[dict[str, dict[str, str]]] = {
    "en": {"grace_app_not_started": "not started yet", "grace_app_stopped": "stopped"},
    "lt": {
        "grace_app_not_started": "dar nepasileido",
        "grace_app_stopped": "sustabdyta",
    },
    "de": {
        "grace_app_not_started": "noch nicht gestartet",
        "grace_app_stopped": "gestoppt",
    },
    "nl": {"grace_app_not_started": "nog niet gestart", "grace_app_stopped": "gestopt"},
    "fr": {
        "grace_app_not_started": "pas encore démarrée",
        "grace_app_stopped": "arrêtée",
    },
    "pl": {
        "grace_app_not_started": "jeszcze nie uruchomiona",
        "grace_app_stopped": "zatrzymana",
    },
    "es": {"grace_app_not_started": "aún no iniciada", "grace_app_stopped": "detenida"},
    "pt": {
        "grace_app_not_started": "ainda não iniciada",
        "grace_app_stopped": "parada",
    },
    "pt-BR": {
        "grace_app_not_started": "ainda não iniciado",
        "grace_app_stopped": "parado",
    },
}
for _lang, _texts in _APP_GRACE_TEXTS.items():
    _TEXTS[_lang].update(_texts)
