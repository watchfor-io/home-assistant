"""Dutch strings (writes translations/nl.json; keys must mirror English).

HA terms followed (frontend 20261125.5 + core 2026.12.2, nl):
  Settings › Devices & services = Instellingen › Apparaten en diensten,
  Settings › System › Backups = Instellingen › Systeem › Back-ups,
  Repairs = Reparaties, Add integration = Integratie toevoegen,
  Configure = Configureer, Reconfigure = Herconfigureer (config_entry.*),
  config-flow Submit = Verzend, Skip and finish = Overslaan en voltooien,
  System health = Systeemstatus, device = apparaat, entity = entiteit,
  area = ruimte, floor = verdieping, administrator = beheerder,
  sign in = aanmelden, credentials = inloggegevens, conversation agent = gespreksagent,
  numeric Below / Above = Onder / Boven (numeric_state), last reported = gerapporteerd,
  automation editor For at least = Voor minstens (triggers.type.state.for).
WatchFor words: monitor/monitors (noun; "monitoren" is also the verb), watch = bewaking,
  heartbeat = heartbeat, incident = incident, acknowledge = bevestigen, resolve = oplossen,
  maintenance = onderhoud, host = server, probe = controleserver, alert = melding / waarschuwen.
Voice: informal "je", quotes ‘…’, "20%", "min" as HA nl writes them.
"""

from translation_tools import write_language

entry_fields = {
    "config_entry_id": {
        "name": "WatchFor-organisatie",
        "description": "Alleen nodig als Home Assistant met meer dan één WatchFor-organisatie is verbonden.",
    }
}
device_field = {
    "name": "Monitor",
    "description": "De WatchFor-monitor (apparaat) voor deze actie.",
}
monitor_id_field = {
    "name": "Monitor-ID",
    "description": "ID van de WatchFor-monitor, als je geen apparaat kiest.",
}
incident_field = {
    "name": "Incident-ID",
    "description": "Het incidentnummer. Automatiseringen halen het uit de gebeurtenis `watchfor_incident` (`trigger.event.data.incident_id`).",
}
status_states = {
    "up": "Online",
    "degraded": "Verstoord",
    "down": "Offline",
    "paused": "Gepauzeerd",
    "unknown": "Onbekend",
}
event_states = {
    "incident_opened": "Geopend",
    "incident_acknowledged": "Bevestigd",
    "incident_resolved": "Opgelost",
}
mcp_section = {
    "advanced": {
        "name": "Geavanceerd: alle WatchFor-tools",
        "data": {"prepare_mcp": "WatchFor-aanmelding voorbereiden voor de MCP-client"},
        "data_description": {
            "prepare_mcp": "Verbindt de eigen MCP-server van WatchFor ({mcp_url}) via de Model Context Protocol-integratie van Home Assistant. **Let op:** de AI van Home Assistant krijgt dan alle WatchFor-tools met de rechten van je account, ook voor het verwijderen van monitors, alarmregels en statuspagina's. Home Assistant houdt deze tools niet tegen en vraagt geen bevestiging, en iedereen die met die assistent praat, ook via spraak, kan ze gebruiken. Home Assistant bereidt de aanmelding voor; daarna voeg je die integratie toe en plak je het adres."
        },
    }
}
ignore_orphaned_description = "Apparaten van een integratie die is uitgeschakeld, niet geladen of verwijderd, blijven voorgoed ‘niet beschikbaar’: restanten, geen apparaten die zijn weggevallen."
alive_description = "Waarschuwt je binnen enkele minuten van buitenaf als Home Assistant, de stroom of het internet uitvalt. Een geplande herstart geeft nooit een melding."
system_health_description = "Waarschuwt als updates 2 weken wachten, er reparaties openstaan of een integratie niet laadt."
next_steps = "Meldingen gaan naar dezelfde plek als je WatchFor-notificaties (standaard e-mail). In het [WatchFor-dashboard]({dashboard_url}) kun je Slack, Telegram, Discord, ntfy of een ander kanaaltype toevoegen (16 typen in totaal). [Wat je huis verlaat]({privacy_url}).\n\nAls Home Assistant je nu vraagt om apparaten een naam te geven en ruimtes te kiezen, kun je gewoon op **Overslaan en voltooien** drukken."

S = {
    "config": {
        "flow_title": "WatchFor: {name}",
        "step": {
            "user": {
                "title": "WatchFor verbinden",
                "description": "WatchFor bewaakt je huis van buitenaf: als Home Assistant, de stroom of het internet uitvalt, krijg je toch een melding. Daarnaast toont het je WatchFor-monitors in Home Assistant.\n\nNog geen account? Bij het aanmelden kun je er gratis een aanmaken.",
                "menu_options": {
                    "oauth": "Aanmelden met WatchFor (of gratis account aanmaken)",
                    "api_key": "API-sleutel gebruiken",
                },
                "menu_option_descriptions": {
                    "oauth": "Aanbevolen. Opent watchfor.io: je meldt je aan of registreert je, geeft toegang en komt daarna meteen hier terug.",
                    "api_key": "Plak een sleutel uit WatchFor → Settings → API keys.",
                },
            },
            "auth": {
                "title": "Aanmelden bij WatchFor",
                "description": "Er opent een WatchFor-venster. Meld je aan — of maak een gratis account aan — en geef Home Assistant toegang. Daarna kom je meteen hier terug.",
            },
            "api_key": {
                "title": "Plak je API-sleutel",
                "description": "Maak een sleutel aan in WatchFor: [Settings → API keys]({keys_url}). Kies de scope **Read + write**, zodat Home Assistant zijn heartbeat-monitors kan aanmaken en incidenten kan bevestigen.\n\nGeen WatchFor-account? [Maak er gratis een aan]({signup_url}).",
                "data": {"api_key": "API-sleutel"},
                "data_description": {
                    "api_key": "Begint met wf_live_. Wordt alleen in Home Assistant opgeslagen en nooit meer getoond."
                },
                "sections": {
                    "advanced": {
                        "name": "Geavanceerd",
                        "data": {"server": "WatchFor-server"},
                        "data_description": {
                            "server": "Laat de standaardwaarde (watchfor.io) staan, tenzij je een andere WatchFor-server gebruikt."
                        },
                    }
                },
            },
            "read_only": {
                "title": "Deze sleutel kan alleen lezen",
                "description": "Met een sleutel die alleen kan lezen, zie je je WatchFor-monitors in Home Assistant, maar kan WatchFor dit huis niet bewaken (daarvoor is een sleutel met de scope **Read + write** nodig) en werken acties zoals incidenten bevestigen niet.\n\nJe kunt [een sleutel met schrijfrechten aanmaken]({keys_url}) en die later wijzigen via ⋮ → Herconfigureer bij de integratie. Doorgaan met alleen lezen?",
            },
            "organization": {
                "title": "Welke organisatie?",
                "description": "Je WatchFor-account hoort bij meerdere organisaties. Kies de organisatie die dit huis moet gebruiken.",
                "data": {"organization": "Organisatie"},
            },
            "package": {
                "title": "Wat moet WatchFor bewaken?",
                "description": "Alles is al aangevinkt — druk gewoon op **Verzend** en WatchFor begint met bewaken. Je kunt het altijd wijzigen via ‘Configureer’.\n\n**Je huis vanaf het internet:** {outside}\n**Gevonden in dit huis:** {found}; {batteries}.\n**Abonnement:** {plan} — {used} van {limit} monitors in gebruik, {free_slots} vrij. Elke bewaking hieronder gebruikt één monitor.\n\nAlleen wat je kiest verlaat je huis, en alleen als korte reden wanneer er iets mis is ([wat je huis verlaat]({privacy_url})).",
                "data": {
                    "alive": "Deze Home Assistant is online",
                    "backups": "Back-ups",
                    "device_health": "Apparaatstatus",
                    "system_health": "Systeemstatus",
                    "zigbee": "Zigbee-coördinator",
                    "suggestions": "Ook deze van buitenaf bewaken",
                    "check_reachable": "Controleren of mijn Home Assistant bereikbaar is vanaf het internet",
                    "show_monitors": "Mijn WatchFor-monitors en -servers tonen in Home Assistant",
                    "sidebar_dashboard": "WatchFor tonen in de zijbalk",
                    "monitor_scope": "Welke monitors",
                },
                "data_description": {
                    "alive": alive_description,
                    "backups": "Waarschuwt als een automatische back-up mislukt of er 3 dagen lang geen enkele is gelukt. Alleen aangevinkt als automatische back-ups zijn ingesteld (Instellingen › Systeem › Back-ups) — anders zou er meteen een melding komen.",
                    "device_health": "Waarschuwt als apparaten wegvallen (15 min niet beschikbaar) of een batterij onder 20% zakt.",
                    "system_health": system_health_description,
                    "zigbee": "Eén melding als de Zigbee2MQTT-bridge of ZHA 2 minuten stilvalt — in plaats van een melding per Zigbee-apparaat.",
                    "suggestions": "Kant-en-klare bewakingen voor gevonden sensoren. Elke bewaking is één WatchFor-monitor.",
                    "check_reachable": "Stuurt je internetadres één keer naar de controleservers van WatchFor om het te testen. Laat dit uit als je dat liever niet wilt.",
                    "show_monitors": "Elke monitor wordt een apparaat met een probleemsensor, een incidentgebeurtenis, een pauzeschakelaar en een knop ‘Nu controleren’.",
                    "sidebar_dashboard": "Voegt een WatchFor-dashboard toe aan de zijbalk. Het bouwt zichzelf op; je kunt het bewerken of verbergen zoals elk dashboard.",
                    "monitor_scope": "Je organisatie heeft {monitors} monitors. Toon alleen de monitors met de tag home-assistant om Home Assistant snel te houden (problemen van alle monitors verschijnen nog steeds in de WatchFor-kaart en -sensoren).",
                },
                "sections": {
                    "advanced": {
                        "name": "Geavanceerd",
                        "data": {
                            "device_integrations": "Apparaatstatus bewaakt apparaten van",
                            "ignore_orphaned": "Apparaten van niet-actieve integraties negeren",
                            "extra_tags": "Extra tags",
                        },
                        "data_description": {
                            "device_integrations": "Vink integraties uit die voor jou niet belangrijk zijn, bijvoorbeeld een die je gaat verwijderen.",
                            "ignore_orphaned": ignore_orphaned_description,
                            "extra_tags": "Worden toegevoegd aan elke monitor die hier wordt aangemaakt, bijvoorbeeld om meerdere huizen te groeperen.",
                        },
                    }
                },
            },
            "outside": {
                "title": "Je huis vanaf het internet",
                "description": "{result}",
                "data": {
                    "outside_checks": "Mijn adres voor externe toegang van buitenaf controleren"
                },
                "data_description": {
                    "outside_checks": "Elke 5 minuten een HTTPS-controle en een controle van de vervaldatum van het certificaat, vanuit {region}, de controleregio die het dichtst bij je ligt. Gebruikt 2 monitors."
                },
            },
            "reauth_confirm": {
                "title": "Opnieuw aanmelden bij WatchFor",
                "description": "De WatchFor-aanmelding voor {organization} is verlopen. Meld je opnieuw aan om de monitors in Home Assistant actueel te houden. (Home Assistant is intussen gewoon heartbeats naar WatchFor blijven sturen.)",
            },
        },
        "progress": {
            "analyze": "We bekijken je abonnement, je apparaten en of Home Assistant bereikbaar is vanaf het internet… (een paar seconden)",
        },
        "error": {
            "invalid_server": "Gebruik een https://-adres (gewoon http alleen voor een server op deze computer).",
            "invalid_auth": "Die sleutel werkt niet. Controleer of je de hele sleutel hebt gekopieerd en of hij niet is ingetrokken.",
            "cannot_connect": "Kan WatchFor niet bereiken. Controleer de internetverbinding van Home Assistant en probeer het opnieuw.",
            "plan_limit": "Daarvoor zijn {needed} monitors nodig, maar je abonnement heeft er nog {free_slots} vrij. Vink een paar items uit of upgrade je abonnement.",
            "unknown": "Er ging iets onverwachts mis. Probeer het opnieuw.",
        },
        "abort": {
            "already_configured": "Deze WatchFor-organisatie is al verbonden.",
            "reauth_successful": "Opnieuw aangemeld. Alles werkt weer normaal.",
            "reconfigure_successful": "Opgeslagen.",
            "wrong_organization": "Die sleutel of dat account hoort bij een andere WatchFor-organisatie. Gebruik er een van de organisatie die je oorspronkelijk hebt verbonden.",
            "oauth_unavailable": "Aanmelden met WatchFor is nu niet beschikbaar. Gebruik in plaats daarvan een API-sleutel.",
            "no_organization": "Je WatchFor-account heeft nog geen organisatie. Rond de registratie af op watchfor.io en voeg de integratie daarna opnieuw toe.",
            "cannot_connect": "Kan WatchFor niet bereiken. Probeer het over een minuut opnieuw.",
            "user_rejected_authorize": "Je hebt de toegang in WatchFor niet goedgekeurd. Probeer het opnieuw of gebruik een API-sleutel.",
            "oauth_error": "Aanmelden bij WatchFor is niet gelukt. Probeer het opnieuw of gebruik een API-sleutel.",
            "oauth_failed": "Aanmelden bij WatchFor is niet gelukt. Probeer het opnieuw of gebruik een API-sleutel.",
            "oauth_unauthorized": "WatchFor heeft de aanmelding niet geaccepteerd. Probeer het opnieuw of gebruik een API-sleutel.",
            "oauth_timeout": "WatchFor antwoordde niet op tijd. Probeer het opnieuw of gebruik een API-sleutel.",
            "authorize_url_timeout": "WatchFor antwoordde niet op tijd. Probeer het opnieuw of gebruik een API-sleutel.",
            "no_url_available": "Home Assistant kent zijn eigen adres niet, dus de aanmelding kan niet hierheen terugkeren. Gebruik in plaats daarvan een API-sleutel.",
            "missing_configuration": "Aanmelden met WatchFor is niet ingesteld. Gebruik in plaats daarvan een API-sleutel.",
            "missing_credentials": "Aanmelden met WatchFor is niet ingesteld. Gebruik in plaats daarvan een API-sleutel.",
            "oauth_implementation_unavailable": "Aanmelden met WatchFor is nu niet beschikbaar. Gebruik in plaats daarvan een API-sleutel.",
        },
        "create_entry": {
            "created": "WatchFor bewaakt nu je huis. Aangemaakt in WatchFor:\n{created}\n\n"
            + next_steps,
            "created_partial": "WatchFor bewaakt nu je huis. Aangemaakt in WatchFor:\n{created}\n\nNiet aangemaakt:\n{failed}\n\n"
            + next_steps,
            "default": "WatchFor is verbonden.",
        },
    },
    "options": {
        "step": {
            "init": {
                "title": "WatchFor",
                "menu_options": {
                    "add_watch": "Bewaking toevoegen",
                    "manage_watches": "Bewakingen wijzigen of verwijderen",
                    "sensor_groups": "Sensorgroepen: WatchFor beoordeelt",
                    "presets": "Ingebouwde bewakingen (online, back-ups, apparaten, systeem, Zigbee)",
                    "devices": "Apparaatstatus en Zigbee",
                    "monitors": "Monitors in Home Assistant",
                    "ai": "AI-assistenten verbinden",
                    "advanced": "Geavanceerde instellingen",
                },
                "menu_option_descriptions": {
                    "add_watch": "Van buitenaf een melding als er thuis iets mis is — een lek, een deur die openstaat, een te warme vriezer.",
                    "manage_watches": "De regel van een bewaking wijzigen of de bewaking verwijderen.",
                    "sensor_groups": "Bewakingen die WatchFor beoordeelt aan de hand van je sensorwaarden, en welke sensoren Home Assistant verstuurt.",
                    "presets": "De kant-en-klare bewakingen aan- of uitzetten.",
                    "devices": "Welke integraties Apparaatstatus bewaakt, welke restanten genegeerd worden, Zigbee-coördinatoren.",
                    "monitors": "Welke WatchFor-monitors hier apparaten worden, en het dashboard in de zijbalk.",
                    "ai": "Vraag een AI-assistent ‘Wat ligt er plat?’ of laat hem incidenten bevestigen.",
                    "advanced": "Tijden, drempels, genegeerde apparaten en wat er gebeurt bij verwijderen.",
                },
            },
            "add_watch": {
                "title": "Bewaking toevoegen",
                "description": "Kies wat je wilt bewaken in je huis — entiteiten, apparaten, ruimtes, verdiepingen of labels — en geef aan wanneer WatchFor moet waarschuwen. WatchFor waarschuwt van buitenaf, dus het werkt ook als je telefoon je huis niet kan bereiken. Personen, telefoons en locatiesensoren tellen alleen mee als je ze een voor een kiest.",
                "data": {
                    "name": "Naam",
                    "target": "Wat wil je bewaken",
                    "integration": "Alleen entiteiten van deze integratie",
                    "condition": "Waarschuwen als",
                },
                "data_description": {
                    "name": "Wordt getoond in meldingen, bijvoorbeeld ‘Vriezer te warm’.",
                    "target": "Ruimtes, verdiepingen, labels en apparaten omvatten hun entiteiten — ook die je later toevoegt.",
                    "integration": "Optioneel, bijvoorbeeld mqtt voor Zigbee2MQTT-apparaten.",
                    "condition": "Wat als probleem telt.",
                },
            },
            "watch_details": {
                "title": "Voorwaarde-instellingen",
                # QA 0.7.1: how urgent is set in WatchFor per group (describe.py).
                "description": "{urgency}",
                "data": {
                    "below_value": "Onder",
                    "above_value": "Boven",
                    "state": "Status",
                    "value": "Waarde",
                    "attribute": "Attribuut",
                    "for_minutes": "Duurt minstens",
                    "stale_hours": "Stil langer dan",
                    "stale_basis": "Telt als levensteken",
                },
                "data_description": {
                    "below_value": "Een getal in de eenheid van de entiteit, bijvoorbeeld 20 voor 20%.",
                    "above_value": "Een getal in de eenheid van de entiteit, bijvoorbeeld -12 voor een vriezer.",
                    "state": "Kies de status zoals de entiteit die toont — voor een deur is dat Open of Dicht.",
                    "value": "De attribuutwaarde waarbij gewaarschuwd wordt.",
                    "attribute": "Zoals getoond onder Attributen in de details van de entiteit.",
                    "for_minutes": "Negeer korte haperingen: alleen waarschuwen als het zo lang duurt.",
                    "stale_basis": "Wat telt als teken dat de entiteit nog leeft.",
                },
            },
            "watch_schedule": {
                "title": "Moet gebeuren vóór",
                # QA 0.7.1: how urgent is set in WatchFor per group (describe.py).
                "description": "{urgency}",
                "data": {
                    "deadline": "Uiterste tijd (elke dag)",
                    "trigger": "Wat moet er gebeuren",
                    "for_minutes": "Speling na de uiterste tijd",
                },
                "data_description": {
                    "deadline": "In de tijdzone van Home Assistant.",
                    "trigger": "Een van de gekozen automatiseringen wordt uitgevoerd, wat je hebt gekozen verandert van status, of er wordt een eigen gebeurtenis afgevuurd.",
                    "for_minutes": "WatchFor waarschuwt zoveel minuten na de uiterste tijd als het dan nog steeds niet is gebeurd.",
                },
            },
            "watch_event": {
                "title": "Welke gebeurtenis?",
                "data": {"event_type": "Gebeurtenistype"},
                "data_description": {
                    "event_type": "Het event_type dat je automatisering of script afvuurt, bijvoorbeeld backup_finished."
                },
            },
            "watch_state_to": {
                "title": "Welke status?",
                "data": {"state": "Status die bereikt moet worden"},
                "data_description": {"state": "Laat leeg als elke verandering telt."},
            },
            "watch_confirm": {
                "title": "Klopt dit?",
                "description": "**{preview}**\n\nDeze bewaking omvat op dit moment {count}. Bij opslaan wordt één WatchFor-monitor aangemaakt.",
            },
            "watch_confirm_private": {
                "title": "Klopt dit?",
                "description": "**{preview}**\n\nDeze bewaking omvat op dit moment {count}. Bij opslaan wordt één WatchFor-monitor aangemaakt.\n\n🔒 Deze bewaking omvat een persoon, een telefoon of een locatiesensor. WatchFor hoort alleen dat aan de regel is voldaan — nooit waar iemand is.",
            },
            "sensor_groups": {
                "title": "Sensorgroepen: WatchFor beoordeelt",
                "description": "WatchFor beoordeelt deze bewakingen met de sensorgroepen die in WatchFor zijn ingesteld (waterlek, rook, batterijen, offline apparaten …). Home Assistant verstuurt de waarden van de genoemde sensoren — om de paar minuten, en wijzigingen bij lekkage, rook, gas en CO meteen — en beoordeelt deze bewakingen niet meer zelf. Elke naam opent de regels van die bewaking in WatchFor.\n\n{watches}\n\nPer sensor verstuurd: naam, entiteit-ID (tenzij uitgezet bij Geavanceerde instellingen), ruimte, type, waarde of status, eenheid en wanneer die veranderde. Bewegings-, bezettings- en aanwezigheidssensoren en andere sensoren zonder zinvolle waarde: alleen of ze online zijn. Nooit verstuurd: attributen, personen, telefoons, plaatsen. [Wat je huis verlaat]({privacy_url})",
            },
            "manage_watches": {
                "title": "Bewaking wijzigen of verwijderen",
                "data": {"watch": "Bewaking", "action": "Wat wil je doen"},
            },
            "presets": {
                "title": "Ingebouwde bewakingen",
                "data": {
                    "alive": "Deze Home Assistant is online",
                    "backups": "Back-ups",
                    "device_health": "Apparaatstatus",
                    "system_health": "Systeemstatus",
                    "zigbee": "Zigbee-coördinator",
                    "remove_mode": "Als je er een uitzet",
                },
                "data_description": {
                    "alive": alive_description,
                    "backups": "Waarschuwt als een automatische back-up mislukt of er 3 dagen lang geen enkele is gelukt. Vereist automatische back-ups (Instellingen › Systeem › Back-ups).",
                    "device_health": "Waarschuwt als apparaten wegvallen of een batterij bijna leeg is (grenzen onder Geavanceerde instellingen).",
                    "system_health": system_health_description,
                    "zigbee": "Eén melding als de Zigbee2MQTT-bridge of ZHA 2 minuten stilvalt; Apparaatstatus somt dan niet elk Zigbee-apparaat op.",
                    "remove_mode": "Wat er gebeurt met de WatchFor-monitor van een bewaking die je uitzet.",
                },
            },
            "devices": {
                "title": "Apparaatstatus en Zigbee",
                "description": "Apparaatstatus meldt twee dingen: **apparaten die offline gaan** (niet beschikbaar blijven) en **bijna lege batterijen**. Kies voor elk de integraties — de getallen tonen hoeveel apparaten elke integratie hier heeft. Bij nieuwe installaties tellen telefoons (Mobile App) niet mee voor de batterijcontrole: een telefoon die bijna leeg raakt, is normaal. Uitgeschakelde of verwijderde integraties worden automatisch genegeerd.",
                "data": {
                    "scope_quick": "Snelle keuze",
                    "battery_integrations": "Bijna lege batterijen: batterijen controleren van",
                    "device_integrations": "Offline apparaten: apparaten bewaken van",
                    "ignore_orphaned": "Apparaten van niet-actieve integraties negeren",
                    "ignore_media_devices": "Tv’s, speakers en consoles niet als offline tellen",
                    "coordinators": "Te bewaken Zigbee-coördinatoren",
                },
                "data_description": {
                    "scope_quick": "‘De lijsten hieronder behouden’ gebruikt je vinkjes; de andere keuzes vervangen beide lijsten als je op Verzend drukt.",
                    "battery_integrations": "Alleen integraties die hierboven ook zijn aangevinkt, tellen mee. Integraties die je later toevoegt, worden ook gecontroleerd.",
                    "device_integrations": "Integraties die je later toevoegt, worden ook bewaakt.",
                    "ignore_orphaned": ignore_orphaned_description,
                    "ignore_media_devices": "Ze staan vaak uit. Ze blijven zichtbaar in de details van Apparaatstatus, als ‘niet meegeteld’.",
                    "coordinators": "Gebruikt door de bewaking ‘Zigbee-coördinator’ (Ingebouwde bewakingen). Een ZHA die sinds de start van Home Assistant nog niet is gestart, telt niet mee — Systeemstatus meldt dat.",
                },
            },
            "monitors": {
                "title": "Monitors in Home Assistant",
                "description": "Minder monitors tonen houdt Home Assistant snel. Problemen van elke monitor komen nog steeds in de WatchFor-kaart en de organisatiesensoren terecht.",
                "data": {
                    "monitor_scope": "Tonen",
                    "monitor_tags": "Tags",
                    "show_hosts": "Servers (hosts) tonen",
                    "sidebar_dashboard": "WatchFor tonen in de zijbalk",
                    "monitors_visible_to": "Wie monitors en incidenten ziet",
                },
                "data_description": {
                    "monitor_tags": "Gebruikt als alleen monitors met tags worden getoond.",
                    "sidebar_dashboard": "Het WatchFor-dashboard dat deze integratie heeft toegevoegd. Uitzetten verwijdert dat dashboard; dashboards die je zelf hebt gemaakt, blijven altijd ongemoeid.",
                    "monitors_visible_to": "Alleen beheerders: andere gebruikers van Home Assistant en spraakassistenten zien in de WatchFor-kaart, het dashboard in de zijbalk en Assist alleen de gezondheid van je huis (de bewakingen en hun status), en het logboek en de incidentgebeurtenissen noemen geen monitor. Home Assistant kan entiteiten niet voor een deel van de gebruikers verbergen, dus de WatchFor-apparaten blijven voor iedereen zichtbaar: elke monitor en server die hier wordt getoond, en de organisatie met haar naam, aantallen, incidentgebeurtenissen en onderhoudsagenda. ‘Geen’ hierboven haalt de monitors en servers weg.",
                },
            },
            "ai": {
                "title": "AI-assistenten verbinden",
                "description": "**Werkt al:** je AI-assistent ({agents}) kan WatchFor lezen — vraag ‘Wat ligt er plat?’ of ‘Is mijn website online?’. Wil je dat hij incidenten bevestigt, onderhoud start of bewakingen instelt, zet dan **Assist mag wijzigingen aanbrengen** aan onder Geavanceerde instellingen. Ook dan kunnen alleen beheerders van Home Assistant dat, en de assistent vraagt het eerst.",
                "sections": mcp_section,
            },
            "ai_no_agent": {
                "title": "AI-assistenten verbinden",
                "description": "Nog geen AI-gespreksagent. Voeg er een toe (OpenAI, Google Gemini, Anthropic, Ollama…) via Instellingen › Apparaten en diensten, sta toe dat hij Home Assistant bedient en vraag hem daarna ‘Wat ligt er plat?’. De ingebouwde Assist van Home Assistant zonder AI begrijpt deze vragen niet.",
                "sections": mcp_section,
            },
            "advanced": {
                "title": "Geavanceerde instellingen",
                "data": {
                    "assist_actions": "Assist mag wijzigingen aanbrengen",
                    "voice_acknowledge": "Spraak mag incidenten bevestigen",
                    "report_ok_items": "Gezonde sensoren opnemen in rapporten",
                    "send_entity_ids": "Entiteit-ID's meesturen met de sensorwaarden",
                    "poll_interval": "WatchFor controleren elke",
                    "silence_minutes": "Waarschuwen als Home Assistant stil is gedurende",
                    "restart_grace_minutes": "Een geplande herstart mag duren tot",
                    "unavailable_minutes": "Een apparaat telt als weg na",
                    "include_unknown": "Ook ‘onbekend’ tellen als weg",
                    "battery_threshold": "Grens voor bijna lege batterij",
                    "exclude_entities": "Deze entiteiten negeren",
                    "exclude_devices": "Deze apparaten negeren",
                    "update_days": "Updates mogen wachten",
                    "backup_max_age_hours": "Waarschuwen als de laatste back-up ouder is dan",
                    "extra_tags": "Extra tags op hier aangemaakte monitors",
                    "remove_mode": "Als deze integratie wordt verwijderd",
                },
                "data_description": {
                    "assist_actions": "Laat een AI-assistent incidenten bevestigen, onderhoud starten en bewakingen instellen als een beheerder van Home Assistant daarom vraagt. Hij vraagt het eerst, maar tekst uit WatchFor kan hem misleiden, dus zet dit alleen aan als je het nodig hebt. Uit: hij kan WatchFor alleen lezen.",
                    "voice_acknowledge": "Spraakassistenten weten niet wie er praat, dus standaard kunnen ze WatchFor alleen lezen. Zet dit aan om ze ook incidenten te laten bevestigen — verder niets.",
                    "report_ok_items": "Elk rapport aan WatchFor noemt de bewaakte sensoren met een probleem; staat dit aan, dan ook de sensoren die in orde zijn (naam, ruimte, status), tot 10 KB. Uit: alleen problemen en aantallen.",
                    "send_entity_ids": "Alleen voor bewakingen die WatchFor beoordeelt (sensorgroepen): de rapporten bevatten de entiteit-ID van elke sensor (bijv. binary_sensor.kitchen_leak), handig voor support. Uit: alleen een sleutel die niet te herleiden is (namen worden nog steeds verstuurd).",
                    "poll_interval": "Hoe vaak Home Assistant WatchFor om nieuws vraagt (elke 60 s ≈ 1–2 verzoeken per minuut).",
                    "silence_minutes": "De bewaking ‘Home Assistant online’ waarschuwt als WatchFor zo lang niets hoort. Met deze instellingen en je abonnement waarschuwt WatchFor na ongeveer {alive_detect} min zonder contact.",
                    "restart_grace_minutes": "De langste wachttijd na een herstart. Een geplande herstart opent een onderhoudsvenster van deze duur, zodat er geen melding komt; het eindigt zodra Home Assistant terug is. Controles oordelen zodra alle apparaten die eerder online waren terug zijn, uiterlijk na deze tijd.",
                    "unavailable_minutes": "Apparaatstatus telt een apparaat als weg als het zo lang niet beschikbaar blijft.",
                    "include_unknown": "Sommige integraties tonen ‘onbekend’ in plaats van ‘niet beschikbaar’ als een apparaat weg is.",
                    "battery_threshold": "Apparaatstatus waarschuwt als een batterij onder deze grens zakt.",
                    "exclude_entities": "Tellen nooit mee voor Apparaatstatus of Systeemstatus.",
                    "exclude_devices": "Tellen nooit mee voor Apparaatstatus — bijvoorbeeld een apparaat dat je bewust hebt losgekoppeld.",
                    "update_days": "Systeemstatus waarschuwt als een update langer wacht.",
                    "backup_max_age_hours": "De bewaking ‘Back-ups’ waarschuwt als de laatste geslaagde automatische back-up ouder is.",
                    "extra_tags": "Worden toegevoegd aan elke WatchFor-monitor die deze Home Assistant aanmaakt, bijvoorbeeld om meerdere huizen te groeperen.",
                    "remove_mode": "Wat er gebeurt met de WatchFor-monitors die deze Home Assistant heeft aangemaakt.",
                },
            },
        },
        "error": {
            "attribute_private": "Locatie-attributen (breedtegraad, adres, …) kunnen niet worden bewaakt — die zouden je huis verlaten.",
            "target_required": "Kies minstens één entiteit, apparaat, ruimte, verdieping, label of integratie.",
            "plan_limit": "Je WatchFor-abonnement heeft geen vrije monitor meer. Verwijder een bewaking of upgrade je abonnement.",
            "forbidden": "WatchFor weigerde: deze sleutel of dit account kan geen monitors aanmaken (schrijfrechten nodig).",
            "cannot_connect": "Kan WatchFor niet bereiken. Probeer het opnieuw.",
        },
        "abort": {
            "ai_done": "Er is niets gewijzigd. De tools van WatchFor blijven beschikbaar voor je AI-assistent.",
            "mcp_ready": "Klaar. Voeg nu de Model Context Protocol-integratie toe (Instellingen › Apparaten en diensten › Integratie toevoegen, of [deze link]({start_url})), plak {mcp_url}, kies **WatchFor** als om inloggegevens wordt gevraagd en geef toegang. Schakel de integratie daarna in bij de instellingen van je gespreksagent.",
            "mcp_failed": "Kon de aanmelding niet voorbereiden: {error}",
            "not_loaded": "WatchFor draait nu niet (controleer de verbinding), dus bewakingen kunnen niet worden gewijzigd.",
        },
    },
    "selector": {
        "device_scope_quick": {
            "options": {
                "keep": "De lijsten hieronder behouden",
                "only_mqtt": "Alleen MQTT (Zigbee2MQTT)",
                "none": "Geen (geen offline apparaten, geen batterijen)",
                "all": "Alle integraties",
            }
        },
        "monitors_visible_to": {
            "options": {
                "everyone": "Iedereen",
                "admins": "Alleen beheerders",
            }
        },
        "monitor_scope": {
            "options": {
                "all": "Alle monitors",
                "tags": "Alleen monitors met deze tags",
                "none": "Geen",
            }
        },
        "condition": {
            "options": {
                "below": "een getal lager wordt dan…",
                "above": "een getal hoger wordt dan…",
                "state_is": "de status gelijk is aan…",
                "state_not": "de status niet gelijk is aan…",
                "unavailable": "het niet beschikbaar of onbekend is",
                "stale": "het niets meer meldt",
                "attribute_is": "een attribuut gelijk is aan…",
                "happens_by": "iets niet vóór een vast tijdstip is gebeurd (dagelijks)",
            }
        },
        "stale_basis": {
            "options": {
                "last_reported": "Elke rapportage (ook met dezelfde waarde)",
                "last_updated": "Elke update",
                "last_changed": "Een gewijzigde waarde",
            }
        },
        "trigger": {
            "options": {
                "state": "Wat ik heb gekozen, verandert van status",
                "automation": "Een van de gekozen automatiseringen wordt uitgevoerd",
                "event": "Een eigen gebeurtenis wordt afgevuurd",
            }
        },
        "watch_action": {
            "options": {
                "edit": "Wijzigen",
                "remove_delete": "Verwijderen en ook de WatchFor-monitor ervan verwijderen",
                "remove_pause": "Verwijderen en de WatchFor-monitor pauzeren (geschiedenis blijft)",
                "remove_keep": "Verwijderen, WatchFor-monitor behouden",
            }
        },
        "remove_mode": {
            "options": {
                "delete": "De aangemaakte monitors verwijderen",
                "pause": "Ze pauzeren (geschiedenis blijft)",
                "keep": "Ze laten draaien",
            }
        },
    },
    "entity": {
        "binary_sensor": {
            "monitor_problem": {
                "name": "Status",
                "state_attributes": {
                    "status": {"name": "WatchFor-status", "state": status_states},
                    "maintenance": {"name": "In onderhoud"},
                    "last_check_failed": {
                        "name": "Laatste controle mislukt (niet bevestigd)"
                    },
                    "reason": {"name": "Reden"},
                    "incident_id": {"name": "Incident"},
                    "incident_url": {"name": "Incident in WatchFor"},
                    "since": {"name": "Sinds"},
                    "severity": {
                        "name": "Ernst",
                        "state": {"critical": "Kritiek", "warning": "Waarschuwing"},
                    },
                    "locations": {"name": "Mislukte locaties"},
                    "last_incident_id": {"name": "Laatste incident"},
                    "last_incident_reason": {"name": "Reden van het laatste incident"},
                    "last_incident_since": {"name": "Laatste incident begonnen"},
                    "last_incident_resolved_at": {"name": "Laatste incident opgelost"},
                },
            },
            "host_online": {
                "name": "Online",
                "state_attributes": {
                    "status": {
                        "name": "WatchFor-status",
                        "state": {
                            "online": "Online",
                            "stale": "Te laat",
                            "offline": "Offline",
                            "never": "Nooit gemeld",
                        },
                    }
                },
            },
            "organization_problem": {"name": "Algemene status"},
            "watch": {"state_attributes": {"reason": {"name": "Reden"}}},
            "watch_alive": {
                "name": "Home Assistant online",
                "state_attributes": {"reason": {"name": "Reden"}},
            },
            "watch_backups": {
                "name": "Back-ups",
                "state_attributes": {"reason": {"name": "Reden"}},
            },
            "watch_device_health": {
                "name": "Apparaatstatus",
                "state_attributes": {"reason": {"name": "Reden"}},
            },
            "watch_system_health": {
                "name": "Systeemstatus",
                "state_attributes": {"reason": {"name": "Reden"}},
            },
            "watch_zigbee": {
                "name": "Zigbee-coördinator",
                "state_attributes": {"reason": {"name": "Reden"}},
            },
        },
        "sensor": {
            "open_incidents": {
                "name": "Open incidenten",
                "unit_of_measurement": "incidenten",
            },
            "monitors_down": {
                "name": "Monitors offline",
                "unit_of_measurement": "monitors",
            },
            "monitors_degraded": {
                "name": "Monitors verstoord",
                "unit_of_measurement": "monitors",
            },
            "monitors_total": {"name": "Monitors"},
            "health_score": {"name": "Gezondheidsscore"},
            "monitor_status": {"name": "WatchFor-status", "state": status_states},
            "response_time": {"name": "Reactietijd"},
            "uptime_30d": {"name": "Uptime (30 dagen)"},
            "last_check": {"name": "Laatste controle"},
            "ssl_days_left": {"name": "Certificaat verloopt over"},
            "ssl_expires": {"name": "Vervaldatum certificaat"},
            "domain_days_left": {"name": "Domein verloopt over"},
            "domain_expires": {"name": "Vervaldatum domein"},
            "cpu": {"name": "CPU"},
            "memory": {"name": "Geheugen"},
            "disk": {"name": "Schijf"},
            "last_seen": {"name": "Laatst gezien"},
        },
        "switch": {"monitoring": {"name": "Monitoring"}},
        "button": {"check_now": {"name": "Nu controleren"}},
        "event": {
            "incident": {
                "name": "Incident",
                "state_attributes": {"event_type": {"state": event_states}},
            },
            "organization_incident": {
                "name": "Incident",
                "state_attributes": {"event_type": {"state": event_states}},
            },
        },
        "image": {"screenshot": {"name": "Laatste schermafbeelding"}},
        "calendar": {"maintenance": {"name": "Onderhoud"}},
    },
    # Automation editor (device triggers/conditions/actions). HA nl style: triggers as participles
    # ("{entity_name} aangezet", "Incident geopend"), conditions as "… is …", actions as infinitives.
    "device_automation": {
        "trigger_type": {
            "went_down": "Offline gegaan",
            "recovered": "Hersteld (weer online)",
            "certificate_expires": "Certificaat verloopt binnen het opgegeven aantal dagen",
            "domain_expires": "Domein verloopt binnen het opgegeven aantal dagen",
            "incident_opened": "Incident geopend",
            "incident_acknowledged": "Incident bevestigd",
            "incident_resolved": "Incident opgelost",
            "went_offline": "Server is offline gegaan",
            "came_online": "Server is weer online gekomen",
            "disk_above": "Schijfgebruik is boven het opgegeven percentage gestegen",
            "watch_problem": "{entity_name} meldt een probleem",
            "watch_ok": "{entity_name} is weer in orde",
        },
        "condition_type": {
            "is_down": "Is offline",
            "is_up": "Is online",
            "certificate_within": "Certificaat verloopt binnen het opgegeven aantal dagen",
            "domain_within": "Domein verloopt binnen het opgegeven aantal dagen",
            "has_open_incident": "Heeft een open incident",
            "is_offline": "Server is offline",
            "is_online": "Server is online",
            "disk_above": "Schijfgebruik ligt boven het opgegeven percentage",
            "watch_is_problem": "{entity_name} meldt een probleem",
            "watch_is_ok": "{entity_name} is in orde",
        },
        "action_type": {
            "check_now": "Nu controleren",
            "pause": "Monitoring pauzeren",
            "resume": "Monitoring hervatten",
            "acknowledge": "Het open incident bevestigen",
            "start_maintenance": "Onderhoud starten",
        },
        "extra_fields": {
            "days": "Dagen",
            "percent": "Percentage",
            "duration": "Duur",
            "for": "Voor minstens",
        },
        "extra_fields_descriptions": {
            "days": "Gaat af bij dit aantal resterende dagen of minder (14 = twee weken of minder).",
            "percent": "Gaat af als het schijfgebruik van de server boven deze waarde stijgt.",
            "duration": "Hoe lang het onderhoudsvenster duurt, in minuten. In die tijd worden meldingen tegengehouden.",
            "for": "Gaat pas af als de status minstens zo lang aanhoudt.",
        },
    },
    "exceptions": {
        "automation_device_missing": {
            "message": "Het WatchFor-apparaat {device_id} bestaat niet meer of is nog niet geladen."
        },
        "automation_entity_missing": {
            "message": "Het WatchFor-apparaat {device_id} heeft geen ingeschakelde entiteit ‘{key}’; schakel die in bij de entiteiten van het apparaat."
        },
        "admin_required": {
            "message": "Alleen een beheerder van Home Assistant kan WatchFor-monitors wijzigen."
        },
        "auth_failed": {
            "message": "WatchFor heeft de sleutel geweigerd of de aanmelding is verlopen."
        },
        "organization_gone": {
            "message": "Je WatchFor-account heeft geen toegang meer tot deze organisatie."
        },
        "rate_limited": {
            "message": "WatchFor vroeg Home Assistant om het rustiger aan te doen; het wordt later opnieuw geprobeerd."
        },
        "update_failed": {"message": "Kon geen gegevens van WatchFor ophalen: {error}"},
        "cannot_connect": {"message": "Kan WatchFor niet bereiken: {error}"},
        "action_failed": {"message": "WatchFor kon dat niet uitvoeren: {error}"},
        "forbidden": {
            "message": "Niet toegestaan door WatchFor (de sleutel heeft schrijfrechten nodig, of een limiet van het abonnement): {error}"
        },
        "conflict": {"message": "Nu niet mogelijk: {error}"},
        "entry_not_found": {
            "message": "Die WatchFor-organisatie is niet ingesteld in Home Assistant."
        },
        "entry_not_loaded": {"message": "WatchFor is nu niet verbonden."},
        "entry_ambiguous": {
            "message": "Er is meer dan één WatchFor-organisatie verbonden; kies er een."
        },
        "not_a_monitor": {"message": "Apparaat {device_id} is geen WatchFor-monitor."},
        "monitor_required": {
            "message": "Kies een monitor (apparaat) of geef een monitor-ID op."
        },
        "incident_required": {
            "message": "Geef een incident-ID op of kies de monitor van het bedoelde incident."
        },
        "no_open_incident": {"message": "Die monitor heeft geen open incident."},
    },
    "issues": {
        "too_many_monitors": {
            "title": "{limit} van {total} WatchFor-monitors getoond",
            "description": "{organization} heeft {total} monitors; Home Assistant toont de eerste {limit} om licht te blijven. Kies er minder via WatchFor → Configureer → Monitors in Home Assistant (bijvoorbeeld alleen monitors met de tag home-assistant).",
        },
        "plan_limit": {
            "title": "WatchFor-abonnement is vol",
            "description": "WatchFor kon geen monitor aanmaken voor {organization}: {error}\n\nVerwijder een bewaking via ‘Configureer’ of upgrade het WatchFor-abonnement; Home Assistant probeert het opnieuw na de volgende herstart of na herladen.",
        },
        "watch_entities_missing": {
            "title": "‘{watch}’ bewaakt entiteiten die niet meer bestaan",
            "description": "De bewaking ‘{watch}’ noemt {count} entiteiten die Home Assistant niet meer heeft: {entities}. Ze zijn verwijderd of hernoemd, dus niets controleert ze. De bewaking beoordeelt de overgebleven entiteiten; is er geen meer over, dan meldt ze een probleem aan WatchFor.\n\nOpen *Instellingen › Apparaten & diensten › WatchFor › Configureren › Bewakingen wijzigen of verwijderen* en kies de entiteiten opnieuw.",
        },
        "heartbeat_failed": {
            "title": "WatchFor-monitor kon niet worden aangemaakt",
            "description": "Het aanmaken van een monitor voor {organization} is mislukt: {error}\n\nHerlaad de integratie om het opnieuw te proberen.",
        },
        "heartbeat_missing": {
            "title": "WatchFor-monitor voor ‘{watch}’ is verwijderd",
            "fix_flow": {
                "step": {
                    "confirm": {
                        "title": "Opnieuw aanmaken?",
                        "description": "De WatchFor-monitor achter ‘{watch}’ bestaat niet meer, dus deze bewaking kan niet waarschuwen. Een nieuwe aanmaken?",
                    }
                },
                "abort": {
                    "failed": "Kon hem niet aanmaken: {error}",
                    "reports_through_home": "Niets te doen: ‘{watch}’ meldt nu via het huis in WatchFor, de oude monitor is niet meer nodig.",
                },
            },
        },
        "entry_down": {
            "title": "{name} start niet: {devices} zonder verbinding",
            "fix_flow": {
                "step": {
                    "init": {
                        "title": "{name} start niet",
                        "description": "{name} start {since} niet, dus {counted}. Heb je dit apparaat verwijderd, verwijder dan de vermelding via **Instellingen › Apparaten & diensten** ([{integration} openen]({entry_url})) en de melding sluit. Hoort het te draaien, controleer dan of het stroom heeft en online is.\n\nOf stop hier met bewaken: alleen de apparaten ervan worden overgeslagen (ongedaan maken onder Configureren › Geavanceerde instellingen › Deze apparaten negeren).",
                        "menu_options": {
                            "stop_watching": "{name} niet meer bewaken",
                        },
                    }
                },
                "abort": {"failed": "Kon het niet wijzigen: {error}"},
            },
        },
        "matter_down": {
            "title": "{name} offline: {devices} zonder verbinding",
            "fix_flow": {
                "step": {
                    "init": {
                        "title": "{name} offline",
                        "description": "{name} bereikt de Matter Server {since} niet, dus {counted}. Controleer of de Matter Server-app (Instellingen › Apps) of je eigen Matter-server draait. Zodra die draait, maakt Home Assistant binnen 10 minuten zelf weer verbinding; herlaad {name} via **Instellingen › Apparaten & diensten** ([openen]({entry_url})) om meteen te verbinden.\n\nOf stop hier met het bewaken van de apparaten (ongedaan maken onder Configureren).",
                        "menu_options": {
                            "stop_watching": "Apparaten van {name} niet meer bewaken",
                        },
                    }
                },
                "abort": {"failed": "Kon het niet wijzigen: {error}"},
            },
        },
        "zwave_down": {
            "title": "{name} offline: {devices} zonder verbinding",
            "fix_flow": {
                "step": {
                    "init": {
                        "title": "{name} offline",
                        "description": "{name} bereikt Z-Wave JS {since} niet, dus {counted}. Controleer of de Z-Wave JS-app (Instellingen › Apps) of je eigen Z-Wave JS-server draait en de Z-Wave-stick erin zit. Zodra die draait, maakt Home Assistant binnen 10 minuten zelf weer verbinding; herlaad {name} via **Instellingen › Apparaten & diensten** ([openen]({entry_url})) om meteen te verbinden.\n\nOf stop hier met het bewaken van de apparaten (ongedaan maken onder Configureren).",
                        "menu_options": {
                            "stop_watching": "Apparaten van {name} niet meer bewaken",
                        },
                    }
                },
                "abort": {"failed": "Kon het niet wijzigen: {error}"},
            },
        },
        "integration_down": {
            "title": "{name} draait niet: {devices} zonder verbinding",
            "fix_flow": {
                "step": {
                    "init": {
                        "title": "{name} draait niet",
                        "description": "{name} start {since} niet, dus {counted}. {moved} (bijvoorbeeld Zigbee2MQTT), schakel {name} dan uit of verwijder het via **Instellingen › Apparaten & diensten** ([openen]({entry_url})) en de melding sluit. Hoort {name} te draaien, bekijk dan de logboeken.\n\nOf stop hier met het bewaken van de apparaten (ongedaan maken onder Configureren).",
                        "menu_options": {
                            "stop_watching": "Apparaten van {name} niet meer bewaken",
                        },
                    }
                },
                "abort": {"failed": "Kon het niet wijzigen: {error}"},
            },
        },
        "abandoned_integration": {
            "title": "Gebruik je {name} niet meer? Stop dan met bewaken",
            "fix_flow": {
                "step": {
                    "init": {
                        "title": "Als je {name} niet meer gebruikt…",
                        "description": "{count} apparaten van {name} zijn al meer dan 6 uur offline{since}. Als je {name} niet meer gebruikt — bijvoorbeeld na een overstap van ZHA naar Zigbee2MQTT — kan WatchFor stoppen met het bewaken ervan. Is dit een storing, blijf dan bewaken.\n\nAls je {name} in Home Assistant verwijdert of uitschakelt ([openen](/config/integrations/integration/{domain})), verdwijnt dit ook. WatchFor verwijdert nooit een andere integratie en schakelt er ook nooit een uit.",
                        "menu_options": {
                            "stop_watching": "{name} niet meer bewaken (apparaten en batterijen)",
                            "keep_watching": "{name} blijven bewaken (niet meer vragen)",
                        },
                    }
                },
                "abort": {"failed": "Kon het niet wijzigen: {error}"},
            },
        },
    },
    "services": {
        "acknowledge_incident": {
            "name": "Incident bevestigen",
            "description": "Bevestigt een open WatchFor-incident, zodat de escalatie stopt.",
            "fields": {
                "incident_id": incident_field,
                "device_id": device_field,
                **entry_fields,
            },
        },
        "resolve_incident": {
            "name": "Incident oplossen",
            "description": "Markeert een WatchFor-incident als opgelost.",
            "fields": {
                "incident_id": incident_field,
                "device_id": device_field,
                **entry_fields,
            },
        },
        "pause_monitor": {
            "name": "Monitor pauzeren",
            "description": "Pauzeert een WatchFor-monitor (sluit de open incidenten ervan).",
            "fields": {
                "device_id": device_field,
                "monitor_id": monitor_id_field,
                **entry_fields,
            },
        },
        "resume_monitor": {
            "name": "Monitor hervatten",
            "description": "Hervat een gepauzeerde WatchFor-monitor en voert een controle uit.",
            "fields": {
                "device_id": device_field,
                "monitor_id": monitor_id_field,
                **entry_fields,
            },
        },
        "check_now": {
            "name": "Nu controleren",
            "description": "Voert direct één controle van een WatchFor-monitor uit.",
            "fields": {
                "device_id": device_field,
                "monitor_id": monitor_id_field,
                **entry_fields,
            },
        },
        "start_maintenance": {
            "name": "Onderhoud starten",
            "description": "Zet WatchFor-meldingen een tijdje stil, bijvoorbeeld terwijl je aan het netwerk werkt.",
            "fields": {
                "duration": {"name": "Duur", "description": "Minuten (5 tot 43200)."},
                "name": {"name": "Naam", "description": "Wordt getoond in WatchFor."},
                "device_id": {
                    "name": "Monitors",
                    "description": "Laat leeg voor alle monitors die in Home Assistant worden getoond.",
                },
                **entry_fields,
            },
        },
        "complete_maintenance": {
            "name": "Onderhoud beëindigen",
            "description": "Beëindigt nu het onderhoud dat vanuit Home Assistant is gestart.",
            "fields": {
                "window_id": {
                    "name": "Onderhoudsvenster-ID",
                    "description": "Laat leeg om al het onderhoud te beëindigen dat vanuit deze Home Assistant is gestart.",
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
        "title": "‘{name}’ staat niet meer in Home Assistant",
        "description": "‘{watch}’ bewaakte **{name}** (`{entity_id}`). Die sensor is verwijderd, hernoemd of opnieuw gekoppeld, dus WatchFor controleert hem niet meer.\n\nWat moet de bewaking doen?",
        "menu_options": {
            "use_suggestion": "In plaats daarvan {suggestion} gebruiken",
            "replace": "Vervangen door een andere sensor…",
            "remove": "Uit deze bewaking verwijderen",
            "wait": "Wachten op een sensor",
        },
        "menu_option_descriptions": {
            "use_suggestion": "{suggestion_id} lijkt dezelfde sensor, opnieuw gekoppeld of pas toegevoegd.",
            "replace": "Kies de sensor die zijn plaats inneemt.",
            "remove": "De bewaking blijft haar andere sensoren controleren. Is er geen meer over, dan wacht ze op een nieuwe.",
            "wait": "De bewaking blijft stil tot er een nieuwe sensor is gekozen of dezelfde terugkomt. Haar WatchFor-monitor wordt gepauzeerd, de geschiedenis blijft bewaard.",
        },
    },
    "replace": {
        "title": "‘{name}’ vervangen",
        "description": "Kies de sensor die ‘{watch}’ bewaakt in plaats van {name}. Sensoren van dezelfde soort worden aangeboden; de beste match is al ingevuld.",
        "data": {"replacement": "Nieuwe sensor"},
    },
}
sensor_aborts = {
    "nothing_gone": "Niets te herstellen: de sensoren zijn terug, of de bewaking is gewijzigd.",
    "failed": "Kon de bewaking niet wijzigen: {error}",
}
z2m_flow = {
    "step": {
        "init": {
            "title": "Beschikbaarheid aanzetten in Zigbee2MQTT?",
            "description": "Zigbee2MQTT meldt niet wanneer een sensor op batterij stil wordt, dus een dode lekmelder zou er nog steeds goed uitzien. {count} van je sensoren hangen hiervan af.\n\nBeschikbaarheid aanzetten?",
            "menu_options": {
                "turn_on": "Aanzetten",
                "in_z2m": "Ik doe het in Zigbee2MQTT",
                "not_now": "Nu niet",
            },
        },
        "turn_on": {
            "title": "Beschikbaarheid aanzetten",
            "description": "WatchFor vraagt Zigbee2MQTT om Beschikbaarheid aan te zetten. Een apparaat dat niets meer meldt, wordt dan als niet beschikbaar getoond, en je bewakingen merken het op.\n\n- Apparaten op batterij die zich zelden melden, kunnen na ongeveer {hours} uur als offline verschijnen. Die tijd kun je in Zigbee2MQTT wijzigen (Instellingen › Beschikbaarheid).\n- Zigbee2MQTT moet hiervoor opnieuw opstarten.",
        },
        "restart": {
            "title": "Zigbee2MQTT opnieuw opstarten?",
            "description": "Zigbee2MQTT moet opnieuw opstarten voordat Beschikbaarheid werkt (ongeveer 30 s zonder Zigbee). WatchFor behandelt dat als gepland: geen meldingen, geen aankondigingen.",
            "menu_options": {"restart_now": "Nu opnieuw opstarten", "later": "Later"},
        },
    },
    "abort": {
        "z2m_unknown": "Zigbee2MQTT is nu niet bereikbaar vanuit Home Assistant. Probeer het opnieuw zodra het draait.",
        "z2m_failed": "Zigbee2MQTT heeft het niet geaccepteerd: {error}",
        "z2m_restart_later": "Beschikbaarheid staat aan en werkt zodra Zigbee2MQTT opnieuw opstart.",
        "z2m_in_z2m": "Open Zigbee2MQTT ([{url}]({url})) › Instellingen › Beschikbaarheid en zet het aan. Deze melding verdwijnt zodra het aan staat.",
        "z2m_in_z2m_no_link": "Open Zigbee2MQTT › Instellingen › Beschikbaarheid en zet het aan. Deze melding verdwijnt zodra het aan staat.",
        "z2m_not_now": "Oké, nu niet. WatchFor begint er niet meer over.",
    },
}

S["options"]["step"]["init"]["menu_options"]["gone"] = "Als sensoren verdwijnen"
S["options"]["step"]["init"]["menu_option_descriptions"]["gone"] = (
    "Wat een bewaking doet als een sensor wordt verwijderd, hernoemd of opnieuw gekoppeld."
)
S["options"]["step"]["gone"] = {
    "title": "Als sensoren verdwijnen",
    "description": "Een sensor kan uit Home Assistant verdwijnen: een apparaat verwijderd, een integratie vervangen (ZHA → Zigbee2MQTT), een entiteit hernoemd. Een hernoemde sensor wordt vanzelf gevolgd; voor de andere gevallen kies je hier.\n\nEen incident werkt als een taak: het blijft open tot je de sensor vervangt, uit de bewaking verwijdert of de bewaking op een sensor laat wachten. Het incident in WatchFor oplossen telt als ‘Wachten op een sensor’: de bewaking wacht dan stil, met haar WatchFor-monitor gepauzeerd. Met ‘Alleen een melding in Home Assistant’ wacht de bewaking meteen op een sensor, en Reparaties vraagt je wat je wilt doen.",
    "data": {
        "gone_all": "Alle sensoren van een bewaking zijn weg",
        "gone_some": "Sommige sensoren van een bewaking zijn weg",
        "gone_new_sensor": "Een wachtende bewaking vindt dezelfde sensor terug",
    },
    "data_description": {
        "gone_all": "De bewaking beschermt niets tot je iets doet. Een waarschuwingsincident is zichtbaar in WatchFor en telt niet mee voor de uptime; een verwijderde sensor wordt nooit via een speaker aangekondigd.",
        "gone_some": "De bewaking blijft de andere controleren.",
        "gone_new_sensor": "Hetzelfde apparaat opnieuw gekoppeld (zelfde Zigbee- of netwerkadres).",
    },
}
S["options"]["step"]["watch_details"]["data"]["gone_action"] = (
    "Als alle sensoren van deze bewaking weg zijn"
)
S["options"]["step"]["watch_details"]["data_description"]["gone_action"] = (
    "Bijvoorbeeld ‘Kritiek incident’ voor je enige rookmelder."
)
S["options"]["step"].update(sensor_steps)
S["options"]["abort"].update(sensor_aborts)
S["selector"]["watch_action"]["options"]["fix_sensors"] = (
    "Ontbrekende sensoren herstellen"
)
S["selector"]["gone_all"] = {
    "options": {
        "critical": "Kritiek incident",
        "warning": "Waarschuwingsincident",
        "notify": "Alleen een melding in Home Assistant",
    }
}
S["selector"]["gone_some"] = {
    "options": {
        "notice": "Een melding bij de bewaking en in Reparaties",
        "warning": "Waarschuwingsincident",
    }
}
S["selector"]["gone_new_sensor"] = {
    "options": {"ask": "Vraag het mij", "auto": "Automatisch gebruiken"}
}
S["selector"]["gone_action"] = {
    "options": {
        "default": "Zoals ingesteld bij ‘Als sensoren verdwijnen’",
        "critical": "Kritiek incident",
        "warning": "Waarschuwingsincident",
        "notify": "Alleen een melding in Home Assistant",
    }
}
S["issues"]["heartbeat_missing"]["fix_flow"]["step"]["init"] = {
    "title": "De WatchFor-monitor van ‘{watch}’ is verwijderd",
    "description": "De WatchFor-monitor achter ‘{watch}’ bestaat niet meer, dus deze bewaking kan niet waarschuwen.",
    "menu_options": {
        "confirm": "De monitor opnieuw aanmaken",
        "remove_watch": "De bewaking verwijderen",
    },
}
S["issues"]["watch_sensors_gone"] = {
    "title": "{watch}: ‘{entities}’ staat niet meer in Home Assistant",
    "fix_flow": {"step": dict(sensor_steps), "abort": dict(sensor_aborts)},
}
S["issues"]["watch_sensors_gone_many"] = {
    "title": "{watch}: {count} sensoren staan niet meer in Home Assistant",
    "fix_flow": {"step": dict(sensor_steps), "abort": dict(sensor_aborts)},
}
S["issues"]["watch_waiting"] = {
    "title": "{watch} wacht op een sensor",
    "fix_flow": {
        "step": {
            "init": {
                "title": "{watch} wacht op een sensor",
                "description": "Alle sensoren van ‘{watch}’ zijn uit Home Assistant verdwenen, dus de bewaking wacht op een sensor: er wordt niets gecontroleerd, haar WatchFor-monitor is gepauzeerd en de geschiedenis blijft bewaard.",
                "menu_options": {
                    "pick": "Kies een sensor…",
                    "keep_waiting": "Blijven wachten (geen herinneringen meer)",
                    "remove_delete": S["selector"]["watch_action"]["options"][
                        "remove_delete"
                    ],
                    "remove_pause": S["selector"]["watch_action"]["options"][
                        "remove_pause"
                    ],
                },
                "menu_option_descriptions": {
                    "pick": "De bewaking controleert hem vanaf nu; haar WatchFor-monitor wordt hervat.",
                    "keep_waiting": "Voor als je later een nieuwe sensor koppelt.",
                },
            },
            "pick": {
                "title": "Kies een sensor voor {watch}",
                "description": "Sensoren van dezelfde soort worden aangeboden.",
                "data": {"replacement": "Sensor"},
            },
        },
        "abort": dict(sensor_aborts),
    },
}
S["issues"]["sensors_moved"] = {
    "title": "{count} sensoren van {from} zijn weg. Verhuisd naar {to}?",
    "fix_flow": {
        "step": {
            "init": {
                "title": "{count} sensoren van {from} zijn weg",
                "description": "Het lijkt erop dat je ze naar {to} hebt verhuisd. Voor {matched} ervan vond WatchFor hetzelfde apparaat:\n\n{rows}\n\nGebruik deze, loop ze een voor een door, of laat de bewakingen op sensoren wachten.",
                "menu_options": {
                    "use_matches": "De matches gebruiken (de rest wacht)",
                    "one_by_one": "Een voor een…",
                    "wait_all": "Wachten op sensoren",
                },
            },
            **sensor_steps,
        },
        "abort": dict(sensor_aborts),
    },
}
S["issues"]["new_sensor"] = {
    "title": "‘{watch}’ kan {new} gebruiken in plaats van {old}",
    "fix_flow": {
        "step": {
            "init": {
                "title": "De nieuwe sensor gebruiken?",
                "description": "`{entity_id}` lijkt hetzelfde apparaat waar de bewaking op wacht. Gebruiken? De bewaking gaat het dan controleren en haar WatchFor-monitor wordt hervat.",
            }
        },
        "abort": dict(sensor_aborts),
    },
}
S["issues"]["sensor_back"] = {
    "title": "‘{watch}’: {old} is terug in Home Assistant",
    "fix_flow": {
        "step": {
            "init": {
                "title": "{old} weer controleren?",
                "description": "`{entity_id}` is precies de sensor waar de bewaking op wacht, terug in Home Assistant. Weer controleren? De bewaking gaat hem dan controleren en haar WatchFor-monitor wordt hervat.",
            }
        },
        "abort": dict(sensor_aborts),
    },
}
S["issues"]["z2m_availability"] = {
    "title": "Zigbee2MQTT meldt niet wanneer een sensor op batterij stil wordt",
    "fix_flow": z2m_flow,
}
S["issues"]["z2m_restart"] = {
    "title": "Zigbee2MQTT moet opnieuw opstarten voordat Beschikbaarheid werkt",
    "fix_flow": z2m_flow,
}


# ---- 0.6.0: one home, one channel (onboarding, battery levels, homes) ----
S["config"]["step"]["watched"] = {
    "title": "Bijna klaar",
    "description": "{headline} Wat er bewaakt wordt:\n{watched}\n\n{recipient}\n\n{result}\n\nAlles hieronder is optioneel; je kunt het later in WatchFor aanpassen.",
    "menu_options": {
        "test_alert": "Stuur me een testmelding",
        "telegram": "Meldingen via Telegram",
        "app": "Meldingen in de WatchFor-app",
        "email": "Meldingen per e-mail",
        "finish": "Installatie afronden",
    },
    "menu_option_descriptions": {
        "test_alert": "Gaat nu meteen de deur uit, net als een echte melding.",
        "telegram": "Opent de WatchFor-bot: tik op Start en kom dan terug.",
        "app": "Pushmeldingen op je telefoon.",
        "email": "Naar het e-mailadres van je WatchFor-account.",
        "finish": "Het huis staat binnen een paar seconden in WatchFor.",
    },
}
S["config"]["step"]["app"] = {
    "title": "WatchFor-app",
    "description": "1. Installeer de app: [Google Play]({play_url}){qr}\n\nLog in met je WatchFor-account; meldingen voor dit huis komen dan binnen als pushmelding. Druk op **Verzenden** om terug te gaan.",
}
S["config"]["progress"]["telegram"] = (
    "Open [de WatchFor-bot in Telegram]({link}) op je telefoon of computer en tik op **Start**. Dit venster gaat vanzelf verder zodra Telegram gekoppeld is (tot 5 minuten)."
)
S["config"]["create_entry"]["created_home_more"] = (
    "WatchFor bewaakt **{home}** nu als één huis: één verbinding en één rapport voor alle bewakingen. [Het huis openen in WatchFor]({home_url}).\n\nOok aangemaakt:\n{created}\n\nWatchFor verstuurt de meldingen zelf, dus ze komen ook aan als thuis de stroom of het internet uitvalt. [Wat je huis verlaat]({privacy_url}).\n\nAls Home Assistant nu vraagt om apparaten een naam en ruimte te geven, kun je gewoon op **Overslaan en voltooien** drukken."
)
S["config"]["create_entry"]["created_home"] = (
    "WatchFor bewaakt **{home}** nu als één huis: één verbinding en één rapport voor alle bewakingen. [Het huis openen in WatchFor]({home_url}).\n\nWatchFor verstuurt de meldingen zelf, dus ze komen ook aan als thuis de stroom of het internet uitvalt. [Wat je huis verlaat]({privacy_url}).\n\nAls Home Assistant nu vraagt om apparaten een naam en ruimte te geven, kun je gewoon op **Overslaan en voltooien** drukken."
)
S["config"]["step"]["telegram"] = {"title": "Telegram koppelen"}
S["options"]["step"]["advanced"]["data"]["battery_critical"] = (
    "Grens voor kritieke batterijen"
)
S["options"]["step"]["advanced"]["data"]["battery_critical_safety"] = (
    "Kritieke grens voor veiligheidssensoren"
)
S["options"]["step"]["advanced"]["data_description"]["battery_threshold"] = (
    "Een batterij op of onder deze waarde telt als bijna leeg."
)
S["options"]["step"]["advanced"]["data_description"]["battery_critical"] = (
    "Een batterij op of onder deze waarde is kritiek: WatchFor meldt het meteen. Mag niet hoger zijn dan de grens voor bijna lege batterijen."
)
S["options"]["step"]["advanced"]["data_description"]["battery_critical_safety"] = (
    "Hetzelfde voor batterijen van lek-, rook-, gas- en deursensoren die een veiligheidsbewaking dekt: die waarschuwen eerder."
)
S["options"]["error"]["critical_above_low"] = (
    "Een kritieke grens mag niet hoger zijn dan de grens voor bijna lege batterijen."
)
S["options"]["error"]["safety_below_critical"] = (
    "De grens voor veiligheidssensoren mag niet lager zijn dan de kritieke grens."
)
S["options"]["step"]["advanced"]["description"] = "{home_note}"
S["options"]["step"]["gone"]["description"] += "\n\n{home_note}"
S["options"]["step"]["gone"]["data"]["new_safety_sensor"] = (
    "Er wordt een nieuwe lek-, rook- of deursensor gekoppeld"
)
S["options"]["step"]["gone"]["data_description"]["new_safety_sensor"] = (
    "Hem vanzelf toevoegen aan de veiligheidsbewaking van zijn soort, of eerst vragen via Reparaties."
)
S["selector"]["new_safety_sensor"] = {
    "options": {"auto": "Automatisch toevoegen", "ask": "Eerst vragen"}
}
S["config"]["step"]["privacy"] = {
    "title": "Sensornamen in WatchFor?",
    "description": "WatchFor moet weten wanneer er iets mis is. Hoe je sensoren heten, hoeft het niet te weten. Kies wat de rapporten aan WatchFor bevatten ([wat je huis verlaat]({privacy_url})).\n\nIn de privémodus staat in een melding ‘Waterlek · 1 sensor reports a problem’, en welke het is zie je in Home Assistant. Je kunt dit later wijzigen onder Configureren › Geavanceerde instellingen.",
    "menu_options": {
        "share_names": "Sensornamen delen (nuttigere meldingen)",
        "private_names": "Privé: namen blijven in Home Assistant",
    },
    "menu_option_descriptions": {
        "share_names": "Meldingen noemen de sensor, ruimte en batterijstand: ‘Lekkage keuken: nat’.",
        "private_names": "Alleen problemen en aantallen verlaten je huis. Je eigen bewakingen heten ‘Watch 1’, ‘Watch 2’ …",
    },
}
S["options"]["step"]["advanced"]["data"]["private_mode"] = (
    "Privémodus: namen blijven in Home Assistant"
)
S["options"]["step"]["advanced"]["data_description"]["private_mode"] = (
    "Rapporten bevatten alleen problemen en aantallen: geen namen van sensoren, apparaten of ruimtes, geen entiteit-ID’s, geen batterijpercentages, en je eigen bewakingen heten ‘Watch 1’, ‘Watch 2’ … Een melding zegt dan ‘Waterlek · 1 sensor reports a problem’, en welke het is zie je in Home Assistant."
)
S["issues"]["home_waiting_for_slot"] = {
    "title": "Je WatchFor-huis wacht op een vrije plek",
    "description": "Het WatchFor-abonnement van {organization} heeft geen vrije plek voor een huis, dus WatchFor bewaakt dit huis nog niet als één huis. Bewakingen die al een eigen WatchFor-monitor hadden, houden die tot dan. Maak een plek vrij of kies een ander abonnement; Home Assistant schakelt vanzelf over.",
}
S["issues"]["home_claim_blocked"] = {
    "title": "WatchFor kon de bewakingen van dit huis nog niet samenvoegen",
    "description": "{reason}\n\nWatchFor heeft niets veranderd: elke bewaking houdt een eigen WatchFor-monitor en meldt zoals voorheen. Bekijk je huizen in WatchFor ({url}); Home Assistant probeert het om de paar uur opnieuw.",
}
S["issues"]["home_unmerged"] = {
    "title": "Dit huis is in WatchFor geen geheel meer",
    "fix_flow": {
        "step": {
            "init": {
                "title": "De bewakingen weer samenvoegen tot één huis?",
                "description": "Het huis van {organization} staat niet meer in WatchFor: het is weer opgesplitst in monitors per bewaking, of verwijderd. Opgesplitst meldt elke bewaking weer aan een eigen WatchFor-monitor. Verwijderd bewaakt niets dit huis van buitenaf tot je de bewakingen weer groepeert. Verzend om er weer één huis van te maken, of negeer dit om alles te laten zoals het is.",
            }
        },
        "abort": {"failed": "Het lukte niet: {error}"},
    },
}
S["config"]["step"]["package"]["description"] = "\n".join(
    "{plan_line}" if "{free_slots}" in _line else _line
    for _line in S["config"]["step"]["package"]["description"].split("\n")
)
S["config"]["step"]["package"]["data_description"]["device_health"] = (
    "Meldt wanneer apparaten wegvallen (15 min niet beschikbaar) of een batterij op 20 % of lager staat."
)
S["config"]["step"]["package"]["data_description"]["suggestions"] = (
    "Kant-en-klare bewakingen voor gevonden sensoren."
)
S["config"]["create_entry"]["created_waiting"] = (
    "Alle huizen van je abonnement zijn in gebruik, dus voorlopig heeft elke bewaking zoals vroeger een eigen WatchFor-monitor:\n{created}\n\nZodra er een huis vrij is (verwijder er een in WatchFor › Huizen of kies een groter abonnement), worden ze vanzelf één huis. Tot die tijd staat er een melding onder Instellingen › Reparaties. [Wat je huis verlaat]({privacy_url}).\n\nVraagt Home Assistant je nu apparaten een naam en een ruimte te geven, dan kun je gewoon op **Overslaan en voltooien** drukken."
)
S["config"]["create_entry"]["created_home_paused"] = (
    "**{home}** staat in WatchFor, maar het huis is daar **gepauzeerd**: er gaan geen meldingen uit tot je het hervat ([huis openen]({home_url})). Tot dan herinnert Instellingen › Reparaties je eraan.\n\n[Wat je huis verlaat]({privacy_url}).\n\nVraagt Home Assistant je nu apparaten een naam en een ruimte te geven, dan kun je gewoon op **Overslaan en voltooien** drukken."
)
S["config"]["error"]["homes_busy"] = (
    "WatchFor is nu even druk (te veel verzoeken). Wacht een moment en druk opnieuw op Verzenden: er is niets dubbel ingesteld."
)
S["issues"]["home_paused"] = {
    "title": "Je WatchFor-huis is gepauzeerd",
    "description": "Het huis van {organization} is gepauzeerd in WatchFor, dus er gaan geen meldingen voor uit, ook niet als Home Assistant offline gaat. Home Assistant blijft rapporteren. Hervat het in WatchFor ([huis openen]({url})); geschiedenis en instellingen blijven bewaard.",
}
S["issues"]["home_too_many_checks"] = {
    "title": "Meer dan 64 controles voor één huis",
    "description": "Een WatchFor-huis meldt hoogstens {limit} controles, en dit huis heeft er {count}. De eerste {limit} gaan in het rapport van het huis; de andere {left} houden hun eigen WatchFor-monitor als ze die hadden, en worden anders niet van buitenaf bewaakt. Verwijder een paar bewakingen via Configureren om alles in het huis te krijgen.",
}
S["issues"]["new_safety_sensor"] = {
    "title": "Nieuwe sensor {sensor}: bewaken in ‘{watch}’?",
    "fix_flow": {
        "step": {
            "init": {
                "title": "{sensor} bewaken?",
                "description": "`{entity_id}` is net gekoppeld en lijkt op de sensoren van de veiligheidsbewaking ‘{watch}’. Verzend om hem toe te voegen, of negeer dit om hem weg te laten.",
            }
        },
        "abort": {
            "failed": "Het lukte niet: {error}",
            "nothing_new": "Die sensor of bewaking is er niet meer.",
        },
    },
}

# 0.6.7: Repairs notes when WatchFor's answer or address can't be used.
S["issues"]["metrics_unavailable"] = {
    "title": "Beschikbaarheidscijfers van WatchFor zijn niet te lezen",
    "description": (
        "Home Assistant kon de cijfers voor beschikbaarheid, reactietijd en vervaldatums van {organization} niet uit WatchFor lezen: {error}\n\nAl het andere blijft werken, en die cijfers blijven zoals ze het laatst zijn gelezen. Home Assistant probeert het elke 5 minuten opnieuw; deze melding verdwijnt zodra het lukt."
    ),
}
S["issues"]["ping_refused"] = {
    "title": "Home Assistant stuurt geen heartbeats meer naar WatchFor",
    "description": (
        "WatchFor gaf {organization} een heartbeat-adres dat niet op de WatchFor-server staat waarmee deze integratie is ingesteld ({server}), dus Home Assistant heeft daar niets heen gestuurd. Tot dat is opgelost, krijgt WatchFor van dit huis geen heartbeat of rapport en kan het melden dat het offline is.\n\nAls {server} de juiste server is, verwijder dan de WatchFor-integratie en voeg haar opnieuw toe, zodat WatchFor een nieuw adres geeft. Deze melding verdwijnt zodra er een heartbeat uitgaat."
    ),
}
S["issues"]["screenshot_refused"] = {
    "title": "Een schermafbeelding van WatchFor is niet geladen",
    "description": (
        "WatchFor gaf Home Assistant een link naar een schermafbeelding van {monitor} die niet op WatchFors eigen opslag staat ({host}), dus Home Assistant heeft die niet geopend en toont de laatste schermafbeelding. Deze melding verdwijnt zodra er een schermafbeelding laadt."
    ),
}
# 0.7: the sensors of the machine Home Assistant runs on.
S["entity"]["sensor"].update(
    {
        "host_cpu": {"name": "CPU"},
        "host_memory": {"name": "Geheugen"},
        "host_disk": {"name": "Schijf"},
        "host_disk_free": {"name": "Vrije schijfruimte"},
        "host_database": {"name": "Databasegrootte"},
    }
)

# 0.7.0: one mode. Home Assistant connects to WatchFor only as a home: no
# monitor per watch, no claim, nothing deleted or re-created per watch.
S["config"]["step"]["api_key"]["description"] = (
    "Maak een sleutel aan in WatchFor: [Settings → API keys]({keys_url}). {scopes}\n\nGeen WatchFor-account? [Maak er gratis een aan]({signup_url})."
)
S["config"]["step"]["access"] = {
    "title": "Wat mag Home Assistant in WatchFor wijzigen?",
    "description": "Je kunt dit later wijzigen via Configureren (je meldt je dan opnieuw aan).",
    "menu_options": {
        "access_write": "Lezen + schrijven (aanbevolen)",
        "access_home_only": "Lezen + alleen dit huis",
        "access_read": "Alleen lezen",
    },
    "menu_option_descriptions": {
        "access_write": "Dit huis, je monitors, incidenten en onderhoud: bevestigen en pauzeren vanuit Home Assistant.",
        "access_home_only": "Minste toegang: Home Assistant wijzigt alleen dit huis. Incidenten bevestig je en monitors pauzeer je in WatchFor.",
        "access_read": "Je monitors in Home Assistant, maar geen huis in WatchFor: niets bewaakt dit huis van buitenaf.",
    },
}
S["config"]["error"].pop("plan_limit")
for _key in ("created", "created_partial", "created_waiting"):
    S["config"]["create_entry"].pop(_key)
S["config"]["create_entry"]["created_no_home"] = (
    "WatchFor Homes is nog niet beschikbaar voor je organisatie, dus WatchFor bewaakt dit huis nog niet van buitenaf. Je bewakingen worden in Home Assistant gecontroleerd, en een melding onder Instellingen › Reparaties laat weten wanneer dit verandert; Home Assistant vraagt het WatchFor één keer per dag.\n\nOok aangemaakt:\n{created}\n\n[WatchFor openen]({dashboard_url}). [Wat je huis verlaat]({privacy_url}).\n\nAls Home Assistant je nu vraagt om apparaten een naam te geven en ruimtes te kiezen, kun je gewoon op **Overslaan en voltooien** drukken."
)
S["config"]["create_entry"]["created_read_only"] = (
    "Je WatchFor-monitors staan nu in Home Assistant. Met een alleen-lezen-verbinding bewaakt WatchFor dit huis niet van buitenaf.\n\n[WatchFor openen]({dashboard_url}). [Wat je huis verlaat]({privacy_url}).\n\nAls Home Assistant je nu vraagt om apparaten een naam te geven en ruimtes te kiezen, kun je gewoon op **Overslaan en voltooien** drukken."
)
S["config"]["step"]["reauth_confirm"]["description"] = (
    "De WatchFor-aanmelding voor {organization} is verlopen. Meld je opnieuw aan om de monitors in Home Assistant actueel te houden. (Home Assistant is intussen gewoon aan WatchFor blijven rapporteren.)"
)
S["options"]["step"]["watch_confirm"]["description"] = (
    "**{preview}**\n\nDeze bewaking omvat op dit moment {count}. Bij opslaan komt ze bij de controles van dit huis in WatchFor."
)
S["options"]["step"]["watch_confirm_private"]["description"] = (
    "**{preview}**\n\nDeze bewaking omvat op dit moment {count}. Bij opslaan komt ze bij de controles van dit huis in WatchFor.\n\n🔒 Deze bewaking omvat een persoon, een telefoon of een locatiesensor. WatchFor hoort alleen dat aan de regel is voldaan — nooit waar iemand is."
)
S["options"]["step"]["presets"]["data"].pop("remove_mode")
S["options"]["step"]["presets"]["data_description"].pop("remove_mode")
for _key in ("silence_minutes",):
    S["options"]["step"]["advanced"]["data"].pop(_key)
    S["options"]["step"]["advanced"]["data_description"].pop(_key)
S["options"]["step"]["advanced"]["data_description"]["extra_tags"] = (
    "Worden toegevoegd aan de controles van buitenaf die deze Home Assistant aanmaakt, bijvoorbeeld om meerdere huizen te groeperen."
)
S["options"]["step"]["advanced"]["data_description"]["remove_mode"] = (
    "Wat er met dit huis en de controles van buitenaf in WatchFor gebeurt."
)
S["options"]["step"]["gone"]["description"] = (
    "Een sensor kan uit Home Assistant verdwijnen: een apparaat verwijderd, een integratie vervangen (ZHA → Zigbee2MQTT), een entiteit hernoemd. Een hernoemde sensor wordt vanzelf gevolgd; voor de andere gevallen kies je hier.\n\nHet rapport van het huis noemt de verdwenen sensoren tot je de sensor vervangt, uit de bewaking verwijdert of de bewaking op een sensor laat wachten (haar controle is dan in WatchFor gepauzeerd, de geschiedenis blijft bewaard). Met ‘Alleen een melding in Home Assistant’ wacht de bewaking meteen op een sensor, en Reparaties vraagt je wat je wilt doen.\n\n{home_note}"
)
S["options"]["step"]["init"]["menu_options"]["access"] = "Toegang"
S["options"]["step"]["init"]["menu_option_descriptions"]["access"] = (
    "Wat Home Assistant in WatchFor mag wijzigen: lezen + schrijven, alleen dit huis of alleen lezen."
)
S["options"]["step"]["access"] = {
    "title": "Toegang",
    "description": "Nu: **{current}**. Om dit te wijzigen meld je je opnieuw aan bij WatchFor en kies je daar de toegang. Verstuur om te beginnen.",
}
S["options"]["abort"]["reauth_started"] = (
    "Home Assistant vraagt je om je opnieuw aan te melden bij WatchFor: open de melding in Instellingen."
)
S["options"]["error"].pop("plan_limit")
S["options"]["error"].pop("forbidden")
S["options"]["error"].pop("cannot_connect")
S["selector"]["watch_action"]["options"] = {
    "edit": "Wijzigen",
    "fix_sensors": "Ontbrekende sensoren herstellen",
    "remove": "Verwijderen",
}
S["selector"]["remove_mode"]["options"] = {
    "delete": "Het huis en de aangemaakte controles verwijderen",
    "pause": "Het huis pauzeren (geschiedenis blijft)",
    "keep": "Ze laten draaien",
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
    "Alle sensoren van ‘{watch}’ zijn uit Home Assistant verdwenen, dus de bewaking wacht op een sensor: er wordt niets gecontroleerd, haar controle is in WatchFor gepauzeerd en de geschiedenis blijft bewaard."
)
_waiting["menu_options"] = {
    "pick": "Kies een sensor…",
    "keep_waiting": "Blijven wachten (geen herinneringen meer)",
    "remove": "Bewaking verwijderen",
}
_waiting["menu_option_descriptions"]["pick"] = (
    "De bewaking controleert hem vanaf nu; haar controle in WatchFor gaat door."
)
S["issues"]["new_sensor"]["fix_flow"]["step"]["init"]["description"] = (
    "`{entity_id}` lijkt hetzelfde apparaat waar de bewaking op wacht. Gebruiken? De bewaking gaat het dan controleren en haar controle in WatchFor gaat door."
)
S["issues"]["sensor_back"]["fix_flow"]["step"]["init"]["description"] = (
    "`{entity_id}` is precies de sensor waar de bewaking op wacht, terug in Home Assistant. Weer controleren? De bewaking gaat hem dan controleren en haar controle in WatchFor gaat door."
)
S["issues"]["home_waiting_for_slot"] = {
    "title": "Je WatchFor-huis wacht op een vrije plek",
    "description": "Het WatchFor-abonnement van {organization} heeft geen vrije plek voor een huis, dus WatchFor bewaakt dit huis nog niet. Maak een plek vrij of kies een groter abonnement; het huis start vanzelf.",
}
S["issues"]["home_unmerged"] = {
    "title": "Dit huis is uit WatchFor verwijderd",
    "fix_flow": {
        "step": {
            "init": {
                "title": "Dit huis weer aan WatchFor toevoegen?",
                "description": "Het huis van {organization} is uit WatchFor verwijderd, dus niets bewaakt het van buitenaf. Verstuur om het weer toe te voegen, of negeer dit om het weg te laten.",
            }
        },
        "abort": {"failed": "Het lukte niet: {error}"},
    },
}
S["issues"]["home_too_many_checks"] = {
    "title": "Bewakingen die niet naar WatchFor gaan: {count}",
    "description": "Een WatchFor-huis heeft hoogstens {limit} controles. Deze bewakingen vallen buiten de limiet en gaan niet naar WatchFor, dus niets bewaakt ze van buitenaf: {watches}.\n\nVerwijder of combineer bewakingen via Configureren om ze te versturen.",
}
S["issues"]["homes_unavailable"] = {
    "title": "WatchFor Homes is nog niet beschikbaar voor je organisatie",
    "description": "WatchFor Homes is nog niet beschikbaar voor {organization}, dus WatchFor bewaakt dit huis niet van buitenaf. Je bewakingen worden nog steeds in Home Assistant gecontroleerd, en je monitors blijven werken.\n\nBlijf tot die tijd op WatchFor voor Home Assistant 0.6.x. Home Assistant vraagt het WatchFor één keer per dag opnieuw; deze melding verdwijnt zodra het huis is ingesteld.",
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
    "title": "WatchFor Homes is nog niet beschikbaar voor je organisatie",
    "description": "WatchFor Homes is nog niet beschikbaar voor {organization}, dus WatchFor waarschuwt je niet over deze controles. Blijf tot dan op 0.6.x – 0.7.0 stopt de oude monitors per controle, en die zouden een melding geven.\n\nJe controles worden nog steeds in Home Assistant gedaan en je monitors blijven werken. Home Assistant vraagt het WatchFor één keer per dag opnieuw; deze melding verdwijnt zodra het huis is ingesteld.",
}
S["config"]["create_entry"]["created_no_home"] = (
    "WatchFor Homes is nog niet beschikbaar voor je organisatie, dus WatchFor waarschuwt je niet over deze controles. Blijf tot dan op 0.6.x – 0.7.0 stopt de oude monitors per controle, en die zouden een melding geven. Een melding onder Instellingen › Reparaties laat weten wanneer dit verandert.\n\nOok aangemaakt:\n{created}\n\n[WatchFor openen]({dashboard_url}). [Wat je huis verlaat]({privacy_url}).\n\nAls Home Assistant je nu vraagt apparaten een naam te geven en ruimtes te kiezen, kun je gewoon op **Overslaan en voltooien** drukken."
)
S["issues"]["home_blocked"] = {
    "title": "Deze WatchFor-koppeling kan dit huis niet toevoegen",
    "fix_flow": {
        "step": {
            "init": {
                "title": "Opnieuw met WatchFor verbinden?",
                "description": "WatchFor weigerde het huis van {organization} toe te voegen: {reason}\n\nDat gebeurt bij de aanmelding van een lid dat geen eigenaar of beheerder is, een sleutel met alleen leesrechten, of een sleutel „alleen dit huis” die voor een andere Home Assistant is gemaakt. Bevestig om je opnieuw aan te melden (of een nieuwe sleutel te plakken) als eigenaar of beheerder. Home Assistant vraagt het ook één keer per dag opnieuw.",
            }
        },
        "abort": {"failed": "Dat lukte niet: {error}"},
    },
}
S["config"]["error"]["home_refused"] = (
    "WatchFor weigerde dit huis toe te voegen: deze aanmelding of sleutel kan geen huizen toevoegen (een lid dat geen eigenaar of beheerder is, een sleutel met alleen leesrechten, of een sleutel „alleen dit huis” voor een andere Home Assistant). Meld je aan als eigenaar of beheerder, of gebruik een nieuwe sleutel."
)

# 0.7.0 QA: Homes availability told before the questions (a new install never
# hears about 0.6.x), a refusal at setup with WatchFor's reason and two ways
# on, a reconnect from Repairs that says why (never "expired").
S["config"]["step"]["homes_unavailable"] = {
    "title": "WatchFor Homes is nog niet beschikbaar",
    "description": "WatchFor Homes is nog niet beschikbaar voor {organization} – je controles werken nog steeds in Home Assistant, maar WatchFor kan je er niet over waarschuwen.\n\nJe kunt de installatie nu afronden: Home Assistant vraagt het WatchFor één keer per dag en voegt dit huis toe zodra Homes beschikbaar is.",
}
S["config"]["step"]["home_refused"] = {
    "title": "WatchFor kan dit huis niet toevoegen",
    "description": "WatchFor weigerde dit huis toe te voegen: {reason}\n\nDat gebeurt bij de aanmelding van een lid dat geen eigenaar of beheerder is, een sleutel met alleen leesrechten, of een sleutel „alleen dit huis” die voor een andere Home Assistant is gemaakt.",
    "menu_options": {
        "refused_finish": "Afronden zonder huis (Instellingen › Reparaties biedt aan opnieuw te verbinden)",
        "refused_back": "Terug en verbinden als eigenaar of beheerder",
    },
}
S["config"]["step"]["reauth_home"] = {
    "title": "Opnieuw verbinden zodat WatchFor dit huis kan toevoegen",
    "description": "WatchFor weigerde het huis van {organization} toe te voegen: {reason}\n\nMeld je opnieuw aan als eigenaar of beheerder van de organisatie, of plak een sleutel met lees- en schrijfrechten. Je controles blijven intussen werken in Home Assistant.",
}
_tail = S["config"]["create_entry"]["created_no_home"].split("\n\n", 1)[1]
S["config"]["create_entry"]["created_no_home"] = (
    "WatchFor Homes is nog niet beschikbaar voor je organisatie – je controles werken nog steeds in Home Assistant, maar WatchFor kan je er niet over waarschuwen. Home Assistant vraagt het WatchFor één keer per dag en voegt dit huis toe zodra Homes beschikbaar is; intussen zegt een melding onder Instellingen › Reparaties dat."
    + "\n\n"
    + _tail
)
S["config"]["create_entry"]["created_home_blocked"] = (
    "Dit huis staat niet in WatchFor: WatchFor weigerde het toe te voegen ({reason}). Je controles werken nog steeds in Home Assistant, maar WatchFor kan je er niet over waarschuwen. Onder Instellingen › Reparaties kun je opnieuw verbinden als eigenaar of beheerder; Home Assistant vraagt het ook één keer per dag opnieuw."
    + "\n\n"
    + _tail
)
S["config"]["error"].pop("home_refused")
S["issues"]["homes_unavailable_new"] = {
    "title": "WatchFor Homes is nog niet beschikbaar voor je organisatie",
    "description": "WatchFor Homes is nog niet beschikbaar voor {organization} – je controles werken nog steeds in Home Assistant, maar WatchFor kan je er niet over waarschuwen.\n\nHome Assistant vraagt het WatchFor één keer per dag opnieuw; deze melding verdwijnt zodra het huis is ingesteld.",
}
S["issues"]["home_blocked"]["fix_flow"]["abort"]["reconnect_started"] = (
    "Opnieuw verbinden zodat WatchFor dit huis kan toevoegen: open [WatchFor onder Instellingen › Apparaten en diensten]({url}) en rond het verbinden daar af. Deze melding verdwijnt zodra het huis is toegevoegd."
)

# QA batch 2: Repairs' own Ignore (in the note's menu) is named, never a
# button this dialog doesn't have.
S["issues"]["home_unmerged"]["fix_flow"]["step"]["init"]["description"] = (
    "Het huis van {organization} is uit WatchFor verwijderd, dus niemand bewaakt het van buitenaf. Bevestig om het opnieuw toe te voegen. Wil je het weglaten, sluit dit dan en kies **Negeren** in het ⋮-menu van deze melding onder Instellingen › Reparaties."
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
    + "Plak een API-sleutel met lees- en schrijfrechten van een eigenaar of beheerder van de organisatie. Home Assistant vraagt het WatchFor dan meteen opnieuw.",
    "data": {"api_key": S["config"]["step"]["api_key"]["data"]["api_key"]},
}
_flow["error"] = {
    "invalid_auth": S["config"]["error"]["invalid_auth"],
    "cannot_connect": S["config"]["error"]["cannot_connect"],
    "wrong_organization": S["config"]["abort"]["wrong_organization"],
    "read_only": "Deze sleutel kan alleen lezen. Maak als eigenaar of beheerder een sleutel met lees- en schrijfrechten.",
}
_flow["abort"].pop("reconnect_started")
_flow["abort"]["reconnect_reconfigure"] = (
    "Opnieuw verbinden zodat WatchFor dit huis kan toevoegen: open [WatchFor onder Instellingen › Apparaten en diensten]({url}), kies ⋮ › **Opnieuw configureren** en meld je aan als eigenaar of beheerder van de organisatie."
)
S["config"]["step"].pop("reauth_home")

# 0.7.1: one set of checks for a watch (Configure and the dashboard's editor).
S["options"]["error"]["value_number"] = "Vul een getal in, bijvoorbeeld 20 of 4,5."
S["options"]["error"]["value_required"] = "Vul dit in."
S["options"]["error"]["too_long"] = "Dat is te lang. Maak het korter."

# 0.7.3: WatchFor no longer adds a dashboard itself (HACS review). Setup says
# how to add it, in Home Assistant's own words for the buttons.
_DASHBOARD_TIP = "**Je WatchFor-dashboard:** open [Instellingen › Dashboards](/config/lovelace/dashboards), kies **Dashboard toevoegen**, dan **WatchFor** en **Maak aan**. Het bouwt zichzelf op uit dit huis."
for _step in (S["config"]["step"]["package"], S["options"]["step"]["monitors"]):
    _step["data"].pop("sidebar_dashboard")
    _step["data_description"].pop("sidebar_dashboard")
S["options"]["step"]["init"]["menu_option_descriptions"]["monitors"] = (
    "Welke WatchFor-monitors hier apparaten worden."
)
_visible = S["options"]["step"]["monitors"]["data_description"]
assert "het dashboard in de zijbalk" in _visible["monitors_visible_to"]
_visible["monitors_visible_to"] = _visible["monitors_visible_to"].replace(
    "het dashboard in de zijbalk", "het WatchFor-dashboard"
)
for _key, _text in S["config"]["create_entry"].items():
    _head, _sep, _rest = _text.partition("\n\n")
    S["config"]["create_entry"][_key] = _head + "\n\n" + _DASHBOARD_TIP + _sep + _rest

if __name__ == "__main__":
    write_language("nl", S)
