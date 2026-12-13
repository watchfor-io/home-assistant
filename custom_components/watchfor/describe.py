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
        "judged_by_watchfor": "Sensor groups: judged by WatchFor",
        "online_only": "online/offline only",
        "sg_no_sensors": "no sensor Home Assistant can send, so Home Assistant keeps judging this watch",
        "sg_refused": "WatchFor refused the values for now; Home Assistant judges this watch until it tries again",
        "sg_waiting": "waiting for WatchFor to confirm; Home Assistant judges this watch until then",
        "sg_not_eligible": "not eligible for WatchFor sensor groups: contains {entities}, which can't be sent. Home Assistant keeps judging this watch",
        "reason_entities": "Problems ({count}): {items}",
        "reason_missing": "No longer in Home Assistant ({count}): {items}",
        "waiting_for_sensor": "Waiting for a sensor: pair one and pick it in this watch",
        "item_cant_report": "{name} can't report ({since})",
        "not_seen_yet": "Not in Home Assistant right now ({count}): {items}",
        "nothing_to_check": "Nothing to check",
        "note_turned_off": "Turned off ({count}): {items}",
        "note_integration_down": "{integration} isn't running ({count} can't report)",
        "gone_one": "{name} was removed from Home Assistant (deleted, renamed or re-paired). WatchFor stopped checking it.",
        "gone_many": "{count} sensors were removed from Home Assistant: {items}. WatchFor stopped checking them.",
        "unprotected_leak": "Nothing is watching for water leaks there now.",
        "unprotected_smoke": "Nothing is watching for smoke, gas or CO there now.",
        "nothing_checked": "This watch checks nothing until you replace it.",
        "fix_in_repairs": "Fix it in Home Assistant: {url}",
        "another_integration": "another integration",
        "suggest_same": "Looks like you re-paired {name}: use {candidate} ({entity_id})?",
        "suggest_maybe": "Maybe {candidate} ({entity_id}) took its place?",
        "gone_notification_title": "WatchFor: sensors removed from Home Assistant",
        "new_sensor_taken": "A matching sensor showed up and the watch uses it now: {items}",
        "item_value": "{name} is {value}{unit}",
        "item_state": "{name}: {value}",
        "item_unavailable": "{name} unavailable ({since})",
        "item_stale": "{name} silent since {time}",
        "item_attribute": "{name}: {attribute} = “{value}”",
        "item_matched": "{name}: matches the rule",
        "ok_entities": "{count} watched, all OK",
        "devices_unavailable": "Offline devices ({count}): {items}",
        "batteries_low": "Low batteries ({count}): {items}",
        "battery_item": "{name} {value} %",
        "battery_item_low": "{name} battery low",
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
        "system_ok": "No pending updates, repairs or failing integrations",
        "outside_not_public": "Home Assistant isn't reachable from the internet — that's normal and safe. Home Assistant reports to WatchFor by itself: a heartbeat tells WatchFor within minutes if Home Assistant, the power or the internet stops.",
        "rule_run_failed": "Problem reported",
        "outside_http_name": "Remote access (HTTPS)",
        "outside_ssl_name": "Remote access certificate",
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
        "zigbee_waiting": "Waiting for the Zigbee coordinator to start",
        "zigbee_ok": "Online: {names}",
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
        "judged_by_watchfor": "Jutiklių grupės: vertina WatchFor",
        "online_only": "tik ar prisijungęs",
        "sg_no_sensors": "nėra jutiklių, kuriuos Home Assistant galėtų siųsti, todėl šią patikrą toliau vertina Home Assistant",
        "sg_refused": "WatchFor kol kas atmetė reikšmes; kol bus bandoma iš naujo, šią patikrą vertina Home Assistant",
        "sg_waiting": "laukiama WatchFor patvirtinimo; iki tol šią patikrą vertina Home Assistant",
        "sg_not_eligible": "netinka WatchFor jutiklių grupėms: joje yra {entities}, kurių negalima siųsti. Šią patikrą toliau vertina Home Assistant",
        "reason_entities": "Problemos ({count}): {items}",
        "reason_missing": "Nebėra Home Assistant ({count}): {items}",
        "waiting_for_sensor": "Laukiama jutiklio: susiekite jį ir pasirinkite šioje patikroje",
        "item_cant_report": "{name} negali pranešti ({since})",
        "not_seen_yet": "Šiuo metu nėra Home Assistant ({count}): {items}",
        "nothing_to_check": "Nėra ką tikrinti",
        "note_turned_off": "Išjungti ({count}): {items}",
        "note_integration_down": "{integration} neveikia ({count} negali pranešti)",
        "gone_one": "{name} pašalintas iš Home Assistant (ištrintas, pervadintas arba iš naujo susietas). WatchFor jo nebetikrina.",
        "gone_many": "Iš Home Assistant pašalinta jutiklių: {count} ({items}). WatchFor jų nebetikrina.",
        "unprotected_leak": "Dabar ten niekas nestebi vandens nuotėkio.",
        "unprotected_smoke": "Dabar ten niekas nestebi dūmų, dujų ar CO.",
        "nothing_checked": "Ši patikra nieko netikrina, kol to nesutvarkysite.",
        "fix_in_repairs": "Sutvarkykite Home Assistant skiltyje „Remontai“: {url}",
        "another_integration": "kitą integraciją",
        "suggest_same": "Atrodo, {name} susiejote iš naujo: naudoti {candidate} ({entity_id})?",
        "suggest_maybe": "Gal jo vietą užėmė {candidate} ({entity_id})?",
        "gone_notification_title": "WatchFor: jutikliai pašalinti iš Home Assistant",
        "new_sensor_taken": "Atsirado tinkamas jutiklis, patikra jį jau naudoja: {items}",
        "item_value": "{name} yra {value}{unit}",
        "item_state": "{name}: {value}",
        "item_unavailable": "{name} – nėra ryšio ({since})",
        "item_stale": "{name} tyli nuo {time}",
        "item_attribute": "{name}: {attribute} = „{value}“",
        "item_matched": "{name}: atitinka taisyklę",
        "ok_entities": "Stebima: {count}, viskas tvarkoje",
        "devices_unavailable": "Neprisijungę prietaisai ({count}): {items}",
        "batteries_low": "Senka baterijos ({count}): {items}",
        "battery_item": "{name} {value} %",
        "battery_item_low": "{name} – senka baterija",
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
        "system_ok": "Nėra laukiančių atnaujinimų, remontų ar neveikiančių integracijų",
        "outside_not_public": "Home Assistant nepasiekiamas iš interneto – tai normalu ir saugu. Home Assistant pats praneša WatchFor: gyvybės signalas per kelias minutes praneš, jei sustos Home Assistant, dings elektra ar internetas.",
        "outside_ask": "Home Assistant turi interneto adresą ({url}). Jei norite, WatchFor tikrinimo serveriai gali jį vieną kartą patikrinti iš išorės – pažymėkite langelį žemiau.",
        "outside_reachable": "{url} atsako iš interneto (ką tik patikrino WatchFor tikrinimo serveris). Galime jį tikrinti iš regiono „{region}“ kas 5 minutes.",
        "outside_unreachable": "{url} nurodytas kaip išorinis adresas, bet WatchFor tikrinimo serveris jo nepasiekė ({detail}). Gedimus vis tiek aprėpia gyvybės signalas.",
        "rule_run_failed": "Pranešta apie problemą",
        "outside_http_name": "Nuotolinė prieiga (HTTPS)",
        "outside_ssl_name": "Nuotolinės prieigos sertifikatas",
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
        "zigbee_waiting": "Laukiama, kol pasileis Zigbee koordinatorius",
        "zigbee_ok": "Veikia: {names}",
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
        "judged_by_watchfor": "Sensorgruppen: WatchFor bewertet",
        "online_only": "nur online/offline",
        "sg_no_sensors": "kein Sensor, den Home Assistant senden kann – Home Assistant bewertet diesen Wächter weiter selbst",
        "sg_refused": "WatchFor hat die Werte vorerst abgelehnt – bis zum nächsten Versuch bewertet Home Assistant diesen Wächter",
        "sg_waiting": "wartet auf die Bestätigung von WatchFor – bis dahin bewertet Home Assistant diesen Wächter",
        "sg_not_eligible": "nicht für WatchFor-Sensorgruppen geeignet: enthält {entities} (kann nicht gesendet werden). Home Assistant bewertet diesen Wächter weiter selbst",
        "reason_entities": "Probleme ({count}): {items}",
        "reason_missing": "Nicht mehr in Home Assistant ({count}): {items}",
        "waiting_for_sensor": "Wartet auf einen Sensor: kopple einen und wähle ihn in diesem Wächter",
        "item_cant_report": "{name} kann nichts melden ({since})",
        "not_seen_yet": "Gerade nicht in Home Assistant ({count}): {items}",
        "nothing_to_check": "Nichts zu prüfen",
        "note_turned_off": "Deaktiviert ({count}): {items}",
        "note_integration_down": "{integration} läuft nicht ({count} ohne Verbindung)",
        "gone_one": "{name} wurde aus Home Assistant entfernt (gelöscht, umbenannt oder neu gekoppelt). WatchFor prüft den Sensor nicht mehr.",
        "gone_many": "{count} Sensoren wurden aus Home Assistant entfernt: {items}. WatchFor prüft sie nicht mehr.",
        "unprotected_leak": "Dort achtet jetzt nichts mehr auf Wasserlecks.",
        "unprotected_smoke": "Dort achtet jetzt nichts mehr auf Rauch, Gas oder CO.",
        "nothing_checked": "Dieser Wächter prüft nichts, bis du das behebst.",
        "fix_in_repairs": "In Home Assistant beheben: {url}",
        "another_integration": "einer anderen Integration",
        "suggest_same": "Sieht aus, als hättest du {name} neu gekoppelt: {candidate} ({entity_id}) verwenden?",
        "suggest_maybe": "Hat vielleicht {candidate} ({entity_id}) seinen Platz eingenommen?",
        "gone_notification_title": "WatchFor: Sensoren aus Home Assistant entfernt",
        "new_sensor_taken": "Ein passender Sensor ist aufgetaucht, der Wächter verwendet ihn jetzt: {items}",
        "item_value": "{name} liegt bei {value}{unit}",
        "item_state": "{name}: {value}",
        "item_unavailable": "{name} nicht verfügbar ({since})",
        "item_stale": "{name} ohne Meldung seit {time}",
        "item_attribute": "{name}: {attribute} = „{value}“",
        "item_matched": "{name}: entspricht der Regel",
        "ok_entities": "{count} überwacht, alle OK",
        "devices_unavailable": "Offline-Geräte ({count}): {items}",
        "batteries_low": "Schwache Batterien ({count}): {items}",
        "battery_item": "{name} {value} %",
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
        "system_ok": "Keine wartenden Updates, offenen Reparaturen oder fehlerhaften Integrationen",
        "outside_not_public": "Home Assistant ist aus dem Internet nicht erreichbar – das ist normal und sicher. Home Assistant meldet sich selbst bei WatchFor: Ein Heartbeat sagt WatchFor innerhalb von Minuten Bescheid, wenn Home Assistant, der Strom oder das Internet ausfällt.",
        "rule_run_failed": "Problem gemeldet",
        "outside_http_name": "Fernzugriff (HTTPS)",
        "outside_ssl_name": "Zertifikat für Fernzugriff",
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
        "zigbee_waiting": "Warten auf den Start des Zigbee-Koordinators",
        "zigbee_ok": "Online: {names}",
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
        "judged_by_watchfor": "Sensorgroepen: WatchFor beoordeelt",
        "online_only": "alleen online/offline",
        "sg_no_sensors": "geen sensor die Home Assistant kan versturen, dus Home Assistant blijft deze bewaking zelf beoordelen",
        "sg_refused": "WatchFor heeft de waarden voorlopig geweigerd; tot de volgende poging beoordeelt Home Assistant deze bewaking",
        "sg_waiting": "wacht op bevestiging van WatchFor; tot dan beoordeelt Home Assistant deze bewaking",
        "sg_not_eligible": "niet geschikt voor WatchFor-sensorgroepen: bevat {entities} (kan niet worden verstuurd). Home Assistant blijft deze bewaking zelf beoordelen",
        "reason_entities": "Problemen ({count}): {items}",
        "reason_missing": "Niet meer in Home Assistant ({count}): {items}",
        "waiting_for_sensor": "Wacht op een sensor: koppel er een en kies hem in deze bewaking",
        "item_cant_report": "{name} kan niets melden ({since})",
        "not_seen_yet": "Nu niet in Home Assistant ({count}): {items}",
        "nothing_to_check": "Niets te controleren",
        "note_turned_off": "Uitgeschakeld ({count}): {items}",
        "note_integration_down": "{integration} draait niet ({count} zonder verbinding)",
        "gone_one": "{name} is uit Home Assistant verwijderd (gewist, hernoemd of opnieuw gekoppeld). WatchFor controleert de sensor niet meer.",
        "gone_many": "{count} sensoren zijn uit Home Assistant verwijderd: {items}. WatchFor controleert ze niet meer.",
        "unprotected_leak": "Daar let nu niets meer op waterlekken.",
        "unprotected_smoke": "Daar let nu niets meer op rook, gas of CO.",
        "nothing_checked": "Deze bewaking controleert niets tot je dit oplost.",
        "fix_in_repairs": "Los het op in Home Assistant: {url}",
        "another_integration": "een andere integratie",
        "suggest_same": "Het lijkt erop dat je {name} opnieuw hebt gekoppeld: {candidate} ({entity_id}) gebruiken?",
        "suggest_maybe": "Heeft {candidate} ({entity_id}) misschien zijn plaats ingenomen?",
        "gone_notification_title": "WatchFor: sensoren uit Home Assistant verwijderd",
        "new_sensor_taken": "Er is een passende sensor verschenen en de bewaking gebruikt hem nu: {items}",
        "item_value": "{name} is {value}{unit}",
        "item_state": "{name}: {value}",
        "item_unavailable": "{name} niet beschikbaar ({since})",
        "item_stale": "{name} stil sinds {time}",
        "item_attribute": "{name}: {attribute} = ‘{value}’",
        "item_matched": "{name}: voldoet aan de regel",
        "ok_entities": "{count} bewaakt, alles in orde",
        "devices_unavailable": "Offline apparaten ({count}): {items}",
        "batteries_low": "Bijna lege batterijen ({count}): {items}",
        "battery_item": "{name} {value}%",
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
        "system_ok": "Geen wachtende updates, reparaties of falende integraties",
        "outside_not_public": "Home Assistant is niet bereikbaar vanaf het internet — dat is normaal en veilig. Home Assistant meldt zich zelf bij WatchFor: een heartbeat laat WatchFor binnen enkele minuten weten dat Home Assistant, de stroom of het internet is uitgevallen.",
        "rule_run_failed": "Probleem gemeld",
        "outside_http_name": "Externe toegang (HTTPS)",
        "outside_ssl_name": "Certificaat externe toegang",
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
        "zigbee_waiting": "Wachten tot de Zigbee-coördinator is gestart",
        "zigbee_ok": "Online: {names}",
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
        "judged_by_watchfor": "Groupes de capteurs : jugés par WatchFor",
        "online_only": "en ligne / hors ligne seulement",
        "sg_no_sensors": "aucun capteur que Home Assistant puisse envoyer : Home Assistant continue de juger cette surveillance",
        "sg_refused": "WatchFor a refusé les valeurs pour l’instant ; Home Assistant juge cette surveillance jusqu’au prochain essai",
        "sg_waiting": "en attente de la confirmation de WatchFor ; d’ici là, Home Assistant juge cette surveillance",
        "sg_not_eligible": "non éligible aux groupes de capteurs WatchFor : contient {entities} (impossible à envoyer). Home Assistant continue de juger cette surveillance",
        "reason_entities": "Problèmes ({count}) : {items}",
        "reason_missing": "Plus dans Home Assistant ({count}) : {items}",
        "waiting_for_sensor": "En attente d'un capteur : appairez-en un et choisissez-le dans cette surveillance",
        "item_cant_report": "{name} ne peut pas communiquer ({since})",
        "not_seen_yet": "Absents de Home Assistant pour l'instant ({count}) : {items}",
        "nothing_to_check": "Rien à vérifier",
        "note_turned_off": "Désactivés ({count}) : {items}",
        "note_integration_down": "{integration} ne fonctionne pas ({count} sans connexion)",
        "gone_one": "{name} a été retiré de Home Assistant (supprimé, renommé ou réappairé). WatchFor a cessé de le vérifier.",
        "gone_many": "{count} capteurs ont été retirés de Home Assistant : {items}. WatchFor a cessé de les vérifier.",
        "unprotected_leak": "Plus rien n'y surveille les fuites d'eau.",
        "unprotected_smoke": "Plus rien n'y surveille la fumée, le gaz ou le CO.",
        "nothing_checked": "Cette surveillance ne vérifie rien tant que ce n'est pas corrigé.",
        "fix_in_repairs": "À corriger dans Home Assistant : {url}",
        "another_integration": "une autre intégration",
        "suggest_same": "Il semble que vous ayez réappairé {name} : utiliser {candidate} ({entity_id}) ?",
        "suggest_maybe": "{candidate} ({entity_id}) a-t-il pris sa place ?",
        "gone_notification_title": "WatchFor : capteurs retirés de Home Assistant",
        "new_sensor_taken": "Un capteur correspondant est apparu et la surveillance l'utilise désormais : {items}",
        "item_value": "{name} est à {value}{unit}",
        "item_state": "{name} : {value}",
        "item_unavailable": "{name} indisponible ({since})",
        "item_stale": "{name} : aucun signe de vie depuis {time}",
        "item_attribute": "{name} : {attribute} = « {value} »",
        "item_matched": "{name} : correspond à la règle",
        "ok_entities": "Entités surveillées : {count}, tout va bien",
        "devices_unavailable": "Appareils hors ligne ({count}) : {items}",
        "batteries_low": "Batteries faibles ({count}) : {items}",
        "battery_item": "{name} {value} %",
        "battery_item_low": "{name} : batterie faible",
        "devices_ok": "{devices} en ligne, aucune batterie faible",
        "backup_failed": "Échec de la sauvegarde automatique : {reason}",
        "backup_failed_noreason": "Échec de la sauvegarde automatique",
        "backup_old": "Aucune sauvegarde automatique réussie depuis {time}",
        "backup_never": "Aucune sauvegarde automatique réussie pour l'instant",
        "backup_not_setup": "Les sauvegardes automatiques ne sont pas configurées dans Home Assistant",
        "backup_ok": "Dernière sauvegarde réussie : {time}",
        "updates_pending": "Mises à jour en attente depuis plus de {days} : {items}",
        "update_item": "{name} {version}",
        "repairs_open": "Corrections en attente ({count}) : {items}",
        "integrations_failing": "Intégrations qui ne se chargent pas : {items}",
        "integration_item": "{name} ({state})",
        "state_setup_error": "échec de la configuration",
        "state_setup_retry": "nouvel essai en cours",
        "state_migration_error": "erreur de migration",
        "system_ok": "Aucune mise à jour en attente, aucune correction ni intégration en échec",
        "outside_not_public": "Home Assistant n'est pas accessible depuis Internet — c'est normal et sûr. Home Assistant donne lui-même de ses nouvelles à WatchFor : un signal de vie (heartbeat) prévient WatchFor en quelques minutes si Home Assistant s'arrête ou si le courant ou Internet est coupé.",
        "rule_run_failed": "Problème signalé",
        "outside_http_name": "Accès à distance (HTTPS)",
        "outside_ssl_name": "Certificat de l'accès à distance",
        "preset_alive": "Home Assistant en ligne",
        "preset_backups": "Sauvegardes",
        "preset_device_health": "Santé des appareils",
        "preset_system_health": "Santé du système",
        "preset_zigbee": "Coordinateur Zigbee",
        "zigbee_offline": "{name} hors ligne ({since})",
        "zigbee_unavailable": "{name} : aucun statut de Zigbee2MQTT ({since}) — vérifiez que Zigbee2MQTT et le broker MQTT fonctionnent",
        "zigbee_mqtt_not_loaded": "{name} : l'intégration MQTT ne fonctionne pas",
        "zigbee_no_entity": "{name} : son capteur « Connection state » est absent ou désactivé",
        "zigbee_not_loaded": "ZHA ne fonctionne pas — la clé Zigbee est-elle branchée ? ({since})",
        "zigbee_repair": "ZHA signale un problème (Paramètres › Corrections)",
        "zigbee_none": "Aucun coordinateur Zigbee trouvé dans Home Assistant",
        "zigbee_waiting": "En attente du démarrage du coordinateur Zigbee",
        "zigbee_ok": "En ligne : {names}",
        "zigbee_found": "Coordinateur Zigbee : {names}",
        "devices_skipped": "Tant que {name} est hors ligne, appareils non vérifiés : {count}",
        "coordinator_down_devices": "{name} hors ligne ({since}), appareils injoignables : {count}",
        "integration_devices_offline": "{name} : {count} appareils hors ligne ({since})",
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
        "judged_by_watchfor": "Grupy czujników: ocenia WatchFor",
        "online_only": "tylko online/offline",
        "sg_no_sensors": "brak czujników, które Home Assistant może wysłać, więc tę obserwację nadal ocenia Home Assistant",
        "sg_refused": "WatchFor na razie odrzucił wartości; do kolejnej próby tę obserwację ocenia Home Assistant",
        "sg_waiting": "czeka na potwierdzenie WatchFor; do tego czasu tę obserwację ocenia Home Assistant",
        "sg_not_eligible": "nie kwalifikuje się do grup czujników WatchFor: zawiera {entities} (nie można wysłać). Tę obserwację nadal ocenia Home Assistant",
        "reason_entities": "Problemy ({count}): {items}",
        "reason_missing": "Nie ma już w Home Assistant ({count}): {items}",
        "waiting_for_sensor": "Czeka na czujnik: sparuj nowy i wybierz go w tej obserwacji",
        "item_cant_report": "{name}: nie może się zgłaszać ({since})",
        "not_seen_yet": "Chwilowo nie ma w Home Assistant ({count}): {items}",
        "nothing_to_check": "Nie ma czego sprawdzać",
        "note_turned_off": "Wyłączone ({count}): {items}",
        "note_integration_down": "{integration} nie działa (bez połączenia: {count})",
        "gone_one": "Czujnik {name} zniknął z Home Assistant (usunięty, przemianowany lub ponownie sparowany). WatchFor przestał go sprawdzać.",
        "gone_many": "Z Home Assistant zniknęły czujniki (liczba: {count}): {items}. WatchFor przestał je sprawdzać.",
        "unprotected_leak": "Nic tam teraz nie pilnuje wycieków wody.",
        "unprotected_smoke": "Nic tam teraz nie pilnuje dymu, gazu ani CO.",
        "nothing_checked": "Ta obserwacja niczego nie sprawdza, dopóki tego nie naprawisz.",
        "fix_in_repairs": "Napraw to w Home Assistant: {url}",
        "another_integration": "innej integracji",
        "suggest_same": "Wygląda na to, że czujnik {name} został ponownie sparowany: użyć {candidate} ({entity_id})?",
        "suggest_maybe": "Może jego miejsce zajął {candidate} ({entity_id})?",
        "gone_notification_title": "WatchFor: czujniki zniknęły z Home Assistant",
        "new_sensor_taken": "Pojawił się pasujący czujnik i obserwacja już go używa: {items}",
        "item_value": "{name}: {value}{unit}",
        "item_state": "{name}: {value}",
        "item_unavailable": "{name}: niedostępny ({since})",
        "item_stale": "{name}: brak danych od {time}",
        "item_attribute": "{name}: {attribute} = „{value}”",
        "item_matched": "{name}: spełnia regułę",
        "ok_entities": "Obserwowane: {count}, wszystko OK",
        "devices_unavailable": "Urządzenia offline ({count}): {items}",
        "batteries_low": "Słabe baterie ({count}): {items}",
        "battery_item": "{name} {value}%",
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
        "system_ok": "Brak oczekujących aktualizacji, problemów do naprawy i niedziałających integracji",
        "outside_not_public": "Home Assistant nie jest osiągalny z internetu – to normalne i bezpieczne. Home Assistant sam zgłasza się do WatchFor: dzięki sygnałowi życia (heartbeat) WatchFor w ciągu kilku minut wykryje, że Home Assistant przestał działać albo zabrakło prądu lub internetu.",
        "rule_run_failed": "Zgłoszono problem",
        "outside_http_name": "Dostęp zdalny (HTTPS)",
        "outside_ssl_name": "Certyfikat dostępu zdalnego",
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
        "zigbee_waiting": "Oczekiwanie na uruchomienie koordynatora Zigbee",
        "zigbee_ok": "Online: {names}",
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
        "judged_by_watchfor": "Grupos de sensores: los evalúa WatchFor",
        "online_only": "solo en línea / sin conexión",
        "sg_no_sensors": "ningún sensor que Home Assistant pueda enviar, así que Home Assistant sigue evaluando esta vigilancia",
        "sg_refused": "WatchFor ha rechazado los valores por ahora; Home Assistant evalúa esta vigilancia hasta el próximo intento",
        "sg_waiting": "esperando la confirmación de WatchFor; hasta entonces Home Assistant evalúa esta vigilancia",
        "sg_not_eligible": "no apta para los grupos de sensores de WatchFor: contiene {entities} (no se puede enviar). Home Assistant sigue evaluando esta vigilancia",
        "reason_entities": "Problemas ({count}): {items}",
        "reason_missing": "Ya no están en Home Assistant ({count}): {items}",
        "waiting_for_sensor": "Esperando a un sensor: empareja uno y elígelo en esta vigilancia",
        "item_cant_report": "{name} no puede informar ({since})",
        "not_seen_yet": "Ahora no están en Home Assistant ({count}): {items}",
        "nothing_to_check": "Nada que comprobar",
        "note_turned_off": "Desactivados ({count}): {items}",
        "note_integration_down": "{integration} no está funcionando ({count} sin conexión)",
        "gone_one": "{name} ha desaparecido de Home Assistant (eliminado, renombrado o vuelto a emparejar). WatchFor ha dejado de comprobarlo.",
        "gone_many": "Han desaparecido {count} sensores de Home Assistant: {items}. WatchFor ha dejado de comprobarlos.",
        "unprotected_leak": "Ahora nada vigila allí las fugas de agua.",
        "unprotected_smoke": "Ahora nada vigila allí el humo, el gas ni el CO.",
        "nothing_checked": "Esta vigilancia no comprueba nada hasta que lo arregles.",
        "fix_in_repairs": "Arréglalo en Home Assistant: {url}",
        "another_integration": "otra integración",
        "suggest_same": "Parece que has vuelto a emparejar {name}: ¿usar {candidate} ({entity_id})?",
        "suggest_maybe": "¿Quizá {candidate} ({entity_id}) ha ocupado su lugar?",
        "gone_notification_title": "WatchFor: han desaparecido sensores de Home Assistant",
        "new_sensor_taken": "Ha aparecido un sensor que coincide y la vigilancia ya lo usa: {items}",
        "item_value": "{name} está en {value}{unit}",
        "item_state": "{name}: {value}",
        "item_unavailable": "{name} no disponible ({since})",
        "item_stale": "{name} sin informar desde {time}",
        "item_attribute": "{name}: {attribute} = «{value}»",
        "item_matched": "{name}: cumple la regla",
        "ok_entities": "Entidades vigiladas: {count}, todo bien",
        "devices_unavailable": "Dispositivos sin conexión ({count}): {items}",
        "batteries_low": "Baterías bajas ({count}): {items}",
        "battery_item": "{name} {value} %",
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
        "system_ok": "Sin actualizaciones pendientes, reparaciones ni integraciones con fallos",
        "outside_not_public": "Home Assistant no es accesible desde internet, y eso es normal y seguro. Home Assistant informa a WatchFor por su cuenta: un latido avisa a WatchFor en pocos minutos si Home Assistant deja de funcionar, se va la luz o se cae internet.",
        "rule_run_failed": "Problema notificado",
        "outside_http_name": "Acceso remoto (HTTPS)",
        "outside_ssl_name": "Certificado del acceso remoto",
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
        "zigbee_waiting": "Esperando a que arranque el coordinador Zigbee",
        "zigbee_ok": "En línea: {names}",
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
        "judged_by_watchfor": "Grupos de sensores: avaliados pelo WatchFor",
        "online_only": "apenas online/offline",
        "sg_no_sensors": "nenhum sensor que o Home Assistant possa enviar, por isso o Home Assistant continua a avaliar esta monitorização",
        "sg_refused": "O WatchFor recusou os valores por agora; o Home Assistant avalia esta monitorização até à próxima tentativa",
        "sg_waiting": "a aguardar a confirmação do WatchFor; até lá, o Home Assistant avalia esta monitorização",
        "sg_not_eligible": "não elegível para os grupos de sensores do WatchFor: contém {entities} (não pode ser enviado). O Home Assistant continua a avaliar esta monitorização",
        "reason_entities": "Problemas ({count}): {items}",
        "reason_missing": "Já não existem no Home Assistant ({count}): {items}",
        "waiting_for_sensor": "A aguardar um sensor: emparelhe um e escolha-o nesta monitorização",
        "item_cant_report": "{name} não consegue comunicar ({since})",
        "not_seen_yet": "Neste momento não estão no Home Assistant ({count}): {items}",
        "nothing_to_check": "Nada para verificar",
        "note_turned_off": "Desativados ({count}): {items}",
        "note_integration_down": "{integration} não está a funcionar ({count} sem ligação)",
        "gone_one": "{name} foi removido do Home Assistant (eliminado, mudou de nome ou foi emparelhado de novo). O WatchFor deixou de o verificar.",
        "gone_many": "{count} sensores foram removidos do Home Assistant: {items}. O WatchFor deixou de os verificar.",
        "unprotected_leak": "Agora nada vigia fugas de água nesse local.",
        "unprotected_smoke": "Agora nada vigia fumo, gás ou CO nesse local.",
        "nothing_checked": "Esta monitorização não verifica nada até isto ser corrigido.",
        "fix_in_repairs": "Corrija isto no Home Assistant: {url}",
        "another_integration": "outra integração",
        "suggest_same": "Parece que emparelhou {name} de novo: usar {candidate} ({entity_id})?",
        "suggest_maybe": "Talvez {candidate} ({entity_id}) tenha ficado no lugar dele?",
        "gone_notification_title": "WatchFor: sensores removidos do Home Assistant",
        "new_sensor_taken": "Apareceu um sensor correspondente e a monitorização já o usa: {items}",
        "item_value": "{name}: {value}{unit}",
        "item_state": "{name}: {value}",
        "item_unavailable": "{name} indisponível ({since})",
        "item_stale": "{name} sem dados desde {time}",
        "item_attribute": "{name}: {attribute} = «{value}»",
        "item_matched": "{name}: corresponde à regra",
        "ok_entities": "Monitorizadas: {count}, tudo OK",
        "devices_unavailable": "Dispositivos offline ({count}): {items}",
        "batteries_low": "Baterias fracas ({count}): {items}",
        "battery_item": "{name} {value} %",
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
        "system_ok": "Sem atualizações nem correções pendentes, nem integrações com falhas",
        "outside_not_public": "O Home Assistant não está acessível a partir da internet — isso é normal e seguro. O Home Assistant reporta ao WatchFor por si próprio: um sinal de vida avisa o WatchFor em poucos minutos se o Home Assistant parar ou se faltar a luz ou a internet.",
        "rule_run_failed": "Problema reportado",
        "outside_http_name": "Acesso remoto (HTTPS)",
        "outside_ssl_name": "Certificado do acesso remoto",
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
        "zigbee_waiting": "A aguardar o arranque do coordenador Zigbee",
        "zigbee_ok": "Online: {names}",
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
        "judged_by_watchfor": "Grupos de sensores: avaliados pelo WatchFor",
        "online_only": "apenas online/offline",
        "sg_no_sensors": "nenhum sensor que o Home Assistant possa enviar, então o Home Assistant continua avaliando esta verificação",
        "sg_refused": "O WatchFor recusou os valores por enquanto; o Home Assistant avalia esta verificação até a próxima tentativa",
        "sg_waiting": "aguardando a confirmação do WatchFor; até lá, o Home Assistant avalia esta verificação",
        "sg_not_eligible": "não elegível para os grupos de sensores do WatchFor: contém {entities} (não pode ser enviado). O Home Assistant continua avaliando esta verificação",
        "reason_entities": "Problemas ({count}): {items}",
        "reason_missing": "Não existem mais no Home Assistant ({count}): {items}",
        "waiting_for_sensor": "Aguardando um sensor: pareie um e escolha-o nesta verificação",
        "item_cant_report": "{name} não consegue se comunicar ({since})",
        "not_seen_yet": "Fora do Home Assistant no momento ({count}): {items}",
        "nothing_to_check": "Nada para verificar",
        "note_turned_off": "Desativados ({count}): {items}",
        "note_integration_down": "{integration} não está em execução ({count} sem conexão)",
        "gone_one": "{name} foi removido do Home Assistant (excluído, renomeado ou pareado de novo). O WatchFor parou de monitorá-lo.",
        "gone_many": "{count} sensores foram removidos do Home Assistant: {items}. O WatchFor parou de monitorá-los.",
        "unprotected_leak": "Agora nada está vigiando vazamentos de água ali.",
        "unprotected_smoke": "Agora nada está vigiando fumaça, gás ou CO ali.",
        "nothing_checked": "Esta verificação não monitora nada até você corrigir isso.",
        "fix_in_repairs": "Corrija isso no Home Assistant: {url}",
        "another_integration": "outra integração",
        "suggest_same": "Parece que você pareou {name} de novo: usar {candidate} ({entity_id})?",
        "suggest_maybe": "Será que {candidate} ({entity_id}) ficou no lugar dele?",
        "gone_notification_title": "WatchFor: sensores removidos do Home Assistant",
        "new_sensor_taken": "Apareceu um sensor correspondente e a verificação passou a usá-lo: {items}",
        "item_value": "{name} está em {value}{unit}",
        "item_state": "{name}: {value}",
        "item_unavailable": "{name} indisponível ({since})",
        "item_stale": "{name} sem dados desde {time}",
        "item_attribute": "{name}: {attribute} = “{value}”",
        "item_matched": "{name}: corresponde à regra",
        "ok_entities": "Entidades monitoradas: {count}, tudo OK",
        "devices_unavailable": "Dispositivos offline ({count}): {items}",
        "batteries_low": "Baterias fracas ({count}): {items}",
        "battery_item": "{name} {value}%",
        "battery_item_low": "{name} com bateria fraca",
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
        "system_ok": "Nenhuma atualização pendente, reparo em aberto ou integração com falha",
        "outside_not_public": "O Home Assistant não pode ser acessado pela internet — isso é normal e seguro. O Home Assistant se reporta sozinho ao WatchFor: um heartbeat (sinal de vida) avisa o WatchFor em poucos minutos se o Home Assistant, a energia ou a internet cair.",
        "rule_run_failed": "Problema informado",
        "outside_http_name": "Acesso remoto (HTTPS)",
        "outside_ssl_name": "Certificado do acesso remoto",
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
        "zigbee_waiting": "Aguardando o coordenador Zigbee iniciar",
        "zigbee_ok": "Online: {names}",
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
        "entity": {"one": "{n} entity", "other": "{n} entities"},
        "device": {"one": "{n} device", "other": "{n} devices"},
        "battery_device": {
            "one": "{n} battery-powered device",
            "other": "{n} battery-powered devices",
        },
        "day": {"one": "{n} day", "other": "{n} days"},
    },
    "lt": {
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
        "battery_device": {
            "one": "{n} prietaisas su baterija",
            "few": "{n} prietaisai su baterijomis",
            "other": "{n} prietaisų su baterijomis",
        },
        "day": {"one": "{n} dieną", "few": "{n} dienas", "other": "{n} dienų"},
    },
    "de": {
        "entity": {"one": "{n} Entität", "other": "{n} Entitäten"},
        "device": {"one": "{n} Gerät", "other": "{n} Geräte"},
        "battery_device": {
            "one": "{n} batteriebetriebenes Gerät",
            "other": "{n} batteriebetriebene Geräte",
        },
        "day": {"one": "{n} Tag", "other": "{n} Tagen"},
    },
    "nl": {
        "entity": {"one": "{n} entiteit", "other": "{n} entiteiten"},
        "device": {"one": "{n} apparaat", "other": "{n} apparaten"},
        "battery_device": {
            "one": "{n} apparaat op batterij",
            "other": "{n} apparaten op batterij",
        },
        "day": {"one": "{n} dag", "other": "{n} dagen"},
    },
    "fr": {
        "entity": {"one": "{n} entité", "other": "{n} entités"},
        "device": {"one": "{n} appareil", "other": "{n} appareils"},
        "battery_device": {
            "one": "{n} appareil sur batterie",
            "other": "{n} appareils sur batterie",
        },
        "day": {"one": "{n} jour", "other": "{n} jours"},
    },
    "pl": {
        "entity": {"one": "{n} encję", "few": "{n} encje", "many": "{n} encji"},
        "device": {
            "one": "{n} urządzenie",
            "few": "{n} urządzenia",
            "many": "{n} urządzeń",
        },
        "battery_device": {
            "one": "{n} urządzenie na baterie",
            "few": "{n} urządzenia na baterie",
            "many": "{n} urządzeń na baterie",
        },
        "day": {"one": "{n} dzień", "few": "{n} dni", "many": "{n} dni"},
    },
    "es": {
        "entity": {"one": "{n} entidad", "other": "{n} entidades"},
        "device": {"one": "{n} dispositivo", "other": "{n} dispositivos"},
        "battery_device": {
            "one": "{n} dispositivo con batería",
            "other": "{n} dispositivos con batería",
        },
        "day": {"one": "{n} día", "other": "{n} días"},
    },
    "pt": {
        "entity": {"one": "{n} entidade", "other": "{n} entidades"},
        "device": {"one": "{n} dispositivo", "other": "{n} dispositivos"},
        "battery_device": {
            "one": "{n} dispositivo a bateria",
            "other": "{n} dispositivos a bateria",
        },
        "day": {"one": "{n} dia", "other": "{n} dias"},
    },
    "pt-BR": {
        "entity": {"one": "{n}", "other": "{n}"},
        "device": {"one": "{n} dispositivo", "other": "{n} dispositivos"},
        "battery_device": {
            "one": "dispositivos com bateria: {n}",
            "other": "dispositivos com bateria: {n}",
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
    form = forms.get(plural_category(lang, n)) or forms["other"]
    return form.format(n=n)


RUN_FAILED_RULE: Final = "Run Failed"


def incident_title(lang: str, incident: Incident, *, monitor: bool = True) -> str:
    """'<monitor>: <what>', with WatchFor's cron wording made human.

    A heartbeat created by Home Assistant fails through ``/fail`` with the
    reason in the ping body; WatchFor calls that rule "Run Failed", which
    reads like a broken cron job. Home Assistant says "Problem reported".
    """
    what = incident.rule_name or incident.message or "Incident"
    if incident.rule_name == RUN_FAILED_RULE:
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
    entry = er.async_get(hass).async_get(state.entity_id)
    device_class = state.attributes.get("device_class")
    try:
        return async_translate_state(
            hass,
            state.state,
            state.domain,
            entry.platform if entry else None,
            entry.translation_key if entry else None,
            str(device_class) if device_class else None,
        )
    except Exception:  # noqa: BLE001 - translations not loaded: raw state
        return state.state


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
