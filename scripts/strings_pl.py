"""Polish strings (writes translations/pl.json; keys must mirror English).

Home Assistant terms followed (HA frontend 20261125.5 + core 2026.12.2, pl):
  Ustawienia › Urządzenia oraz usługi › Dodaj integrację; Integracje; Encje / encja;
  Urządzenia / urządzenie; Problemy (Repairs page); Kopie zapasowe; Aktualizacje;
  Kondycja systemu (System health); Konfiguruj; Rekonfiguracja (⋮ menu);
  Zatwierdź (config-flow Submit); Pomiń i zakończ (Skip and finish); Panel / panele
  (dashboard); pasek boczny (sidebar); Obszary, Piętra, Etykiety; Asystent (Assist);
  agent konwersacji; Wczytaj ponownie (Reload); konserwacja (maintenance).
  Entity state labels are lowercase, as Home Assistant's Polish states are.
WatchFor words: monitor (monitor), obserwacja (watch), sygnał życia (heartbeat),
  incydent, potwierdzić (acknowledge), rozwiązać (resolve), serwer (host), tag,
  organizacja, dostępność (uptime), kondycja urządzeń / domu (device / home health).
The user is addressed informally (ty), as Home Assistant's Polish UI does.
Device automations follow HA pl: triggers in the future tense ("zmieni się", "wykryje" →
  "Przestanie działać"), conditions in the present ("jest zamknięty" → "Nie działa"), actions
  imperative; "For at least" = "Przez co najmniej" (HA's own label). The days/percent field
  descriptions are shared by a trigger and a condition, so they say "Zadziała, gdy…" (fits both),
  not "Uruchamia się" (a condition starts nothing).
"""

from translation_tools import write_language

entry_fields = {
    "config_entry_id": {
        "name": "Organizacja WatchFor",
        "description": "Potrzebne tylko wtedy, gdy Home Assistant jest połączony z więcej niż jedną organizacją WatchFor.",
    },
}
device_field = {
    "name": "Monitor",
    "description": "Monitor WatchFor (urządzenie), którego dotyczy akcja.",
}
monitor_id_field = {
    "name": "ID monitora",
    "description": "ID monitora WatchFor, jeśli nie wybierasz urządzenia.",
}
incident_field = {
    "name": "ID incydentu",
    "description": "Numer incydentu. Automatyzacje pobierają go ze zdarzenia `watchfor_incident` (`trigger.event.data.incident_id`).",
}
status_states = {
    "up": "działa",
    "degraded": "zakłócenia",
    "down": "awaria",
    "paused": "wstrzymany",
    "unknown": "nieznany",
}
event_states = {
    "incident_opened": "otwarty",
    "incident_acknowledged": "potwierdzony",
    "incident_resolved": "rozwiązany",
}
reason = {"reason": {"name": "Powód"}}

S = {
    "config": {
        "flow_title": "WatchFor: {name}",
        "step": {
            "user": {
                "title": "Połącz WatchFor",
                "description": "WatchFor obserwuje twój dom z zewnątrz: jeśli Home Assistant przestanie działać albo zabraknie prądu lub internetu, i tak dostaniesz alert. Do tego twoje monitory WatchFor pojawią się w Home Assistant.\n\nNie masz jeszcze konta? Podczas logowania możesz je założyć za darmo.",
                "menu_options": {
                    "oauth": "Zaloguj się przez WatchFor (lub załóż darmowe konto)",
                    "api_key": "Użyj klucza API",
                },
                "menu_option_descriptions": {
                    "oauth": "Zalecane. Otwiera watchfor.io: logujesz się lub rejestrujesz, zatwierdzasz dostęp i od razu wracasz tutaj.",
                    "api_key": "Wklej klucz z WatchFor → Settings → API keys.",
                },
            },
            "auth": {
                "title": "Zaloguj się do WatchFor",
                "description": "Otworzy się okno WatchFor. Zaloguj się – lub załóż darmowe konto – i zatwierdź dostęp dla Home Assistant. Potem od razu wrócisz tutaj.",
            },
            "api_key": {
                "title": "Wklej swój klucz API",
                "description": "Utwórz klucz w WatchFor: [Settings → API keys]({keys_url}). Wybierz zakres **Read + write**, aby Home Assistant mógł tworzyć swoje monitory sygnału życia i potwierdzać incydenty.\n\nNie masz konta WatchFor? [Załóż darmowe]({signup_url}).",
                "data": {"api_key": "Klucz API"},
                "data_description": {
                    "api_key": "Zaczyna się od wf_live_. Jest przechowywany tylko w Home Assistant i nie będzie już wyświetlany."
                },
                "sections": {
                    "advanced": {
                        "name": "Zaawansowane",
                        "data": {"server": "Serwer WatchFor"},
                        "data_description": {
                            "server": "Zostaw domyślny (watchfor.io), chyba że używasz innego serwera WatchFor."
                        },
                    }
                },
            },
            "read_only": {
                "title": "Ten klucz pozwala tylko na odczyt",
                "description": "Z kluczem tylko do odczytu zobaczysz swoje monitory WatchFor w Home Assistant, ale WatchFor nie będzie mógł obserwować tego domu (do tego potrzebny jest klucz z zakresem **Read + write**), a akcje takie jak potwierdzanie incydentów nie będą działać.\n\nMożesz [utworzyć klucz z prawem zapisu]({keys_url}) i zmienić go później w menu ⋮ integracji → Rekonfiguracja. Kontynuować z kluczem tylko do odczytu?",
            },
            "organization": {
                "title": "Która organizacja?",
                "description": "Twoje konto WatchFor należy do kilku organizacji. Wybierz tę, której ma używać ten dom.",
                "data": {"organization": "Organizacja"},
            },
            "package": {
                "title": "Co ma obserwować WatchFor?",
                "description": "Wszystko jest już zaznaczone – wystarczy nacisnąć **Zatwierdź** i monitorowanie się rozpocznie. W każdej chwili możesz to zmienić w opcji „Konfiguruj”.\n\n**Twój dom widziany z internetu:** {outside}\n**Znaleziono w tym domu:** {found}; {batteries}.\n**Plan:** {plan} – monitory w użyciu: {used} z {limit}, wolne: {free_slots}. Każda obserwacja poniżej zajmuje jeden monitor.\n\nTwój dom opuszcza tylko to, co wybierzesz, i tylko jako krótki powód, gdy coś jest nie tak ([co opuszcza twój dom]({privacy_url})).",
                "data": {
                    "alive": "Ten Home Assistant jest online",
                    "backups": "Kopie zapasowe",
                    "device_health": "Kondycja urządzeń",
                    "system_health": "Kondycja systemu",
                    "zigbee": "Koordynator Zigbee",
                    "suggestions": "Obserwuj także te z zewnątrz",
                    "check_reachable": "Sprawdź, czy mój Home Assistant jest osiągalny z internetu",
                    "show_monitors": "Pokaż moje monitory i serwery WatchFor w Home Assistant",
                    "sidebar_dashboard": "Pokaż WatchFor na pasku bocznym",
                    "monitor_scope": "Które monitory",
                },
                "data_description": {
                    "alive": "Powiadomi cię z zewnątrz w ciągu kilku minut, jeśli Home Assistant przestanie działać albo zabraknie prądu lub internetu. Zaplanowane ponowne uruchomienia nigdy nie wywołują alertu.",
                    "backups": "Powiadomi, gdy automatyczna kopia zapasowa się nie uda lub przez 3 dni nie powstanie żadna udana. Zaznaczone tylko wtedy, gdy automatyczne kopie zapasowe są skonfigurowane (Ustawienia › System › Kopie zapasowe) – inaczej alert pojawiłby się od razu.",
                    "device_health": "Powiadomi, gdy urządzenia przestaną odpowiadać (niedostępne przez 15 min) lub bateria spadnie poniżej 20%.",
                    "system_health": "Powiadomi, gdy aktualizacje będą czekać 2 tygodnie, pojawią się problemy do naprawy lub integracja się nie wczyta.",
                    "zigbee": "Jeden alert, gdy mostek Zigbee2MQTT lub ZHA nie działa przez 2 minuty – zamiast osobnego dla każdego urządzenia Zigbee.",
                    "suggestions": "Gotowe obserwacje dla znalezionych czujników. Każda z nich to jeden monitor WatchFor.",
                    "check_reachable": "Jednorazowo wysyła twój adres internetowy do serwerów sprawdzających WatchFor, żeby go przetestowały. Zostaw wyłączone, jeśli wolisz tego nie robić.",
                    "show_monitors": "Każdy monitor staje się urządzeniem z czujnikiem problemu, zdarzeniem incydentu, przełącznikiem wstrzymania i przyciskiem „Sprawdź teraz”.",
                    "sidebar_dashboard": "Dodaje panel WatchFor do paska bocznego. Tworzy się sam; możesz go edytować lub ukryć jak każdy panel.",
                    "monitor_scope": "Liczba monitorów w twojej organizacji: {monitors}. Żeby Home Assistant działał szybko, pokazuj tylko monitory z tagiem home-assistant (problemy wszystkich monitorów i tak pojawią się na karcie WatchFor i w czujnikach).",
                },
                "sections": {
                    "advanced": {
                        "name": "Zaawansowane",
                        "data": {
                            "device_integrations": "Kondycja urządzeń obserwuje urządzenia z",
                            "ignore_orphaned": "Ignoruj urządzenia niedziałających integracji",
                            "extra_tags": "Dodatkowe tagi",
                        },
                        "data_description": {
                            "device_integrations": "Odznacz integracje, które cię nie interesują, np. taką, którą właśnie usuwasz.",
                            "ignore_orphaned": "Urządzenia integracji wyłączonej, niewczytanej lub usuniętej pozostają „niedostępne” na zawsze: to pozostałości, a nie urządzenia, które przestały odpowiadać.",
                            "extra_tags": "Dodawane do każdego monitora utworzonego tutaj, np. żeby pogrupować kilka domów.",
                        },
                    }
                },
            },
            "outside": {
                "title": "Twój dom widziany z internetu",
                "description": "{result}",
                "data": {
                    "outside_checks": "Sprawdzaj z zewnątrz mój adres dostępu zdalnego"
                },
                "data_description": {
                    "outside_checks": "Sprawdzenie HTTPS co 5 minut i sprawdzenie ważności certyfikatu z regionu {region}, najbliższego ci regionu WatchFor. Zajmuje 2 monitory."
                },
            },
            "reauth_confirm": {
                "title": "Zaloguj się ponownie do WatchFor",
                "description": "Logowanie do WatchFor dla organizacji {organization} wygasło. Zaloguj się ponownie, aby monitory w Home Assistant były aktualne. (Home Assistant przez cały ten czas wysyłał sygnały życia do WatchFor.)",
            },
        },
        "progress": {
            "analyze": "Sprawdzam twój plan, urządzenia i to, czy Home Assistant jest osiągalny z internetu… (kilka sekund)",
        },
        "error": {
            "invalid_server": "Użyj adresu https:// (zwykły http tylko dla serwera na tym komputerze).",
            "invalid_auth": "Ten klucz nie działa. Sprawdź, czy został skopiowany w całości i czy nie został unieważniony.",
            "cannot_connect": "Nie można połączyć się z WatchFor. Sprawdź połączenie Home Assistant z internetem i spróbuj ponownie.",
            "plan_limit": "Potrzebne monitory: {needed}, a wolnych w twoim planie: {free_slots}. Odznacz kilka pozycji lub zmień plan na wyższy.",
            "unknown": "Wystąpił nieoczekiwany błąd. Spróbuj ponownie.",
        },
        "abort": {
            "already_configured": "Ta organizacja WatchFor jest już połączona.",
            "reauth_successful": "Zalogowano ponownie. Wszystko wróciło do normy.",
            "reconfigure_successful": "Zapisano.",
            "wrong_organization": "Ten klucz lub konto należy do innej organizacji WatchFor. Użyj klucza lub konta tej organizacji, którą połączono na początku.",
            "oauth_unavailable": "Logowanie przez WatchFor jest teraz niedostępne. Użyj klucza API.",
            "no_organization": "Twoje konto WatchFor nie ma jeszcze organizacji. Dokończ rejestrację na watchfor.io, a potem dodaj integrację ponownie.",
            "cannot_connect": "Nie można połączyć się z WatchFor. Spróbuj ponownie za minutę.",
            "user_rejected_authorize": "Dostęp w WatchFor nie został zatwierdzony. Spróbuj ponownie lub użyj klucza API.",
            "oauth_error": "Logowanie przez WatchFor nie powiodło się. Spróbuj ponownie lub użyj klucza API.",
            "oauth_failed": "Logowanie przez WatchFor nie powiodło się. Spróbuj ponownie lub użyj klucza API.",
            "oauth_unauthorized": "WatchFor nie zaakceptował logowania. Spróbuj ponownie lub użyj klucza API.",
            "oauth_timeout": "WatchFor zbyt długo nie odpowiadał. Spróbuj ponownie lub użyj klucza API.",
            "authorize_url_timeout": "WatchFor zbyt długo nie odpowiadał. Spróbuj ponownie lub użyj klucza API.",
            "no_url_available": "Home Assistant nie zna własnego adresu, więc po zalogowaniu nie da się tu wrócić. Użyj klucza API.",
            "missing_configuration": "Logowanie przez WatchFor nie jest skonfigurowane. Użyj klucza API.",
            "missing_credentials": "Logowanie przez WatchFor nie jest skonfigurowane. Użyj klucza API.",
            "oauth_implementation_unavailable": "Logowanie przez WatchFor jest teraz niedostępne. Użyj klucza API.",
        },
        "create_entry": {
            "created": "WatchFor obserwuje teraz twój dom. Utworzono w WatchFor:\n{created}\n\nAlerty trafiają tam, gdzie twoje powiadomienia WatchFor (domyślnie na e-mail). W [panelu WatchFor]({dashboard_url}) możesz dodać Slack, Telegram, Discord, ntfy lub inny z 16 typów kanałów. [Co opuszcza twój dom]({privacy_url}).\n\nJeśli Home Assistant poprosi teraz o nazwanie urządzeń i wybranie obszarów, możesz po prostu nacisnąć **Pomiń i zakończ**.",
            "created_partial": "WatchFor obserwuje teraz twój dom. Utworzono w WatchFor:\n{created}\n\nNie utworzono:\n{failed}\n\nAlerty trafiają tam, gdzie twoje powiadomienia WatchFor (domyślnie na e-mail). W [panelu WatchFor]({dashboard_url}) możesz dodać Slack, Telegram, Discord, ntfy lub inny z 16 typów kanałów. [Co opuszcza twój dom]({privacy_url}).\n\nJeśli Home Assistant poprosi teraz o nazwanie urządzeń i wybranie obszarów, możesz po prostu nacisnąć **Pomiń i zakończ**.",
            "default": "WatchFor jest połączony.",
        },
    },
    "options": {
        "step": {
            "init": {
                "title": "WatchFor",
                "menu_options": {
                    "add_watch": "Dodaj obserwację",
                    "manage_watches": "Edytuj lub usuń obserwacje",
                    "sensor_groups": "Grupy czujników: ocenia WatchFor",
                    "presets": "Wbudowane obserwacje (online, kopie zapasowe, urządzenia, system, Zigbee)",
                    "devices": "Kondycja urządzeń i Zigbee",
                    "monitors": "Monitory widoczne w Home Assistant",
                    "ai": "Połącz asystentów AI",
                    "advanced": "Ustawienia zaawansowane",
                },
                "menu_option_descriptions": {
                    "add_watch": "Alert z zewnątrz, gdy coś w domu jest nie tak – wyciek, niezamknięte drzwi, za ciepła zamrażarka.",
                    "manage_watches": "Zmień regułę obserwacji albo ją usuń.",
                    "sensor_groups": "Obserwacje, które WatchFor ocenia na podstawie wartości czujników, i czujniki wysyłane przez Home Assistant.",
                    "presets": "Włącz lub wyłącz gotowe obserwacje.",
                    "devices": "Które integracje obserwuje kondycja urządzeń, jakie pozostałości ignorować, koordynatory Zigbee.",
                    "monitors": "Które monitory WatchFor stają się tu urządzeniami oraz panel na pasku bocznym.",
                    "ai": "Zapytaj asystenta AI „Co nie działa?” albo pozwól mu potwierdzać incydenty.",
                    "advanced": "Czasy, progi, ignorowane urządzenia i co się dzieje po usunięciu integracji.",
                },
            },
            "add_watch": {
                "title": "Dodaj obserwację",
                "description": "Wybierz cokolwiek w domu – encje, urządzenia, obszary, piętra lub etykiety – i określ, kiedy WatchFor ma wysłać alert. WatchFor wysyła alerty z zewnątrz, więc działa nawet wtedy, gdy telefon nie może połączyć się z domem. Osoby, telefony i czujniki lokalizacji są uwzględniane tylko wtedy, gdy wybierzesz je pojedynczo.",
                "data": {
                    "name": "Nazwa",
                    "target": "Co obserwować",
                    "integration": "Tylko encje tej integracji",
                    "condition": "Alert, gdy",
                },
                "data_description": {
                    "name": "Widoczna w alertach, np. „Za ciepła zamrażarka”.",
                    "target": "Obszary, piętra, etykiety i urządzenia obejmują swoje encje – także te dodane później.",
                    "integration": "Opcjonalnie, np. mqtt dla urządzeń Zigbee2MQTT.",
                    "condition": "Co uznać za problem.",
                },
            },
            "watch_details": {
                "title": "Ustawienia warunku",
                # QA 0.7.1: how urgent is set in WatchFor per group (describe.py).
                "description": "{urgency}",
                "data": {
                    "below_value": "Poniżej",
                    "above_value": "Powyżej",
                    "state": "Stan",
                    "value": "Wartość",
                    "attribute": "Atrybut",
                    "for_minutes": "Trwa co najmniej",
                    "stale_hours": "Brak danych dłużej niż",
                    "stale_basis": "Co liczy się jako oznaka życia",
                },
                "data_description": {
                    "below_value": "Liczba w jednostce encji, np. 20 dla 20%.",
                    "above_value": "Liczba w jednostce encji, np. -12 dla zamrażarki.",
                    "state": "Wybierz stan tak, jak pokazuje go encja – dla drzwi to „otwarto” lub „zamknięto”.",
                    "value": "Wartość atrybutu, przy której ma być alert.",
                    "attribute": "Tak jak w sekcji „Atrybuty” w szczegółach encji.",
                    "for_minutes": "Ignoruj chwilowe wahania: alert tylko wtedy, gdy stan utrzymuje się tak długo.",
                    "stale_basis": "Po czym poznać, że encja wciąż działa.",
                },
            },
            "watch_schedule": {
                "title": "Musi się wydarzyć do",
                # QA 0.7.1: how urgent is set in WatchFor per group (describe.py).
                "description": "{urgency}",
                "data": {
                    "deadline": "Termin (codziennie)",
                    "trigger": "Co ma się wydarzyć",
                    "for_minutes": "Zapas po terminie",
                },
                "data_description": {
                    "deadline": "W strefie czasowej Home Assistant.",
                    "trigger": "Uruchamia się jedna z wybranych automatyzacji, wybrany element zmienia stan lub wywoływane jest własne zdarzenie.",
                    "for_minutes": "WatchFor wyśle alert tyle minut po terminie, jeśli nadal nic się nie wydarzyło.",
                },
            },
            "watch_event": {
                "title": "Które zdarzenie?",
                "data": {"event_type": "Typ zdarzenia"},
                "data_description": {
                    "event_type": "event_type wywoływany przez twoją automatyzację lub skrypt, np. backup_finished."
                },
            },
            "watch_state_to": {
                "title": "Jaki stan?",
                "data": {"state": "Stan docelowy"},
                "data_description": {
                    "state": "Zostaw puste, jeśli liczy się każda zmiana."
                },
            },
            "watch_confirm": {
                "title": "Wszystko się zgadza?",
                "description": "**{preview}**\n\nTa obserwacja obejmuje teraz {count}. Zapisanie utworzy jeden monitor WatchFor.",
            },
            "watch_confirm_private": {
                "title": "Wszystko się zgadza?",
                "description": "**{preview}**\n\nTa obserwacja obejmuje teraz {count}. Zapisanie utworzy jeden monitor WatchFor.\n\n🔒 Ta obserwacja uwzględnia osobę, telefon lub czujnik lokalizacji. WatchFor dowie się tylko, że reguła została spełniona – nigdy, gdzie ktoś jest.",
            },
            "sensor_groups": {
                "title": "Grupy czujników: ocenia WatchFor",
                "description": "WatchFor ocenia te obserwacje według grup czujników ustawionych w WatchFor (zalanie, dym, baterie, urządzenia offline…). Home Assistant wysyła wartości wymienionych czujników — co kilka minut, a zmiany zalania, dymu, gazu i czadu od razu — i sam już tych obserwacji nie ocenia. Każda nazwa otwiera reguły tej obserwacji w WatchFor.\n\n{watches}\n\nDla każdego czujnika wysyłane są: nazwa, identyfikator encji (chyba że wyłączono go w ustawieniach zaawansowanych), obszar, typ, wartość lub stan, jednostka i czas ostatniej zmiany. Czujniki ruchu, zajętości, obecności i inne bez wartości wartej wysłania: tylko to, czy są online. Nigdy nie są wysyłane: atrybuty, osoby, telefony, miejsca. [Co opuszcza twój dom]({privacy_url})",
            },
            "manage_watches": {
                "title": "Edytuj lub usuń obserwację",
                "data": {"watch": "Obserwacja", "action": "Co zrobić"},
            },
            "presets": {
                "title": "Wbudowane obserwacje",
                "data": {
                    "alive": "Ten Home Assistant jest online",
                    "backups": "Kopie zapasowe",
                    "device_health": "Kondycja urządzeń",
                    "system_health": "Kondycja systemu",
                    "zigbee": "Koordynator Zigbee",
                    "remove_mode": "Gdy którąś wyłączysz",
                },
                "data_description": {
                    "alive": "Powiadomi cię z zewnątrz w ciągu kilku minut, jeśli Home Assistant przestanie działać albo zabraknie prądu lub internetu. Zaplanowane ponowne uruchomienia nigdy nie wywołują alertu.",
                    "backups": "Powiadomi, gdy automatyczna kopia zapasowa się nie uda lub przez 3 dni nie powstanie żadna udana. Wymaga automatycznych kopii zapasowych (Ustawienia › System › Kopie zapasowe).",
                    "device_health": "Powiadomi, gdy urządzenia przestaną odpowiadać lub bateria będzie słaba (progi w ustawieniach zaawansowanych).",
                    "system_health": "Powiadomi, gdy aktualizacje będą czekać 2 tygodnie, pojawią się problemy do naprawy lub integracja się nie wczyta.",
                    "zigbee": "Jeden alert, gdy mostek Zigbee2MQTT lub ZHA nie działa przez 2 minuty; kondycja urządzeń nie wymienia wtedy każdego urządzenia Zigbee.",
                    "remove_mode": "Co się dzieje z monitorem WatchFor obserwacji, którą wyłączasz.",
                },
            },
            "devices": {
                "title": "Kondycja urządzeń i Zigbee",
                "description": "Kondycja urządzeń zgłasza dwie rzeczy: **urządzenia offline** (długo niedostępne) i **słabe baterie**. Wybierz integracje dla każdej z nich – liczby pokazują, ile urządzeń ma tutaj każda integracja. Przy nowych instalacjach telefony (Mobile App) są pomijane w sprawdzaniu baterii: rozładowujący się telefon to nic niezwykłego. Integracje wyłączone lub usunięte są ignorowane automatycznie.",
                "data": {
                    "scope_quick": "Szybki wybór",
                    "battery_integrations": "Słabe baterie: sprawdzaj baterie z",
                    "device_integrations": "Urządzenia offline: obserwuj urządzenia z",
                    "ignore_orphaned": "Ignoruj urządzenia niedziałających integracji",
                    "ignore_media_devices": "Nie uznawaj telewizorów, głośników i konsol za offline",
                    "coordinators": "Obserwowane koordynatory Zigbee",
                },
                "data_description": {
                    "scope_quick": "„Zachowaj listy poniżej” używa twoich zaznaczeń; pozostałe opcje po zatwierdzeniu zastępują obie listy.",
                    "battery_integrations": "Liczą się tylko integracje zaznaczone także wyżej. Integracje dodane później też są sprawdzane.",
                    "device_integrations": "Integracje dodane później też są obserwowane.",
                    "ignore_orphaned": "Urządzenia integracji wyłączonej, niewczytanej lub usuniętej pozostają „niedostępne” na zawsze: to pozostałości, a nie urządzenia, które przestały odpowiadać.",
                    "ignore_media_devices": "Często są wyłączone. Nadal widać je w szczegółach kondycji urządzeń jako „nie liczone”.",
                    "coordinators": "Używane przez obserwację „Koordynator Zigbee” (Wbudowane obserwacje). ZHA, która nie uruchomiła się ani razu od startu Home Assistant, nie jest liczona – zgłasza ją kondycja systemu.",
                },
            },
            "monitors": {
                "title": "Monitory widoczne w Home Assistant",
                "description": "Mniej widocznych monitorów to szybszy Home Assistant. Problemy wszystkich monitorów i tak trafiają na kartę WatchFor i do czujników organizacji.",
                "data": {
                    "monitor_scope": "Pokaż",
                    "monitor_tags": "Tagi",
                    "show_hosts": "Pokaż serwery (hosty)",
                    "sidebar_dashboard": "Pokaż WatchFor na pasku bocznym",
                    "monitors_visible_to": "Kto widzi monitory i incydenty",
                },
                "data_description": {
                    "monitor_tags": "Używane, gdy wyświetlane są tylko monitory z tagami.",
                    "sidebar_dashboard": "Panel WatchFor dodany przez tę integrację. Wyłączenie usuwa ten panel; panele utworzone przez ciebie nigdy nie są zmieniane.",
                    "monitors_visible_to": "Tylko administratorzy: inni użytkownicy Home Assistant i asystenci głosowi widzą na karcie WatchFor, w panelu na pasku bocznym i w Assist tylko stan twojego domu (obserwacje i ich stany), a dziennik i zdarzenia incydentów nie podają nazw monitorów. Home Assistant nie potrafi ukryć encji przed częścią użytkowników, więc urządzenia WatchFor pozostają widoczne dla wszystkich: każdy pokazany tu monitor i serwer oraz organizacja z nazwą, licznikami, zdarzeniami incydentów i kalendarzem konserwacji. „Żadne” wyżej usuwa monitory i serwery.",
                },
            },
            "ai": {
                "title": "Połącz asystentów AI",
                "description": "**Już działa:** twój asystent AI ({agents}) może odczytywać WatchFor – zapytaj go „Co nie działa?” albo „Czy moja strona działa?”. Aby mógł potwierdzać incydenty, rozpoczynać konserwację lub tworzyć obserwacje, włącz **Assist może wprowadzać zmiany** w ustawieniach zaawansowanych. Nawet wtedy mogą to robić tylko administratorzy Home Assistant, a asystent najpierw pyta.",
                "sections": {
                    "advanced": {
                        "name": "Zaawansowane: wszystkie narzędzia WatchFor",
                        "data": {
                            "prepare_mcp": "Przygotuj logowanie WatchFor dla klienta MCP"
                        },
                        "data_description": {
                            "prepare_mcp": "Łączy własny serwer MCP WatchFor ({mcp_url}) przez integrację Model Context Protocol w Home Assistant. **Uwaga:** AI w Home Assistant dostaje wtedy wszystkie narzędzia WatchFor z uprawnieniami twojego konta, także do usuwania monitorów, reguł alertów i stron statusu. Home Assistant nie blokuje tych narzędzi ani nie prosi o potwierdzenie, a może ich używać każdy, kto rozmawia z tym asystentem, także głosowo. Home Assistant przygotuje logowanie; potem dodajesz tę integrację i wklejasz adres."
                        },
                    }
                },
            },
            "ai_no_agent": {
                "title": "Połącz asystentów AI",
                "description": "Nie ma jeszcze agenta konwersacji AI. Dodaj go (OpenAI, Google Gemini, Anthropic, Ollama…) w Ustawienia › Urządzenia oraz usługi, pozwól mu sterować Home Assistant, a potem zapytaj „Co nie działa?”. Wbudowany Asystent Home Assistant bez AI nie rozumie takich pytań.",
                "sections": {
                    "advanced": {
                        "name": "Zaawansowane: wszystkie narzędzia WatchFor",
                        "data": {
                            "prepare_mcp": "Przygotuj logowanie WatchFor dla klienta MCP"
                        },
                        "data_description": {
                            "prepare_mcp": "Łączy własny serwer MCP WatchFor ({mcp_url}) przez integrację Model Context Protocol w Home Assistant. **Uwaga:** AI w Home Assistant dostaje wtedy wszystkie narzędzia WatchFor z uprawnieniami twojego konta, także do usuwania monitorów, reguł alertów i stron statusu. Home Assistant nie blokuje tych narzędzi ani nie prosi o potwierdzenie, a może ich używać każdy, kto rozmawia z tym asystentem, także głosowo. Home Assistant przygotuje logowanie; potem dodajesz tę integrację i wklejasz adres."
                        },
                    }
                },
            },
            "advanced": {
                "title": "Ustawienia zaawansowane",
                "data": {
                    "assist_actions": "Assist może wprowadzać zmiany",
                    "voice_acknowledge": "Asystenci głosowi mogą potwierdzać incydenty",
                    "report_ok_items": "Uwzględniaj w raportach sprawne czujniki",
                    "send_entity_ids": "Wysyłaj identyfikatory encji z wartościami czujników",
                    "poll_interval": "Sprawdzaj WatchFor co",
                    "silence_minutes": "Alert, gdy Home Assistant milczy przez",
                    "restart_grace_minutes": "Zaplanowane ponowne uruchomienie może trwać do",
                    "unavailable_minutes": "Urządzenie uznaje się za utracone po",
                    "include_unknown": "Licz też stan „nieznany” jako utratę",
                    "battery_threshold": "Próg słabej baterii",
                    "exclude_entities": "Ignoruj te encje",
                    "exclude_devices": "Ignoruj te urządzenia",
                    "update_days": "Aktualizacje mogą czekać",
                    "backup_max_age_hours": "Alert, gdy ostatnia kopia jest starsza niż",
                    "extra_tags": "Dodatkowe tagi dla monitorów utworzonych tutaj",
                    "remove_mode": "Gdy ta integracja zostanie usunięta",
                },
                "data_description": {
                    "assist_actions": "Pozwala asystentowi AI potwierdzać incydenty, rozpoczynać konserwację i tworzyć obserwacje, gdy poprosi o to administrator Home Assistant. Asystent pyta przed działaniem, ale tekst z WatchFor może go wprowadzić w błąd, więc włącz to tylko wtedy, gdy tego potrzebujesz. Wyłączone: może tylko odczytywać WatchFor.",
                    "voice_acknowledge": "Asystenci głosowi nie wiedzą, kto mówi, więc domyślnie mogą tylko odczytywać dane z WatchFor. Włącz to, aby mogli też potwierdzać incydenty – nic więcej.",
                    "report_ok_items": "Każdy raport do WatchFor wymienia obserwowane czujniki z problemem; po włączeniu także te sprawne (nazwa, obszar, stan), do 10 KB. Wyłączone: tylko problemy i liczby.",
                    "send_entity_ids": "Tylko dla obserwacji ocenianych przez WatchFor (grupy czujników): raporty zawierają identyfikator encji każdego czujnika (np. binary_sensor.kitchen_leak), co pomaga wsparciu. Wyłączone: tylko klucz, którego nie da się odtworzyć (nazwy są nadal wysyłane).",
                    "poll_interval": "Jak często Home Assistant pyta WatchFor o nowości (co 60 s ≈ 1–2 zapytania na minutę).",
                    "silence_minutes": "Obserwacja „Home Assistant online” wysyła alert, gdy WatchFor nie dostaje żadnego sygnału przez tyle czasu. Przy tych ustawieniach i Twoim planie WatchFor wysyła alert po około {alive_detect} min bez kontaktu.",
                    "restart_grace_minutes": "Najdłuższe oczekiwanie po ponownym uruchomieniu. Zaplanowane ponowne uruchomienie otwiera okno konserwacji o tej długości, więc nie wywołuje alertu; kończy się, gdy tylko Home Assistant znów działa. Kontrole oceniają, gdy tylko wrócą wszystkie urządzenia, które wcześniej były online, najpóźniej po tym czasie.",
                    "unavailable_minutes": "Kondycja urządzeń uznaje urządzenie za utracone, gdy jest niedostępne przez tyle czasu.",
                    "include_unknown": "Niektóre integracje pokazują „nieznany” zamiast „niedostępny”, gdy urządzenie zniknie.",
                    "battery_threshold": "Kondycja urządzeń wysyła alert, gdy bateria spadnie poniżej tej wartości.",
                    "exclude_entities": "Nigdy nie są liczone przez kondycję urządzeń ani kondycję systemu.",
                    "exclude_devices": "Nigdy nie są liczone przez kondycję urządzeń – np. urządzenie odłączone celowo.",
                    "update_days": "Kondycja systemu wysyła alert, gdy aktualizacja czeka dłużej.",
                    "backup_max_age_hours": "Obserwacja „Kopie zapasowe” wysyła alert, gdy ostatnia udana automatyczna kopia jest starsza.",
                    "extra_tags": "Dodawane do każdego monitora WatchFor utworzonego przez ten Home Assistant, np. żeby pogrupować kilka domów.",
                    "remove_mode": "Co się dzieje z monitorami WatchFor utworzonymi przez ten Home Assistant.",
                },
            },
        },
        "error": {
            "attribute_private": "Atrybutów lokalizacji (szerokość geograficzna, adres, …) nie można obserwować – opuściłyby twój dom.",
            "target_required": "Wybierz co najmniej jedną encję, urządzenie, obszar, piętro, etykietę lub integrację.",
            "plan_limit": "W twoim planie WatchFor nie ma już wolnego monitora. Usuń jakąś obserwację lub zmień plan na wyższy.",
            "forbidden": "WatchFor odmówił: ten klucz lub konto nie może tworzyć monitorów (potrzebny jest dostęp do zapisu).",
            "cannot_connect": "Nie można połączyć się z WatchFor. Spróbuj ponownie.",
        },
        "abort": {
            "ai_done": "Nic nie zmieniono. Narzędzia WatchFor pozostają dostępne dla twojego asystenta AI.",
            "mcp_ready": "Gotowe. Teraz dodaj integrację Model Context Protocol (Ustawienia › Urządzenia oraz usługi › Dodaj integrację lub [ten link]({start_url})), wklej {mcp_url}, wybierz **WatchFor**, gdy pojawi się pytanie o dane logowania, i zatwierdź dostęp. Potem włącz ją w ustawieniach swojego agenta konwersacji.",
            "mcp_failed": "Nie udało się przygotować logowania: {error}",
            "not_loaded": "WatchFor teraz nie działa (sprawdź połączenie), więc nie można zmieniać obserwacji.",
        },
    },
    "selector": {
        "monitors_visible_to": {
            "options": {
                "everyone": "Wszyscy",
                "admins": "Tylko administratorzy",
            }
        },
        "monitor_scope": {
            "options": {
                "all": "Wszystkie monitory",
                "tags": "Tylko monitory z tymi tagami",
                "none": "Żadne",
            }
        },
        "condition": {
            "options": {
                "below": "liczba spada poniżej…",
                "above": "liczba przekracza…",
                "state_is": "stan jest równy…",
                "state_not": "stan jest inny niż…",
                "unavailable": "encja jest niedostępna lub nieznana",
                "stale": "encja przestaje wysyłać dane",
                "attribute_is": "atrybut jest równy…",
                "happens_by": "coś nie wydarzy się do określonej godziny (codziennie)",
            }
        },
        "stale_basis": {
            "options": {
                "last_reported": "Każdy raport (nawet ta sama wartość)",
                "last_updated": "Każda aktualizacja",
                "last_changed": "Zmiana wartości",
            }
        },
        "trigger": {
            "options": {
                "state": "Wybrany element zmienia stan",
                "automation": "Uruchamia się jedna z wybranych automatyzacji",
                "event": "Wywoływane jest własne zdarzenie",
            }
        },
        "watch_action": {
            "options": {
                "edit": "Edytuj",
                "remove_delete": "Usuń razem z jej monitorem WatchFor",
                "remove_pause": "Usuń i wstrzymaj jej monitor WatchFor (z zachowaniem historii)",
                "remove_keep": "Usuń, ale zostaw monitor WatchFor",
            }
        },
        "remove_mode": {
            "options": {
                "delete": "Usuń utworzone przez nią monitory",
                "pause": "Wstrzymaj je (z zachowaniem historii)",
                "keep": "Pozostaw je włączone",
            }
        },
        "device_scope_quick": {
            "options": {
                "keep": "Zachowaj listy poniżej",
                "only_mqtt": "Tylko MQTT (Zigbee2MQTT)",
                "none": "Żadne (bez urządzeń offline i baterii)",
                "all": "Wszystkie integracje",
            }
        },
    },
    "entity": {
        "binary_sensor": {
            "monitor_problem": {
                "name": "Status",
                "state_attributes": {
                    "status": {"name": "Status WatchFor", "state": status_states},
                    "maintenance": {"name": "W trakcie konserwacji"},
                    "last_check_failed": {
                        "name": "Ostatnie sprawdzenie nieudane (niepotwierdzone)"
                    },
                    "reason": {"name": "Przyczyna"},
                    "incident_id": {"name": "Incydent"},
                    "incident_url": {"name": "Incydent w WatchFor"},
                    "since": {"name": "Od"},
                    "severity": {
                        "name": "Ważność",
                        "state": {"critical": "Krytyczny", "warning": "Ostrzeżenie"},
                    },
                    "locations": {"name": "Lokalizacje z błędem"},
                    "last_incident_id": {"name": "Ostatni incydent"},
                    "last_incident_reason": {"name": "Przyczyna ostatniego incydentu"},
                    "last_incident_since": {"name": "Początek ostatniego incydentu"},
                    "last_incident_resolved_at": {
                        "name": "Ostatni incydent rozwiązany"
                    },
                },
            },
            "host_online": {
                "name": "Online",
                "state_attributes": {
                    "status": {
                        "name": "Status WatchFor",
                        "state": {
                            "online": "online",
                            "stale": "opóźniony",
                            "offline": "offline",
                            "never": "jeszcze nie raportował",
                        },
                    }
                },
            },
            "organization_problem": {"name": "Stan ogólny"},
            "watch": {"state_attributes": reason},
            "watch_alive": {
                "name": "Home Assistant online",
                "state_attributes": reason,
            },
            "watch_backups": {"name": "Kopie zapasowe", "state_attributes": reason},
            "watch_device_health": {
                "name": "Kondycja urządzeń",
                "state_attributes": reason,
            },
            "watch_system_health": {
                "name": "Kondycja systemu",
                "state_attributes": reason,
            },
            "watch_zigbee": {"name": "Koordynator Zigbee", "state_attributes": reason},
        },
        "sensor": {
            "open_incidents": {"name": "Otwarte incydenty"},
            "monitors_down": {"name": "Monitory z awarią"},
            "monitors_degraded": {"name": "Monitory z zakłóceniami"},
            "monitors_total": {"name": "Monitory"},
            "health_score": {"name": "Wskaźnik kondycji"},
            "monitor_status": {"name": "Status WatchFor", "state": status_states},
            "response_time": {"name": "Czas odpowiedzi"},
            "uptime_30d": {"name": "Dostępność (30 dni)"},
            "last_check": {"name": "Ostatnie sprawdzenie"},
            "ssl_days_left": {"name": "Certyfikat wygasa za"},
            "ssl_expires": {"name": "Wygaśnięcie certyfikatu"},
            "domain_days_left": {"name": "Domena wygasa za"},
            "domain_expires": {"name": "Wygaśnięcie domeny"},
            "cpu": {"name": "CPU"},
            "memory": {"name": "Pamięć"},
            "disk": {"name": "Dysk"},
            "last_seen": {"name": "Ostatnio widziany"},
        },
        "switch": {"monitoring": {"name": "Monitorowanie"}},
        "button": {"check_now": {"name": "Sprawdź teraz"}},
        "event": {
            "incident": {
                "name": "Incydent",
                "state_attributes": {"event_type": {"state": event_states}},
            },
            "organization_incident": {
                "name": "Incydent",
                "state_attributes": {"event_type": {"state": event_states}},
            },
        },
        "image": {"screenshot": {"name": "Ostatni zrzut ekranu"}},
        "calendar": {"maintenance": {"name": "Konserwacja"}},
    },
    # Phrased as Home Assistant's Polish device automations: triggers in the future tense
    # ("sensor {entity_name} wykryje ruch"), conditions in the present ("… wykrywa ruch").
    "device_automation": {
        "trigger_type": {
            "went_down": "Przestanie działać",
            "recovered": "Znów zacznie działać",
            "certificate_expires": "Certyfikat wygaśnie w ciągu podanej liczby dni",
            "domain_expires": "Domena wygaśnie w ciągu podanej liczby dni",
            "incident_opened": "Incydent zostanie otwarty",
            "incident_acknowledged": "Incydent zostanie potwierdzony",
            "incident_resolved": "Incydent zostanie rozwiązany",
            "went_offline": "Serwer przejdzie w tryb offline",
            "came_online": "Serwer znów będzie online",
            "disk_above": "Zajętość dysku przekroczy podany procent",
            "watch_problem": "{entity_name} zgłosi problem",
            "watch_ok": "{entity_name} znów będzie OK",
        },
        "condition_type": {
            "is_down": "Nie działa",
            "is_up": "Działa",
            "certificate_within": "Certyfikat wygasa w ciągu podanej liczby dni",
            "domain_within": "Domena wygasa w ciągu podanej liczby dni",
            "has_open_incident": "Ma otwarty incydent",
            "is_offline": "Serwer jest offline",
            "is_online": "Serwer jest online",
            "disk_above": "Zajętość dysku przekracza podany procent",
            "watch_is_problem": "{entity_name} zgłasza problem",
            "watch_is_ok": "{entity_name} jest OK",
        },
        "action_type": {
            "check_now": "Sprawdź teraz",
            "pause": "Wstrzymaj monitorowanie",
            "resume": "Wznów monitorowanie",
            "acknowledge": "Potwierdź otwarty incydent",
            "start_maintenance": "Rozpocznij konserwację",
        },
        "extra_fields": {
            "days": "Dni",
            "percent": "Procent",
            "duration": "Czas trwania",
            "for": "Przez co najmniej",
        },
        "extra_fields_descriptions": {
            "days": "Zadziała, gdy do wygaśnięcia zostanie tyle dni lub mniej (14 = dwa tygodnie lub mniej).",
            "percent": "Zadziała, gdy zajętość dysku serwera przekracza tę wartość.",
            "duration": "Jak długo trwa okno konserwacji, w minutach. W tym czasie alerty są wstrzymywane.",
            "for": "Zadziała dopiero wtedy, gdy stan utrzyma się co najmniej tak długo.",
        },
    },
    "exceptions": {
        "automation_device_missing": {
            "message": "Urządzenie WatchFor {device_id} już nie istnieje lub nie zostało jeszcze wczytane."
        },
        "automation_entity_missing": {
            "message": "Urządzenie WatchFor {device_id} nie ma włączonej encji „{key}”; włącz ją na liście encji tego urządzenia."
        },
        "admin_required": {
            "message": "Tylko administrator Home Assistant może zmieniać monitory WatchFor."
        },
        "auth_failed": {"message": "WatchFor odrzucił klucz albo logowanie wygasło."},
        "organization_gone": {
            "message": "Twoje konto WatchFor nie ma już dostępu do tej organizacji."
        },
        "rate_limited": {
            "message": "WatchFor poprosił Home Assistant o zwolnienie tempa; ponowna próba nastąpi później."
        },
        "update_failed": {
            "message": "Nie udało się odczytać danych z WatchFor: {error}"
        },
        "cannot_connect": {"message": "Nie można połączyć się z WatchFor: {error}"},
        "action_failed": {"message": "WatchFor nie mógł tego wykonać: {error}"},
        "forbidden": {
            "message": "WatchFor na to nie pozwala (klucz wymaga dostępu do zapisu lub osiągnięto limit planu): {error}"
        },
        "conflict": {"message": "To teraz niemożliwe: {error}"},
        "entry_not_found": {
            "message": "Ta organizacja WatchFor nie jest skonfigurowana w Home Assistant."
        },
        "entry_not_loaded": {"message": "WatchFor nie jest teraz połączony."},
        "entry_ambiguous": {
            "message": "Połączona jest więcej niż jedna organizacja WatchFor; wybierz jedną."
        },
        "not_a_monitor": {
            "message": "Urządzenie {device_id} nie jest monitorem WatchFor."
        },
        "monitor_required": {
            "message": "Wybierz monitor (urządzenie) lub podaj ID monitora."
        },
        "incident_required": {
            "message": "Podaj ID incydentu lub wybierz monitor, którego incydent masz na myśli."
        },
        "no_open_incident": {"message": "Ten monitor nie ma otwartego incydentu."},
    },
    "issues": {
        "too_many_monitors": {
            "title": "Wyświetlane monitory WatchFor: {limit} z {total}",
            "description": "Liczba monitorów w organizacji {organization}: {total}. Żeby nie obciążać systemu, Home Assistant pokazuje tylko pierwsze z nich (limit: {limit}). Wybierz mniej w WatchFor → Konfiguruj → Monitory widoczne w Home Assistant (np. tylko monitory z tagiem home-assistant).",
        },
        "plan_limit": {
            "title": "Wyczerpano limit planu WatchFor",
            "description": "WatchFor nie mógł utworzyć monitora dla organizacji {organization}: {error}\n\nUsuń jakąś obserwację w opcji „Konfiguruj” lub zmień plan WatchFor na wyższy; Home Assistant spróbuje ponownie przy następnym uruchomieniu lub ponownym wczytaniu integracji.",
        },
        "watch_entities_missing": {
            "title": "„{watch}” obserwuje encje, których już nie ma",
            "description": "Obserwacja „{watch}” wskazuje {count} encji, których Home Assistant już nie ma: {entities}. Zostały usunięte lub przemianowane, więc nic ich nie sprawdza. Obserwacja nadal ocenia pozostałe encje; jeśli nie została żadna, zgłasza problem do WatchFor.\n\nOtwórz *Ustawienia › Urządzenia i usługi › WatchFor › Konfiguruj › Edytuj lub usuń obserwacje* i wybierz encje ponownie.",
        },
        "heartbeat_failed": {
            "title": "Nie udało się utworzyć monitora WatchFor",
            "description": "Tworzenie monitora dla organizacji {organization} nie powiodło się: {error}\n\nWczytaj integrację ponownie, aby spróbować jeszcze raz.",
        },
        "heartbeat_missing": {
            "title": "Usunięto monitor WatchFor dla obserwacji „{watch}”",
            "fix_flow": {
                "step": {
                    "confirm": {
                        "title": "Utworzyć go ponownie?",
                        "description": "Monitor WatchFor powiązany z obserwacją „{watch}” już nie istnieje, więc ta obserwacja nie może wysyłać alertów. Utworzyć nowy?",
                    }
                },
                "abort": {
                    "failed": "Nie udało się go utworzyć: {error}",
                    "reports_through_home": "Nic nie trzeba robić: obserwacja „{watch}” zgłasza się teraz przez dom w WatchFor, więc stary monitor nie jest już potrzebny.",
                },
            },
        },
        "entry_down": {
            "title": "{name} nie uruchamia się (bez połączenia: {devices})",
            "fix_flow": {
                "step": {
                    "init": {
                        "title": "{name} nie uruchamia się",
                        "description": "{name} nie uruchamia się {since}, więc {counted}. Jeśli to urządzenie zostało usunięte, usuń jego wpis w **Ustawienia › Urządzenia oraz usługi** ([otwórz {integration}]({entry_url})), a alert się zamknie. Jeśli powinno działać, sprawdź zasilanie i połączenie z siecią.\n\nMożesz też tutaj przestać je obserwować: pominięte zostaną tylko jego urządzenia (cofniesz to w Konfiguruj › Ustawienia zaawansowane › Ignoruj te urządzenia).",
                        "menu_options": {
                            "stop_watching": "Przestań obserwować {name}",
                        },
                    }
                },
                "abort": {"failed": "Nie udało się tego zmienić: {error}"},
            },
        },
        "matter_down": {
            "title": "{name} offline (bez połączenia: {devices})",
            "fix_flow": {
                "step": {
                    "init": {
                        "title": "{name} offline",
                        "description": "Integracja {name} nie łączy się z Matter Server {since}, więc {counted}. Sprawdź, czy działa aplikacja Matter Server (Ustawienia › Aplikacje) lub Twój własny serwer Matter. Gdy zadziała, Home Assistant sam połączy się w ciągu 10 minut; aby połączyć od razu, przeładuj {name} w **Ustawienia › Urządzenia oraz usługi** ([otwórz]({entry_url})).\n\nMożesz też tutaj przestać obserwować jej urządzenia (cofniesz to w sekcji Konfiguruj).",
                        "menu_options": {
                            "stop_watching": "Przestań obserwować urządzenia integracji {name}",
                        },
                    }
                },
                "abort": {"failed": "Nie udało się tego zmienić: {error}"},
            },
        },
        "zwave_down": {
            "title": "{name} offline (bez połączenia: {devices})",
            "fix_flow": {
                "step": {
                    "init": {
                        "title": "{name} offline",
                        "description": "Integracja {name} nie łączy się z Z-Wave JS {since}, więc {counted}. Sprawdź, czy działa aplikacja Z-Wave JS (Ustawienia › Aplikacje) lub Twój własny serwer Z-Wave JS i czy stick Z-Wave jest podłączony. Gdy zadziała, Home Assistant sam połączy się w ciągu 10 minut; aby połączyć od razu, przeładuj {name} w **Ustawienia › Urządzenia oraz usługi** ([otwórz]({entry_url})).\n\nMożesz też tutaj przestać obserwować jej urządzenia (cofniesz to w sekcji Konfiguruj).",
                        "menu_options": {
                            "stop_watching": "Przestań obserwować urządzenia integracji {name}",
                        },
                    }
                },
                "abort": {"failed": "Nie udało się tego zmienić: {error}"},
            },
        },
        "integration_down": {
            "title": "{name} nie działa (bez połączenia: {devices})",
            "fix_flow": {
                "step": {
                    "init": {
                        "title": "{name} nie działa",
                        "description": "Integracja {name} nie uruchamia się {since}, więc {counted}. {moved} (na przykład Zigbee2MQTT), wyłącz lub usuń {name} w **Ustawienia › Urządzenia oraz usługi** ([otwórz]({entry_url})), a alert się zamknie. Jeśli {name} powinna działać, sprawdź jej logi.\n\nMożesz też tutaj przestać obserwować jej urządzenia (cofniesz to w sekcji Konfiguruj).",
                        "menu_options": {
                            "stop_watching": "Przestań obserwować urządzenia integracji {name}",
                        },
                    }
                },
                "abort": {"failed": "Nie udało się tego zmienić: {error}"},
            },
        },
        "abandoned_integration": {
            "title": "Jeśli nie używasz już integracji {name}, przestań ją obserwować",
            "fix_flow": {
                "step": {
                    "init": {
                        "title": "Jeśli nie używasz już integracji {name}…",
                        "description": "Urządzenia integracji {name} (liczba: {count}) są offline już ponad 6 godzin{since}. Jeśli ta integracja nie jest już używana – na przykład po przejściu z ZHA na Zigbee2MQTT – WatchFor może przestać ją obserwować. Jeśli to awaria, obserwuj dalej.\n\nUsunięcie lub wyłączenie integracji {name} w Home Assistant ([otwórz ją](/config/integrations/integration/{domain})) również to rozwiązuje. WatchFor nigdy nie usuwa ani nie wyłącza innej integracji.",
                        "menu_options": {
                            "stop_watching": "Przestań obserwować integrację {name} (urządzenia i baterie)",
                            "keep_watching": "Obserwuj dalej integrację {name} (nie pytaj ponownie)",
                        },
                    }
                },
                "abort": {"failed": "Nie udało się tego zmienić: {error}"},
            },
        },
    },
    "services": {
        "acknowledge_incident": {
            "name": "Potwierdź incydent",
            "description": "Potwierdza otwarty incydent WatchFor („zajmuję się tym”), co zatrzymuje eskalację.",
            "fields": {
                "incident_id": incident_field,
                "device_id": device_field,
                **entry_fields,
            },
        },
        "resolve_incident": {
            "name": "Rozwiąż incydent",
            "description": "Rozwiązuje (zamyka) incydent WatchFor.",
            "fields": {
                "incident_id": incident_field,
                "device_id": device_field,
                **entry_fields,
            },
        },
        "pause_monitor": {
            "name": "Wstrzymaj monitor",
            "description": "Wstrzymuje monitor WatchFor (zamyka jego otwarte incydenty).",
            "fields": {
                "device_id": device_field,
                "monitor_id": monitor_id_field,
                **entry_fields,
            },
        },
        "resume_monitor": {
            "name": "Wznów monitor",
            "description": "Wznawia wstrzymany monitor WatchFor i uruchamia sprawdzenie.",
            "fields": {
                "device_id": device_field,
                "monitor_id": monitor_id_field,
                **entry_fields,
            },
        },
        "check_now": {
            "name": "Sprawdź teraz",
            "description": "Uruchamia jedno natychmiastowe sprawdzenie monitora WatchFor.",
            "fields": {
                "device_id": device_field,
                "monitor_id": monitor_id_field,
                **entry_fields,
            },
        },
        "start_maintenance": {
            "name": "Rozpocznij konserwację",
            "description": "Wycisza na pewien czas alerty WatchFor, np. podczas prac przy sieci.",
            "fields": {
                "duration": {
                    "name": "Czas trwania",
                    "description": "Minuty (od 5 do 43200).",
                },
                "name": {"name": "Nazwa", "description": "Widoczna w WatchFor."},
                "device_id": {
                    "name": "Monitory",
                    "description": "Zostaw puste, aby objąć wszystkie monitory widoczne w Home Assistant.",
                },
                **entry_fields,
            },
        },
        "complete_maintenance": {
            "name": "Zakończ konserwację",
            "description": "Natychmiast kończy konserwację rozpoczętą z Home Assistant.",
            "fields": {
                "window_id": {
                    "name": "ID okna konserwacji",
                    "description": "Zostaw puste, aby zakończyć wszystkie konserwacje rozpoczęte z tego Home Assistant.",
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
        "title": "Czujnika „{name}” nie ma już w Home Assistant",
        "description": "Obserwacja „{watch}” sprawdzała czujnik **{name}** (`{entity_id}`). Został on usunięty, przemianowany lub ponownie sparowany, więc WatchFor przestał go sprawdzać.\n\nCo ma zrobić obserwacja?",
        "menu_options": {
            "use_suggestion": "Użyj zamiast niego {suggestion}",
            "replace": "Zastąp go innym czujnikiem…",
            "remove": "Usuń go z tej obserwacji",
            "wait": "Czekaj na czujnik",
        },
        "menu_option_descriptions": {
            "use_suggestion": "{suggestion_id} wygląda na ten sam czujnik, ponownie sparowany lub niedawno dodany.",
            "replace": "Wybierz czujnik, który zajmie jego miejsce.",
            "remove": "Obserwacja dalej sprawdza pozostałe czujniki. Jeśli nie zostanie żaden, czeka na nowy.",
            "wait": "Obserwacja milczy, dopóki nie wybierzesz nowego czujnika albo nie wróci ten sam. Jej monitor WatchFor zostaje wstrzymany, historia jest zachowana.",
        },
    },
    "replace": {
        "title": "Zastąp czujnik „{name}”",
        "description": "Wybierz czujnik, który obserwacja „{watch}” ma sprawdzać zamiast {name}. Proponowane są czujniki tego samego rodzaju; najlepsze dopasowanie jest już wpisane.",
        "data": {"replacement": "Nowy czujnik"},
    },
}
sensor_aborts = {
    "nothing_gone": "Nie ma czego naprawiać: czujniki wróciły albo obserwacja się zmieniła.",
    "failed": "Nie udało się zmienić obserwacji: {error}",
}
z2m_flow = {
    "step": {
        "init": {
            "title": "Włączyć dostępność w Zigbee2MQTT?",
            "description": "Zigbee2MQTT nie zgłasza, gdy czujnik na baterie milknie, więc martwy czujnik zalania nadal wyglądałby na sprawny. Od tego zależą twoje czujniki (liczba: {count}).\n\nWłączyć dostępność?",
            "menu_options": {
                "turn_on": "Włącz",
                "in_z2m": "Zrobię to w Zigbee2MQTT",
                "not_now": "Nie teraz",
            },
        },
        "turn_on": {
            "title": "Włącz dostępność",
            "description": "WatchFor poprosi Zigbee2MQTT o włączenie dostępności. Wtedy urządzenie, które przestaje się zgłaszać, będzie widoczne jako niedostępne, a twoje obserwacje to zauważą.\n\n- Urządzenia na baterie, które rzadko się zgłaszają, mogą pojawić się jako offline po około {hours} godz. Ten czas możesz zmienić w Zigbee2MQTT (Ustawienia › Dostępność).\n- Aby to zadziałało, Zigbee2MQTT trzeba uruchomić ponownie.",
        },
        "restart": {
            "title": "Uruchomić ponownie Zigbee2MQTT?",
            "description": "Aby dostępność zadziałała, Zigbee2MQTT trzeba uruchomić ponownie (ok. 30 s bez Zigbee). WatchFor traktuje to jako zaplanowane: bez alertów, bez komunikatów głosowych.",
            "menu_options": {
                "restart_now": "Uruchom ponownie teraz",
                "later": "Później",
            },
        },
    },
    "abort": {
        "z2m_unknown": "Zigbee2MQTT jest teraz nieosiągalny z Home Assistant. Spróbuj ponownie, gdy zacznie działać.",
        "z2m_failed": "Zigbee2MQTT tego nie przyjął: {error}",
        "z2m_restart_later": "Dostępność jest włączona i zadziała po ponownym uruchomieniu Zigbee2MQTT.",
        "z2m_in_z2m": "Otwórz Zigbee2MQTT ([{url}]({url})) › Ustawienia › Dostępność i włącz ją. Ten komunikat zniknie, gdy będzie włączona.",
        "z2m_in_z2m_no_link": "Otwórz Zigbee2MQTT › Ustawienia › Dostępność i włącz ją. Ten komunikat zniknie, gdy będzie włączona.",
        "z2m_not_now": "OK, nie teraz. WatchFor nie będzie już o to pytać.",
    },
}

S["options"]["step"]["init"]["menu_options"]["gone"] = "Gdy czujniki znikają"
S["options"]["step"]["init"]["menu_option_descriptions"]["gone"] = (
    "Co robi obserwacja, gdy czujnik zostanie usunięty, przemianowany lub ponownie sparowany."
)
S["options"]["step"]["gone"] = {
    "title": "Gdy czujniki znikają",
    "description": "Czujnik może zniknąć z Home Assistant: usunięte urządzenie, wymieniona integracja (ZHA → Zigbee2MQTT), encja o nowej nazwie. Za przemianowanym czujnikiem obserwacja podąża sama; w pozostałych przypadkach wybierasz tutaj.\n\nIncydent działa jak zadanie do wykonania: pozostaje otwarty, dopóki nie zastąpisz czujnika, nie usuniesz go z obserwacji albo nie pozwolisz obserwacji czekać na czujnik. Rozwiązanie go w WatchFor działa jak opcja „Czekaj na czujnik”: obserwacja czeka wtedy po cichu, a jej monitor WatchFor jest wstrzymany. Przy opcji „Tylko powiadomienie w Home Assistant” obserwacja od razu czeka na czujnik, a w sekcji Problemy pojawia się pytanie, co zrobić.",
    "data": {
        "gone_all": "Zniknęły wszystkie czujniki obserwacji",
        "gone_some": "Zniknęła część czujników obserwacji",
        "gone_new_sensor": "Czekająca obserwacja znów znajduje ten sam czujnik",
    },
    "data_description": {
        "gone_all": "Obserwacja nic nie chroni, dopóki nie zareagujesz. Incydent ostrzegawczy jest widoczny w WatchFor i nie obniża dostępności; usunięty czujnik nigdy nie jest ogłaszany przez głośnik.",
        "gone_some": "Obserwacja dalej sprawdza pozostałe.",
        "gone_new_sensor": "To samo urządzenie ponownie sparowane (ten sam adres Zigbee lub sieciowy).",
    },
}
S["options"]["step"]["watch_details"]["data"]["gone_action"] = (
    "Gdy znikną wszystkie czujniki tej obserwacji"
)
S["options"]["step"]["watch_details"]["data_description"]["gone_action"] = (
    "Na przykład „Incydent krytyczny” dla jedynego czujnika dymu."
)
S["options"]["step"].update(sensor_steps)
S["options"]["abort"].update(sensor_aborts)
S["selector"]["watch_action"]["options"]["fix_sensors"] = "Napraw brakujące czujniki"
S["selector"]["gone_all"] = {
    "options": {
        "critical": "Incydent krytyczny",
        "warning": "Incydent ostrzegawczy",
        "notify": "Tylko powiadomienie w Home Assistant",
    }
}
S["selector"]["gone_some"] = {
    "options": {
        "notice": "Komunikat przy obserwacji i w sekcji Problemy",
        "warning": "Incydent ostrzegawczy",
    }
}
S["selector"]["gone_new_sensor"] = {
    "options": {"ask": "Zapytaj mnie", "auto": "Użyj automatycznie"}
}
S["selector"]["gone_action"] = {
    "options": {
        "default": "Jak ustawiono w „Gdy czujniki znikają”",
        "critical": "Incydent krytyczny",
        "warning": "Incydent ostrzegawczy",
        "notify": "Tylko powiadomienie w Home Assistant",
    }
}
S["issues"]["heartbeat_missing"]["fix_flow"]["step"]["init"] = {
    "title": "Usunięto monitor WatchFor obserwacji „{watch}”",
    "description": "Monitor WatchFor powiązany z obserwacją „{watch}” już nie istnieje, więc ta obserwacja nie może wysyłać alertów.",
    "menu_options": {
        "confirm": "Utwórz monitor ponownie",
        "remove_watch": "Usuń obserwację",
    },
}
S["issues"]["watch_sensors_gone"] = {
    "title": "{watch}: czujnika „{entities}” nie ma już w Home Assistant",
    "fix_flow": {"step": dict(sensor_steps), "abort": dict(sensor_aborts)},
}
S["issues"]["watch_sensors_gone_many"] = {
    "title": "{watch}: czujników nie ma już w Home Assistant (liczba: {count})",
    "fix_flow": {"step": dict(sensor_steps), "abort": dict(sensor_aborts)},
}
S["issues"]["watch_waiting"] = {
    "title": "{watch} czeka na czujnik",
    "fix_flow": {
        "step": {
            "init": {
                "title": "{watch} czeka na czujnik",
                "description": "Wszystkie czujniki obserwacji „{watch}” zniknęły z Home Assistant, więc czeka ona na czujnik: nic nie jest sprawdzane, jej monitor WatchFor jest wstrzymany, a historia zachowana.",
                "menu_options": {
                    "pick": "Wybierz czujnik…",
                    "keep_waiting": "Czekaj dalej (bez przypomnień)",
                    "remove_delete": S["selector"]["watch_action"]["options"][
                        "remove_delete"
                    ],
                    "remove_pause": S["selector"]["watch_action"]["options"][
                        "remove_pause"
                    ],
                },
                "menu_option_descriptions": {
                    "pick": "Obserwacja sprawdza go od teraz; jej monitor WatchFor zostaje wznowiony.",
                    "keep_waiting": "Na wypadek, gdy nowy czujnik sparujesz później.",
                },
            },
            "pick": {
                "title": "Wybierz czujnik dla obserwacji {watch}",
                "description": "Proponowane są czujniki tego samego rodzaju.",
                "data": {"replacement": "Czujnik"},
            },
        },
        "abort": dict(sensor_aborts),
    },
}
S["issues"]["sensors_moved"] = {
    "title": "Zniknęły czujniki z {from} (liczba: {count}). Przeniesione do {to}?",
    "fix_flow": {
        "step": {
            "init": {
                "title": "Zniknęły czujniki z {from} (liczba: {count})",
                "description": "Wygląda na to, że przeniesiono je do {to}. WatchFor znalazł to samo urządzenie dla {matched} z nich:\n\n{rows}\n\nUżyj tych dopasowań, przejrzyj je po kolei albo pozwól obserwacjom czekać na czujniki.",
                "menu_options": {
                    "use_matches": "Użyj dopasowań (pozostałe czekają)",
                    "one_by_one": "Po kolei…",
                    "wait_all": "Czekaj na czujniki",
                },
            },
            **sensor_steps,
        },
        "abort": dict(sensor_aborts),
    },
}
S["issues"]["new_sensor"] = {
    "title": "„{watch}” może użyć {new} zamiast {old}",
    "fix_flow": {
        "step": {
            "init": {
                "title": "Użyć nowego czujnika?",
                "description": "`{entity_id}` wygląda na to samo urządzenie, na które czeka obserwacja. Użyć go? Obserwacja zacznie go sprawdzać, a jej monitor WatchFor zostanie wznowiony.",
            }
        },
        "abort": dict(sensor_aborts),
    },
}
S["issues"]["sensor_back"] = {
    "title": "„{watch}”: {old} wrócił do Home Assistant",
    "fix_flow": {
        "step": {
            "init": {
                "title": "Znowu sprawdzać {old}?",
                "description": "`{entity_id}` to dokładnie ten czujnik, na który czeka obserwacja, i znowu jest w Home Assistant. Znowu go sprawdzać? Obserwacja zacznie go sprawdzać, a jej monitor WatchFor zostanie wznowiony.",
            }
        },
        "abort": dict(sensor_aborts),
    },
}
S["issues"]["z2m_availability"] = {
    "title": "Zigbee2MQTT nie zgłasza, gdy czujnik na baterie milknie",
    "fix_flow": z2m_flow,
}
S["issues"]["z2m_restart"] = {
    "title": "Zigbee2MQTT wymaga ponownego uruchomienia, aby dostępność zadziałała",
    "fix_flow": z2m_flow,
}


# ---- 0.6.0: one home, one channel (onboarding, battery levels, homes) ----
S["config"]["step"]["watched"] = {
    "title": "Prawie gotowe",
    "description": "{headline} Co jest obserwowane:\n{watched}\n\n{recipient}\n\n{result}\n\nWszystko poniżej jest opcjonalne; możesz to później zmienić w WatchFor.",
    "menu_options": {
        "test_alert": "Wyślij mi alert testowy",
        "telegram": "Alerty w Telegramie",
        "app": "Alerty w aplikacji WatchFor",
        "email": "Alerty e-mailem",
        "finish": "Zakończ konfigurację",
    },
    "menu_option_descriptions": {
        "test_alert": "Wychodzi od razu, tak samo jak prawdziwy alert.",
        "telegram": "Otwiera bota WatchFor: naciśnij Start i wróć tutaj.",
        "app": "Powiadomienia push na telefonie.",
        "email": "Na adres e-mail Twojego konta WatchFor.",
        "finish": "Dom pojawi się w WatchFor w ciągu kilku sekund.",
    },
}
S["config"]["step"]["app"] = {
    "title": "Aplikacja WatchFor",
    "description": "1. Zainstaluj aplikację: [Google Play]({play_url}){qr}\n\nZaloguj się na swoje konto WatchFor, a alerty z tego domu będą przychodzić jako powiadomienia push. Naciśnij **Zatwierdź**, aby wrócić.",
}
S["config"]["progress"]["telegram"] = (
    "Otwórz [bota WatchFor w Telegramie]({link}) na telefonie lub komputerze i naciśnij **Start**. To okno samo przejdzie dalej, gdy Telegram zostanie połączony (do 5 minut)."
)
S["config"]["create_entry"]["created_home_more"] = (
    "WatchFor obserwuje teraz **{home}** jako jeden dom: jedno połączenie i jeden raport ze wszystkich obserwacji. [Otwórz dom w WatchFor]({home_url}).\n\nUtworzono też:\n{created}\n\nAlerty wysyła sam WatchFor, więc dochodzą nawet wtedy, gdy w domu nie ma prądu albo internetu. [Co opuszcza Twój dom]({privacy_url}).\n\nJeśli Home Assistant poprosi teraz o nazwanie urządzeń i wybór obszarów, możesz po prostu nacisnąć **Pomiń i zakończ**."
)
S["config"]["create_entry"]["created_home"] = (
    "WatchFor obserwuje teraz **{home}** jako jeden dom: jedno połączenie i jeden raport ze wszystkich obserwacji. [Otwórz dom w WatchFor]({home_url}).\n\nAlerty wysyła sam WatchFor, więc dochodzą nawet wtedy, gdy w domu nie ma prądu albo internetu. [Co opuszcza Twój dom]({privacy_url}).\n\nJeśli Home Assistant poprosi teraz o nazwanie urządzeń i wybór obszarów, możesz po prostu nacisnąć **Pomiń i zakończ**."
)
S["config"]["step"]["telegram"] = {"title": "Połącz Telegram"}
S["options"]["step"]["advanced"]["data"]["battery_critical"] = "Próg krytycznej baterii"
S["options"]["step"]["advanced"]["data"]["battery_critical_safety"] = (
    "Próg krytyczny dla czujników bezpieczeństwa"
)
S["options"]["step"]["advanced"]["data_description"]["battery_threshold"] = (
    "Bateria na tym poziomie lub niżej uchodzi za słabą."
)
S["options"]["step"]["advanced"]["data_description"]["battery_critical"] = (
    "Bateria na tym poziomie lub niżej jest krytyczna: WatchFor daje znać od razu. Nie może być wyższy niż próg słabej baterii."
)
S["options"]["step"]["advanced"]["data_description"]["battery_critical_safety"] = (
    "To samo dla baterii czujników zalania, dymu, gazu i drzwi objętych obserwacją bezpieczeństwa: ostrzegają wcześniej."
)
S["options"]["error"]["critical_above_low"] = (
    "Próg krytyczny nie może być wyższy niż próg słabej baterii."
)
S["options"]["error"]["safety_below_critical"] = (
    "Próg dla czujników bezpieczeństwa nie może być niższy niż próg krytyczny."
)
S["options"]["step"]["advanced"]["description"] = "{home_note}"
S["options"]["step"]["gone"]["description"] += "\n\n{home_note}"
S["options"]["step"]["gone"]["data"]["new_safety_sensor"] = (
    "Sparowano nowy czujnik zalania, dymu lub drzwi"
)
S["options"]["step"]["gone"]["data_description"]["new_safety_sensor"] = (
    "Dodać go samemu do obserwacji bezpieczeństwa tego rodzaju albo najpierw zapytać w Naprawach."
)
S["selector"]["new_safety_sensor"] = {
    "options": {"auto": "Dodaj automatycznie", "ask": "Najpierw zapytaj"}
}
S["config"]["step"]["privacy"] = {
    "title": "Nazwy czujników w WatchFor?",
    "description": "WatchFor musi wiedzieć, kiedy coś jest nie tak. Nie musi wiedzieć, jak nazywają się Twoje czujniki. Wybierz, co zawierają raporty do WatchFor ([co opuszcza Twój dom]({privacy_url})).\n\nW trybie prywatnym alert brzmi „Wyciek wody · 1 sensor reports a problem”, a który to czujnik, sprawdzasz w Home Assistant. Możesz to zmienić później w Konfiguruj › Ustawienia zaawansowane.",
    "menu_options": {
        "share_names": "Wysyłaj nazwy czujników (bardziej przydatne alerty)",
        "private_names": "Prywatnie: nazwy zostają w Home Assistant",
    },
    "menu_option_descriptions": {
        "share_names": "Alerty podają czujnik, pomieszczenie i poziom baterii: „Zalanie kuchnia: mokro”.",
        "private_names": "Dom opuszczają tylko problemy i liczby. Twoje własne obserwacje nazywają się „Watch 1”, „Watch 2” …",
    },
}
S["options"]["step"]["advanced"]["data"]["private_mode"] = (
    "Tryb prywatny: nazwy zostają w Home Assistant"
)
S["options"]["step"]["advanced"]["data_description"]["private_mode"] = (
    "Raporty zawierają tylko problemy i liczby: żadnych nazw czujników, urządzeń ani pomieszczeń, żadnych ID encji, żadnych procentów baterii, a Twoje własne obserwacje nazywają się „Watch 1”, „Watch 2” … Alert brzmi wtedy „Wyciek wody · 1 sensor reports a problem”, a który to czujnik, sprawdzasz w Home Assistant."
)
S["issues"]["home_waiting_for_slot"] = {
    "title": "Twój dom w WatchFor czeka na wolne miejsce",
    "description": "Plan WatchFor organizacji {organization} nie ma wolnego miejsca na dom, więc WatchFor nie obserwuje jeszcze tego domu jako jednego domu. Obserwacje, które miały już własny monitor WatchFor, zachowują go do tego czasu. Zwolnij miejsce albo zmień plan; Home Assistant przełączy się sam.",
}
S["issues"]["home_claim_blocked"] = {
    "title": "WatchFor nie mógł jeszcze połączyć obserwacji tego domu",
    "description": "{reason}\n\nWatchFor niczego nie zmienił: każda obserwacja zachowuje własny monitor WatchFor i alarmuje jak dotąd. Sprawdź swoje domy w WatchFor ({url}); Home Assistant spróbuje ponownie za kilka godzin.",
}
S["issues"]["home_unmerged"] = {
    "title": "Ten dom nie jest już jednym domem w WatchFor",
    "fix_flow": {
        "step": {
            "init": {
                "title": "Połączyć obserwacje znowu w jeden dom?",
                "description": "Domu {organization} nie ma już w WatchFor: został z powrotem podzielony na osobne monitory albo usunięty. Po podziale każda obserwacja znów raportuje do własnego monitora WatchFor. Po usunięciu nic nie obserwuje tego domu z zewnątrz, dopóki nie zgrupujesz obserwacji ponownie. Zatwierdź, aby znów zrobić z nich jeden dom, albo zignoruj, aby zostawić wszystko tak, jak jest.",
            }
        },
        "abort": {"failed": "Nie udało się: {error}"},
    },
}
S["config"]["step"]["package"]["description"] = "\n".join(
    "{plan_line}" if "{free_slots}" in _line else _line
    for _line in S["config"]["step"]["package"]["description"].split("\n")
)
S["config"]["step"]["package"]["data_description"]["device_health"] = (
    "Alarmuje, gdy urządzenia znikają (niedostępne przez 15 min) lub bateria ma 20 % lub mniej."
)
S["config"]["step"]["package"]["data_description"]["suggestions"] = (
    "Gotowe obserwacje dla znalezionych czujników."
)
S["config"]["create_entry"]["created_waiting"] = (
    "Wszystkie domy w Twoim planie są zajęte, więc na razie każda obserwacja ma własny monitor WatchFor, jak dotąd:\n{created}\n\nGdy tylko zwolni się miejsce na dom (usuń jeden w WatchFor › Domy albo przejdź na większy plan), same staną się jednym domem. Do tego czasu przypomina o tym uwaga w Ustawienia › Naprawy. [Co opuszcza Twój dom]({privacy_url}).\n\nJeśli Home Assistant poprosi teraz o nazwanie urządzeń i wybór obszarów, możesz po prostu nacisnąć **Pomiń i zakończ**."
)
S["config"]["create_entry"]["created_home_paused"] = (
    "**{home}** jest w WatchFor, ale dom jest tam **wstrzymany**: żadne alerty nie wychodzą, dopóki go nie wznowisz ([otwórz dom]({home_url})). Do tego czasu przypomina o tym Ustawienia › Naprawy.\n\n[Co opuszcza Twój dom]({privacy_url}).\n\nJeśli Home Assistant poprosi teraz o nazwanie urządzeń i wybór obszarów, możesz po prostu nacisnąć **Pomiń i zakończ**."
)
S["config"]["error"]["homes_busy"] = (
    "WatchFor jest teraz zajęty (zbyt wiele żądań). Poczekaj chwilę i ponownie naciśnij Zatwierdź: nic nie zostało skonfigurowane dwa razy."
)
S["issues"]["home_paused"] = {
    "title": "Twój dom w WatchFor jest wstrzymany",
    "description": "Dom {organization} jest wstrzymany w WatchFor, więc nie wychodzą dla niego żadne alerty, nawet gdy Home Assistant przestanie działać. Home Assistant nadal wysyła raporty. Wznów go w WatchFor ([otwórz dom]({url})); historia i ustawienia zostają.",
}
S["issues"]["home_too_many_checks"] = {
    "title": "Ponad 64 sprawdzenia dla jednego domu",
    "description": "Dom WatchFor raportuje najwyżej {limit} sprawdzeń, a ten ma {count}. Pierwsze {limit} trafiają do raportu domu; pozostałe {left} zachowują własny monitor WatchFor, jeśli go miały, a w przeciwnym razie nie są obserwowane z zewnątrz. Usuń kilka obserwacji w Konfiguruj, aby wszystko zmieściło się w domu.",
}
S["issues"]["new_safety_sensor"] = {
    "title": "Nowy czujnik {sensor}: obserwować go w „{watch}”?",
    "fix_flow": {
        "step": {
            "init": {
                "title": "Obserwować {sensor}?",
                "description": "`{entity_id}` właśnie został sparowany i wygląda jak czujniki obserwacji bezpieczeństwa „{watch}”. Zatwierdź, aby go dodać, albo zignoruj, aby go pominąć.",
            }
        },
        "abort": {
            "failed": "Nie udało się: {error}",
            "nothing_new": "Tego czujnika lub tej obserwacji już nie ma.",
        },
    },
}

# 0.6.7: Repairs notes when WatchFor's answer or address can't be used.
S["issues"]["metrics_unavailable"] = {
    "title": "Nie można odczytać liczb dostępności z WatchFor",
    "description": (
        "Home Assistant nie mógł odczytać z WatchFor liczb dostępności, czasu odpowiedzi i dat wygaśnięcia organizacji {organization}: {error}\n\nWszystko inne działa dalej, a te liczby zostają takie, jak przy ostatnim odczycie. Home Assistant próbuje ponownie co 5 minut; ta informacja zniknie, gdy się uda."
    ),
}
S["issues"]["ping_refused"] = {
    "title": "Home Assistant przestał wysyłać sygnały życia do WatchFor",
    "description": (
        "WatchFor podał organizacji {organization} adres sygnału życia, który nie jest na serwerze WatchFor, z którym skonfigurowano tę integrację ({server}), więc Home Assistant nic tam nie wysłał. Dopóki to nie zostanie naprawione, WatchFor nie dostaje z tego domu sygnału życia ani raportu i może zgłosić, że dom jest offline.\n\nJeśli {server} to właściwy serwer, usuń integrację WatchFor i dodaj ją ponownie, aby WatchFor podał nowy adres. Ta informacja zniknie, gdy tylko wyjdzie sygnał życia."
    ),
}
S["issues"]["screenshot_refused"] = {
    "title": "Nie wczytano zrzutu ekranu z WatchFor",
    "description": (
        "WatchFor podał Home Assistant link do zrzutu ekranu dla {monitor}, który nie jest w magazynie WatchFor ({host}), więc Home Assistant go nie otworzył i nadal pokazuje ostatni zrzut. Ta informacja zniknie, gdy wczyta się zrzut ekranu."
    ),
}
# 0.7: the sensors of the machine Home Assistant runs on.
S["entity"]["sensor"].update(
    {
        "host_cpu": {"name": "Procesor"},
        "host_memory": {"name": "Pamięć"},
        "host_disk": {"name": "Dysk"},
        "host_disk_free": {"name": "Wolne miejsce na dysku"},
        "host_database": {"name": "Rozmiar bazy danych"},
    }
)

# 0.7.0: one mode. Home Assistant connects to WatchFor only as a home: no
# monitor per watch, no claim, nothing deleted or re-created per watch.
S["config"]["step"]["api_key"]["description"] = (
    "Utwórz klucz w WatchFor: [Settings → API keys]({keys_url}). {scopes}\n\nNie masz konta WatchFor? [Załóż darmowe]({signup_url})."
)
S["config"]["step"]["access"] = {
    "title": "Co Home Assistant może zmieniać w WatchFor?",
    "description": "Możesz to zmienić później w Konfiguruj (zalogujesz się ponownie).",
    "menu_options": {
        "access_write": "Odczyt + zapis (zalecane)",
        "access_home_only": "Odczyt + tylko ten dom",
        "access_read": "Tylko odczyt",
    },
    "menu_option_descriptions": {
        "access_write": "Ten dom, Twoje monitory, incydenty i konserwacja: potwierdzaj i wstrzymuj z Home Assistant.",
        "access_home_only": "Najmniejszy dostęp: Home Assistant zmienia tylko ten dom. Incydenty potwierdzasz, a monitory wstrzymujesz w WatchFor.",
        "access_read": "Twoje monitory w Home Assistant, ale bez domu w WatchFor: nic nie obserwuje tego domu z zewnątrz.",
    },
}
S["config"]["error"].pop("plan_limit")
for _key in ("created", "created_partial", "created_waiting"):
    S["config"]["create_entry"].pop(_key)
S["config"]["create_entry"]["created_no_home"] = (
    "WatchFor Homes nie jest jeszcze dostępne dla Twojej organizacji, więc WatchFor jeszcze nie obserwuje tego domu z zewnątrz. Twoje obserwacje są sprawdzane w Home Assistant, a uwaga w Ustawienia › Naprawy powie, gdy to się zmieni; Home Assistant pyta WatchFor raz dziennie.\n\nUtworzono też:\n{created}\n\n[Otwórz WatchFor]({dashboard_url}). [Co opuszcza Twój dom]({privacy_url}).\n\nJeśli Home Assistant poprosi teraz o nazwanie urządzeń i wybór obszarów, możesz po prostu nacisnąć **Pomiń i zakończ**."
)
S["config"]["create_entry"]["created_read_only"] = (
    "Twoje monitory WatchFor są teraz w Home Assistant. Przy połączeniu tylko do odczytu WatchFor nie obserwuje tego domu z zewnątrz.\n\n[Otwórz WatchFor]({dashboard_url}). [Co opuszcza Twój dom]({privacy_url}).\n\nJeśli Home Assistant poprosi teraz o nazwanie urządzeń i wybór obszarów, możesz po prostu nacisnąć **Pomiń i zakończ**."
)
S["config"]["step"]["reauth_confirm"]["description"] = (
    "Logowanie do WatchFor dla organizacji {organization} wygasło. Zaloguj się ponownie, aby monitory w Home Assistant były aktualne. (Home Assistant przez cały ten czas raportował do WatchFor.)"
)
S["options"]["step"]["watch_confirm"]["description"] = (
    "**{preview}**\n\nTa obserwacja obejmuje teraz {count}. Zapisanie doda ją do sprawdzeń tego domu w WatchFor."
)
S["options"]["step"]["watch_confirm_private"]["description"] = (
    "**{preview}**\n\nTa obserwacja obejmuje teraz {count}. Zapisanie doda ją do sprawdzeń tego domu w WatchFor.\n\n🔒 Ta obserwacja uwzględnia osobę, telefon lub czujnik lokalizacji. WatchFor dowie się tylko, że reguła została spełniona – nigdy, gdzie ktoś jest."
)
S["options"]["step"]["presets"]["data"].pop("remove_mode")
S["options"]["step"]["presets"]["data_description"].pop("remove_mode")
for _key in ("silence_minutes",):
    S["options"]["step"]["advanced"]["data"].pop(_key)
    S["options"]["step"]["advanced"]["data_description"].pop(_key)
S["options"]["step"]["advanced"]["data_description"]["extra_tags"] = (
    "Dodawane do sprawdzeń z zewnątrz, które tworzy ten Home Assistant, np. żeby pogrupować kilka domów."
)
S["options"]["step"]["advanced"]["data_description"]["remove_mode"] = (
    "Co dzieje się z tym domem i sprawdzeniami z zewnątrz w WatchFor."
)
S["options"]["step"]["gone"]["description"] = (
    "Czujnik może zniknąć z Home Assistant: usunięte urządzenie, wymieniona integracja (ZHA → Zigbee2MQTT), encja o nowej nazwie. Za przemianowanym czujnikiem obserwacja podąża sama; w pozostałych przypadkach wybierasz tutaj.\n\nRaport domu wymienia zniknięte czujniki, dopóki nie zastąpisz czujnika, nie usuniesz go z obserwacji albo nie pozwolisz obserwacji czekać na czujnik (jej sprawdzenie jest wtedy wstrzymane w WatchFor, a historia zachowana). Przy opcji „Tylko powiadomienie w Home Assistant” obserwacja od razu czeka na czujnik, a w sekcji Naprawy pojawia się pytanie, co zrobić.\n\n{home_note}"
)
S["options"]["step"]["init"]["menu_options"]["access"] = "Dostęp"
S["options"]["step"]["init"]["menu_option_descriptions"]["access"] = (
    "Co Home Assistant może zmieniać w WatchFor: odczyt + zapis, tylko ten dom albo tylko odczyt."
)
S["options"]["step"]["access"] = {
    "title": "Dostęp",
    "description": "Teraz: **{current}**. Aby to zmienić, zaloguj się ponownie do WatchFor i wybierz tam dostęp. Zatwierdź, aby zacząć.",
}
S["options"]["abort"]["reauth_started"] = (
    "Home Assistant prosi o ponowne zalogowanie do WatchFor: otwórz powiadomienie w Ustawieniach."
)
S["options"]["error"].pop("plan_limit")
S["options"]["error"].pop("forbidden")
S["options"]["error"].pop("cannot_connect")
S["selector"]["watch_action"]["options"] = {
    "edit": "Edytuj",
    "fix_sensors": "Napraw brakujące czujniki",
    "remove": "Usuń",
}
S["selector"]["remove_mode"]["options"] = {
    "delete": "Usuń dom i utworzone sprawdzenia",
    "pause": "Wstrzymaj dom (z zachowaniem historii)",
    "keep": "Pozostaw je włączone",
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
    "Wszystkie czujniki obserwacji „{watch}” zniknęły z Home Assistant, więc czeka ona na czujnik: nic nie jest sprawdzane, jej sprawdzenie jest wstrzymane w WatchFor, a historia zachowana."
)
_waiting["menu_options"] = {
    "pick": "Wybierz czujnik…",
    "keep_waiting": "Czekaj dalej (bez przypomnień)",
    "remove": "Usuń obserwację",
}
_waiting["menu_option_descriptions"]["pick"] = (
    "Obserwacja sprawdza go od teraz; jej sprawdzenie w WatchFor trwa dalej."
)
S["issues"]["new_sensor"]["fix_flow"]["step"]["init"]["description"] = (
    "`{entity_id}` wygląda na to samo urządzenie, na które czeka obserwacja. Użyć go? Obserwacja zacznie go sprawdzać, a jej sprawdzenie w WatchFor trwa dalej."
)
S["issues"]["sensor_back"]["fix_flow"]["step"]["init"]["description"] = (
    "`{entity_id}` to dokładnie ten czujnik, na który czeka obserwacja, i znowu jest w Home Assistant. Znowu go sprawdzać? Obserwacja zacznie go sprawdzać, a jej sprawdzenie w WatchFor trwa dalej."
)
S["issues"]["home_waiting_for_slot"] = {
    "title": "Twój dom w WatchFor czeka na wolne miejsce",
    "description": "Plan WatchFor organizacji {organization} nie ma wolnego miejsca na dom, więc WatchFor jeszcze nie obserwuje tego domu. Zwolnij miejsce lub zmień plan; dom ruszy sam.",
}
S["issues"]["home_unmerged"] = {
    "title": "Ten dom został usunięty z WatchFor",
    "fix_flow": {
        "step": {
            "init": {
                "title": "Dodać ten dom ponownie do WatchFor?",
                "description": "Dom {organization} został usunięty z WatchFor, więc nic nie obserwuje go z zewnątrz. Zatwierdź, aby dodać go ponownie, lub zignoruj, aby go pominąć.",
            }
        },
        "abort": {"failed": "Nie udało się: {error}"},
    },
}
S["issues"]["home_too_many_checks"] = {
    "title": "Obserwacje niewysyłane do WatchFor: {count}",
    "description": "Dom WatchFor ma najwyżej {limit} sprawdzeń. Te obserwacje przekraczają limit i nie są wysyłane do WatchFor, więc nic nie obserwuje ich z zewnątrz: {watches}.\n\nUsuń lub połącz obserwacje w Konfiguruj, aby je wysyłać.",
}
S["issues"]["homes_unavailable"] = {
    "title": "WatchFor Homes nie jest jeszcze dostępne dla Twojej organizacji",
    "description": "WatchFor Homes nie jest jeszcze dostępne dla {organization}, więc WatchFor nie obserwuje tego domu z zewnątrz. Twoje obserwacje są nadal sprawdzane w Home Assistant, a Twoje monitory działają dalej.\n\nDo tego czasu zostań przy WatchFor dla Home Assistant 0.6.x. Home Assistant pyta WatchFor ponownie raz dziennie; ta uwaga zniknie, gdy dom zostanie skonfigurowany.",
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
    "title": "WatchFor Homes nie jest jeszcze dostępne dla Twojej organizacji",
    "description": "WatchFor Homes nie jest jeszcze dostępne dla {organization}, więc WatchFor nie powiadomi Cię o tych obserwacjach. Do tego czasu zostań przy 0.6.x – 0.7.0 zatrzymuje stare monitory dla każdej obserwacji, a one zaczęłyby alarmować.\n\nTwoje obserwacje są nadal sprawdzane w Home Assistant, a Twoje monitory działają dalej. Home Assistant pyta WatchFor ponownie raz dziennie; ta uwaga zniknie, gdy dom zostanie skonfigurowany.",
}
S["config"]["create_entry"]["created_no_home"] = (
    "WatchFor Homes nie jest jeszcze dostępne dla Twojej organizacji, więc WatchFor nie powiadomi Cię o tych obserwacjach. Do tego czasu zostań przy 0.6.x – 0.7.0 zatrzymuje stare monitory dla każdej obserwacji, a one zaczęłyby alarmować. Uwaga w Ustawienia › Naprawy powie, kiedy to się zmieni.\n\nUtworzono też:\n{created}\n\n[Otwórz WatchFor]({dashboard_url}). [Co opuszcza Twój dom]({privacy_url}).\n\nJeśli Home Assistant poprosi teraz o nazwanie urządzeń i wybór obszarów, możesz po prostu nacisnąć **Pomiń i zakończ**."
)
S["issues"]["home_blocked"] = {
    "title": "To połączenie z WatchFor nie może dodać tego domu",
    "fix_flow": {
        "step": {
            "init": {
                "title": "Połączyć ponownie z WatchFor?",
                "description": "WatchFor odmówił dodania domu organizacji {organization}: {reason}\n\nTak się dzieje przy logowaniu członka, który nie jest właścicielem ani administratorem, przy kluczu tylko do odczytu albo przy kluczu „tylko ten dom” utworzonym dla innego Home Assistant. Zatwierdź, aby zalogować się ponownie (lub wkleić nowy klucz) jako właściciel lub administrator. Home Assistant pyta też ponownie raz dziennie.",
            }
        },
        "abort": {"failed": "Nie udało się: {error}"},
    },
}
S["config"]["error"]["home_refused"] = (
    "WatchFor odmówił dodania tego domu: to logowanie lub ten klucz nie może dodawać domów (członek, który nie jest właścicielem ani administratorem, klucz tylko do odczytu albo klucz „tylko ten dom” utworzony dla innego Home Assistant). Zaloguj się jako właściciel lub administrator albo użyj nowego klucza."
)

# 0.7.0 QA: Homes availability told before the questions (a new install never
# hears about 0.6.x), a refusal at setup with WatchFor's reason and two ways
# on, a reconnect from Repairs that says why (never "expired").
S["config"]["step"]["homes_unavailable"] = {
    "title": "WatchFor Homes nie jest jeszcze dostępne",
    "description": "WatchFor Homes nie jest jeszcze dostępne dla {organization} – Twoje obserwacje nadal działają w Home Assistant, ale WatchFor nie może Cię o nich powiadamiać.\n\nMożesz teraz dokończyć konfigurację: Home Assistant raz dziennie pyta WatchFor i dodaje ten dom, gdy Homes będzie dostępne.",
}
S["config"]["step"]["home_refused"] = {
    "title": "WatchFor nie może dodać tego domu",
    "description": "WatchFor odmówił dodania tego domu: {reason}\n\nTak się dzieje przy logowaniu członka, który nie jest właścicielem ani administratorem, przy kluczu tylko do odczytu lub przy kluczu „tylko ten dom” utworzonym dla innego Home Assistant.",
    "menu_options": {
        "refused_finish": "Zakończ bez domu (Ustawienia › Naprawy zaproponują ponowne połączenie)",
        "refused_back": "Wróć i połącz się jako właściciel lub administrator",
    },
}
S["config"]["step"]["reauth_home"] = {
    "title": "Połącz się ponownie, aby WatchFor mógł dodać ten dom",
    "description": "WatchFor odmówił dodania domu {organization}: {reason}\n\nZaloguj się ponownie jako właściciel lub administrator organizacji albo wklej klucz z odczytem i zapisem. Twoje obserwacje w tym czasie nadal działają w Home Assistant.",
}
_tail = S["config"]["create_entry"]["created_no_home"].split("\n\n", 1)[1]
S["config"]["create_entry"]["created_no_home"] = (
    "WatchFor Homes nie jest jeszcze dostępne dla Twojej organizacji – Twoje obserwacje nadal działają w Home Assistant, ale WatchFor nie może Cię o nich powiadamiać. Home Assistant raz dziennie pyta WatchFor i dodaje ten dom, gdy Homes będzie dostępne; do tego czasu przypomina o tym uwaga w Ustawienia › Naprawy."
    + "\n\n"
    + _tail
)
S["config"]["create_entry"]["created_home_blocked"] = (
    "Tego domu nie ma w WatchFor: WatchFor odmówił jego dodania ({reason}). Twoje obserwacje nadal działają w Home Assistant, ale WatchFor nie może Cię o nich powiadamiać. W Ustawienia › Naprawy możesz połączyć się ponownie jako właściciel lub administrator; Home Assistant też pyta ponownie raz dziennie."
    + "\n\n"
    + _tail
)
S["config"]["error"].pop("home_refused")
S["issues"]["homes_unavailable_new"] = {
    "title": "WatchFor Homes nie jest jeszcze dostępne dla Twojej organizacji",
    "description": "WatchFor Homes nie jest jeszcze dostępne dla {organization} – Twoje obserwacje nadal działają w Home Assistant, ale WatchFor nie może Cię o nich powiadamiać.\n\nHome Assistant pyta WatchFor ponownie raz dziennie; ta uwaga zniknie, gdy dom zostanie skonfigurowany.",
}
S["issues"]["home_blocked"]["fix_flow"]["abort"]["reconnect_started"] = (
    "Połącz się ponownie, aby WatchFor mógł dodać ten dom: otwórz [WatchFor w Ustawienia › Urządzenia oraz usługi]({url}) i dokończ tam łączenie. Ta uwaga zniknie, gdy dom zostanie dodany."
)

# QA batch 2: Repairs' own Ignore (in the note's menu) is named, never a
# button this dialog doesn't have.
S["issues"]["home_unmerged"]["fix_flow"]["step"]["init"]["description"] = (
    "Dom {organization} usunięto z WatchFor, więc nic nie obserwuje go z zewnątrz. Zatwierdź, aby dodać go ponownie. Aby go pominąć, zamknij to okno i wybierz **Ignoruj** w menu ⋮ tej uwagi w Ustawienia › Naprawy."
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
    + "Wklej klucz API z odczytem i zapisem właściciela lub administratora organizacji. Home Assistant od razu zapyta WatchFor ponownie.",
    "data": {"api_key": S["config"]["step"]["api_key"]["data"]["api_key"]},
}
_flow["error"] = {
    "invalid_auth": S["config"]["error"]["invalid_auth"],
    "cannot_connect": S["config"]["error"]["cannot_connect"],
    "wrong_organization": S["config"]["abort"]["wrong_organization"],
    "read_only": "Ten klucz pozwala tylko na odczyt. Utwórz klucz z odczytem i zapisem jako właściciel lub administrator.",
}
_flow["abort"].pop("reconnect_started")
_flow["abort"]["reconnect_reconfigure"] = (
    "Połącz się ponownie, aby WatchFor mógł dodać ten dom: otwórz [WatchFor w Ustawienia › Urządzenia oraz usługi]({url}), wybierz ⋮ › **Zmień konfigurację** i zaloguj się jako właściciel lub administrator organizacji."
)
S["config"]["step"].pop("reauth_home")

# 0.7.1: one set of checks for a watch (Configure and the dashboard's editor).
S["options"]["error"]["value_number"] = "Wpisz liczbę, np. 20 lub 4,5."
S["options"]["error"]["value_required"] = "Wypełnij to pole."
S["options"]["error"]["too_long"] = "To jest za długie. Skróć to."

# 0.7.3: WatchFor no longer adds a dashboard itself (HACS review). Setup says
# how to add it, in Home Assistant's own words for the buttons.
_DASHBOARD_TIP = "**Twój panel WatchFor:** otwórz [Ustawienia › Panele](/config/lovelace/dashboards), kliknij **Dodaj panel**, wybierz **WatchFor** i kliknij **Utwórz**. Zbuduje się sam z tego domu."
for _step in (S["config"]["step"]["package"], S["options"]["step"]["monitors"]):
    _step["data"].pop("sidebar_dashboard")
    _step["data_description"].pop("sidebar_dashboard")
S["options"]["step"]["init"]["menu_option_descriptions"]["monitors"] = (
    "Które monitory WatchFor stają się tu urządzeniami."
)
_visible = S["options"]["step"]["monitors"]["data_description"]
assert "w panelu na pasku bocznym" in _visible["monitors_visible_to"]
_visible["monitors_visible_to"] = _visible["monitors_visible_to"].replace(
    "w panelu na pasku bocznym", "w panelu WatchFor"
)
for _key, _text in S["config"]["create_entry"].items():
    _head, _sep, _rest = _text.partition("\n\n")
    S["config"]["create_entry"][_key] = _head + "\n\n" + _DASHBOARD_TIP + _sep + _rest

if __name__ == "__main__":
    write_language("pl", S)
