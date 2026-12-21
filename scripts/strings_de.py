"""German strings (writes translations/de.json; keys must mirror English).

Home Assistant terms followed (HA frontend 20261125.5 + core 2026.12.2, de):
  Einstellungen › Geräte & Dienste, Integrationen, Entitäten, Geräte, Bereiche,
  Etagen, Labels, Reparaturen, Automationen, Dashboards, Seitenleiste, Backups,
  Konfigurieren, Neu konfigurieren, Integration hinzufügen, Systemzustand,
  Konversationsagent, Zeitzone, Nicht verfügbar, Unbekannt, Pausiert, Quittiert.
  Config-flow buttons: Submit = „OK“, Skip and finish = „Überspringen und fertigstellen“.
  Address: informal „du“, like HA's German strings. Quotes: „…“.
WatchFor words: monitor = Monitor, watch = Wächter, incident = Vorfall,
  acknowledge = quittieren, resolve = lösen, heartbeat = Heartbeat,
  maintenance = Wartung, uptime = Verfügbarkeit, host = Server, plan = Tarif,
  probe = Prüfserver, alert = Alarm / alarmieren.
"""

from translation_tools import write_language

entry_fields = {
    "config_entry_id": {
        "name": "WatchFor-Organisation",
        "description": "Nur nötig, wenn Home Assistant mit mehr als einer WatchFor-Organisation verbunden ist.",
    }
}
device_field = {
    "name": "Monitor",
    "description": "Der WatchFor-Monitor (Gerät), auf den die Aktion wirkt.",
}
monitor_id_field = {
    "name": "Monitor-ID",
    "description": "ID des WatchFor-Monitors, falls du kein Gerät auswählst.",
}
incident_field = {
    "name": "Vorfall-ID",
    "description": "Die Nummer des Vorfalls. Automationen erhalten sie aus dem Ereignis `watchfor_incident` (`trigger.event.data.incident_id`).",
}
status_states = {
    "up": "Online",
    "degraded": "Eingeschränkt",
    "down": "Ausgefallen",
    "paused": "Pausiert",
    "unknown": "Unbekannt",
}
event_states = {
    "incident_opened": "Eröffnet",
    "incident_acknowledged": "Quittiert",
    "incident_resolved": "Gelöst",
}
reason = {"reason": {"name": "Grund"}}

alive_description = "Alarmiert dich innerhalb von Minuten von außen, wenn Home Assistant, der Strom oder das Internet ausfällt. Geplante Neustarts lösen nie einen Alarm aus."
system_health_description = "Alarmiert, wenn Updates 2 Wochen lang warten, Reparaturen offen sind oder eine Integration nicht geladen werden kann."
ignore_orphaned = "Geräte nicht laufender Integrationen ignorieren"
ignore_orphaned_description = "Geräte einer deaktivierten, nicht geladenen oder entfernten Integration bleiben dauerhaft „Nicht verfügbar“: Das sind Überbleibsel, keine ausgefallenen Geräte."
mcp_section = {
    "advanced": {
        "name": "Erweitert: alle WatchFor-Tools",
        "data": {"prepare_mcp": "WatchFor-Anmeldung für den MCP-Client vorbereiten"},
        "data_description": {
            "prepare_mcp": "Verbindet den eigenen MCP-Server von WatchFor ({mcp_url}) über die Home-Assistant-Integration „Model Context Protocol“. **Vorsicht:** Die KI von Home Assistant bekommt dann alle WatchFor-Tools mit den Rechten deines Kontos, auch zum Löschen von Monitoren, Alarmregeln und Statusseiten. Home Assistant hält diese Tools weder auf noch fragt es nach, und jeder, der mit diesem Assistenten spricht – auch per Sprache –, kann sie nutzen. Home Assistant bereitet die Anmeldung vor; danach fügst du diese Integration hinzu und trägst die Adresse ein."
        },
    }
}
created_tail = "Alarme gehen dorthin, wohin auch deine WatchFor-Benachrichtigungen gehen (standardmäßig per E-Mail). Im [WatchFor-Dashboard]({dashboard_url}) kannst du Slack, Telegram, Discord, ntfy oder einen anderen der 16 Kanaltypen hinzufügen. [Was dein Zuhause verlässt]({privacy_url}).\n\nWenn Home Assistant dich jetzt bittet, Geräte zu benennen und Bereiche zuzuweisen, kannst du einfach **Überspringen und fertigstellen** wählen."
use_api_key = "Verwende stattdessen einen API-Schlüssel."
retry_or_key = "Versuche es erneut oder verwende einen API-Schlüssel."

S = {
    "config": {
        "flow_title": "WatchFor: {name}",
        "step": {
            "user": {
                "title": "WatchFor verbinden",
                "description": "WatchFor überwacht dein Zuhause von außen: Fällt Home Assistant, der Strom oder das Internet aus, bekommst du trotzdem einen Alarm. Außerdem zeigt es deine WatchFor-Monitore in Home Assistant an.\n\nNoch kein Konto? Bei der Anmeldung kannst du kostenlos eins erstellen.",
                "menu_options": {
                    "oauth": "Mit WatchFor anmelden (oder kostenloses Konto erstellen)",
                    "api_key": "API-Schlüssel verwenden",
                },
                "menu_option_descriptions": {
                    "oauth": "Empfohlen. Öffnet watchfor.io: Du meldest dich an oder registrierst dich, erlaubst den Zugriff und bist sofort wieder hier.",
                    "api_key": "Füge einen Schlüssel aus WatchFor → Settings → API keys ein.",
                },
            },
            "auth": {
                "title": "Bei WatchFor anmelden",
                "description": "Ein WatchFor-Fenster öffnet sich. Melde dich an – oder erstelle ein kostenloses Konto – und erlaube Home Assistant den Zugriff. Danach bist du sofort wieder hier.",
            },
            "api_key": {
                "title": "API-Schlüssel einfügen",
                "description": "Erstelle einen Schlüssel in WatchFor: [Settings → API keys]({keys_url}). Wähle die Berechtigung **Read + write**, damit Home Assistant seine Heartbeat-Monitore anlegen und Vorfälle quittieren kann.\n\nKein WatchFor-Konto? [Erstelle ein kostenloses]({signup_url}).",
                "data": {"api_key": "API-Schlüssel"},
                "data_description": {
                    "api_key": "Beginnt mit wf_live_. Er wird nur in Home Assistant gespeichert und nie wieder angezeigt."
                },
                "sections": {
                    "advanced": {
                        "name": "Erweitert",
                        "data": {"server": "WatchFor-Server"},
                        "data_description": {
                            "server": "Behalte den Standardwert (watchfor.io) bei, außer du nutzt einen anderen WatchFor-Server."
                        },
                    }
                },
            },
            "read_only": {
                "title": "Dieser Schlüssel kann nur lesen",
                "description": "Mit einem Nur-Lese-Schlüssel siehst du deine WatchFor-Monitore in Home Assistant, aber WatchFor kann dieses Zuhause nicht überwachen (dafür braucht es einen Schlüssel mit der Berechtigung **Read + write**), und Aktionen wie das Quittieren von Vorfällen funktionieren nicht.\n\nDu kannst [einen Schlüssel mit Schreibzugriff erstellen]({keys_url}) und ihn später über ⋮ → Neu konfigurieren bei der Integration austauschen. Nur mit Lesezugriff fortfahren?",
            },
            "organization": {
                "title": "Welche Organisation?",
                "description": "Dein WatchFor-Konto gehört zu mehreren Organisationen. Wähle die, die dieses Zuhause verwenden soll.",
                "data": {"organization": "Organisation"},
            },
            "package": {
                "title": "Was soll WatchFor überwachen?",
                "description": "Alles ist schon angehakt – wähle einfach **OK**, und die Überwachung startet. Du kannst das jederzeit unter „Konfigurieren“ ändern.\n\n**Dein Zuhause vom Internet aus:** {outside}\n**In diesem Zuhause gefunden:** {found}; {batteries}.\n**Tarif:** {plan} – {used} von {limit} Monitoren belegt, {free_slots} frei. Jeder Wächter unten belegt einen Monitor.\n\nNur was du auswählst, verlässt dein Zuhause – und nur als kurzer Grund, wenn etwas nicht stimmt ([was dein Zuhause verlässt]({privacy_url})).",
                "data": {
                    "alive": "Home Assistant ist online",
                    "backups": "Backups",
                    "device_health": "Gerätezustand",
                    "system_health": "Systemzustand",
                    "zigbee": "Zigbee-Koordinator",
                    "suggestions": "Auch diese von außen überwachen",
                    "check_reachable": "Prüfen, ob mein Home Assistant aus dem Internet erreichbar ist",
                    "show_monitors": "Meine WatchFor-Monitore und -Server in Home Assistant anzeigen",
                    "sidebar_dashboard": "WatchFor in der Seitenleiste anzeigen",
                    "monitor_scope": "Welche Monitore",
                },
                "data_description": {
                    "alive": alive_description,
                    "backups": "Alarmiert, wenn ein automatisches Backup fehlschlägt oder 3 Tage lang keins gelungen ist. Nur angehakt, wenn automatische Backups eingerichtet sind (Einstellungen › System › Backups) – sonst gäbe es sofort einen Alarm.",
                    "device_health": "Alarmiert, wenn Geräte ausfallen (15 Min. nicht verfügbar) oder eine Batterie unter 20 % sinkt.",
                    "system_health": system_health_description,
                    "zigbee": "Ein Alarm, wenn die Zigbee2MQTT-Bridge oder ZHA 2 Minuten lang ausfällt – statt eines Alarms für jedes Zigbee-Gerät.",
                    "suggestions": "Fertige Wächter für die gefundenen Sensoren. Jeder ist ein WatchFor-Monitor.",
                    "check_reachable": "Sendet deine Internetadresse einmalig an die Prüfserver von WatchFor, um sie zu testen. Lass es aus, wenn du das nicht möchtest.",
                    "show_monitors": "Jeder Monitor wird zu einem Gerät mit Problemsensor, Vorfall-Ereignis, Pausenschalter und „Jetzt prüfen“-Taste.",
                    "sidebar_dashboard": "Fügt der Seitenleiste ein WatchFor-Dashboard hinzu. Es baut sich selbst auf; du kannst es wie jedes Dashboard bearbeiten oder ausblenden.",
                    "monitor_scope": "Deine Organisation hat {monitors} Monitore. Damit Home Assistant schnell bleibt, zeig nur die Monitore mit dem Tag home-assistant an (Probleme aller Monitore erscheinen weiterhin in der WatchFor-Karte und den Sensoren).",
                },
                "sections": {
                    "advanced": {
                        "name": "Erweitert",
                        "data": {
                            "device_integrations": "Gerätezustand überwacht Geräte von",
                            "ignore_orphaned": ignore_orphaned,
                            "extra_tags": "Zusätzliche Tags",
                        },
                        "data_description": {
                            "device_integrations": "Entferne den Haken bei Integrationen, die dir egal sind, z. B. bei einer, die du gerade entfernst.",
                            "ignore_orphaned": ignore_orphaned_description,
                            "extra_tags": "Werden jedem hier angelegten Monitor hinzugefügt, z. B. um mehrere Zuhause zu gruppieren.",
                        },
                    }
                },
            },
            "outside": {
                "title": "Dein Zuhause vom Internet aus",
                "description": "{result}",
                "data": {
                    "outside_checks": "Meine Fernzugriffsadresse von außen prüfen"
                },
                "data_description": {
                    "outside_checks": "Eine HTTPS-Prüfung alle 5 Minuten und eine Prüfung des Zertifikatsablaufs von {region} aus, der Prüfregion, die dir am nächsten liegt. Belegt 2 Monitore."
                },
            },
            "reauth_confirm": {
                "title": "Erneut bei WatchFor anmelden",
                "description": "Die WatchFor-Anmeldung für {organization} ist abgelaufen. Melde dich erneut an, damit die Monitore in Home Assistant aktuell bleiben. (Home Assistant hat in der Zwischenzeit weiter seine Heartbeats an WatchFor gesendet.)",
            },
        },
        "progress": {
            "analyze": "Tarif, Geräte und Erreichbarkeit von Home Assistant aus dem Internet werden geprüft… (ein paar Sekunden)",
        },
        "error": {
            "invalid_server": "Verwende eine https://-Adresse (einfaches http nur für einen Server auf diesem Computer).",
            "invalid_auth": "Dieser Schlüssel funktioniert nicht. Stelle sicher, dass du den ganzen Schlüssel kopiert hast und er nicht widerrufen wurde.",
            "cannot_connect": "WatchFor ist nicht erreichbar. Prüfe die Internetverbindung von Home Assistant und versuche es erneut.",
            "plan_limit": "Dafür braucht es {needed} Monitore, dein Tarif hat aber nur {free_slots} frei. Entferne ein paar Haken oder wähle einen größeren Tarif.",
            "unknown": "Etwas Unerwartetes ist schiefgelaufen. Versuche es erneut.",
        },
        "abort": {
            "already_configured": "Diese WatchFor-Organisation ist bereits verbunden.",
            "reauth_successful": "Erneut angemeldet. Alles läuft wieder normal.",
            "reconfigure_successful": "Gespeichert.",
            "wrong_organization": "Dieser Schlüssel oder dieses Konto gehört zu einer anderen WatchFor-Organisation. Verwende einen Schlüssel oder ein Konto der ursprünglich verbundenen Organisation.",
            "oauth_unavailable": f"Die Anmeldung mit WatchFor ist gerade nicht verfügbar. {use_api_key}",
            "no_organization": "Dein WatchFor-Konto hat noch keine Organisation. Schließe die Registrierung auf watchfor.io ab und füge die Integration dann erneut hinzu.",
            "cannot_connect": "WatchFor ist nicht erreichbar. Versuche es in einer Minute erneut.",
            "user_rejected_authorize": f"Du hast den Zugriff in WatchFor nicht erlaubt. {retry_or_key}",
            "oauth_error": f"Die Anmeldung bei WatchFor hat nicht geklappt. {retry_or_key}",
            "oauth_failed": f"Die Anmeldung bei WatchFor hat nicht geklappt. {retry_or_key}",
            "oauth_unauthorized": f"WatchFor hat die Anmeldung nicht akzeptiert. {retry_or_key}",
            "oauth_timeout": f"WatchFor hat zu lange nicht geantwortet. {retry_or_key}",
            "authorize_url_timeout": f"WatchFor hat zu lange nicht geantwortet. {retry_or_key}",
            "no_url_available": f"Home Assistant kennt seine eigene Adresse nicht, daher kann die Anmeldung nicht hierher zurückkehren. {use_api_key}",
            "missing_configuration": f"Die Anmeldung mit WatchFor ist nicht eingerichtet. {use_api_key}",
            "missing_credentials": f"Die Anmeldung mit WatchFor ist nicht eingerichtet. {use_api_key}",
            "oauth_implementation_unavailable": f"Die Anmeldung mit WatchFor ist gerade nicht verfügbar. {use_api_key}",
        },
        "create_entry": {
            "created": "WatchFor überwacht jetzt dein Zuhause. In WatchFor angelegt:\n{created}\n\n"
            + created_tail,
            "created_partial": "WatchFor überwacht jetzt dein Zuhause. In WatchFor angelegt:\n{created}\n\nNicht angelegt:\n{failed}\n\n"
            + created_tail,
            "default": "WatchFor ist verbunden.",
        },
    },
    "options": {
        "step": {
            "init": {
                "title": "WatchFor",
                "menu_options": {
                    "add_watch": "Wächter hinzufügen",
                    "manage_watches": "Wächter bearbeiten oder entfernen",
                    "sensor_groups": "Sensorgruppen: WatchFor bewertet",
                    "presets": "Eingebaute Wächter (online, Backups, Geräte, System, Zigbee)",
                    "devices": "Gerätezustand und Zigbee",
                    "monitors": "In Home Assistant angezeigte Monitore",
                    "ai": "KI-Assistenten verbinden",
                    "advanced": "Erweiterte Einstellungen",
                },
                "menu_option_descriptions": {
                    "add_watch": "Alarm von außen, wenn zu Hause etwas nicht stimmt – ein Wasserleck, eine offen gelassene Tür, ein zu warmer Gefrierschrank.",
                    "manage_watches": "Die Regel eines Wächters ändern oder ihn entfernen.",
                    "sensor_groups": "Wächter, die WatchFor anhand der Sensorwerte bewertet, und welche Sensoren Home Assistant sendet.",
                    "presets": "Die fertigen Wächter ein- oder ausschalten.",
                    "devices": "Welche Integrationen der Gerätezustand überwacht, welche Überbleibsel ignoriert werden, Zigbee-Koordinatoren.",
                    "monitors": "Welche WatchFor-Monitore hier zu Geräten werden, und das Dashboard in der Seitenleiste.",
                    "ai": "Frag einen KI-Assistenten „Was ist ausgefallen?“ oder lass ihn Vorfälle quittieren.",
                    "advanced": "Zeiten, Schwellenwerte, ignorierte Geräte und was beim Entfernen passiert.",
                },
            },
            "add_watch": {
                "title": "Wächter hinzufügen",
                "description": "Wähle irgendetwas in deinem Zuhause – Entitäten, Geräte, Bereiche, Etagen oder Labels – und sag WatchFor, wann es alarmieren soll. WatchFor alarmiert von außen, daher klappt es auch, wenn dein Smartphone dein Zuhause nicht erreicht. Personen, Smartphones und Standortsensoren werden nur einbezogen, wenn du sie einzeln auswählst.",
                "data": {
                    "name": "Name",
                    "target": "Was überwacht werden soll",
                    "integration": "Nur Entitäten dieser Integration",
                    "condition": "Alarmieren, wenn",
                },
                "data_description": {
                    "name": "Wird in Alarmen angezeigt, z. B. „Gefrierschrank zu warm“.",
                    "target": "Bereiche, Etagen, Labels und Geräte schließen ihre Entitäten ein – auch später hinzugefügte.",
                    "integration": "Optional, z. B. mqtt für Zigbee2MQTT-Geräte.",
                    "condition": "Was als Problem gilt.",
                },
            },
            "watch_details": {
                "title": "Einstellungen der Bedingung",
                # QA 0.7.1: how urgent is set in WatchFor per group (describe.py).
                "description": "{urgency}",
                "data": {
                    "below_value": "Unter",
                    "above_value": "Über",
                    "state": "Zustand",
                    "value": "Wert",
                    "attribute": "Attribut",
                    "for_minutes": "Dauert mindestens",
                    "stale_hours": "Keine Meldung seit mehr als",
                    "stale_basis": "Als Lebenszeichen gilt",
                },
                "data_description": {
                    "below_value": "Eine Zahl in der Einheit der Entität, z. B. 20 für 20 %.",
                    "above_value": "Eine Zahl in der Einheit der Entität, z. B. -12 für einen Gefrierschrank.",
                    "state": "Wähle den Zustand so, wie die Entität ihn anzeigt – bei einer Tür „Geöffnet“ oder „Geschlossen“.",
                    "value": "Der Attributwert, bei dem alarmiert wird.",
                    "attribute": "So, wie es in den Details der Entität unter „Attribute“ steht.",
                    "for_minutes": "Kurze Aussetzer ignorieren: Nur alarmieren, wenn es so lange anhält.",
                    "stale_basis": "Woran zu erkennen ist, dass die Entität noch lebt.",
                },
            },
            "watch_schedule": {
                "title": "Tägliche Frist",
                # QA 0.7.1: how urgent is set in WatchFor per group (describe.py).
                "description": "{urgency}",
                "data": {
                    "deadline": "Frist (jeden Tag)",
                    "trigger": "Was passieren muss",
                    "for_minutes": "Nachfrist",
                },
                "data_description": {
                    "deadline": "In der Zeitzone von Home Assistant.",
                    "trigger": "Eine der ausgewählten Automationen läuft, das Ausgewählte ändert seinen Zustand oder ein eigenes Ereignis wird ausgelöst.",
                    "for_minutes": "WatchFor alarmiert so viele Minuten nach der Frist, wenn es dann immer noch nicht passiert ist.",
                },
            },
            "watch_event": {
                "title": "Welches Ereignis?",
                "data": {"event_type": "Ereignistyp"},
                "data_description": {
                    "event_type": "Der event_type, den deine Automation oder dein Skript auslöst, z. B. backup_finished."
                },
            },
            "watch_state_to": {
                "title": "Welcher Zustand?",
                "data": {"state": "Zustand, der erreicht werden muss"},
                "data_description": {"state": "Leer lassen, wenn jede Änderung zählt."},
            },
            "watch_confirm": {
                "title": "Passt das so?",
                "description": "**{preview}**\n\nDieser Wächter umfasst derzeit {count}. Beim Speichern wird ein WatchFor-Monitor angelegt.",
            },
            "watch_confirm_private": {
                "title": "Passt das so?",
                "description": "**{preview}**\n\nDieser Wächter umfasst derzeit {count}. Beim Speichern wird ein WatchFor-Monitor angelegt.\n\n🔒 Dieser Wächter umfasst eine Person, ein Smartphone oder einen Standortsensor. WatchFor erfährt nur, dass die Regel zutrifft – niemals, wo sich jemand aufhält.",
            },
            "sensor_groups": {
                "title": "Sensorgruppen: WatchFor bewertet",
                "description": "WatchFor bewertet diese Wächter mit den in WatchFor eingerichteten Sensorgruppen (Wasserleck, Rauch, Batterien, Geräte offline …). Home Assistant sendet die Werte der aufgeführten Sensoren – alle paar Minuten, Änderungen bei Wasser, Rauch, Gas und CO sofort – und bewertet diese Wächter nicht mehr selbst. Jeder Name öffnet die Regeln dieses Wächters in WatchFor.\n\n{watches}\n\nPro Sensor gesendet: Name, Entitäts-ID (außer in den erweiterten Einstellungen ausgeschaltet), Bereich, Typ, Wert oder Zustand, Einheit und wann er sich geändert hat. Bewegungs-, Belegungs- und Anwesenheitssensoren und andere Sensoren ohne sendenswerten Wert: nur, ob sie online sind. Nie gesendet: Attribute, Personen, Telefone, Orte. [Was dein Zuhause verlässt]({privacy_url})",
            },
            "manage_watches": {
                "title": "Wächter bearbeiten oder entfernen",
                "data": {"watch": "Wächter", "action": "Was tun"},
            },
            "presets": {
                "title": "Eingebaute Wächter",
                "data": {
                    "alive": "Home Assistant ist online",
                    "backups": "Backups",
                    "device_health": "Gerätezustand",
                    "system_health": "Systemzustand",
                    "zigbee": "Zigbee-Koordinator",
                    "remove_mode": "Wenn du einen ausschaltest",
                },
                "data_description": {
                    "alive": alive_description,
                    "backups": "Alarmiert, wenn ein automatisches Backup fehlschlägt oder 3 Tage lang keins gelungen ist. Setzt automatische Backups voraus (Einstellungen › System › Backups).",
                    "device_health": "Alarmiert, wenn Geräte ausfallen oder eine Batterie schwach wird (Grenzwerte unter „Erweiterte Einstellungen“).",
                    "system_health": system_health_description,
                    "zigbee": "Ein Alarm, wenn die Zigbee2MQTT-Bridge oder ZHA 2 Minuten lang ausfällt; der Gerätezustand listet dann nicht jedes einzelne Zigbee-Gerät auf.",
                    "remove_mode": "Was mit dem WatchFor-Monitor eines ausgeschalteten Wächters passiert.",
                },
            },
            "devices": {
                "title": "Gerätezustand und Zigbee",
                "description": "Der Gerätezustand meldet zwei Dinge: **Geräte, die offline gehen** (länger nicht verfügbar) und **schwache Batterien**. Wähle für beides die Integrationen aus – die Zahlen zeigen, wie viele Geräte jede hier hat. Smartphones (Mobile App) sind bei neuen Installationen von der Batterieprüfung ausgenommen: Ein fast leerer Smartphone-Akku ist normal. Deaktivierte oder entfernte Integrationen werden automatisch ignoriert.",
                "data": {
                    "scope_quick": "Schnellauswahl",
                    "battery_integrations": "Schwache Batterien: Batterien prüfen von",
                    "device_integrations": "Offline-Geräte: Geräte überwachen von",
                    "ignore_orphaned": ignore_orphaned,
                    "ignore_media_devices": "Fernseher, Lautsprecher und Konsolen nicht als offline zählen",
                    "coordinators": "Zu überwachende Zigbee-Koordinatoren",
                },
                "data_description": {
                    "scope_quick": "„Listen unten beibehalten“ nutzt deine Haken; die anderen Optionen ersetzen beim Absenden beide Listen.",
                    "battery_integrations": "Es zählen nur Integrationen, die auch oben angehakt sind. Später hinzugefügte Integrationen werden ebenfalls geprüft.",
                    "device_integrations": "Später hinzugefügte Integrationen werden ebenfalls überwacht.",
                    "ignore_orphaned": ignore_orphaned_description,
                    "ignore_media_devices": "Sie sind oft ausgeschaltet. In den Details des Gerätezustands stehen sie weiter, als „nicht gezählt“.",
                    "coordinators": "Wird vom Wächter „Zigbee-Koordinator“ verwendet (Eingebaute Wächter). Eine ZHA-Integration, die seit dem Start von Home Assistant noch nie lief, zählt nicht – sie meldet der Systemzustand.",
                },
            },
            "monitors": {
                "title": "In Home Assistant angezeigte Monitore",
                "description": "Weniger angezeigte Monitore halten Home Assistant schnell. Probleme aller Monitore erreichen weiterhin die WatchFor-Karte und die Organisationssensoren.",
                "data": {
                    "monitor_scope": "Anzeigen",
                    "monitor_tags": "Tags",
                    "show_hosts": "Server anzeigen (Hosts)",
                    "sidebar_dashboard": "WatchFor in der Seitenleiste anzeigen",
                    "monitors_visible_to": "Wer Monitore und Vorfälle sieht",
                },
                "data_description": {
                    "monitor_tags": "Gilt, wenn nur Monitore mit diesen Tags angezeigt werden.",
                    "sidebar_dashboard": "Das WatchFor-Dashboard, das diese Integration hinzugefügt hat. Ausschalten entfernt dieses Dashboard; selbst erstellte Dashboards werden nie angerührt.",
                    "monitors_visible_to": "Nur Administratoren: Andere Home-Assistant-Benutzer und Sprachassistenten sehen in der WatchFor-Karte, im Seitenleisten-Dashboard und in Assist nur den Zustand deines Zuhauses (die Wächter und ihre Zustände), und Logbuch und Vorfallereignisse nennen keinen Monitor. Home Assistant kann Entitäten nicht vor einzelnen Benutzern verbergen, daher bleiben die WatchFor-Geräte für alle sichtbar: jeder hier angezeigte Monitor und Server sowie die Organisation mit Name, Zahlen, Vorfallereignissen und Wartungskalender. „Keine“ oben entfernt die Monitore und Server.",
                },
            },
            "ai": {
                "title": "KI-Assistenten verbinden",
                "description": "**Funktioniert bereits:** Dein KI-Assistent ({agents}) kann WatchFor lesen – frag ihn „Was ist ausgefallen?“ oder „Ist meine Website online?“. Damit er Vorfälle quittieren, Wartungen starten oder Wächter einrichten kann, schalte unter „Erweiterte Einstellungen“ **Assist darf Änderungen vornehmen** ein. Auch dann können das nur Home-Assistant-Administratoren, und der Assistent fragt vorher nach.",
                "sections": mcp_section,
            },
            "ai_no_agent": {
                "title": "KI-Assistenten verbinden",
                "description": "Noch kein KI-Konversationsagent vorhanden. Füge unter Einstellungen › Geräte & Dienste einen hinzu (OpenAI, Google Gemini, Anthropic, Ollama …), erlaube ihm, Home Assistant zu steuern, und frag ihn dann „Was ist ausgefallen?“. Der eingebaute Assist von Home Assistant ohne KI versteht diese Fragen nicht.",
                "sections": mcp_section,
            },
            "advanced": {
                "title": "Erweiterte Einstellungen",
                "data": {
                    "assist_actions": "Assist darf Änderungen vornehmen",
                    "voice_acknowledge": "Sprachassistenten dürfen Vorfälle quittieren",
                    "report_ok_items": "Fehlerfreie Sensoren in Berichte aufnehmen",
                    "send_entity_ids": "Entitäts-IDs mit den Sensorwerten senden",
                    "poll_interval": "WatchFor abfragen alle",
                    "silence_minutes": "Alarmieren, wenn Home Assistant länger still ist als",
                    "restart_grace_minutes": "Ein geplanter Neustart darf höchstens dauern",
                    "unavailable_minutes": "Ein Gerät gilt als ausgefallen nach",
                    "include_unknown": "„Unbekannt“ auch als ausgefallen zählen",
                    "battery_threshold": "Grenze für schwache Batterie",
                    "exclude_entities": "Diese Entitäten ignorieren",
                    "exclude_devices": "Diese Geräte ignorieren",
                    "update_days": "Updates dürfen warten",
                    "backup_max_age_hours": "Alarmieren, wenn das letzte Backup älter ist als",
                    "extra_tags": "Zusätzliche Tags für hier angelegte Monitore",
                    "remove_mode": "Wenn diese Integration entfernt wird",
                },
                "data_description": {
                    "assist_actions": "Erlaubt einem KI-Assistenten, Vorfälle zu quittieren, Wartungen zu starten und Wächter einzurichten, wenn ein Home-Assistant-Administrator darum bittet. Er fragt vorher nach, aber Text aus WatchFor könnte ihn täuschen – schalte das nur ein, wenn du es brauchst. Aus: Er kann WatchFor nur lesen.",
                    "voice_acknowledge": "Sprachassistenten wissen nicht, wer spricht, daher können sie WatchFor standardmäßig nur lesen. Schalte das ein, damit sie auch Vorfälle quittieren können – sonst nichts.",
                    "report_ok_items": "Jeder Bericht an WatchFor listet die überwachten Sensoren mit Problem auf; ist das an, auch die fehlerfreien (Name, Bereich, Zustand), bis 10 KB. Aus: nur Probleme und Anzahlen.",
                    "send_entity_ids": "Nur für Wächter, die WatchFor bewertet (Sensorgruppen): Die Berichte enthalten die Entitäts-ID jedes Sensors (z. B. binary_sensor.kitchen_leak), das hilft dem Support. Aus: nur ein nicht rückverfolgbarer Schlüssel (Namen werden weiter gesendet).",
                    "poll_interval": "Wie oft Home Assistant WatchFor nach Neuigkeiten fragt (alle 60 s ≈ 1–2 Anfragen pro Minute).",
                    "silence_minutes": "Der Wächter „Home Assistant online“ alarmiert, wenn WatchFor so lange nichts hört. Mit diesen Einstellungen und Ihrem Tarif alarmiert WatchFor nach etwa {alive_detect} Min. ohne Kontakt.",
                    "restart_grace_minutes": "Die längste Wartezeit nach einem Neustart. Ein geplanter Neustart öffnet ein Wartungsfenster dieser Länge, damit er keinen Alarm auslöst; es endet, sobald Home Assistant wieder da ist. Die Prüfungen bewerten, sobald alle Geräte, die vorher online waren, zurück sind, spätestens nach dieser Zeit.",
                    "unavailable_minutes": "Der Gerätezustand zählt ein Gerät als ausgefallen, wenn es so lange nicht verfügbar ist.",
                    "include_unknown": "Manche Integrationen zeigen „Unbekannt“ statt „Nicht verfügbar“, wenn ein Gerät ausgefallen ist.",
                    "battery_threshold": "Der Gerätezustand alarmiert, wenn eine Batterie darunter liegt.",
                    "exclude_entities": "Werden nie vom Gerätezustand oder Systemzustand gezählt.",
                    "exclude_devices": "Werden nie vom Gerätezustand gezählt – z. B. ein Gerät, das du absichtlich ausgesteckt hast.",
                    "update_days": "Der Systemzustand alarmiert, wenn ein Update länger wartet.",
                    "backup_max_age_hours": "Der Wächter „Backups“ alarmiert, wenn das letzte erfolgreiche automatische Backup älter ist.",
                    "extra_tags": "Werden jedem WatchFor-Monitor hinzugefügt, den diese Home-Assistant-Instanz anlegt, z. B. um mehrere Zuhause zu gruppieren.",
                    "remove_mode": "Was mit den WatchFor-Monitoren passiert, die diese Home-Assistant-Instanz angelegt hat.",
                },
            },
        },
        "error": {
            "attribute_private": "Standortattribute (Breitengrad, Adresse, …) können nicht überwacht werden – sie würden dein Zuhause verlassen.",
            "target_required": "Wähle mindestens eine Entität, ein Gerät, einen Bereich, eine Etage, ein Label oder eine Integration.",
            "plan_limit": "Dein WatchFor-Tarif hat keinen freien Monitor mehr. Entferne einen Wächter oder wähle einen größeren Tarif.",
            "forbidden": "WatchFor hat abgelehnt: Dieser Schlüssel oder dieses Konto darf keine Monitore anlegen (braucht Schreibzugriff).",
            "cannot_connect": "WatchFor ist nicht erreichbar. Versuche es erneut.",
        },
        "abort": {
            "ai_done": "Nichts geändert. Die WatchFor-Tools bleiben für deinen KI-Assistenten verfügbar.",
            "mcp_ready": "Bereit. Füge jetzt die Integration „Model Context Protocol“ hinzu (Einstellungen › Geräte & Dienste › Integration hinzufügen oder über [diesen Link]({start_url})), trage {mcp_url} ein, wähle **WatchFor**, wenn nach Zugangsdaten gefragt wird, und erlaube den Zugriff. Aktiviere sie dann in den Einstellungen deines Konversationsagenten.",
            "mcp_failed": "Die Anmeldung konnte nicht vorbereitet werden: {error}",
            "not_loaded": "WatchFor läuft gerade nicht (prüfe die Verbindung), daher können Wächter nicht geändert werden.",
        },
    },
    "selector": {
        "device_scope_quick": {
            "options": {
                "keep": "Listen unten beibehalten",
                "only_mqtt": "Nur MQTT (Zigbee2MQTT)",
                "none": "Keine (keine Offline-Geräte, keine Batterien)",
                "all": "Alle Integrationen",
            }
        },
        "monitors_visible_to": {
            "options": {
                "everyone": "Alle",
                "admins": "Nur Administratoren",
            }
        },
        "monitor_scope": {
            "options": {
                "all": "Alle Monitore",
                "tags": "Nur Monitore mit diesen Tags",
                "none": "Keine",
            }
        },
        "condition": {
            # Completes "Alarmieren, wenn …" (verb last).
            "options": {
                "below": "ein Wert unter … fällt",
                "above": "ein Wert über … steigt",
                "state_is": "der Zustand … ist",
                "state_not": "der Zustand nicht … ist",
                "unavailable": "es nicht verfügbar oder unbekannt ist",
                "stale": "es nichts mehr meldet",
                "attribute_is": "ein Attribut gleich … ist",
                "happens_by": "etwas bis zu einer Uhrzeit nicht passiert ist (täglich)",
            }
        },
        "stale_basis": {
            "options": {
                "last_reported": "Jede Meldung (auch derselbe Wert)",
                "last_updated": "Jede Aktualisierung",
                "last_changed": "Ein geänderter Wert",
            }
        },
        "trigger": {
            "options": {
                "state": "Das Ausgewählte ändert seinen Zustand",
                "automation": "Eine der ausgewählten Automationen läuft",
                "event": "Ein eigenes Ereignis wird ausgelöst",
            }
        },
        "watch_action": {
            "options": {
                "edit": "Bearbeiten",
                "remove_delete": "Entfernen und seinen WatchFor-Monitor löschen",
                "remove_pause": "Entfernen und seinen WatchFor-Monitor pausieren (Verlauf bleibt)",
                "remove_keep": "Entfernen, WatchFor-Monitor behalten",
            }
        },
        "remove_mode": {
            "options": {
                "delete": "Die angelegten Monitore löschen",
                "pause": "Sie pausieren (Verlauf bleibt)",
                "keep": "Weiterlaufen lassen",
            }
        },
    },
    "entity": {
        "binary_sensor": {
            "monitor_problem": {
                "name": "Status",
                "state_attributes": {
                    "status": {"name": "WatchFor-Status", "state": status_states},
                    "maintenance": {"name": "In Wartung"},
                    "last_check_failed": {
                        "name": "Letzte Prüfung fehlgeschlagen (nicht bestätigt)"
                    },
                    "reason": {"name": "Grund"},
                    "incident_id": {"name": "Vorfall"},
                    "incident_url": {"name": "Vorfall in WatchFor"},
                    "since": {"name": "Seit"},
                    "severity": {
                        "name": "Schweregrad",
                        "state": {"critical": "Kritisch", "warning": "Warnung"},
                    },
                    "locations": {"name": "Fehlgeschlagene Standorte"},
                    "last_incident_id": {"name": "Letzter Vorfall"},
                    "last_incident_reason": {"name": "Grund des letzten Vorfalls"},
                    "last_incident_since": {"name": "Letzter Vorfall begann"},
                    "last_incident_resolved_at": {"name": "Letzter Vorfall gelöst"},
                },
            },
            "host_online": {
                "name": "Online",
                "state_attributes": {
                    "status": {
                        "name": "WatchFor-Status",
                        "state": {
                            "online": "Online",
                            "stale": "Verspätet",
                            "offline": "Offline",
                            "never": "Nie gemeldet",
                        },
                    }
                },
            },
            "organization_problem": {"name": "Gesamtstatus"},
            "watch": {"state_attributes": reason},
            "watch_alive": {
                "name": "Home Assistant online",
                "state_attributes": reason,
            },
            "watch_backups": {"name": "Backups", "state_attributes": reason},
            "watch_device_health": {
                "name": "Gerätezustand",
                "state_attributes": reason,
            },
            "watch_system_health": {
                "name": "Systemzustand",
                "state_attributes": reason,
            },
            "watch_zigbee": {"name": "Zigbee-Koordinator", "state_attributes": reason},
        },
        "sensor": {
            "open_incidents": {
                "name": "Offene Vorfälle",
                "unit_of_measurement": "Vorfälle",
            },
            "monitors_down": {
                "name": "Ausgefallene Monitore",
                "unit_of_measurement": "Monitore",
            },
            "monitors_degraded": {
                "name": "Eingeschränkte Monitore",
                "unit_of_measurement": "Monitore",
            },
            "monitors_total": {"name": "Monitore"},
            "health_score": {"name": "Zustandswert"},
            "monitor_status": {"name": "WatchFor-Status", "state": status_states},
            "response_time": {"name": "Antwortzeit"},
            "uptime_30d": {"name": "Verfügbarkeit (30 Tage)"},
            "last_check": {"name": "Letzte Prüfung"},
            "ssl_days_left": {"name": "Zertifikat läuft ab in"},
            "ssl_expires": {"name": "Zertifikatsablauf"},
            "domain_days_left": {"name": "Domain läuft ab in"},
            "domain_expires": {"name": "Domainablauf"},
            "cpu": {"name": "CPU"},
            "memory": {"name": "Arbeitsspeicher"},
            "disk": {"name": "Datenträger"},
            "last_seen": {"name": "Zuletzt gesehen"},
        },
        "switch": {"monitoring": {"name": "Überwachung"}},
        "button": {"check_now": {"name": "Jetzt prüfen"}},
        "event": {
            "incident": {
                "name": "Vorfall",
                "state_attributes": {"event_type": {"state": event_states}},
            },
            "organization_incident": {
                "name": "Vorfall",
                "state_attributes": {"event_type": {"state": event_states}},
            },
        },
        "image": {"screenshot": {"name": "Letztes Bildschirmfoto"}},
        "calendar": {"maintenance": {"name": "Wartung"}},
    },
    # HA de device-automation wording: triggers "Sobald …", conditions "Wenn … ist", actions infinitive.
    "device_automation": {
        "trigger_type": {
            "went_down": "Sobald der Monitor ausfällt",
            "recovered": "Sobald der Monitor wieder online ist",
            "certificate_expires": "Sobald das Zertifikat innerhalb der angegebenen Tage abläuft",
            "domain_expires": "Sobald die Domain innerhalb der angegebenen Tage abläuft",
            "incident_opened": "Sobald ein Vorfall eröffnet wird",
            "incident_acknowledged": "Sobald ein Vorfall quittiert wird",
            "incident_resolved": "Sobald ein Vorfall gelöst wird",
            "went_offline": "Sobald der Server offline geht",
            "came_online": "Sobald der Server wieder online ist",
            "disk_above": "Sobald die Datenträgerbelegung den angegebenen Prozentwert übersteigt",
            "watch_problem": "Sobald {entity_name} ein Problem meldet",
            "watch_ok": "Sobald {entity_name} wieder OK ist",
        },
        "condition_type": {
            "is_down": "Wenn der Monitor ausgefallen ist",
            "is_up": "Wenn der Monitor online ist",
            "certificate_within": "Wenn das Zertifikat innerhalb der angegebenen Tage abläuft",
            "domain_within": "Wenn die Domain innerhalb der angegebenen Tage abläuft",
            "has_open_incident": "Wenn der Monitor einen offenen Vorfall hat",
            "is_offline": "Wenn der Server offline ist",
            "is_online": "Wenn der Server online ist",
            "disk_above": "Wenn die Datenträgerbelegung über dem angegebenen Prozentwert liegt",
            "watch_is_problem": "Wenn {entity_name} ein Problem meldet",
            "watch_is_ok": "Wenn {entity_name} OK ist",
        },
        "action_type": {
            "check_now": "Jetzt prüfen",
            "pause": "Überwachung pausieren",
            "resume": "Überwachung fortsetzen",
            "acknowledge": "Offenen Vorfall quittieren",
            "start_maintenance": "Wartung starten",
        },
        "extra_fields": {
            "days": "Tage",
            "percent": "Prozent",
            "duration": "Dauer",
            "for": "Für mindestens",
        },
        # days/percent are shared by triggers and conditions: "Greift" fits both ("Löst aus" would not).
        "extra_fields_descriptions": {
            "days": "Greift, wenn noch höchstens so viele Tage übrig sind (14 = zwei Wochen oder weniger).",
            "percent": "Greift, wenn die Datenträgerbelegung des Servers diesen Wert übersteigt.",
            "duration": "Dauer des Wartungsfensters in Minuten. Währenddessen werden Alarme zurückgehalten.",
            "for": "Erst auslösen, wenn der Zustand mindestens so lange besteht.",
        },
    },
    "exceptions": {
        "automation_device_missing": {
            "message": "Das WatchFor-Gerät {device_id} existiert nicht mehr oder ist noch nicht geladen."
        },
        "automation_entity_missing": {
            "message": "Das WatchFor-Gerät {device_id} hat keine aktivierte Entität {key}; aktiviere sie unter den Entitäten des Geräts."
        },
        "admin_required": {
            "message": "Nur ein Home-Assistant-Administrator kann WatchFor-Monitore ändern."
        },
        "auth_failed": {
            "message": "WatchFor hat den Schlüssel abgelehnt, oder die Anmeldung ist abgelaufen."
        },
        "organization_gone": {
            "message": "Dein WatchFor-Konto hat keinen Zugriff mehr auf diese Organisation."
        },
        "rate_limited": {
            "message": "WatchFor hat Home Assistant gebeten, weniger Anfragen zu senden; später wird es erneut versucht."
        },
        "update_failed": {
            "message": "Daten von WatchFor konnten nicht abgerufen werden: {error}"
        },
        "cannot_connect": {"message": "WatchFor ist nicht erreichbar: {error}"},
        "action_failed": {"message": "WatchFor konnte das nicht ausführen: {error}"},
        "forbidden": {
            "message": "Von WatchFor nicht erlaubt (Schlüssel braucht Schreibzugriff oder Tariflimit erreicht): {error}"
        },
        "conflict": {"message": "Gerade nicht möglich: {error}"},
        "entry_not_found": {
            "message": "Diese WatchFor-Organisation ist in Home Assistant nicht eingerichtet."
        },
        "entry_not_loaded": {"message": "WatchFor ist gerade nicht verbunden."},
        "entry_ambiguous": {
            "message": "Mehr als eine WatchFor-Organisation ist verbunden; wähle eine aus."
        },
        "not_a_monitor": {"message": "Gerät {device_id} ist kein WatchFor-Monitor."},
        "monitor_required": {
            "message": "Wähle einen Monitor (Gerät) aus oder gib eine Monitor-ID an."
        },
        "incident_required": {
            "message": "Gib eine Vorfall-ID an oder wähle den Monitor, dessen Vorfall du meinst."
        },
        "no_open_incident": {"message": "Dieser Monitor hat keinen offenen Vorfall."},
    },
    "issues": {
        "too_many_monitors": {
            "title": "{limit} von {total} WatchFor-Monitoren angezeigt",
            "description": "{organization} hat {total} Monitore; Home Assistant zeigt die ersten {limit}, um schlank zu bleiben. Wähle unter WatchFor → Konfigurieren → In Home Assistant angezeigte Monitore weniger aus (zum Beispiel nur Monitore mit dem Tag home-assistant).",
        },
        "plan_limit": {
            "title": "WatchFor-Tarif ausgeschöpft",
            "description": "WatchFor konnte keinen Monitor für {organization} anlegen: {error}\n\nEntferne einen Wächter unter „Konfigurieren“ oder wähle einen größeren WatchFor-Tarif; Home Assistant versucht es beim nächsten Neustart oder Neuladen erneut.",
        },
        "watch_entities_missing": {
            "title": "„{watch}“ überwacht Entitäten, die es nicht mehr gibt",
            "description": "Der Wächter „{watch}“ nennt {count} Entitäten, die Home Assistant nicht mehr hat: {entities}. Sie wurden entfernt oder umbenannt, also prüft sie niemand. Der Wächter beurteilt weiter die übrigen Entitäten; ist keine mehr übrig, meldet er WatchFor ein Problem.\n\nÖffnen Sie *Einstellungen › Geräte & Dienste › WatchFor › Konfigurieren › Wächter bearbeiten oder entfernen* und wählen Sie die Entitäten neu aus.",
        },
        "heartbeat_failed": {
            "title": "WatchFor-Monitor konnte nicht angelegt werden",
            "description": "Das Anlegen eines Monitors für {organization} ist fehlgeschlagen: {error}\n\nLade die Integration neu, um es erneut zu versuchen.",
        },
        "heartbeat_missing": {
            "title": "WatchFor-Monitor für „{watch}“ wurde gelöscht",
            "fix_flow": {
                "step": {
                    "confirm": {
                        "title": "Neu anlegen?",
                        "description": "Der WatchFor-Monitor hinter „{watch}“ existiert nicht mehr, daher kann dieser Wächter nicht alarmieren. Einen neuen anlegen?",
                    }
                },
                "abort": {
                    "failed": "Anlegen fehlgeschlagen: {error}",
                    "reports_through_home": "Nichts zu tun: „{watch}“ meldet jetzt über das Zuhause in WatchFor, der alte Monitor wird nicht mehr gebraucht.",
                },
            },
        },
        "entry_down": {
            "title": "{name} startet nicht: {devices} ohne Verbindung",
            "fix_flow": {
                "step": {
                    "init": {
                        "title": "{name} startet nicht",
                        "description": "{name} startet {since} nicht, daher {counted}. Wenn du dieses Gerät entfernt hast, lösche seinen Eintrag unter **Einstellungen › Geräte & Dienste** ([{integration} öffnen]({entry_url})), dann schließt sich die Warnung. Wenn es laufen sollte, prüfe Stromversorgung und Netzwerk.\n\nOder beende hier die Überwachung: nur seine Geräte werden ausgelassen (rückgängig unter „Konfigurieren“ › „Erweiterte Einstellungen“ › „Diese Geräte ignorieren“).",
                        "menu_options": {
                            "stop_watching": "{name} nicht mehr überwachen",
                        },
                    }
                },
                "abort": {"failed": "Konnte nicht geändert werden: {error}"},
            },
        },
        "matter_down": {
            "title": "{name} offline: {devices} ohne Verbindung",
            "fix_flow": {
                "step": {
                    "init": {
                        "title": "{name} offline",
                        "description": "{name} erreicht den Matter-Server {since} nicht, daher {counted}. Prüfe, ob die Matter-Server-App (Einstellungen › Apps) bzw. dein eigener Matter-Server läuft. Sobald er läuft, verbindet sich Home Assistant innerhalb von 10 Minuten von selbst; lade {name} unter **Einstellungen › Geräte & Dienste** ([öffnen]({entry_url})) neu, um sofort zu verbinden.\n\nOder beende hier die Überwachung seiner Geräte (rückgängig unter „Konfigurieren“).",
                        "menu_options": {
                            "stop_watching": "Geräte von {name} nicht mehr überwachen",
                        },
                    }
                },
                "abort": {"failed": "Konnte nicht geändert werden: {error}"},
            },
        },
        "zwave_down": {
            "title": "{name} offline: {devices} ohne Verbindung",
            "fix_flow": {
                "step": {
                    "init": {
                        "title": "{name} offline",
                        "description": "{name} erreicht Z-Wave JS {since} nicht, daher {counted}. Prüfe, ob die Z-Wave-JS-App (Einstellungen › Apps) bzw. dein eigener Z-Wave-JS-Server läuft und der Z-Wave-Stick eingesteckt ist. Sobald er läuft, verbindet sich Home Assistant innerhalb von 10 Minuten von selbst; lade {name} unter **Einstellungen › Geräte & Dienste** ([öffnen]({entry_url})) neu, um sofort zu verbinden.\n\nOder beende hier die Überwachung seiner Geräte (rückgängig unter „Konfigurieren“).",
                        "menu_options": {
                            "stop_watching": "Geräte von {name} nicht mehr überwachen",
                        },
                    }
                },
                "abort": {"failed": "Konnte nicht geändert werden: {error}"},
            },
        },
        "integration_down": {
            "title": "{name} läuft nicht: {devices} ohne Verbindung",
            "fix_flow": {
                "step": {
                    "init": {
                        "title": "{name} läuft nicht",
                        "description": "{name} startet {since} nicht, daher {counted}. {moved} (zum Beispiel Zigbee2MQTT), deaktiviere oder lösche {name} unter **Einstellungen › Geräte & Dienste** ([öffnen]({entry_url})), dann schließt sich die Warnung. Wenn {name} laufen sollte, prüfe seine Protokolle.\n\nOder beende hier die Überwachung seiner Geräte (rückgängig unter „Konfigurieren“).",
                        "menu_options": {
                            "stop_watching": "Geräte von {name} nicht mehr überwachen",
                        },
                    }
                },
                "abort": {"failed": "Konnte nicht geändert werden: {error}"},
            },
        },
        "abandoned_integration": {
            "title": "Wenn du {name} nicht mehr nutzt, beende die Überwachung",
            "fix_flow": {
                "step": {
                    "init": {
                        "title": "Nutzt du {name} nicht mehr?",
                        "description": "{count} Geräte von {name} sind schon länger als 6 Stunden offline{since}. Wenn du {name} nicht mehr nutzt (zum Beispiel nach dem Umstieg von ZHA auf Zigbee2MQTT), kann WatchFor die Überwachung beenden. Handelt es sich um einen Ausfall, überwache weiter.\n\nWenn du {name} in Home Assistant entfernst oder deaktivierst ([öffnen](/config/integrations/integration/{domain})), verschwindet diese Meldung ebenfalls. WatchFor entfernt oder deaktiviert nie eine andere Integration.",
                        "menu_options": {
                            "stop_watching": "{name} nicht mehr überwachen (Geräte und Batterien)",
                            "keep_watching": "{name} weiter überwachen (nicht mehr fragen)",
                        },
                    }
                },
                "abort": {"failed": "Konnte nicht geändert werden: {error}"},
            },
        },
    },
    "services": {
        "acknowledge_incident": {
            "name": "Vorfall quittieren",
            "description": "Quittiert einen offenen WatchFor-Vorfall, damit die Eskalation stoppt.",
            "fields": {
                "incident_id": incident_field,
                "device_id": device_field,
                **entry_fields,
            },
        },
        "resolve_incident": {
            "name": "Vorfall lösen",
            "description": "Markiert einen WatchFor-Vorfall als gelöst.",
            "fields": {
                "incident_id": incident_field,
                "device_id": device_field,
                **entry_fields,
            },
        },
        "pause_monitor": {
            "name": "Monitor pausieren",
            "description": "Pausiert einen WatchFor-Monitor (schließt seine offenen Vorfälle).",
            "fields": {
                "device_id": device_field,
                "monitor_id": monitor_id_field,
                **entry_fields,
            },
        },
        "resume_monitor": {
            "name": "Monitor fortsetzen",
            "description": "Setzt einen pausierten WatchFor-Monitor fort und führt eine Prüfung aus.",
            "fields": {
                "device_id": device_field,
                "monitor_id": monitor_id_field,
                **entry_fields,
            },
        },
        "check_now": {
            "name": "Jetzt prüfen",
            "description": "Führt sofort eine Prüfung eines WatchFor-Monitors aus.",
            "fields": {
                "device_id": device_field,
                "monitor_id": monitor_id_field,
                **entry_fields,
            },
        },
        "start_maintenance": {
            "name": "Wartung starten",
            "description": "Schaltet WatchFor-Alarme für eine Weile stumm, z. B. während du am Netzwerk arbeitest.",
            "fields": {
                "duration": {"name": "Dauer", "description": "Minuten (5 bis 43200)."},
                "name": {"name": "Name", "description": "Wird in WatchFor angezeigt."},
                "device_id": {
                    "name": "Monitore",
                    "description": "Leer lassen für alle in Home Assistant angezeigten Monitore.",
                },
                **entry_fields,
            },
        },
        "complete_maintenance": {
            "name": "Wartung beenden",
            "description": "Beendet jetzt eine von Home Assistant gestartete Wartung.",
            "fields": {
                "window_id": {
                    "name": "Wartungsfenster-ID",
                    "description": "Leer lassen, um alle von dieser Home-Assistant-Instanz gestarteten Wartungen zu beenden.",
                },
                **entry_fields,
            },
        },
    },
}

# ---------------------------------------------------------------- 0.5.0
# Sensors gone from Home Assistant; the Zigbee2MQTT Availability tip.
sensor_steps = {
    "sensor": {
        "title": "„{name}“ ist nicht mehr in Home Assistant",
        "description": "„{watch}“ hat **{name}** (`{entity_id}`) überwacht. Der Sensor wurde gelöscht, umbenannt oder neu gekoppelt, daher prüft WatchFor ihn nicht mehr.\n\nWas soll der Wächter tun?",
        "menu_options": {
            "use_suggestion": "Stattdessen {suggestion} verwenden",
            "replace": "Durch einen anderen Sensor ersetzen…",
            "remove": "Aus diesem Wächter entfernen",
            "wait": "Auf einen Sensor warten",
        },
        "menu_option_descriptions": {
            "use_suggestion": "{suggestion_id} scheint derselbe Sensor zu sein, neu gekoppelt oder kürzlich hinzugefügt.",
            "replace": "Wähle den Sensor, der seinen Platz einnimmt.",
            "remove": "Der Wächter prüft seine anderen Sensoren weiter. Bleibt keiner übrig, wartet er auf einen.",
            "wait": "Der Wächter bleibt still, bis ein neuer Sensor gewählt wird oder derselbe zurückkommt. Sein WatchFor-Monitor wird pausiert, der Verlauf bleibt erhalten.",
        },
    },
    "replace": {
        "title": "„{name}“ ersetzen",
        "description": "Wähle den Sensor, den „{watch}“ statt {name} überwachen soll. Angeboten werden Sensoren derselben Art; der beste Treffer ist schon eingetragen.",
        "data": {"replacement": "Neuer Sensor"},
    },
}
sensor_aborts = {
    "nothing_gone": "Nichts zu beheben: Die Sensoren sind zurück, oder der Wächter wurde geändert.",
    "failed": "Der Wächter konnte nicht geändert werden: {error}",
}
z2m_flow = {
    "step": {
        "init": {
            "title": "Verfügbarkeit in Zigbee2MQTT einschalten?",
            "description": "Zigbee2MQTT meldet nicht, wenn ein Batteriesensor verstummt – ein ausgefallener Wassermelder sähe also weiter in Ordnung aus. {count} deiner Sensoren hängen davon ab.\n\nVerfügbarkeit einschalten?",
            "menu_options": {
                "turn_on": "Einschalten",
                "in_z2m": "Ich mache das in Zigbee2MQTT",
                "not_now": "Nicht jetzt",
            },
        },
        "turn_on": {
            "title": "Verfügbarkeit einschalten",
            "description": "WatchFor bittet Zigbee2MQTT, die Verfügbarkeit einzuschalten. Dann wird ein Gerät, das sich nicht mehr meldet, als nicht verfügbar angezeigt, und deine Wächter bemerken es.\n\n- Batteriegeräte, die sich selten melden, können nach etwa {hours} Stunden als offline erscheinen. Diese Zeit kannst du in Zigbee2MQTT ändern (Einstellungen › Verfügbarkeit).\n- Damit das wirkt, muss Zigbee2MQTT neu starten.",
        },
        "restart": {
            "title": "Zigbee2MQTT neu starten?",
            "description": "Damit die Verfügbarkeit wirkt, muss Zigbee2MQTT neu starten (etwa 30 s ohne Zigbee). WatchFor behandelt das als geplant: keine Alarme, keine Durchsagen.",
            "menu_options": {"restart_now": "Jetzt neu starten", "later": "Später"},
        },
    },
    "abort": {
        "z2m_unknown": "Zigbee2MQTT ist von Home Assistant aus gerade nicht erreichbar. Versuch es noch einmal, sobald es läuft.",
        "z2m_failed": "Zigbee2MQTT hat es nicht angenommen: {error}",
        "z2m_restart_later": "Die Verfügbarkeit ist eingeschaltet und wirkt, sobald Zigbee2MQTT neu startet.",
        "z2m_in_z2m": "Öffne Zigbee2MQTT ([{url}]({url})) › Einstellungen › Verfügbarkeit und schalte sie ein. Dieser Hinweis verschwindet, sobald sie eingeschaltet ist.",
        "z2m_in_z2m_no_link": "Öffne Zigbee2MQTT › Einstellungen › Verfügbarkeit und schalte sie ein. Dieser Hinweis verschwindet, sobald sie eingeschaltet ist.",
        "z2m_not_now": "OK, nicht jetzt. WatchFor fragt nicht noch einmal danach.",
    },
}

S["options"]["step"]["init"]["menu_options"]["gone"] = "Wenn Sensoren verschwinden"
S["options"]["step"]["init"]["menu_option_descriptions"]["gone"] = (
    "Was ein Wächter tut, wenn ein Sensor gelöscht, umbenannt oder neu gekoppelt wird."
)
S["options"]["step"]["gone"] = {
    "title": "Wenn Sensoren verschwinden",
    "description": "Ein Sensor kann aus Home Assistant verschwinden: ein Gerät entfernt, eine Integration ersetzt (ZHA → Zigbee2MQTT), eine Entität umbenannt. Einem umbenannten Sensor folgt der Wächter von selbst; für die anderen Fälle entscheidest du hier.\n\nEin Vorfall funktioniert wie eine Aufgabe: Er bleibt offen, bis du den Sensor ersetzt, ihn aus dem Wächter entfernst oder den Wächter auf einen Sensor warten lässt. Löst du ihn in WatchFor, zählt das als „Auf einen Sensor warten“: Der Wächter wartet dann still, sein WatchFor-Monitor ist pausiert. Bei „Nur Benachrichtigung in Home Assistant“ wartet der Wächter sofort auf einen Sensor, und unter Reparaturen wirst du gefragt, was zu tun ist.",
    "data": {
        "gone_all": "Alle Sensoren eines Wächters sind weg",
        "gone_some": "Einige Sensoren eines Wächters sind weg",
        "gone_new_sensor": "Ein wartender Wächter findet denselben Sensor wieder",
    },
    "data_description": {
        "gone_all": "Der Wächter schützt nichts, bis du handelst. Ein Vorfall der Stufe Warnung ist in WatchFor sichtbar und zählt nicht gegen die Verfügbarkeit; ein entfernter Sensor wird nie über einen Lautsprecher angesagt.",
        "gone_some": "Der Wächter prüft die übrigen weiter.",
        "gone_new_sensor": "Dasselbe Gerät neu gekoppelt (gleiche Zigbee- oder Netzwerkadresse).",
    },
}
S["options"]["step"]["watch_details"]["data"]["gone_action"] = (
    "Wenn alle Sensoren dieses Wächters weg sind"
)
S["options"]["step"]["watch_details"]["data_description"]["gone_action"] = (
    "Zum Beispiel „Kritischer Vorfall“ für deinen einzigen Rauchmelder."
)
S["options"]["step"].update(sensor_steps)
S["options"]["abort"].update(sensor_aborts)
S["selector"]["watch_action"]["options"]["fix_sensors"] = "Fehlende Sensoren beheben"
S["selector"]["gone_all"] = {
    "options": {
        "critical": "Kritischer Vorfall",
        "warning": "Vorfall als Warnung",
        "notify": "Nur Benachrichtigung in Home Assistant",
    }
}
S["selector"]["gone_some"] = {
    "options": {
        "notice": "Ein Hinweis am Wächter und unter Reparaturen",
        "warning": "Vorfall als Warnung",
    }
}
S["selector"]["gone_new_sensor"] = {
    "options": {"ask": "Mich fragen", "auto": "Automatisch verwenden"}
}
S["selector"]["gone_action"] = {
    "options": {
        "default": "Wie unter „Wenn Sensoren verschwinden“ eingestellt",
        "critical": "Kritischer Vorfall",
        "warning": "Vorfall als Warnung",
        "notify": "Nur Benachrichtigung in Home Assistant",
    }
}
S["issues"]["heartbeat_missing"]["fix_flow"]["step"]["init"] = {
    "title": "Der WatchFor-Monitor von „{watch}“ wurde gelöscht",
    "description": "Der WatchFor-Monitor hinter „{watch}“ existiert nicht mehr, daher kann dieser Wächter nicht alarmieren.",
    "menu_options": {
        "confirm": "Monitor neu anlegen",
        "remove_watch": "Wächter entfernen",
    },
}
S["issues"]["watch_sensors_gone"] = {
    "title": "{watch}: „{entities}“ ist nicht mehr in Home Assistant",
    "fix_flow": {"step": dict(sensor_steps), "abort": dict(sensor_aborts)},
}
S["issues"]["watch_sensors_gone_many"] = {
    "title": "{watch}: {count} Sensoren sind nicht mehr in Home Assistant",
    "fix_flow": {"step": dict(sensor_steps), "abort": dict(sensor_aborts)},
}
S["issues"]["watch_waiting"] = {
    "title": "{watch} wartet auf einen Sensor",
    "fix_flow": {
        "step": {
            "init": {
                "title": "{watch} wartet auf einen Sensor",
                "description": "Alle Sensoren von „{watch}“ haben Home Assistant verlassen, daher wartet der Wächter auf einen Sensor: Nichts wird geprüft, sein WatchFor-Monitor ist pausiert, der Verlauf bleibt erhalten.",
                "menu_options": {
                    "pick": "Sensor wählen…",
                    "keep_waiting": "Weiter warten (keine Erinnerungen mehr)",
                    "remove_delete": S["selector"]["watch_action"]["options"][
                        "remove_delete"
                    ],
                    "remove_pause": S["selector"]["watch_action"]["options"][
                        "remove_pause"
                    ],
                },
                "menu_option_descriptions": {
                    "pick": "Der Wächter prüft ihn ab jetzt; sein WatchFor-Monitor läuft wieder.",
                    "keep_waiting": "Für den Fall, dass du später einen neuen Sensor koppelst.",
                },
            },
            "pick": {
                "title": "Sensor für {watch} wählen",
                "description": "Angeboten werden Sensoren derselben Art.",
                "data": {"replacement": "Sensor"},
            },
        },
        "abort": dict(sensor_aborts),
    },
}
S["issues"]["sensors_moved"] = {
    "title": "{count} Sensoren von {from} sind weg. Zu {to} umgezogen?",
    "fix_flow": {
        "step": {
            "init": {
                "title": "{count} Sensoren von {from} sind weg",
                "description": "Sieht so aus, als hättest du sie zu {to} umgezogen. Für {matched} davon hat WatchFor dasselbe Gerät gefunden:\n\n{rows}\n\nÜbernimm diese Treffer, geh sie einzeln durch oder lass die Wächter auf Sensoren warten.",
                "menu_options": {
                    "use_matches": "Treffer übernehmen (die anderen warten)",
                    "one_by_one": "Einzeln…",
                    "wait_all": "Auf Sensoren warten",
                },
            },
            **sensor_steps,
        },
        "abort": dict(sensor_aborts),
    },
}
S["issues"]["new_sensor"] = {
    "title": "„{watch}“ kann {new} statt {old} verwenden",
    "fix_flow": {
        "step": {
            "init": {
                "title": "Neuen Sensor verwenden?",
                "description": "`{entity_id}` scheint dasselbe Gerät zu sein, auf das der Wächter wartet. Verwenden? Der Wächter prüft es dann, und sein WatchFor-Monitor läuft wieder.",
            }
        },
        "abort": dict(sensor_aborts),
    },
}
S["issues"]["sensor_back"] = {
    "title": "„{watch}“: {old} ist wieder in Home Assistant",
    "fix_flow": {
        "step": {
            "init": {
                "title": "{old} wieder prüfen?",
                "description": "`{entity_id}` ist genau der Sensor, auf den der Wächter wartet, und wieder in Home Assistant. Wieder prüfen? Der Wächter prüft ihn dann, und sein WatchFor-Monitor läuft wieder.",
            }
        },
        "abort": dict(sensor_aborts),
    },
}
S["issues"]["z2m_availability"] = {
    "title": "Zigbee2MQTT meldet nicht, wenn ein Batteriesensor verstummt",
    "fix_flow": z2m_flow,
}
S["issues"]["z2m_restart"] = {
    "title": "Zigbee2MQTT muss neu starten, damit die Verfügbarkeit wirkt",
    "fix_flow": z2m_flow,
}


# ---- 0.6.0: one home, one channel (onboarding, battery levels, homes) ----
S["config"]["step"]["watched"] = {
    "title": "Fast geschafft",
    "description": "{headline} Das wird überwacht:\n{watched}\n\n{recipient}\n\n{result}\n\nAlles darunter ist freiwillig; du kannst es später in WatchFor ändern.",
    "menu_options": {
        "test_alert": "Testalarm senden",
        "telegram": "Alarme in Telegram",
        "app": "Alarme in der WatchFor-App",
        "email": "Alarme per E-Mail",
        "finish": "Einrichtung abschließen",
    },
    "menu_option_descriptions": {
        "test_alert": "Geht sofort raus, genau wie ein echter Alarm.",
        "telegram": "Öffnet den WatchFor-Bot: auf Start tippen, dann zurückkommen.",
        "app": "Push-Alarme auf deinem Handy.",
        "email": "An die E-Mail-Adresse deines WatchFor-Kontos.",
        "finish": "Das Zuhause erscheint in wenigen Sekunden in WatchFor.",
    },
}
S["config"]["step"]["app"] = {
    "title": "WatchFor-App",
    "description": "1. App installieren: [Google Play]({play_url}){qr}\n\nMelde dich mit deinem WatchFor-Konto an; Alarme für dieses Zuhause kommen dann als Push-Benachrichtigung. Mit **Absenden** geht es zurück.",
}
S["config"]["progress"]["telegram"] = (
    "Öffne [den WatchFor-Bot in Telegram]({link}) auf dem Handy oder Computer und tippe auf **Start**. Dieses Fenster geht von selbst weiter, sobald Telegram verbunden ist (bis zu 5 Minuten)."
)
S["config"]["create_entry"]["created_home_more"] = (
    "WatchFor überwacht **{home}** jetzt als ein Zuhause: eine Verbindung und ein Bericht für alle Überwachungen. [Das Zuhause in WatchFor öffnen]({home_url}).\n\nAußerdem angelegt:\n{created}\n\nAlarme verschickt WatchFor selbst, sie kommen also auch an, wenn zu Hause Strom oder Internet ausfällt. [Was dein Zuhause verlässt]({privacy_url}).\n\nWenn Home Assistant jetzt fragt, Geräte zu benennen und Bereichen zuzuordnen, kannst du einfach **Überspringen und abschließen** wählen."
)
S["config"]["create_entry"]["created_home"] = (
    "WatchFor überwacht **{home}** jetzt als ein Zuhause: eine Verbindung und ein Bericht für alle Überwachungen. [Das Zuhause in WatchFor öffnen]({home_url}).\n\nAlarme verschickt WatchFor selbst, sie kommen also auch an, wenn zu Hause Strom oder Internet ausfällt. [Was dein Zuhause verlässt]({privacy_url}).\n\nWenn Home Assistant jetzt fragt, Geräte zu benennen und Bereichen zuzuordnen, kannst du einfach **Überspringen und abschließen** wählen."
)
S["config"]["step"]["telegram"] = {"title": "Telegram verbinden"}
S["options"]["step"]["advanced"]["data"]["battery_critical"] = (
    "Grenze für kritische Batterien"
)
S["options"]["step"]["advanced"]["data"]["battery_critical_safety"] = (
    "Kritische Grenze für Sicherheitssensoren"
)
S["options"]["step"]["advanced"]["data_description"]["battery_threshold"] = (
    "Eine Batterie mit diesem Stand oder weniger gilt als schwach."
)
S["options"]["step"]["advanced"]["data_description"]["battery_critical"] = (
    "Eine Batterie mit diesem Stand oder weniger ist kritisch: WatchFor meldet es sofort. Darf nicht höher sein als die Grenze für schwache Batterien."
)
S["options"]["step"]["advanced"]["data_description"]["battery_critical_safety"] = (
    "Dasselbe für Batterien von Wasser-, Rauch-, Gas- und Türsensoren, die eine Sicherheitsüberwachung abdeckt: Sie warnen früher."
)
S["options"]["error"]["critical_above_low"] = (
    "Eine kritische Grenze darf nicht höher sein als die Grenze für schwache Batterien."
)
S["options"]["error"]["safety_below_critical"] = (
    "Die Grenze für Sicherheitssensoren darf nicht unter der kritischen Grenze liegen."
)
S["options"]["step"]["advanced"]["description"] = "{home_note}"
S["options"]["step"]["gone"]["description"] += "\n\n{home_note}"
S["options"]["step"]["gone"]["data"]["new_safety_sensor"] = (
    "Ein neuer Wasser-, Rauch- oder Türsensor wird gekoppelt"
)
S["options"]["step"]["gone"]["data_description"]["new_safety_sensor"] = (
    "Ihn von selbst zur passenden Sicherheitsüberwachung hinzufügen oder erst unter Reparaturen fragen."
)
S["selector"]["new_safety_sensor"] = {
    "options": {"auto": "Automatisch hinzufügen", "ask": "Erst fragen"}
}
S["config"]["step"]["privacy"] = {
    "title": "Sensornamen in WatchFor?",
    "description": "WatchFor muss wissen, wenn etwas nicht stimmt. Wie deine Sensoren heißen, muss es nicht wissen. Wähle, was die Berichte an WatchFor enthalten ([was dein Zuhause verlässt]({privacy_url})).\n\nIm privaten Modus steht in einem Alarm „Wasserleck · 1 sensor reports a problem“, und welcher es ist, siehst du in Home Assistant. Du kannst das später unter Konfigurieren › Erweiterte Einstellungen ändern.",
    "menu_options": {
        "share_names": "Sensornamen senden (hilfreichere Alarme)",
        "private_names": "Privat: Namen bleiben in Home Assistant",
    },
    "menu_option_descriptions": {
        "share_names": "Alarme nennen Sensor, Raum und Batteriestand: „Küche Wassermelder: nass“.",
        "private_names": "Nur Probleme und Zahlen verlassen dein Zuhause. Deine eigenen Überwachungen heißen „Watch 1“, „Watch 2“ …",
    },
}
S["options"]["step"]["advanced"]["data"]["private_mode"] = (
    "Privater Modus: Namen bleiben in Home Assistant"
)
S["options"]["step"]["advanced"]["data_description"]["private_mode"] = (
    "Berichte enthalten nur Probleme und Zahlen: keine Sensor-, Geräte- oder Raumnamen, keine Entitäts-IDs, keine Batterieprozente, und deine eigenen Überwachungen heißen „Watch 1“, „Watch 2“ … Ein Alarm lautet dann „Wasserleck · 1 sensor reports a problem“, und welcher es ist, siehst du in Home Assistant."
)
S["issues"]["home_waiting_for_slot"] = {
    "title": "Dein WatchFor-Zuhause wartet auf einen freien Platz",
    "description": "Der WatchFor-Tarif von {organization} hat keinen freien Platz für ein Zuhause, deshalb überwacht WatchFor dieses Zuhause noch nicht als ein Zuhause. Überwachungen, die schon einen eigenen WatchFor-Monitor hatten, behalten ihn bis dahin. Gib einen Platz frei oder wechsle den Tarif; Home Assistant stellt dann von selbst um.",
}
S["issues"]["home_claim_blocked"] = {
    "title": "WatchFor konnte die Überwachungen dieses Zuhauses noch nicht zusammenführen",
    "description": "{reason}\n\nWatchFor hat nichts geändert: Jeder Wächter behält seinen eigenen WatchFor-Monitor und alarmiert wie bisher. Sieh dir deine Zuhause in WatchFor an ({url}); Home Assistant versucht es alle paar Stunden erneut.",
}
S["issues"]["home_unmerged"] = {
    "title": "Dieses Zuhause ist in WatchFor kein einzelnes Zuhause mehr",
    "fix_flow": {
        "step": {
            "init": {
                "title": "Die Überwachungen wieder zu einem Zuhause zusammenführen?",
                "description": "Das Zuhause von {organization} ist nicht mehr in WatchFor: Es wurde wieder in Monitore pro Wächter aufgeteilt oder gelöscht. Aufgeteilt meldet jeder Wächter wieder an seinen eigenen WatchFor-Monitor. Gelöscht überwacht nichts dieses Zuhause von außen, bis du die Wächter wieder gruppierst. Sende das Formular ab, um wieder ein Zuhause daraus zu machen, oder ignoriere dies, damit alles bleibt, wie es ist.",
            }
        },
        "abort": {"failed": "Hat nicht geklappt: {error}"},
    },
}
S["config"]["step"]["package"]["description"] = "\n".join(
    "{plan_line}" if "{free_slots}" in _line else _line
    for _line in S["config"]["step"]["package"]["description"].split("\n")
)
S["config"]["step"]["package"]["data_description"]["device_health"] = (
    "Alarmiert, wenn Geräte ausfallen (15 Min. nicht verfügbar) oder eine Batterie bei 20 % oder darunter ist."
)
S["config"]["step"]["package"]["data_description"]["suggestions"] = (
    "Fertige Wächter für die gefundenen Sensoren."
)
S["config"]["create_entry"]["created_waiting"] = (
    "Alle Zuhause deines Tarifs sind belegt, deshalb hat vorerst jeder Wächter wie bisher einen eigenen WatchFor-Monitor:\n{created}\n\nSobald ein Zuhause frei wird (entferne eines unter WatchFor › Zuhause oder wechsle in einen größeren Tarif), werden sie von selbst ein Zuhause. Bis dahin steht ein Hinweis unter Einstellungen › Reparaturen. [Was dein Zuhause verlässt]({privacy_url}).\n\nWenn Home Assistant dich jetzt bittet, Geräte zu benennen und Bereiche zu wählen, kannst du einfach **Überspringen und beenden** wählen."
)
S["config"]["create_entry"]["created_home_paused"] = (
    "**{home}** ist in WatchFor, aber das Zuhause ist dort **pausiert**: Es gehen keine Alarme raus, bis du es fortsetzt ([Zuhause öffnen]({home_url})). Bis dahin erinnert dich Einstellungen › Reparaturen daran.\n\n[Was dein Zuhause verlässt]({privacy_url}).\n\nWenn Home Assistant dich jetzt bittet, Geräte zu benennen und Bereiche zu wählen, kannst du einfach **Überspringen und beenden** wählen."
)
S["config"]["error"]["homes_busy"] = (
    "WatchFor ist gerade ausgelastet (zu viele Anfragen). Warte kurz und wähle erneut OK: Nichts wurde doppelt eingerichtet."
)
S["issues"]["home_paused"] = {
    "title": "Dein WatchFor-Zuhause ist pausiert",
    "description": "Das Zuhause von {organization} ist in WatchFor pausiert, daher gibt es dafür keine Alarme, auch nicht, wenn Home Assistant offline geht. Home Assistant meldet weiter. Setze es in WatchFor fort ([Zuhause öffnen]({url})); Verlauf und Einstellungen bleiben erhalten.",
}
S["issues"]["home_too_many_checks"] = {
    "title": "Mehr als 64 Prüfungen für ein Zuhause",
    "description": "Ein WatchFor-Zuhause meldet höchstens {limit} Prüfungen, dieses hat {count}. Die ersten {limit} kommen in den Bericht des Zuhauses; die übrigen {left} behalten ihren eigenen WatchFor-Monitor, falls sie einen hatten, und werden sonst nicht von außen überwacht. Entferne unter „Konfigurieren“ ein paar Wächter, damit alles ins Zuhause passt.",
}
S["issues"]["new_safety_sensor"] = {
    "title": "Neuer Sensor {sensor}: in „{watch}“ überwachen?",
    "fix_flow": {
        "step": {
            "init": {
                "title": "{sensor} überwachen?",
                "description": "`{entity_id}` wurde gerade gekoppelt und sieht aus wie die Sensoren der Sicherheitsüberwachung „{watch}“. Mit Absenden kommt er dazu, oder ignoriere das, um ihn auszulassen.",
            }
        },
        "abort": {
            "failed": "Hat nicht geklappt: {error}",
            "nothing_new": "Dieser Sensor oder diese Überwachung ist nicht mehr da.",
        },
    },
}

# 0.6.7: Repairs notes when WatchFor's answer or address can't be used.
S["issues"]["metrics_unavailable"] = {
    "title": "Verfügbarkeitszahlen von WatchFor nicht lesbar",
    "description": (
        "Home Assistant konnte die Zahlen zu Verfügbarkeit, Antwortzeit und Ablaufdaten von {organization} nicht von WatchFor lesen: {error}\n\nAlles andere funktioniert weiter, und diese Zahlen bleiben auf dem zuletzt gelesenen Stand. Home Assistant versucht es alle 5 Minuten erneut; dieser Hinweis verschwindet, sobald es klappt."
    ),
}
S["issues"]["ping_refused"] = {
    "title": "Home Assistant sendet keine Heartbeats mehr an WatchFor",
    "description": (
        "WatchFor hat {organization} eine Heartbeat-Adresse gegeben, die nicht auf dem WatchFor-Server liegt, mit dem diese Integration eingerichtet ist ({server}). Deshalb hat Home Assistant nichts dorthin gesendet. Bis das behoben ist, bekommt WatchFor von diesem Zuhause weder Heartbeat noch Bericht und meldet es womöglich als offline.\n\nWenn {server} der richtige Server ist, entferne die WatchFor-Integration und füge sie neu hinzu, damit WatchFor eine neue Adresse vergibt. Dieser Hinweis verschwindet, sobald ein Heartbeat rausgeht."
    ),
}
S["issues"]["screenshot_refused"] = {
    "title": "Ein Bildschirmfoto von WatchFor wurde nicht geladen",
    "description": (
        "WatchFor hat Home Assistant für {monitor} einen Link zu einem Bildschirmfoto gegeben, der nicht auf WatchFors eigenem Speicher liegt ({host}). Home Assistant hat ihn deshalb nicht geöffnet und zeigt weiter das letzte Bildschirmfoto. Dieser Hinweis verschwindet, sobald ein Bildschirmfoto lädt."
    ),
}
# 0.7: the sensors of the machine Home Assistant runs on.
S["entity"]["sensor"].update(
    {
        "host_cpu": {"name": "CPU"},
        "host_memory": {"name": "Arbeitsspeicher"},
        "host_disk": {"name": "Datenträger"},
        "host_disk_free": {"name": "Freier Speicherplatz"},
        "host_database": {"name": "Datenbankgröße"},
    }
)

# 0.7.0: one mode. Home Assistant connects to WatchFor only as a home: no
# monitor per watch, no claim, nothing deleted or re-created per watch.
S["config"]["step"]["api_key"]["description"] = (
    "Erstelle einen Schlüssel in WatchFor: [Settings → API keys]({keys_url}). {scopes}\n\nKein WatchFor-Konto? [Erstelle ein kostenloses]({signup_url})."
)
S["config"]["step"]["access"] = {
    "title": "Was darf Home Assistant in WatchFor ändern?",
    "description": "Das kannst du später unter Konfigurieren ändern (du meldest dich erneut an).",
    "menu_options": {
        "access_write": "Lesen + Schreiben (empfohlen)",
        "access_home_only": "Lesen + nur dieses Zuhause",
        "access_read": "Nur lesen",
    },
    "menu_option_descriptions": {
        "access_write": "Dieses Zuhause, deine Monitore, Vorfälle und Wartung: quittieren und pausieren direkt aus Home Assistant.",
        "access_home_only": "Geringster Zugriff: Home Assistant ändert nur dieses Zuhause. Vorfälle quittierst und Monitore pausierst du in WatchFor.",
        "access_read": "Deine Monitore in Home Assistant, aber kein Zuhause in WatchFor: Nichts überwacht dieses Zuhause von außen.",
    },
}
S["config"]["error"].pop("plan_limit")
for _key in ("created", "created_partial", "created_waiting"):
    S["config"]["create_entry"].pop(_key)
S["config"]["create_entry"]["created_no_home"] = (
    "WatchFor Homes ist für deine Organisation noch nicht verfügbar, daher überwacht WatchFor dieses Zuhause noch nicht von außen. Deine Wächter werden in Home Assistant geprüft, und ein Hinweis unter Einstellungen › Reparaturen sagt Bescheid, wenn sich das ändert; Home Assistant fragt WatchFor einmal am Tag.\n\nAußerdem angelegt:\n{created}\n\n[WatchFor öffnen]({dashboard_url}). [Was dein Zuhause verlässt]({privacy_url}).\n\nWenn Home Assistant dich jetzt bittet, Geräte zu benennen und Bereiche zuzuweisen, kannst du einfach **Überspringen und fertigstellen** wählen."
)
S["config"]["create_entry"]["created_read_only"] = (
    "Deine WatchFor-Monitore sind jetzt in Home Assistant. Mit einer Nur-Lesen-Verbindung überwacht WatchFor dieses Zuhause nicht von außen.\n\n[WatchFor öffnen]({dashboard_url}). [Was dein Zuhause verlässt]({privacy_url}).\n\nWenn Home Assistant dich jetzt bittet, Geräte zu benennen und Bereiche zuzuweisen, kannst du einfach **Überspringen und fertigstellen** wählen."
)
S["config"]["step"]["reauth_confirm"]["description"] = (
    "Die WatchFor-Anmeldung für {organization} ist abgelaufen. Melde dich erneut an, damit die Monitore in Home Assistant aktuell bleiben. (Home Assistant hat in der Zwischenzeit weiter an WatchFor gemeldet.)"
)
S["options"]["step"]["watch_confirm"]["description"] = (
    "**{preview}**\n\nDieser Wächter umfasst derzeit {count}. Beim Speichern kommt er zu den Prüfungen dieses Zuhauses in WatchFor."
)
S["options"]["step"]["watch_confirm_private"]["description"] = (
    "**{preview}**\n\nDieser Wächter umfasst derzeit {count}. Beim Speichern kommt er zu den Prüfungen dieses Zuhauses in WatchFor.\n\n🔒 Dieser Wächter umfasst eine Person, ein Smartphone oder einen Standortsensor. WatchFor erfährt nur, dass die Regel zutrifft – niemals, wo sich jemand aufhält."
)
S["options"]["step"]["presets"]["data"].pop("remove_mode")
S["options"]["step"]["presets"]["data_description"].pop("remove_mode")
for _key in ("silence_minutes",):
    S["options"]["step"]["advanced"]["data"].pop(_key)
    S["options"]["step"]["advanced"]["data_description"].pop(_key)
S["options"]["step"]["advanced"]["data_description"]["extra_tags"] = (
    "Werden den Prüfungen von außen hinzugefügt, die diese Home-Assistant-Instanz anlegt, z. B. um mehrere Zuhause zu gruppieren."
)
S["options"]["step"]["advanced"]["data_description"]["remove_mode"] = (
    "Was mit diesem Zuhause und den Prüfungen von außen in WatchFor passiert."
)
S["options"]["step"]["gone"]["description"] = (
    "Ein Sensor kann aus Home Assistant verschwinden: ein Gerät entfernt, eine Integration ersetzt (ZHA → Zigbee2MQTT), eine Entität umbenannt. Einem umbenannten Sensor folgt der Wächter von selbst; für die anderen Fälle entscheidest du hier.\n\nDer Bericht des Zuhauses nennt die verschwundenen Sensoren, bis du den Sensor ersetzt, ihn aus dem Wächter entfernst oder den Wächter auf einen Sensor warten lässt (seine Prüfung ist dann in WatchFor pausiert, der Verlauf bleibt erhalten). Bei „Nur Benachrichtigung in Home Assistant“ wartet der Wächter sofort auf einen Sensor, und unter Reparaturen wirst du gefragt, was zu tun ist.\n\n{home_note}"
)
S["options"]["step"]["init"]["menu_options"]["access"] = "Zugriff"
S["options"]["step"]["init"]["menu_option_descriptions"]["access"] = (
    "Was Home Assistant in WatchFor ändern darf: Lesen + Schreiben, nur dieses Zuhause oder nur lesen."
)
S["options"]["step"]["access"] = {
    "title": "Zugriff",
    "description": "Jetzt: **{current}**. Um das zu ändern, meldest du dich erneut bei WatchFor an und wählst dort den Zugriff. Sende ab, um zu starten.",
}
S["options"]["abort"]["reauth_started"] = (
    "Home Assistant bittet dich, dich erneut bei WatchFor anzumelden: Öffne die Benachrichtigung in den Einstellungen."
)
S["options"]["error"].pop("plan_limit")
S["options"]["error"].pop("forbidden")
S["options"]["error"].pop("cannot_connect")
S["selector"]["watch_action"]["options"] = {
    "edit": "Bearbeiten",
    "fix_sensors": "Fehlende Sensoren beheben",
    "remove": "Entfernen",
}
S["selector"]["remove_mode"]["options"] = {
    "delete": "Das Zuhause und die angelegten Prüfungen löschen",
    "pause": "Das Zuhause pausieren (Verlauf bleibt)",
    "keep": "Weiterlaufen lassen",
}
for _key in (
    "plan_limit",
    "heartbeat_failed",
    "heartbeat_missing",
    "home_claim_blocked",
):
    S["issues"].pop(_key)
_waiting = S["issues"]["watch_waiting"]["fix_flow"]["step"]["init"]
_waiting["description"] = (
    "Alle Sensoren von „{watch}“ haben Home Assistant verlassen, daher wartet der Wächter auf einen Sensor: Nichts wird geprüft, seine Prüfung ist in WatchFor pausiert, der Verlauf bleibt erhalten."
)
_waiting["menu_options"] = {
    "pick": "Sensor wählen…",
    "keep_waiting": "Weiter warten (keine Erinnerungen mehr)",
    "remove": "Wächter entfernen",
}
_waiting["menu_option_descriptions"]["pick"] = (
    "Der Wächter prüft ihn ab jetzt; seine Prüfung in WatchFor läuft weiter."
)
S["issues"]["new_sensor"]["fix_flow"]["step"]["init"]["description"] = (
    "`{entity_id}` scheint dasselbe Gerät zu sein, auf das der Wächter wartet. Verwenden? Der Wächter prüft es dann, und seine Prüfung in WatchFor läuft weiter."
)
S["issues"]["sensor_back"]["fix_flow"]["step"]["init"]["description"] = (
    "`{entity_id}` ist genau der Sensor, auf den der Wächter wartet, und wieder in Home Assistant. Wieder prüfen? Der Wächter prüft ihn dann, und seine Prüfung in WatchFor läuft weiter."
)
S["issues"]["home_waiting_for_slot"] = {
    "title": "Dein WatchFor-Zuhause wartet auf einen freien Platz",
    "description": "Im WatchFor-Tarif von {organization} ist kein Platz für ein Zuhause frei, daher überwacht WatchFor dieses Zuhause noch nicht. Gib einen Platz frei oder wechsle den Tarif; das Zuhause startet von selbst.",
}
S["issues"]["home_unmerged"] = {
    "title": "Dieses Zuhause wurde aus WatchFor entfernt",
    "fix_flow": {
        "step": {
            "init": {
                "title": "Dieses Zuhause wieder zu WatchFor hinzufügen?",
                "description": "Das Zuhause von {organization} wurde aus WatchFor entfernt, daher überwacht es nichts von außen. Sende ab, um es wieder hinzuzufügen, oder ignoriere das, um es draußen zu lassen.",
            }
        },
        "abort": {"failed": "Hat nicht geklappt: {error}"},
    },
}
S["issues"]["home_too_many_checks"] = {
    "title": "Nicht an WatchFor gesendete Wächter: {count}",
    "description": "Ein WatchFor-Zuhause hat höchstens {limit} Prüfungen. Diese Wächter liegen über der Grenze und werden nicht an WatchFor gesendet, daher überwacht sie nichts von außen: {watches}.\n\nEntferne oder kombiniere unter Konfigurieren Wächter, damit sie gesendet werden.",
}
S["issues"]["homes_unavailable"] = {
    "title": "WatchFor Homes ist für deine Organisation noch nicht verfügbar",
    "description": "WatchFor Homes ist für {organization} noch nicht verfügbar, daher überwacht WatchFor dieses Zuhause nicht von außen. Deine Wächter werden weiter in Home Assistant geprüft, und deine Monitore funktionieren weiter.\n\nBleib bis dahin bei WatchFor für Home Assistant 0.6.x. Home Assistant fragt WatchFor einmal am Tag erneut; dieser Hinweis verschwindet, sobald das Zuhause eingerichtet ist.",
}

# 0.7.0: sensor groups are gone (they needed a monitor per watch). Sensor
# values no longer go to WatchFor; Home Assistant judges those watches and
# reports problems in the home's report.
S["options"]["step"]["init"]["menu_options"].pop("sensor_groups")
S["options"]["step"]["init"]["menu_option_descriptions"].pop("sensor_groups")
S["options"]["step"].pop("sensor_groups")
S["options"]["step"]["advanced"]["data"].pop("send_entity_ids")
S["options"]["step"]["advanced"]["data_description"].pop("send_entity_ids")

# 0.7.0: no homes for the organization (404) and a connection that can't add
# the home (403) are told apart.
S["issues"]["homes_unavailable"] = {
    "title": "WatchFor Homes ist für deine Organisation noch nicht verfügbar",
    "description": "WatchFor Homes ist für {organization} noch nicht verfügbar, darum alarmiert dich WatchFor zu diesen Prüfungen nicht. Bleib bis dahin bei 0.6.x – 0.7.0 stoppt die alten Monitore pro Prüfung, und sie würden Alarm geben.\n\nDeine Prüfungen laufen weiter in Home Assistant, und deine Monitore arbeiten weiter. Home Assistant fragt WatchFor einmal am Tag erneut; dieser Hinweis verschwindet, sobald das Zuhause eingerichtet ist.",
}
S["config"]["create_entry"]["created_no_home"] = (
    "WatchFor Homes ist für deine Organisation noch nicht verfügbar, darum alarmiert dich WatchFor zu diesen Prüfungen nicht. Bleib bis dahin bei 0.6.x – 0.7.0 stoppt die alten Monitore pro Prüfung, und sie würden Alarm geben. Ein Hinweis unter Einstellungen › Reparaturen sagt Bescheid, wenn sich das ändert.\n\nAußerdem angelegt:\n{created}\n\n[WatchFor öffnen]({dashboard_url}). [Was dein Zuhause verlässt]({privacy_url}).\n\nWenn Home Assistant dich jetzt bittet, Geräte zu benennen und Bereiche zu wählen, kannst du einfach **Überspringen und beenden** drücken."
)
S["issues"]["home_blocked"] = {
    "title": "Diese WatchFor-Verbindung kann dieses Zuhause nicht hinzufügen",
    "fix_flow": {
        "step": {
            "init": {
                "title": "Neu mit WatchFor verbinden?",
                "description": "WatchFor hat abgelehnt, das Zuhause von {organization} hinzuzufügen: {reason}\n\nDas passiert mit der Anmeldung eines Mitglieds, das weder Eigentümer noch Admin ist, mit einem Nur-Lese-Schlüssel oder mit einem Schlüssel „nur dieses Zuhause“, der für ein anderes Home Assistant erstellt wurde. Bestätige, um dich als Eigentümer oder Admin neu anzumelden (oder einen neuen Schlüssel einzufügen). Home Assistant fragt außerdem einmal am Tag erneut.",
            }
        },
        "abort": {"failed": "Das hat nicht geklappt: {error}"},
    },
}
S["config"]["error"]["home_refused"] = (
    "WatchFor hat abgelehnt, dieses Zuhause hinzuzufügen: Diese Anmeldung oder dieser Schlüssel kann keine Zuhause hinzufügen (ein Mitglied, das weder Eigentümer noch Admin ist, ein Nur-Lese-Schlüssel oder ein Schlüssel „nur dieses Zuhause“ für ein anderes Home Assistant). Melde dich als Eigentümer oder Admin an oder nimm einen neuen Schlüssel."
)

# 0.7.0 QA: Homes availability told before the questions (a new install never
# hears about 0.6.x), a refusal at setup with WatchFor's reason and two ways
# on, a reconnect from Repairs that says why (never "expired").
S["config"]["step"]["homes_unavailable"] = {
    "title": "WatchFor Homes ist noch nicht verfügbar",
    "description": "WatchFor Homes ist für {organization} noch nicht verfügbar – deine Prüfungen laufen weiter in Home Assistant, aber WatchFor kann dich dazu nicht alarmieren.\n\nDu kannst die Einrichtung jetzt abschließen: Home Assistant fragt WatchFor einmal am Tag und fügt dieses Zuhause hinzu, sobald Homes verfügbar ist.",
}
S["config"]["step"]["home_refused"] = {
    "title": "WatchFor kann dieses Zuhause nicht hinzufügen",
    "description": "WatchFor hat abgelehnt, dieses Zuhause hinzuzufügen: {reason}\n\nDas passiert bei der Anmeldung eines Mitglieds, das weder Eigentümer noch Admin ist, bei einem Schlüssel nur zum Lesen oder bei einem „Nur dieses Zuhause“-Schlüssel für ein anderes Home Assistant.",
    "menu_options": {
        "refused_finish": "Ohne Zuhause abschließen (Einstellungen › Reparaturen bietet die erneute Verbindung an)",
        "refused_back": "Zurück und als Eigentümer oder Admin verbinden",
    },
}
S["config"]["step"]["reauth_home"] = {
    "title": "Neu verbinden, damit WatchFor dieses Zuhause hinzufügen kann",
    "description": "WatchFor hat abgelehnt, das Zuhause von {organization} hinzuzufügen: {reason}\n\nMelde dich erneut als Eigentümer oder Admin der Organisation an oder füge einen Schlüssel mit Lesen + Schreiben ein. Deine Prüfungen laufen solange in Home Assistant weiter.",
}
_tail = S["config"]["create_entry"]["created_no_home"].split("\n\n", 1)[1]
S["config"]["create_entry"]["created_no_home"] = (
    "WatchFor Homes ist für deine Organisation noch nicht verfügbar – deine Prüfungen laufen weiter in Home Assistant, aber WatchFor kann dich dazu nicht alarmieren. Home Assistant fragt WatchFor einmal am Tag und fügt dieses Zuhause hinzu, sobald Homes verfügbar ist; bis dahin sagt es ein Hinweis unter Einstellungen › Reparaturen."
    + "\n\n"
    + _tail
)
S["config"]["create_entry"]["created_home_blocked"] = (
    "Dieses Zuhause ist nicht in WatchFor: WatchFor hat abgelehnt, es hinzuzufügen ({reason}). Deine Prüfungen laufen weiter in Home Assistant, aber WatchFor kann dich dazu nicht alarmieren. Unter Einstellungen › Reparaturen kannst du dich als Eigentümer oder Admin neu verbinden; Home Assistant fragt außerdem einmal am Tag erneut."
    + "\n\n"
    + _tail
)
S["config"]["error"].pop("home_refused")
S["issues"]["homes_unavailable_new"] = {
    "title": "WatchFor Homes ist für deine Organisation noch nicht verfügbar",
    "description": "WatchFor Homes ist für {organization} noch nicht verfügbar – deine Prüfungen laufen weiter in Home Assistant, aber WatchFor kann dich dazu nicht alarmieren.\n\nHome Assistant fragt WatchFor einmal am Tag erneut; dieser Hinweis verschwindet, sobald das Zuhause eingerichtet ist.",
}
S["issues"]["home_blocked"]["fix_flow"]["abort"]["reconnect_started"] = (
    "Neu verbinden, damit WatchFor dieses Zuhause hinzufügen kann: Öffne [WatchFor unter Einstellungen › Geräte & Dienste]({url}) und schließe die Verbindung dort ab. Dieser Hinweis verschwindet, sobald das Zuhause hinzugefügt ist."
)

# QA batch 2: Repairs' own Ignore (in the note's menu) is named, never a
# button this dialog doesn't have.
S["issues"]["home_unmerged"]["fix_flow"]["step"]["init"]["description"] = (
    "Das Zuhause von {organization} wurde aus WatchFor entfernt, darum überwacht es niemand von außen. Bestätige, um es wieder hinzuzufügen. Um es draußen zu lassen, schließe dies und wähle unter Einstellungen › Reparaturen im ⋮-Menü dieses Hinweises **Ignorieren**."
)

# QA final: Reconnect never starts Home Assistant's re-authentication (its
# own "Authentication expired" note): a key is pasted in the fix flow; a
# sign-in is changed with the entry's Reconfigure.
_flow = S["issues"]["home_blocked"]["fix_flow"]
_first = _flow["step"]["init"]["description"].split("\n\n", 1)[0]
_flow["step"]["init"] = {
    "title": S["config"]["step"]["reauth_home"]["title"],
    "description": _first
    + "\n\n"
    + "Füge einen API-Schlüssel mit Lesen + Schreiben eines Eigentümers oder Admins der Organisation ein. Home Assistant fragt WatchFor dann sofort erneut.",
    "data": {"api_key": S["config"]["step"]["api_key"]["data"]["api_key"]},
}
_flow["error"] = {
    "invalid_auth": S["config"]["error"]["invalid_auth"],
    "cannot_connect": S["config"]["error"]["cannot_connect"],
    "wrong_organization": S["config"]["abort"]["wrong_organization"],
    "read_only": "Dieser Schlüssel kann nur lesen. Erstelle als Eigentümer oder Admin einen Schlüssel mit Lesen + Schreiben.",
}
_flow["abort"].pop("reconnect_started")
_flow["abort"]["reconnect_reconfigure"] = (
    "Neu verbinden, damit WatchFor dieses Zuhause hinzufügen kann: Öffne [WatchFor unter Einstellungen › Geräte & Dienste]({url}), wähle ⋮ › **Neu konfigurieren** und melde dich als Eigentümer oder Admin der Organisation an."
)
S["config"]["step"].pop("reauth_home")

# 0.7.1: one set of checks for a watch (Configure and the dashboard's editor).
S["options"]["error"]["value_number"] = "Gib eine Zahl ein, z. B. 20 oder 4,5."
S["options"]["error"]["value_required"] = "Füll dieses Feld aus."
S["options"]["error"]["too_long"] = "Das ist zu lang. Bitte kürzen."

# 0.7.3: WatchFor no longer adds a dashboard itself (HACS review). Setup says
# how to add it, in Home Assistant's own words for the buttons.
_DASHBOARD_TIP = "**Dein WatchFor-Dashboard:** Öffne [Einstellungen › Dashboards](/config/lovelace/dashboards), tippe auf **Dashboard hinzufügen**, wähle **WatchFor** und dann **Erstellen**. Es baut sich aus diesem Zuhause selbst auf."
for _step in (S["config"]["step"]["package"], S["options"]["step"]["monitors"]):
    _step["data"].pop("sidebar_dashboard")
    _step["data_description"].pop("sidebar_dashboard")
S["options"]["step"]["init"]["menu_option_descriptions"]["monitors"] = (
    "Welche WatchFor-Monitore hier zu Geräten werden."
)
_visible = S["options"]["step"]["monitors"]["data_description"]
assert "im Seitenleisten-Dashboard" in _visible["monitors_visible_to"]
_visible["monitors_visible_to"] = _visible["monitors_visible_to"].replace(
    "im Seitenleisten-Dashboard", "im WatchFor-Dashboard"
)
for _key, _text in S["config"]["create_entry"].items():
    _head, _sep, _rest = _text.partition("\n\n")
    S["config"]["create_entry"][_key] = _head + "\n\n" + _DASHBOARD_TIP + _sep + _rest

if __name__ == "__main__":
    write_language("de", S)
