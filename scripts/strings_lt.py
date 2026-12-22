"""Lithuanian strings (writes translations/lt.json; keys must mirror English)."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "custom_components" / "watchfor"

entry_fields = {
    "config_entry_id": {
        "name": "WatchFor organizacija",
        "description": "Reikia tik tada, kai Home Assistant prijungtas prie kelių WatchFor organizacijų.",
    }
}
device_field = {
    "name": "Monitorius",
    "description": "WatchFor monitorius (prietaisas), kuriam taikomas veiksmas.",
}
monitor_id_field = {
    "name": "Monitoriaus ID",
    "description": "WatchFor monitoriaus ID, jei nepasirenkate prietaiso.",
}
incident_field = {
    "name": "Incidento ID",
    "description": "Incidento numeris. Automatizacijos jį gauna iš įvykio `watchfor_incident` (`trigger.event.data.incident_id`).",
}
status_states = {
    "up": "Veikia",
    "degraded": "Sutrikęs",
    "down": "Neveikia",
    "paused": "Pristabdytas",
    "unknown": "Nežinoma",
}
event_states = {
    "incident_opened": "Atidarytas",
    "incident_acknowledged": "Perimtas",
    "incident_resolved": "Išspręstas",
}

S = {
    "config": {
        "flow_title": "WatchFor: {name}",
        "step": {
            "user": {
                "title": "Prijunkite WatchFor",
                "description": "WatchFor stebi jūsų namus iš išorės: jei sustoja Home Assistant, dingsta elektra ar internetas, įspėjimą vis tiek gausite. Be to, jūsų WatchFor monitoriai atsiras Home Assistant.\n\nDar neturite paskyros? Prisijungdami galėsite ją susikurti nemokamai.",
                "menu_options": {
                    "oauth": "Prisijungti per WatchFor (arba susikurti nemokamą paskyrą)",
                    "api_key": "Naudoti API raktą",
                },
                "menu_option_descriptions": {
                    "oauth": "Rekomenduojama. Atsidarys watchfor.io: prisijungsite arba užsiregistruosite, leisite prieigą ir iškart grįšite čia.",
                    "api_key": "Įklijuokite raktą iš WatchFor → Settings → API keys.",
                },
            },
            "auth": {
                "title": "Prisijunkite prie WatchFor",
                "description": "Atsidarys WatchFor langas. Prisijunkite arba susikurkite nemokamą paskyrą ir leiskite Home Assistant prieigą. Po to iškart grįšite čia.",
            },
            "api_key": {
                "title": "Įklijuokite API raktą",
                "description": "Sukurkite raktą WatchFor: [Settings → API keys]({keys_url}). Pasirinkite teises **Read + write**, kad Home Assistant galėtų kurti savo monitorius WatchFor ir perimti incidentus.\n\nNeturite WatchFor paskyros? [Susikurkite nemokamą]({signup_url}).",
                "data": {"api_key": "API raktas"},
                "data_description": {
                    "api_key": "Prasideda wf_live_. Saugomas tik Home Assistant ir daugiau nerodomas."
                },
                "sections": {
                    "advanced": {
                        "name": "Išplėstiniai nustatymai",
                        "data": {"server": "WatchFor serveris"},
                        "data_description": {
                            "server": "Palikite numatytąjį (watchfor.io), nebent naudojate kitą WatchFor serverį."
                        },
                    }
                },
            },
            "read_only": {
                "title": "Šis raktas gali tik skaityti",
                "description": "Su tik skaitymo raktu matysite savo WatchFor monitorius Home Assistant, bet WatchFor negalės stebėti šių namų (tam reikia rakto su teisėmis **Read + write**), o veiksmai, pvz., incidentų perėmimas, neveiks.\n\nGalite [sukurti rašymo raktą]({keys_url}) ir vėliau jį pakeisti per integracijos ⋮ → Perkonfigūruoti. Tęsti tik su skaitymu?",
            },
            "organization": {
                "title": "Kuri organizacija?",
                "description": "Jūsų WatchFor paskyra priklauso kelioms organizacijoms. Pasirinkite, kurią naudos šie namai.",
                "data": {"organization": "Organizacija"},
            },
            "package": {
                "title": "Ką WatchFor turėtų stebėti?",
                "description": "Viskas jau pažymėta – tiesiog spauskite **Pateikti**, ir stebėjimas prasidės. Bet kada galėsite pakeisti per „Konfigūruoti“.\n\n**Jūsų namai iš interneto:** {outside}\n**Rasta namuose:** {found}; {batteries}.\n**Planas:** {plan} – naudojama {used} iš {limit} monitorių, laisvų: {free_slots}. Kiekviena patikra žemiau naudoja vieną monitorių.\n\nIš namų išeina tik tai, ką pasirenkate, ir tik kaip trumpa priežastis, kai kas nors negerai ([kas išeina iš namų]({privacy_url})).",
                "data": {
                    "alive": "Šis Home Assistant veikia",
                    "backups": "Atsarginės kopijos",
                    "device_health": "Prietaisų būklė",
                    "system_health": "Sistemos būklė",
                    "zigbee": "Zigbee koordinatorius",
                    "suggestions": "Stebėti ir šiuos iš išorės",
                    "check_reachable": "Patikrinti, ar mano Home Assistant pasiekiamas iš interneto",
                    "show_monitors": "Rodyti mano WatchFor monitorius ir serverius Home Assistant",
                    "sidebar_dashboard": "Rodyti WatchFor šoninėje juostoje",
                    "monitor_scope": "Kuriuos monitorius",
                },
                "data_description": {
                    "alive": "Per kelias minutes įspės iš išorės, jei sustos Home Assistant, dings elektra ar internetas. Planiniai paleidimai iš naujo įspėjimų nesukelia.",
                    "backups": "Įspės, kai automatinė kopija nepavyks arba 3 dienas nebus nė vienos sėkmingos. Pažymėta tik tada, kai automatinės kopijos įjungtos (Nustatymai › Sistema › Atsarginės kopijos), – kitaip įspėtų iškart.",
                    "device_health": "Įspės, kai prietaisai atsijungs (nepasiekiami 15 min.) arba baterija nukris žemiau 20 %.",
                    "system_health": "Įspės, kai atnaujinimai lauks 2 savaites, bus atvirų remontų ar neįsikraus integracija.",
                    "zigbee": "Vienas įspėjimas, kai Zigbee2MQTT tiltas ar ZHA neveikia 2 minutes, – užuot įspėjus apie kiekvieną Zigbee prietaisą.",
                    "suggestions": "Paruoštos patikros rastiems jutikliams. Kiekviena – vienas WatchFor monitorius.",
                    "check_reachable": "Vieną kartą nusiunčia jūsų interneto adresą WatchFor tikrinimo serveriams. Jei nenorite – palikite išjungtą.",
                    "show_monitors": "Kiekvienas monitorius taps prietaisu su problemos jutikliu, incidentų įvykiu, pristabdymo jungikliu ir „Tikrinti dabar“ mygtuku.",
                    "sidebar_dashboard": "Prideda WatchFor prietaisų skydelį į šoninę juostą. Jis susikuria pats; galite jį keisti ar paslėpti kaip bet kurį skydelį.",
                    "monitor_scope": "Jūsų organizacijoje yra monitorių: {monitors}. Kad Home Assistant veiktų sparčiau, rodykite tik monitorius su žyma home-assistant (visų monitorių problemos vis tiek matysis WatchFor kortelėje ir jutikliuose).",
                },
                "sections": {
                    "advanced": {
                        "name": "Išplėstiniai nustatymai",
                        "data": {
                            "device_integrations": "Prietaisų būklė stebi šių integracijų prietaisus",
                            "ignore_orphaned": "Nepaisyti neveikiančių integracijų prietaisų",
                            "extra_tags": "Papildoma žyma",
                        },
                        "data_description": {
                            "device_integrations": "Atžymėkite integracijas, kurios jums nesvarbios, pvz., tą, kurią šalinate.",
                            "ignore_orphaned": "Išjungtos, neįkeltos ar pašalintos integracijos prietaisai lieka „nepasiekiami“ visam laikui: tai likučiai, o ne atsijungę prietaisai.",
                            "extra_tags": "Pridedama prie kiekvieno čia sukurto monitoriaus, pvz., kelių namų grupavimui.",
                        },
                    }
                },
            },
            "outside": {
                "title": "Jūsų namai iš interneto",
                "description": "{result}",
                "data": {
                    "outside_checks": "Tikrinti mano nuotolinės prieigos adresą iš išorės"
                },
                "data_description": {
                    "outside_checks": "HTTPS patikra kas 5 minutes ir sertifikato galiojimo patikra iš artimiausio regiono ({region}). Naudoja 2 monitorius."
                },
            },
            "reauth_confirm": {
                "title": "Prisijunkite prie WatchFor iš naujo",
                "description": "Baigėsi organizacijos {organization} prisijungimo prie WatchFor galiojimas. Prisijunkite iš naujo, kad monitoriai Home Assistant būtų atnaujinami. (Gyvybės signalai WatchFor tuo metu buvo siunčiami toliau.)",
            },
        },
        "progress": {
            "analyze": "Tikriname jūsų planą, prietaisus ir ar Home Assistant pasiekiamas iš interneto… (kelios sekundės)"
        },
        "error": {
            "invalid_server": "Naudokite https:// adresą (paprastas http – tik šiame kompiuteryje veikiančiam serveriui).",
            "invalid_auth": "Šis raktas neveikia. Patikrinkite, ar nukopijavote visą raktą ir ar jis neatšauktas.",
            "cannot_connect": "Nepavyksta pasiekti WatchFor. Patikrinkite Home Assistant interneto ryšį ir bandykite dar kartą.",
            "plan_limit": "Tam reikia {needed} monitorių, o jūsų plane laisvų yra {free_slots}. Atžymėkite kelias patikras arba pakeiskite planą.",
            "unknown": "Įvyko netikėta klaida. Bandykite dar kartą.",
        },
        "abort": {
            "already_configured": "Ši WatchFor organizacija jau prijungta.",
            "reauth_successful": "Prisijungta iš naujo. Viskas vėl veikia.",
            "reconfigure_successful": "Išsaugota.",
            "wrong_organization": "Šis raktas ar paskyra priklauso kitai WatchFor organizacijai. Naudokite tos organizacijos, kurią prijungėte iš pradžių.",
            "oauth_unavailable": "Prisijungimas per WatchFor dabar negalimas. Naudokite API raktą.",
            "no_organization": "Jūsų WatchFor paskyra dar neturi organizacijos. Užbaikite registraciją watchfor.io ir pridėkite integraciją iš naujo.",
            "cannot_connect": "Nepavyksta pasiekti WatchFor. Pabandykite po minutės.",
            "user_rejected_authorize": "WatchFor prieiga nepatvirtinta. Bandykite dar kartą arba naudokite API raktą.",
            "oauth_error": "Prisijungti per WatchFor nepavyko. Bandykite dar kartą arba naudokite API raktą.",
            "oauth_failed": "Prisijungti per WatchFor nepavyko. Bandykite dar kartą arba naudokite API raktą.",
            "oauth_unauthorized": "WatchFor nepriėmė prisijungimo. Bandykite dar kartą arba naudokite API raktą.",
            "oauth_timeout": "WatchFor per ilgai neatsakė. Bandykite dar kartą arba naudokite API raktą.",
            "authorize_url_timeout": "WatchFor per ilgai neatsakė. Bandykite dar kartą arba naudokite API raktą.",
            "no_url_available": "Home Assistant nežino savo adreso, todėl prisijungimas negali čia grįžti. Naudokite API raktą.",
            "missing_configuration": "Prisijungimas per WatchFor nenustatytas. Naudokite API raktą.",
            "missing_credentials": "Prisijungimas per WatchFor nenustatytas. Naudokite API raktą.",
            "oauth_implementation_unavailable": "Prisijungimas per WatchFor dabar negalimas. Naudokite API raktą.",
        },
        "create_entry": {
            "created": "WatchFor jau stebi jūsų namus. WatchFor sukurti monitoriai:\n{created}\n\nĮspėjimai keliauja ten, kur jūsų WatchFor pranešimai (numatytai – el. paštu). [WatchFor skydelyje]({dashboard_url}) galite pridėti Slack, Telegram, Discord, ntfy ar kitą iš 16 kanalų tipų. [Kas išeina iš namų]({privacy_url}).\n\nJei Home Assistant dabar paprašys pavadinti prietaisus ir priskirti sritis, galite tiesiog spausti **Praleisti ir baigti**.",
            "created_partial": "WatchFor jau stebi jūsų namus. WatchFor sukurti monitoriai:\n{created}\n\nNesukurta:\n{failed}\n\nĮspėjimai keliauja ten, kur jūsų WatchFor pranešimai (numatytai – el. paštu). [WatchFor skydelyje]({dashboard_url}) galite pridėti Slack, Telegram, Discord, ntfy ar kitą iš 16 kanalų tipų. [Kas išeina iš namų]({privacy_url}).\n\nJei Home Assistant dabar paprašys pavadinti prietaisus ir priskirti sritis, galite tiesiog spausti **Praleisti ir baigti**.",
            "default": "WatchFor prijungtas.",
        },
    },
    "options": {
        "step": {
            "init": {
                "title": "WatchFor",
                "menu_options": {
                    "add_watch": "Pridėti patikrą",
                    "manage_watches": "Keisti ar šalinti patikras",
                    "sensor_groups": "Jutiklių grupės: vertina WatchFor",
                    "presets": "Pagrindinės patikros (veikimas, kopijos, prietaisai, sistema, Zigbee)",
                    "devices": "Prietaisų būklė ir Zigbee",
                    "monitors": "Home Assistant rodomi monitoriai",
                    "ai": "Prijungti AI asistentus",
                    "advanced": "Išplėstiniai nustatymai",
                },
                "menu_option_descriptions": {
                    "add_watch": "Įspėjimas iš išorės, kai namuose kas nors negerai – nuotėkis, paliktos atviros durys, per šiltas šaldiklis.",
                    "manage_watches": "Pakeisti patikros taisyklę arba ją pašalinti.",
                    "sensor_groups": "Patikros, kurias WatchFor vertina pagal jutiklių reikšmes, ir kokius jutiklius siunčia Home Assistant.",
                    "presets": "Įjungti ar išjungti paruoštas patikras.",
                    "devices": "Kurių integracijų prietaisus stebėti, kokių likučių nepaisyti, Zigbee koordinatoriai.",
                    "monitors": "Kurie WatchFor monitoriai čia tampa prietaisais, ir skydelis šoninėje juostoje.",
                    "ai": "Paklauskite AI asistento „Kas neveikia?“ arba leiskite jam perimti incidentus.",
                    "advanced": "Laikai, ribos, ignoruojami prietaisai ir kas nutinka pašalinus integraciją.",
                },
            },
            "add_watch": {
                "title": "Pridėti patikrą",
                "description": "Pasirinkite bet ką savo namuose – subjektus, prietaisus, sritis, aukštus ar etiketes – ir nurodykite, kada WatchFor turi įspėti. WatchFor įspėja iš išorės, todėl veikia net tada, kai telefonas nepasiekia namų. Asmenys, telefonai ir vietos jutikliai įtraukiami tik pasirinkus juos po vieną.",
                "data": {
                    "name": "Pavadinimas",
                    "target": "Ką stebėti",
                    "integration": "Tik šios integracijos subjektai",
                    "condition": "Įspėti, kai",
                },
                "data_description": {
                    "name": "Rodomas įspėjimuose, pvz., „Šaldiklis per šiltas“.",
                    "target": "Sritys, aukštai, etiketės ir prietaisai apima savo subjektus – ir vėliau pridėtus.",
                    "integration": "Nebūtina, pvz., mqtt Zigbee2MQTT prietaisams.",
                    "condition": "Kas laikoma problema.",
                },
            },
            "watch_details": {
                "title": "Sąlygos nustatymai",
                # QA 0.7.1: how urgent is set in WatchFor per group (describe.py).
                "description": "{urgency}",
                "data": {
                    "below_value": "Mažiau nei",
                    "above_value": "Daugiau nei",
                    "state": "Būsena",
                    "value": "Reikšmė",
                    "attribute": "Atributas",
                    "for_minutes": "Trunka bent",
                    "stale_hours": "Tyli ilgiau nei",
                    "stale_basis": "Gyvybės ženklu laikyti",
                },
                "data_description": {
                    "below_value": "Skaičius subjekto matavimo vienetais, pvz., 20, jei 20 %.",
                    "above_value": "Skaičius subjekto matavimo vienetais, pvz., -12 šaldikliui.",
                    "state": "Pasirinkite būseną taip, kaip ją rodo subjektas, – durims tai „Atidaryta“ arba „Uždaryta“.",
                    "value": "Atributo reikšmė, dėl kurios įspėti.",
                    "attribute": "Kaip rodoma subjekto informacijos skiltyje „Atributai“.",
                    "for_minutes": "Neįspėti dėl trumpų šuolių: įspėti tik tada, kai trunka tiek laiko.",
                    "stale_basis": "Kas rodo, kad subjektas vis dar gyvas.",
                },
            },
            "watch_schedule": {
                "title": "Turi įvykti iki",
                # QA 0.7.1: how urgent is set in WatchFor per group (describe.py).
                "description": "{urgency}",
                "data": {
                    "deadline": "Terminas (kasdien)",
                    "trigger": "Kas turi įvykti",
                    "for_minutes": "Papildomas laikas po termino",
                },
                "data_description": {
                    "deadline": "Home Assistant laiko juosta.",
                    "trigger": "Paleidžiama viena iš pasirinktų automatizacijų, pasikeičia pasirinkto subjekto būsena arba įvyksta pasirinktinis įvykis.",
                    "for_minutes": "WatchFor įspės praėjus tiek minučių po termino, jei to vis dar neįvyko.",
                },
            },
            "watch_event": {
                "title": "Koks įvykis?",
                "data": {"event_type": "Įvykio tipas"},
                "data_description": {
                    "event_type": "event_type, kurį siunčia jūsų automatizacija ar scenarijus, pvz., backup_finished."
                },
            },
            "watch_state_to": {
                "title": "Kokia būsena?",
                "data": {"state": "Būsena, kurią turi pasiekti"},
                "data_description": {
                    "state": "Palikite tuščią, jei tinka bet koks pasikeitimas."
                },
            },
            "watch_confirm": {
                "title": "Ar viskas teisingai?",
                "description": "**{preview}**\n\nŠiuo metu tikrinama: {count}. Išsaugojus bus sukurtas vienas WatchFor monitorius.",
            },
            "watch_confirm_private": {
                "title": "Ar viskas teisingai?",
                "description": "**{preview}**\n\nŠiuo metu tikrinama: {count}. Išsaugojus bus sukurtas vienas WatchFor monitorius.\n\n🔒 Ši patikra apima asmenį, telefoną ar vietos jutiklį. WatchFor sužino tik tai, kad taisyklė suveikė, – niekada, kur kas nors yra.",
            },
            "sensor_groups": {
                "title": "Jutiklių grupės: vertina WatchFor",
                "description": "Šias patikras WatchFor vertina pagal WatchFor nustatytas jutiklių grupes (vandens nuotėkis, dūmai, baterijos, neprisijungę prietaisai …). Home Assistant siunčia išvardytų jutiklių reikšmes – kas kelias minutes, o nuotėkio, dūmų, dujų ir CO pokyčius iškart – ir pats šių patikrų nebevertina. Kiekvienas pavadinimas atveria tos patikros taisykles WatchFor.\n\n{watches}\n\nKiekvienam jutikliui siunčiama: pavadinimas, subjekto ID (jei neišjungta išplėstiniuose nustatymuose), sritis, tipas, reikšmė ar būsena, matavimo vienetas ir kada ji pasikeitė. Judesio, buvimo ir kitiems jutikliams, kurių reikšmės siųsti neverta: tik ar jie prisijungę. Niekada nesiunčiama: atributai, asmenys, telefonai, vietos. [Kas išeina iš namų]({privacy_url})",
            },
            "manage_watches": {
                "title": "Keisti ar šalinti patikrą",
                "data": {"watch": "Patikra", "action": "Ką daryti"},
            },
            "presets": {
                "title": "Pagrindinės patikros",
                "data": {
                    "alive": "Šis Home Assistant veikia",
                    "backups": "Atsarginės kopijos",
                    "device_health": "Prietaisų būklė",
                    "system_health": "Sistemos būklė",
                    "zigbee": "Zigbee koordinatorius",
                    "remove_mode": "Kai išjungiate",
                },
                "data_description": {
                    "alive": "Per kelias minutes įspės iš išorės, jei sustos Home Assistant, dings elektra ar internetas. Planiniai paleidimai iš naujo įspėjimų nesukelia.",
                    "backups": "Įspės, kai automatinė kopija nepavyks arba 3 dienas nebus nė vienos sėkmingos. Reikia įjungtų automatinių kopijų (Nustatymai › Sistema › Atsarginės kopijos).",
                    "device_health": "Įspės, kai prietaisai atsijungs arba seks baterija (ribos – išplėstiniuose nustatymuose).",
                    "system_health": "Įspės, kai atnaujinimai lauks 2 savaites, bus atvirų remontų ar neįsikraus integracija.",
                    "zigbee": "Vienas įspėjimas, kai Zigbee2MQTT tiltas ar ZHA neveikia 2 minutes; tada prietaisų būklė neišvardija kiekvieno Zigbee prietaiso.",
                    "remove_mode": "Kas nutinka išjungtos patikros WatchFor monitoriui.",
                },
            },
            "devices": {
                "title": "Prietaisų būklė ir Zigbee",
                "description": "Prietaisų būklė praneša apie du dalykus: **atsijungusius prietaisus** (ilgai nepasiekiamus) ir **senkančias baterijas**. Pažymėkite integracijas kiekvienam – skaičiai rodo, kiek prietaisų kiekviena čia turi. Naujai įdiegus telefonai (Mobile App) į baterijų patikrą neįtraukiami: senkanti telefono baterija – įprastas dalykas. Išjungtų ar pašalintų integracijų prietaisai automatiškai nepaisomi.",
                "data": {
                    "scope_quick": "Greitas pasirinkimas",
                    "battery_integrations": "Senkančios baterijos: tikrinti šių integracijų baterijas",
                    "device_integrations": "Atsijungę prietaisai: stebėti šių integracijų prietaisus",
                    "ignore_orphaned": "Nepaisyti neveikiančių integracijų prietaisų",
                    "ignore_media_devices": "Nelaikyti televizorių, garsiakalbių ir konsolių atsijungusiais",
                    "coordinators": "Stebimi Zigbee koordinatoriai",
                },
                "data_description": {
                    "scope_quick": "„Palikti sąrašus žemiau“ naudoja jūsų pažymėjimus; kiti pasirinkimai pateikiant pakeičia abu sąrašus.",
                    "battery_integrations": "Skaičiuojamos tik ir viršuje pažymėtos integracijos. Vėliau pridėtos integracijos taip pat tikrinamos.",
                    "device_integrations": "Vėliau pridėtos integracijos taip pat stebimos.",
                    "ignore_orphaned": "Išjungtos, neįkeltos ar pašalintos integracijos prietaisai lieka „nepasiekiami“ visam laikui: tai likučiai, o ne atsijungę prietaisai.",
                    "ignore_media_devices": "Jie dažnai išjungiami. Prietaisų būklės išsamioje informacijoje jie vis tiek rodomi kaip „neskaičiuojama“.",
                    "coordinators": "Naudoja patikra „Zigbee koordinatorius“ (Pagrindinės patikros). ZHA, kuri nė karto nepasileido nuo Home Assistant paleidimo, neskaičiuojama – apie ją praneša Sistemos būklė.",
                },
            },
            "monitors": {
                "title": "Home Assistant rodomi monitoriai",
                "description": "Rodant mažiau monitorių Home Assistant veikia sparčiau. Visų monitorių problemos vis tiek patenka į WatchFor kortelę ir organizacijos jutiklius.",
                "data": {
                    "monitor_scope": "Rodyti",
                    "monitor_tags": "Žyma",
                    "show_hosts": "Rodyti serverius",
                    "sidebar_dashboard": "Rodyti WatchFor šoninėje juostoje",
                    "monitors_visible_to": "Kas mato monitorius ir incidentus",
                },
                "data_description": {
                    "monitor_tags": "Naudojama, kai rodomi tik monitoriai su šiomis žymomis.",
                    "sidebar_dashboard": "WatchFor skydelis, kurį pridėjo ši integracija. Išjungus jis pašalinamas; jūsų pačių sukurti skydeliai niekada neliečiami.",
                    "monitors_visible_to": "Tik administratoriai: kiti Home Assistant naudotojai ir balso asistentai WatchFor kortelėje, šoninės juostos skydelyje ir Assist mato tik namų būklę (stebėjimus ir jų būsenas), o žurnale ir incidentų įvykiuose monitoriai nevardijami. Home Assistant negali paslėpti objektų nuo dalies naudotojų, todėl WatchFor prietaisai lieka matomi visiems: kiekvienas čia rodomas monitorius ir serveris, taip pat organizacija su pavadinimu, skaičiais, incidentų įvykiais ir priežiūros kalendoriumi. Aukščiau pasirinkus „Jokių“, monitorių ir serverių neliks.",
                },
            },
            "ai": {
                "title": "Prijungti AI asistentus",
                "description": "**Jau veikia:** jūsų AI asistentas ({agents}) gali skaityti WatchFor – paklauskite „Kas neveikia?“ arba „Ar veikia mano svetainė?“. Kad jis galėtų perimti incidentus, pradėti priežiūrą ar sukurti stebėjimus, išplėstiniuose nustatymuose įjunkite **Assist gali keisti WatchFor**. Net ir tada tai gali tik Home Assistant administratoriai, o asistentas pirma paklausia.",
                "sections": {
                    "advanced": {
                        "name": "Išplėstiniai nustatymai: visi WatchFor įrankiai",
                        "data": {
                            "prepare_mcp": "Paruošti WatchFor prisijungimą MCP klientui"
                        },
                        "data_description": {
                            "prepare_mcp": "Prijungia WatchFor MCP serverį ({mcp_url}) per Home Assistant „Model Context Protocol“ integraciją. **Atsargiai:** Home Assistant AI tada gauna visus WatchFor įrankius su jūsų paskyros teisėmis, taip pat ir monitorių, įspėjimų taisyklių bei būsenos puslapių trynimą. Home Assistant šių įrankių nei sustabdo, nei klausia patvirtinimo, ir jais gali naudotis kiekvienas, kas kalba su tuo asistentu, taip pat balsu. Home Assistant paruoš prisijungimą; tada pridėkite tą integraciją ir įklijuokite adresą."
                        },
                    }
                },
            },
            "ai_no_agent": {
                "title": "Prijungti AI asistentus",
                "description": "AI pokalbių agento dar nėra. Pridėkite jį (OpenAI, Google Gemini, Anthropic, Ollama…) per Nustatymai › Prietaisai ir paslaugos, leiskite jam valdyti Home Assistant ir paklauskite „Kas neveikia?“. Įprastas Home Assistant Assist be AI šių klausimų nesupranta.",
                "sections": {
                    "advanced": {
                        "name": "Išplėstiniai nustatymai: visi WatchFor įrankiai",
                        "data": {
                            "prepare_mcp": "Paruošti WatchFor prisijungimą MCP klientui"
                        },
                        "data_description": {
                            "prepare_mcp": "Prijungia WatchFor MCP serverį ({mcp_url}) per Home Assistant „Model Context Protocol“ integraciją. **Atsargiai:** Home Assistant AI tada gauna visus WatchFor įrankius su jūsų paskyros teisėmis, taip pat ir monitorių, įspėjimų taisyklių bei būsenos puslapių trynimą. Home Assistant šių įrankių nei sustabdo, nei klausia patvirtinimo, ir jais gali naudotis kiekvienas, kas kalba su tuo asistentu, taip pat balsu. Home Assistant paruoš prisijungimą; tada pridėkite tą integraciją ir įklijuokite adresą."
                        },
                    }
                },
            },
            "advanced": {
                "title": "Išplėstiniai nustatymai",
                "data": {
                    "assist_actions": "Assist gali keisti WatchFor",
                    "voice_acknowledge": "Balsu galima perimti incidentus",
                    "report_ok_items": "Ataskaitose rodyti ir tvarkingus jutiklius",
                    "send_entity_ids": "Siųsti subjektų ID kartu su jutiklių reikšmėmis",
                    "poll_interval": "Tikrinti WatchFor kas",
                    "silence_minutes": "Įspėti, kai Home Assistant tyli",
                    "restart_grace_minutes": "Planinis paleidimas iš naujo gali trukti iki",
                    "unavailable_minutes": "Prietaisas laikomas atsijungusiu po",
                    "include_unknown": "Laikyti „nežinoma“ būseną atsijungimu",
                    "battery_threshold": "Žemos baterijos riba",
                    "exclude_entities": "Ignoruoti šiuos subjektus",
                    "exclude_devices": "Ignoruoti šiuos prietaisus",
                    "update_days": "Atnaujinimai gali laukti",
                    "backup_max_age_hours": "Įspėti, kai paskutinė kopija senesnė nei",
                    "extra_tags": "Papildoma žyma čia sukurtiems monitoriams",
                    "remove_mode": "Pašalinus šią integraciją",
                },
                "data_description": {
                    "assist_actions": "Leidžia AI asistentui perimti incidentus, pradėti priežiūrą ir sukurti stebėjimus, kai to paprašo Home Assistant administratorius. Prieš veikdamas jis paklausia, bet WatchFor tekstas gali jį suklaidinti, todėl įjunkite tik jei reikia. Išjungta: jis WatchFor gali tik skaityti.",
                    "voice_acknowledge": "Balso asistentai nežino, kas kalba, todėl numatytai gali tik skaityti WatchFor. Įjunkite, kad jie galėtų ir perimti incidentus – nieko daugiau.",
                    "report_ok_items": "Kiekviena ataskaita WatchFor išvardija stebimus jutiklius su problema; įjungus – ir tvarkingus (pavadinimas, sritis, būsena), iki 10 KB. Išjungus – tik problemos ir skaičiai.",
                    "send_entity_ids": "Tik patikroms, kurias vertina WatchFor (jutiklių grupės): ataskaitose yra kiekvieno jutiklio subjekto ID (pvz., binary_sensor.kitchen_leak) – tai padeda pagalbai. Išjungus – tik neatsekamas raktas (pavadinimai vis tiek siunčiami).",
                    "poll_interval": "Kaip dažnai Home Assistant klausia WatchFor naujienų (kas 60 s – apie 1–2 užklausos per minutę).",
                    "silence_minutes": "Patikra „Home Assistant veikia“ įspėja, kai WatchFor tiek laiko nieko negirdi. Su šiais nustatymais ir jūsų planu WatchFor įspėja maždaug po {alive_detect} min be ryšio.",
                    "restart_grace_minutes": "Ilgiausias laukimas po paleidimo iš naujo. Planinis paleidimas iš naujo atidaro tokio ilgio priežiūros langą, todėl įspėjimo nėra; jis baigiasi, kai tik Home Assistant vėl veikia. Patikros vertina, kai tik grįžta visi prieš tai veikę prietaisai, vėliausiai po šio laiko.",
                    "unavailable_minutes": "Prietaisų būklė laiko prietaisą dingusiu, kai jis tiek laiko nepasiekiamas.",
                    "include_unknown": "Kai kurios integracijos dingusį prietaisą rodo kaip „nežinoma“, o ne „nepasiekiama“.",
                    "battery_threshold": "Prietaisų būklė įspėja, kai baterija žemiau šios ribos.",
                    "exclude_entities": "Niekada neskaičiuojami prietaisų ir sistemos būklės patikrose.",
                    "exclude_devices": "Niekada neskaičiuojami prietaisų būklės patikroje – pvz., prietaisas, kurį atjungėte tyčia.",
                    "update_days": "Sistemos būklė įspėja, kai atnaujinimas laukia ilgiau.",
                    "backup_max_age_hours": "Atsarginių kopijų patikra įspėja, kai paskutinė sėkminga automatinė kopija senesnė.",
                    "extra_tags": "Pridedama prie kiekvieno šio Home Assistant sukurto WatchFor monitoriaus, pvz., kelių namų grupavimui.",
                    "remove_mode": "Kas nutinka šio Home Assistant sukurtiems WatchFor monitoriams.",
                },
            },
        },
        "error": {
            "attribute_private": "Vietos atributų (platuma, adresas, …) stebėti negalima – jie išeitų iš namų.",
            "target_required": "Pasirinkite bent vieną subjektą, prietaisą, sritį, aukštą, etiketę ar integraciją.",
            "plan_limit": "Jūsų WatchFor plane nebėra laisvų monitorių. Pašalinkite kurią nors patikrą arba pakeiskite planą.",
            "forbidden": "WatchFor atsisakė: šis raktas ar paskyra negali kurti monitorių (reikia teisių Read + write).",
            "cannot_connect": "Nepavyksta pasiekti WatchFor. Bandykite dar kartą.",
        },
        "abort": {
            "ai_done": "Nieko nepakeista. WatchFor įrankiai lieka pasiekiami jūsų AI asistentui.",
            "mcp_ready": "Paruošta. Dabar pridėkite Model Context Protocol integraciją (Nustatymai › Prietaisai ir paslaugos › Pridėti integraciją arba [ši nuoroda]({start_url})), įklijuokite {mcp_url}, paklausus prisijungimo duomenų pasirinkite **WatchFor** ir leiskite prieigą. Tada įjunkite ją pokalbių agento nustatymuose.",
            "mcp_failed": "Nepavyko paruošti prisijungimo: {error}",
            "not_loaded": "WatchFor dabar neveikia (patikrinkite ryšį), todėl patikrų keisti negalima.",
        },
    },
    "selector": {
        "device_scope_quick": {
            "options": {
                "keep": "Palikti sąrašus žemiau",
                "only_mqtt": "Tik MQTT (Zigbee2MQTT)",
                "none": "Jokių (nei atsijungusių prietaisų, nei baterijų)",
                "all": "Visos integracijos",
            }
        },
        "monitors_visible_to": {
            "options": {
                "everyone": "Visi",
                "admins": "Tik administratoriai",
            }
        },
        "monitor_scope": {
            "options": {
                "all": "Visus monitorius",
                "tags": "Tik su šiomis žymomis",
                "none": "Jokių",
            }
        },
        "condition": {
            "options": {
                "below": "skaičius nukrenta žemiau…",
                "above": "skaičius pakyla virš…",
                "state_is": "būsena yra…",
                "state_not": "būsena nėra…",
                "unavailable": "subjektas nepasiekiamas ar nežinomas",
                "stale": "subjektas nebesiunčia duomenų",
                "attribute_is": "atributas lygus…",
                "happens_by": "kas nors neįvyksta iki tam tikro laiko kasdien",
            }
        },
        "stale_basis": {
            "options": {
                "last_reported": "Bet kokį pranešimą (net tą pačią reikšmę)",
                "last_updated": "Bet kokį atnaujinimą",
                "last_changed": "Pasikeitusią reikšmę",
            }
        },
        "trigger": {
            "options": {
                "state": "Pasikeičia pasirinkto subjekto būsena",
                "automation": "Paleidžiama viena iš pasirinktų automatizacijų",
                "event": "Įvyksta pasirinktinis įvykis",
            }
        },
        "watch_action": {
            "options": {
                "edit": "Keisti",
                "remove_delete": "Pašalinti ir ištrinti jos WatchFor monitorių",
                "remove_pause": "Pašalinti ir pristabdyti jos WatchFor monitorių (išsaugoti istoriją)",
                "remove_keep": "Pašalinti, WatchFor monitorių palikti",
            }
        },
        "remove_mode": {
            "options": {
                "delete": "Ištrinti jos sukurtus monitorius",
                "pause": "Pristabdyti juos (išsaugoti istoriją)",
                "keep": "Palikti veikiančius",
            }
        },
    },
    "entity": {
        "binary_sensor": {
            "monitor_problem": {
                "name": "Būsena",
                "state_attributes": {
                    "status": {"name": "WatchFor būsena", "state": status_states},
                    "maintenance": {"name": "Priežiūros metu"},
                    "last_check_failed": {
                        "name": "Paskutinė patikra nepavyko (nepatvirtinta)"
                    },
                    "reason": {"name": "Priežastis"},
                    "incident_id": {"name": "Incidentas"},
                    "incident_url": {"name": "Incidentas WatchFor"},
                    "since": {"name": "Nuo"},
                    "severity": {
                        "name": "Svarba",
                        "state": {"critical": "Kritinė", "warning": "Įspėjimas"},
                    },
                    "locations": {"name": "Vietos, iš kurių nepavyko"},
                    "last_incident_id": {"name": "Paskutinis incidentas"},
                    "last_incident_reason": {"name": "Paskutinio incidento priežastis"},
                    "last_incident_since": {"name": "Paskutinis incidentas prasidėjo"},
                    "last_incident_resolved_at": {
                        "name": "Paskutinis incidentas išspręstas"
                    },
                },
            },
            "host_online": {
                "name": "Prisijungęs",
                "state_attributes": {
                    "status": {
                        "name": "WatchFor būsena",
                        "state": {
                            "online": "Prisijungęs",
                            "stale": "Vėluoja",
                            "offline": "Atsijungęs",
                            "never": "Dar nepranešė",
                        },
                    }
                },
            },
            "organization_problem": {"name": "Bendra būsena"},
            "watch": {"state_attributes": {"reason": {"name": "Priežastis"}}},
            "watch_alive": {
                "name": "Home Assistant veikia",
                "state_attributes": {"reason": {"name": "Priežastis"}},
            },
            "watch_backups": {
                "name": "Atsarginės kopijos",
                "state_attributes": {"reason": {"name": "Priežastis"}},
            },
            "watch_device_health": {
                "name": "Prietaisų būklė",
                "state_attributes": {"reason": {"name": "Priežastis"}},
            },
            "watch_system_health": {
                "name": "Sistemos būklė",
                "state_attributes": {"reason": {"name": "Priežastis"}},
            },
            "watch_zigbee": {
                "name": "Zigbee koordinatorius",
                "state_attributes": {"reason": {"name": "Priežastis"}},
            },
        },
        "sensor": {
            "open_incidents": {
                "name": "Atviri incidentai",
                "unit_of_measurement": "incidentai",
            },
            "monitors_down": {
                "name": "Neveikiantys monitoriai",
                "unit_of_measurement": "monitoriai",
            },
            "monitors_degraded": {
                "name": "Sutrikę monitoriai",
                "unit_of_measurement": "monitoriai",
            },
            "monitors_total": {
                "name": "Monitoriai",
                "unit_of_measurement": "monitoriai",
            },
            "health_score": {"name": "Būklės balas"},
            "monitor_status": {"name": "WatchFor būsena", "state": status_states},
            "response_time": {"name": "Atsako laikas"},
            "uptime_30d": {"name": "Pasiekiamumas (30 d.)"},
            "last_check": {"name": "Paskutinė patikra"},
            "ssl_days_left": {"name": "Sertifikatas baigiasi po"},
            "ssl_expires": {"name": "Sertifikato galiojimo pabaiga"},
            "domain_days_left": {"name": "Domenas baigiasi po"},
            "domain_expires": {"name": "Domeno galiojimo pabaiga"},
            "cpu": {"name": "CPU"},
            "memory": {"name": "Atmintis"},
            "disk": {"name": "Diskas"},
            "last_seen": {"name": "Paskutinį kartą matytas"},
        },
        "switch": {"monitoring": {"name": "Stebėjimas"}},
        "button": {"check_now": {"name": "Tikrinti dabar"}},
        "event": {
            "incident": {
                "name": "Incidentas",
                "state_attributes": {"event_type": {"state": event_states}},
            },
            "organization_incident": {
                "name": "Incidentas",
                "state_attributes": {"event_type": {"state": event_states}},
            },
        },
        "image": {"screenshot": {"name": "Paskutinė ekrano nuotrauka"}},
        "calendar": {"maintenance": {"name": "Priežiūra"}},
    },
    "device_automation": {
        "trigger_type": {
            "went_down": "Neveikia",
            "recovered": "Vėl veikia",
            "certificate_expires": "Sertifikatas baigs galioti per nurodytas dienas",
            "domain_expires": "Domenas baigs galioti per nurodytas dienas",
            "incident_opened": "Atidarytas incidentas",
            "incident_acknowledged": "Incidentas perimtas",
            "incident_resolved": "Incidentas išspręstas",
            "went_offline": "Serveris atsijungė",
            "came_online": "Serveris vėl prisijungė",
            "disk_above": "Disko užimtumas viršijo nurodytą procentą",
            "watch_problem": "{entity_name} praneša apie problemą",
            "watch_ok": "{entity_name} vėl tvarkoje",
        },
        "condition_type": {
            "is_down": "Neveikia",
            "is_up": "Veikia",
            "certificate_within": "Sertifikatas baigs galioti per nurodytas dienas",
            "domain_within": "Domenas baigs galioti per nurodytas dienas",
            "has_open_incident": "Turi atvirą incidentą",
            "is_offline": "Serveris atsijungęs",
            "is_online": "Serveris prisijungęs",
            "disk_above": "Disko užimtumas viršija nurodytą procentą",
            "watch_is_problem": "{entity_name} praneša apie problemą",
            "watch_is_ok": "{entity_name} tvarkoje",
        },
        "action_type": {
            "check_now": "Patikrinti dabar",
            "pause": "Pristabdyti stebėjimą",
            "resume": "Tęsti stebėjimą",
            "acknowledge": "Perimti atvirą incidentą",
            "start_maintenance": "Pradėti priežiūrą",
        },
        "extra_fields": {
            "days": "Dienos",
            "percent": "Procentai",
            "duration": "Trukmė",
            "for": "Bent",
        },
        "extra_fields_descriptions": {
            "days": "Kai liko ne daugiau nei tiek dienų (14 = dvi savaitės ar mažiau).",
            "percent": "Kai serverio disko užimtumas viršija šią reikšmę.",
            "duration": "Kiek trunka priežiūros langas, minutėmis. Tuo metu įspėjimai sulaikomi.",
            "for": "Suveikti tik tada, kai būsena truko bent tiek.",
        },
    },
    "exceptions": {
        "automation_device_missing": {
            "message": "WatchFor įrenginio {device_id} nebėra arba jis dar neįkeltas."
        },
        "automation_entity_missing": {
            "message": "WatchFor įrenginys {device_id} neturi įjungto {key} objekto; įjunkite jį įrenginio objektų sąraše."
        },
        "admin_required": {
            "message": "WatchFor monitorius keisti gali tik Home Assistant administratorius."
        },
        "auth_failed": {
            "message": "WatchFor atmetė raktą arba baigėsi prisijungimo galiojimas."
        },
        "organization_gone": {
            "message": "Jūsų WatchFor paskyra nebeturi prieigos prie šios organizacijos."
        },
        "rate_limited": {
            "message": "WatchFor paprašė Home Assistant sulėtinti užklausas; bandysime vėliau."
        },
        "update_failed": {"message": "Nepavyko nuskaityti WatchFor: {error}"},
        "cannot_connect": {"message": "Nepavyksta pasiekti WatchFor: {error}"},
        "action_failed": {"message": "WatchFor nepavyko to atlikti: {error}"},
        "forbidden": {
            "message": "WatchFor neleidžia (raktui reikia rašymo prieigos arba pasiekta plano riba): {error}"
        },
        "conflict": {"message": "Dabar to padaryti negalima: {error}"},
        "entry_not_found": {
            "message": "Ši WatchFor organizacija Home Assistant nenustatyta."
        },
        "entry_not_loaded": {"message": "WatchFor šiuo metu neprijungtas."},
        "entry_ambiguous": {
            "message": "Prijungta daugiau nei viena WatchFor organizacija; pasirinkite vieną."
        },
        "not_a_monitor": {
            "message": "Prietaisas {device_id} nėra WatchFor monitorius."
        },
        "monitor_required": {
            "message": "Pasirinkite monitorių (prietaisą) arba nurodykite monitoriaus ID."
        },
        "incident_required": {
            "message": "Nurodykite incidento ID arba pasirinkite monitorių, kurio incidentą turite omenyje."
        },
        "no_open_incident": {"message": "Šis monitorius neturi atviro incidento."},
    },
    "issues": {
        "too_many_monitors": {
            "title": "Rodoma {limit} iš {total} WatchFor monitorių",
            "description": "Organizacijoje {organization} yra monitorių: {total}; Home Assistant rodo pirmus {limit}, kad veiktų sparčiau. Pasirinkite mažiau per WatchFor → Konfigūruoti → Home Assistant rodomi monitoriai (pvz., tik monitorius su žyma home-assistant).",
        },
        "plan_limit": {
            "title": "WatchFor planas pilnas",
            "description": "WatchFor nepavyko sukurti monitoriaus organizacijai {organization}: {error}\n\nPašalinkite kurią nors patikrą per „Konfigūruoti“ arba pakeiskite WatchFor planą; Home Assistant bandys vėl po paleidimo iš naujo.",
        },
        "watch_entities_missing": {
            "title": "„{watch}“ stebi nebeesančius objektus",
            "description": "Patikra „{watch}“ nurodo {count} objektus, kurių Home Assistant nebeturi: {entities}. Jie buvo pašalinti arba pervadinti, todėl jų niekas netikrina. Patikra toliau vertina likusius objektus; jei neliko nė vieno, ji praneša WatchFor apie problemą.\n\nAtidarykite *Nustatymai › Įrenginiai ir paslaugos › WatchFor › Konfigūruoti › Keisti ar šalinti patikras* ir pasirinkite objektus iš naujo.",
        },
        "heartbeat_failed": {
            "title": "Nepavyko sukurti WatchFor monitoriaus",
            "description": "Monitoriaus kūrimas organizacijai {organization} nepavyko: {error}\n\nĮkelkite integraciją iš naujo ir bandykite dar kartą.",
        },
        "heartbeat_missing": {
            "title": "Patikros „{watch}“ WatchFor monitorius ištrintas",
            "fix_flow": {
                "step": {
                    "confirm": {
                        "title": "Sukurti iš naujo?",
                        "description": "WatchFor monitoriaus, susieto su patikra „{watch}“, nebėra, todėl ši patikra negali įspėti. Sukurti naują?",
                    }
                },
                "abort": {
                    "failed": "Nepavyko sukurti: {error}",
                    "reports_through_home": "Nieko daryti nereikia: „{watch}“ dabar praneša per namus WatchFor, todėl senojo monitoriaus nebereikia.",
                },
            },
        },
        "entry_down": {
            "title": "{name} nepasileidžia: {devices} negali pranešti",
            "fix_flow": {
                "step": {
                    "init": {
                        "title": "{name} nepasileidžia",
                        "description": "{name} nepasileidžia {since}, todėl {counted}. Jei šį įrenginį pašalinote, ištrinkite jo įrašą skiltyje **Nustatymai › Įrenginiai ir paslaugos** ([atidaryti {integration}]({entry_url})) ir įspėjimas užsidarys. Jei jis turėtų veikti, patikrinkite, ar jis maitinamas ir prisijungęs prie tinklo.\n\nArba nebestebėkite jo čia: praleidžiami tik jo įrenginiai (atšaukti galite skiltyje „Konfigūruoti“ › „Išplėstiniai nustatymai“ › „Ignoruoti šiuos prietaisus“).",
                        "menu_options": {
                            "stop_watching": "Nebestebėti {name}",
                        },
                    }
                },
                "abort": {"failed": "Nepavyko pakeisti: {error}"},
            },
        },
        "matter_down": {
            "title": "{name} neveikia: {devices} negali pranešti",
            "fix_flow": {
                "step": {
                    "init": {
                        "title": "{name} neveikia",
                        "description": "{name} nepasiekia Matter Server {since}, todėl {counted}. Patikrinkite, ar veikia Matter Server programa (Nustatymai › Programėlės) arba jūsų Matter serveris. Kai veiks, Home Assistant prisijungs pats per 10 minučių; norėdami iš karto, iš naujo įkelkite {name} skiltyje **Nustatymai › Įrenginiai ir paslaugos** ([atidaryti]({entry_url})).\n\nArba nebestebėkite jo įrenginių čia (atšaukti galite skiltyje „Konfigūruoti“).",
                        "menu_options": {
                            "stop_watching": "Nebestebėti {name} įrenginių",
                        },
                    }
                },
                "abort": {"failed": "Nepavyko pakeisti: {error}"},
            },
        },
        "zwave_down": {
            "title": "{name} neveikia: {devices} negali pranešti",
            "fix_flow": {
                "step": {
                    "init": {
                        "title": "{name} neveikia",
                        "description": "{name} nepasiekia Z-Wave JS {since}, todėl {counted}. Patikrinkite, ar veikia Z-Wave JS programa (Nustatymai › Programėlės) arba jūsų Z-Wave JS serveris ir ar prijungtas Z-Wave adapteris. Kai veiks, Home Assistant prisijungs pats per 10 minučių; norėdami iš karto, iš naujo įkelkite {name} skiltyje **Nustatymai › Įrenginiai ir paslaugos** ([atidaryti]({entry_url})).\n\nArba nebestebėkite jo įrenginių čia (atšaukti galite skiltyje „Konfigūruoti“).",
                        "menu_options": {
                            "stop_watching": "Nebestebėti {name} įrenginių",
                        },
                    }
                },
                "abort": {"failed": "Nepavyko pakeisti: {error}"},
            },
        },
        "integration_down": {
            "title": "{name} neveikia: {devices} negali pranešti",
            "fix_flow": {
                "step": {
                    "init": {
                        "title": "{name} neveikia",
                        "description": "{name} nepavyksta paleisti {since}, todėl {counted}. {moved} (pavyzdžiui, Zigbee2MQTT), išjunkite arba ištrinkite {name} skiltyje **Nustatymai › Įrenginiai ir paslaugos** ([atidaryti]({entry_url})) ir įspėjimas užsidarys. Jei {name} turėtų veikti, peržiūrėkite jo žurnalus.\n\nArba nebestebėkite jo įrenginių čia (atšaukti galite skiltyje „Konfigūruoti“).",
                        "menu_options": {
                            "stop_watching": "Nebestebėti {name} įrenginių",
                        },
                    }
                },
                "abort": {"failed": "Nepavyko pakeisti: {error}"},
            },
        },
        "abandoned_integration": {
            "title": "Jei nebenaudojate integracijos {name}, nebestebėkite jos",
            "fix_flow": {
                "step": {
                    "init": {
                        "title": "Jei nebenaudojate integracijos {name}…",
                        "description": "Neprisijungę {name} prietaisai: {count}. Ryšio su jais nėra jau ilgiau nei 6 valandas{since}. Jei integracijos {name} nebenaudojate (pvz., perėjote nuo ZHA prie Zigbee2MQTT), WatchFor gali nebestebėti šios integracijos. Jei tai laikinas sutrikimas, stebėkite toliau.\n\nŠis pranešimas išnyks ir tada, jei {name} integraciją pašalinsite ar išjungsite Home Assistant nustatymuose ([atidaryti](/config/integrations/integration/{domain})). WatchFor niekada nešalina ir neišjungia kitų integracijų.",
                        "menu_options": {
                            "stop_watching": "Nebestebėti integracijos {name} (prietaisų ir baterijų)",
                            "keep_watching": "Toliau stebėti integraciją {name} (daugiau neklausti)",
                        },
                    }
                },
                "abort": {"failed": "Nepavyko pakeisti: {error}"},
            },
        },
    },
    "services": {
        "acknowledge_incident": {
            "name": "Perimti incidentą",
            "description": "Perima atvirą WatchFor incidentą, kad eskalavimas sustotų.",
            "fields": {
                "incident_id": incident_field,
                "device_id": device_field,
                **entry_fields,
            },
        },
        "resolve_incident": {
            "name": "Išspręsti incidentą",
            "description": "Pažymi WatchFor incidentą išspręstu.",
            "fields": {
                "incident_id": incident_field,
                "device_id": device_field,
                **entry_fields,
            },
        },
        "pause_monitor": {
            "name": "Pristabdyti monitorių",
            "description": "Pristabdo WatchFor monitorių (uždaro atvirus incidentus).",
            "fields": {
                "device_id": device_field,
                "monitor_id": monitor_id_field,
                **entry_fields,
            },
        },
        "resume_monitor": {
            "name": "Vėl paleisti monitorių",
            "description": "Vėl paleidžia pristabdytą WatchFor monitorių ir iškart atlieka patikrą.",
            "fields": {
                "device_id": device_field,
                "monitor_id": monitor_id_field,
                **entry_fields,
            },
        },
        "check_now": {
            "name": "Tikrinti dabar",
            "description": "Iškart atlieka vieną WatchFor monitoriaus patikrą.",
            "fields": {
                "device_id": device_field,
                "monitor_id": monitor_id_field,
                **entry_fields,
            },
        },
        "start_maintenance": {
            "name": "Pradėti priežiūrą",
            "description": "Kuriam laikui nutildo WatchFor įspėjimus, pvz., kol tvarkote tinklą.",
            "fields": {
                "duration": {"name": "Trukmė", "description": "Minutės (5–43200)."},
                "name": {"name": "Pavadinimas", "description": "Rodomas WatchFor."},
                "device_id": {
                    "name": "Monitoriai",
                    "description": "Palikite tuščią – bus taikoma visiems Home Assistant rodomiems monitoriams.",
                },
                **entry_fields,
            },
        },
        "complete_maintenance": {
            "name": "Baigti priežiūrą",
            "description": "Dabar pat baigia iš Home Assistant pradėtą priežiūrą.",
            "fields": {
                "window_id": {
                    "name": "Priežiūros lango ID",
                    "description": "Palikite tuščią – bus baigtos visos iš šio Home Assistant pradėtos priežiūros.",
                },
                **entry_fields,
            },
        },
    },
}


def _check(en: object, lt: object, path: str = "") -> list[str]:
    missing: list[str] = []
    if isinstance(en, dict):
        if not isinstance(lt, dict):
            return [path]
        for key, value in en.items():
            if key not in lt:
                missing.append(f"{path}/{key}")
            else:
                missing += _check(value, lt[key], f"{path}/{key}")
        for key in lt:
            if key not in en:
                missing.append(f"EXTRA {path}/{key}")
    return missing


# ---------------------------------------------------------------- 0.5.0
# Sensors gone from Home Assistant; the Zigbee2MQTT Availability tip.
sensor_steps = {
    "sensor": {
        "title": "„{name}“ nebėra Home Assistant",
        "description": "Patikra „{watch}“ stebėjo **{name}** (`{entity_id}`). Jutiklis buvo ištrintas, pervadintas arba iš naujo susietas, todėl WatchFor jo nebetikrina.\n\nKą turėtų daryti patikra?",
        "menu_options": {
            "use_suggestion": "Vietoj jo naudoti {suggestion}",
            "replace": "Pakeisti kitu jutikliu…",
            "remove": "Pašalinti jį iš šios patikros",
            "wait": "Laukti jutiklio",
        },
        "menu_option_descriptions": {
            "use_suggestion": "{suggestion_id} atrodo kaip tas pats jutiklis, iš naujo susietas arba neseniai pridėtas.",
            "replace": "Pasirinkite jutiklį, kuris užims jo vietą.",
            "remove": "Patikra toliau tikrins kitus savo jutiklius. Jei neliks nė vieno, ji lauks naujo.",
            "wait": "Patikra tylės, kol bus pasirinktas naujas jutiklis arba sugrįš tas pats. Jos WatchFor monitorius pristabdomas, istorija išsaugoma.",
        },
    },
    "replace": {
        "title": "Pakeisti „{name}“",
        "description": "Pasirinkite jutiklį, kurį patikra „{watch}“ stebės vietoj {name}. Siūlomi tos pačios rūšies jutikliai; tinkamiausias jau parinktas.",
        "data": {"replacement": "Naujas jutiklis"},
    },
}
sensor_aborts = {
    "nothing_gone": "Nėra ką taisyti: jutikliai sugrįžo arba patikra pasikeitė.",
    "failed": "Nepavyko pakeisti patikros: {error}",
}
z2m_flow = {
    "step": {
        "init": {
            "title": "Įjungti Zigbee2MQTT funkciją „Availability“?",
            "description": "Zigbee2MQTT nepraneša, kai jutiklis su baterija nutyla, todėl išsikrovęs nuotėkio jutiklis vis tiek atrodytų tvarkingas. Nuo to priklauso jūsų jutiklių: {count}.\n\nĮjungti „Availability“?",
            "menu_options": {
                "turn_on": "Įjungti",
                "in_z2m": "Padarysiu tai Zigbee2MQTT",
                "not_now": "Ne dabar",
            },
        },
        "turn_on": {
            "title": "Įjungti „Availability“",
            "description": "WatchFor paprašys Zigbee2MQTT įjungti „Availability“. Tada nebepranešantis prietaisas bus rodomas kaip nepasiekiamas, ir jūsų patikros tai pastebės.\n\n- Retai prisijungiantys prietaisai su baterijomis gali būti rodomi kaip atsijungę maždaug po {hours} val. Šį laiką galite pakeisti Zigbee2MQTT (Settings › Availability).\n- Kad tai įsigaliotų, Zigbee2MQTT reikia paleisti iš naujo.",
        },
        "restart": {
            "title": "Paleisti Zigbee2MQTT iš naujo?",
            "description": "Kad „Availability“ įsigaliotų, Zigbee2MQTT reikia paleisti iš naujo (apie 30 s be Zigbee). WatchFor tai laiko planiniu darbu: jokių įspėjimų, jokių garsinių pranešimų.",
            "menu_options": {
                "restart_now": "Paleisti iš naujo dabar",
                "later": "Vėliau",
            },
        },
    },
    "abort": {
        "z2m_unknown": "Zigbee2MQTT šiuo metu nepasiekiamas iš Home Assistant. Bandykite dar kartą, kai jis veiks.",
        "z2m_failed": "Zigbee2MQTT to nepriėmė: {error}",
        "z2m_restart_later": "„Availability“ įjungta ir įsigalios, kai Zigbee2MQTT bus paleistas iš naujo.",
        "z2m_in_z2m": "Atidarykite Zigbee2MQTT ([{url}]({url})) › Settings › Availability ir įjunkite. Šis pranešimas dings, kai tai bus įjungta.",
        "z2m_in_z2m_no_link": "Atidarykite Zigbee2MQTT › Settings › Availability ir įjunkite. Šis pranešimas dings, kai tai bus įjungta.",
        "z2m_not_now": "Gerai, ne dabar. WatchFor apie tai daugiau neprimins.",
    },
}

S["options"]["step"]["init"]["menu_options"]["gone"] = "Kai dingsta jutikliai"
S["options"]["step"]["init"]["menu_option_descriptions"]["gone"] = (
    "Ką daro patikra, kai jutiklis ištrinamas, pervadinamas ar iš naujo susiejamas."
)
S["options"]["step"]["gone"] = {
    "title": "Kai dingsta jutikliai",
    "description": "Jutiklis gali dingti iš Home Assistant: pašalinus prietaisą, pakeitus integraciją (ZHA → Zigbee2MQTT), pervadinus subjektą. Pervadintą jutiklį patikra seka savaime; kitais atvejais pasirinkite čia.\n\nIncidentas veikia kaip užduotis: jis lieka atviras, kol pakeisite jutiklį, pašalinsite jį iš patikros arba leisite patikrai laukti jutiklio. Jei incidentą išspręsite WatchFor, tai prilygsta pasirinkimui „Laukti jutiklio“: patikra tada tyliai laukia, o jos WatchFor monitorius pristabdytas. Pasirinkus „Tik Home Assistant pranešimas“, patikra iš karto laukia jutiklio, o skiltyje „Remontai“ jūsų paklausiama, ką daryti.",
    "data": {
        "gone_all": "Dingo visi patikros jutikliai",
        "gone_some": "Dingo dalis patikros jutiklių",
        "gone_new_sensor": "Laukianti patikra vėl randa tą patį jutiklį",
    },
    "data_description": {
        "gone_all": "Kol nieko nepadarysite, patikra nieko nesaugo. Perspėjimo lygio incidentas matomas WatchFor ir neįskaičiuojamas į pasiekiamumą; apie pašalintą jutiklį garsiakalbiu niekada nepranešama.",
        "gone_some": "Patikra toliau tikrina kitus.",
        "gone_new_sensor": "Tas pats prietaisas susietas iš naujo (tas pats Zigbee ar tinklo adresas).",
    },
}
S["options"]["step"]["watch_details"]["data"]["gone_action"] = (
    "Jei dingo visi šios patikros jutikliai"
)
S["options"]["step"]["watch_details"]["data_description"]["gone_action"] = (
    "Pavyzdžiui, „Kritinis incidentas“, jei tai vienintelis dūmų detektorius."
)
S["options"]["step"].update(sensor_steps)
S["options"]["abort"].update(sensor_aborts)
S["selector"]["watch_action"]["options"]["fix_sensors"] = (
    "Sutvarkyti dingusius jutiklius"
)
S["selector"]["gone_all"] = {
    "options": {
        "critical": "Kritinis incidentas",
        "warning": "Perspėjimo lygio incidentas",
        "notify": "Tik Home Assistant pranešimas",
    }
}
S["selector"]["gone_some"] = {
    "options": {
        "notice": "Pranešimas patikroje ir skiltyje „Remontai“",
        "warning": "Perspėjimo lygio incidentas",
    }
}
S["selector"]["gone_new_sensor"] = {
    "options": {"ask": "Klausti manęs", "auto": "Naudoti automatiškai"}
}
S["selector"]["gone_action"] = {
    "options": {
        "default": "Kaip nustatyta skiltyje „Kai dingsta jutikliai“",
        "critical": "Kritinis incidentas",
        "warning": "Perspėjimo lygio incidentas",
        "notify": "Tik Home Assistant pranešimas",
    }
}
S["issues"]["heartbeat_missing"]["fix_flow"]["step"]["init"] = {
    "title": "Patikros „{watch}“ WatchFor monitorius ištrintas",
    "description": "WatchFor monitoriaus, susieto su patikra „{watch}“, nebėra, todėl ši patikra negali įspėti.",
    "menu_options": {
        "confirm": "Sukurti monitorių iš naujo",
        "remove_watch": "Pašalinti patikrą",
    },
}
S["issues"]["watch_sensors_gone"] = {
    "title": "{watch}: „{entities}“ nebėra Home Assistant",
    "fix_flow": {"step": dict(sensor_steps), "abort": dict(sensor_aborts)},
}
S["issues"]["watch_sensors_gone_many"] = {
    "title": "{watch}: Home Assistant nebėra kelių jutiklių ({count})",
    "fix_flow": {"step": dict(sensor_steps), "abort": dict(sensor_aborts)},
}
S["issues"]["watch_waiting"] = {
    "title": "{watch} laukia jutiklio",
    "fix_flow": {
        "step": {
            "init": {
                "title": "{watch} laukia jutiklio",
                "description": "Visi patikros „{watch}“ jutikliai dingo iš Home Assistant, todėl ji laukia jutiklio: niekas netikrinama, jos WatchFor monitorius pristabdytas, istorija išsaugota.",
                "menu_options": {
                    "pick": "Pasirinkti jutiklį…",
                    "keep_waiting": "Toliau laukti (be priminimų)",
                    "remove_delete": S["selector"]["watch_action"]["options"][
                        "remove_delete"
                    ],
                    "remove_pause": S["selector"]["watch_action"]["options"][
                        "remove_pause"
                    ],
                },
                "menu_option_descriptions": {
                    "pick": "Nuo šiol patikra tikrins jį; jos WatchFor monitorius vėl veiks.",
                    "keep_waiting": "Jei naują jutiklį susiesite vėliau.",
                },
            },
            "pick": {
                "title": "Pasirinkti jutiklį patikrai {watch}",
                "description": "Siūlomi tos pačios rūšies jutikliai.",
                "data": {"replacement": "Jutiklis"},
            },
        },
        "abort": dict(sensor_aborts),
    },
}
S["issues"]["sensors_moved"] = {
    "title": "Dingo {from} jutiklių: {count}. Perkėlėte į {to}?",
    "fix_flow": {
        "step": {
            "init": {
                "title": "Dingo {from} jutiklių: {count}",
                "description": "Atrodo, perkėlėte juos į {to}. Tą patį prietaisą WatchFor rado {matched} iš jų:\n\n{rows}\n\nNaudokite atitikmenis, peržiūrėkite juos po vieną arba leiskite patikroms laukti jutiklių.",
                "menu_options": {
                    "use_matches": "Naudoti atitikmenis (kiti lauks)",
                    "one_by_one": "Po vieną…",
                    "wait_all": "Laukti jutiklių",
                },
            },
            **sensor_steps,
        },
        "abort": dict(sensor_aborts),
    },
}
S["issues"]["new_sensor"] = {
    "title": "„{watch}“ gali naudoti {new} vietoj {old}",
    "fix_flow": {
        "step": {
            "init": {
                "title": "Naudoti naują jutiklį?",
                "description": "`{entity_id}` atrodo kaip tas pats prietaisas, kurio laukia patikra. Naudoti jį? Patikra pradės jį tikrinti, o jos WatchFor monitorius vėl veiks.",
            }
        },
        "abort": dict(sensor_aborts),
    },
}
S["issues"]["sensor_back"] = {
    "title": "„{watch}“: {old} vėl yra Home Assistant",
    "fix_flow": {
        "step": {
            "init": {
                "title": "Vėl tikrinti {old}?",
                "description": "`{entity_id}` yra būtent tas jutiklis, kurio laukia patikra, ir jis vėl yra Home Assistant. Vėl jį tikrinti? Patikra pradės jį tikrinti, o jos WatchFor monitorius vėl veiks.",
            }
        },
        "abort": dict(sensor_aborts),
    },
}
S["issues"]["z2m_availability"] = {
    "title": "Zigbee2MQTT nepraneša, kai jutiklis su baterija nutyla",
    "fix_flow": z2m_flow,
}
S["issues"]["z2m_restart"] = {
    "title": "Kad „Availability“ įsigaliotų, Zigbee2MQTT reikia paleisti iš naujo",
    "fix_flow": z2m_flow,
}


# ---- 0.6.0: one home, one channel (onboarding, battery levels, homes) ----
S["config"]["step"]["watched"] = {
    "title": "Beveik baigta",
    "description": "{headline} Kas stebima:\n{watched}\n\n{recipient}\n\n{result}\n\nVisa, kas žemiau, neprivaloma; vėliau tai galite pakeisti WatchFor.",
    "menu_options": {
        "test_alert": "Atsiųsti bandomąjį įspėjimą",
        "telegram": "Gauti įspėjimus per Telegram",
        "app": "Gauti įspėjimus WatchFor programėlėje",
        "email": "Gauti įspėjimus el. paštu",
        "finish": "Baigti sąranką",
    },
    "menu_option_descriptions": {
        "test_alert": "Išsiunčiamas dabar, lygiai taip pat kaip tikras įspėjimas.",
        "telegram": "Atveria WatchFor botą: paspauskite „Start“ ir grįžkite.",
        "app": "Įspėjimai tiesiai į telefoną.",
        "email": "Jūsų WatchFor paskyros el. pašto adresu.",
        "finish": "Namai WatchFor atsiras per kelias sekundes.",
    },
}
S["config"]["step"]["app"] = {
    "title": "WatchFor programėlė",
    "description": "1. Įdiekite programėlę: [Google Play]({play_url}){qr}\n\nPrisijunkite su savo WatchFor paskyra, ir šių namų įspėjimai ateis kaip pranešimai telefone. Paspauskite **Pateikti**, kad grįžtumėte.",
}
S["config"]["progress"]["telegram"] = (
    "Telefone ar kompiuteryje atverkite [WatchFor botą Telegram]({link}) ir paspauskite **Start**. Kai Telegram bus prijungtas, šis langas pats pereis toliau (iki 5 minučių)."
)
S["config"]["create_entry"]["created_home_more"] = (
    "WatchFor dabar stebi **{home}** kaip vienus namus: vienas ryšys ir viena ataskaita apie visus stebėjimus. [Atverti namus WatchFor]({home_url}).\n\nTaip pat sukurta:\n{created}\n\nĮspėjimus siunčia pats WatchFor, todėl jie ateina ir tada, kai namuose dingsta elektra ar internetas. [Kas išsiunčiama iš namų]({privacy_url}).\n\nJei Home Assistant dabar paprašys pavadinti prietaisus ir parinkti zonas, galite tiesiog paspausti **Praleisti ir baigti**."
)
S["config"]["create_entry"]["created_home"] = (
    "WatchFor dabar stebi **{home}** kaip vienus namus: vienas ryšys ir viena ataskaita apie visus stebėjimus. [Atverti namus WatchFor]({home_url}).\n\nĮspėjimus siunčia pats WatchFor, todėl jie ateina ir tada, kai namuose dingsta elektra ar internetas. [Kas išsiunčiama iš namų]({privacy_url}).\n\nJei Home Assistant dabar paprašys pavadinti prietaisus ir parinkti zonas, galite tiesiog paspausti **Praleisti ir baigti**."
)
S["config"]["step"]["telegram"] = {"title": "Telegram prijungimas"}
S["options"]["step"]["advanced"]["data"]["battery_critical"] = "Kritinė baterijos riba"
S["options"]["step"]["advanced"]["data"]["battery_critical_safety"] = (
    "Kritinė riba saugumo jutikliams"
)
S["options"]["step"]["advanced"]["data_description"]["battery_threshold"] = (
    "Baterija, kurios įkrova tokia ar mažesnė, laikoma senkančia."
)
S["options"]["step"]["advanced"]["data_description"]["battery_critical"] = (
    "Baterija, kurios įkrova tokia ar mažesnė, yra kritinė: WatchFor praneša iškart. Negali būti didesnė už senkančios baterijos ribą."
)
S["options"]["step"]["advanced"]["data_description"]["battery_critical_safety"] = (
    "Tas pats nuotėkio, dūmų, dujų ir durų jutiklių baterijoms, kurias apima saugumo stebėjimas: jos įspėja anksčiau."
)
S["options"]["error"]["critical_above_low"] = (
    "Kritinė riba negali būti didesnė už senkančios baterijos ribą."
)
S["options"]["error"]["safety_below_critical"] = (
    "Saugumo jutiklių riba negali būti mažesnė už kritinę ribą."
)
S["options"]["step"]["advanced"]["description"] = "{home_note}"
S["options"]["step"]["gone"]["description"] += "\n\n{home_note}"
S["options"]["step"]["gone"]["data"]["new_safety_sensor"] = (
    "Suporuotas naujas nuotėkio, dūmų ar durų jutiklis"
)
S["options"]["step"]["gone"]["data_description"]["new_safety_sensor"] = (
    "Pačiam įtraukti jį į tos rūšies saugumo stebėjimą arba pirma paklausti per „Taisymai“."
)
S["selector"]["new_safety_sensor"] = {
    "options": {"auto": "Įtraukti automatiškai", "ask": "Pirma paklausti"}
}
S["config"]["step"]["privacy"] = {
    "title": "Jutiklių pavadinimai WatchFor?",
    "description": "WatchFor turi žinoti, kai kas nors negerai. Kaip vadinasi jūsų jutikliai, jam žinoti nebūtina. Pasirinkite, ką turi ataskaitos WatchFor ([kas išsiunčiama iš namų]({privacy_url})).\n\nPrivačiu režimu įspėjime parašyta „Vandens nuotėkis · 1 sensor reports a problem“, o kuris tai jutiklis, pamatote Home Assistant. Vėliau tai galite pakeisti: Konfigūruoti › Išplėstiniai nustatymai.",
    "menu_options": {
        "share_names": "Siųsti jutiklių pavadinimus (naudingesni įspėjimai)",
        "private_names": "Privatu: pavadinimai lieka Home Assistant",
    },
    "menu_option_descriptions": {
        "share_names": "Įspėjime nurodomas jutiklis, patalpa ir baterijos lygis: „Virtuvės nuotėkis: šlapia“.",
        "private_names": "Iš namų išeina tik problemos ir skaičiai. Jūsų pačių stebėjimai vadinami „Watch 1“, „Watch 2“ …",
    },
}
S["options"]["step"]["advanced"]["data"]["private_mode"] = (
    "Privatus režimas: pavadinimai lieka Home Assistant"
)
S["options"]["step"]["advanced"]["data_description"]["private_mode"] = (
    "Ataskaitose siunčiamos tik problemos ir skaičiai: jokių jutiklių, prietaisų ar patalpų pavadinimų, jokių subjektų ID, jokių baterijų procentų, o jūsų pačių stebėjimai vadinami „Watch 1“, „Watch 2“ … Tada įspėjime parašyta „Vandens nuotėkis · 1 sensor reports a problem“, o kuris tai jutiklis, pamatote Home Assistant."
)
S["issues"]["home_waiting_for_slot"] = {
    "title": "Jūsų WatchFor namai laukia laisvos vietos",
    "description": "Organizacijos {organization} WatchFor plane nėra laisvos vietos namams, todėl WatchFor kol kas nestebi šių namų kaip vienų namų. Stebėjimai, kurie jau turėjo savo WatchFor monitorių, iki tol jį ir pasilieka. Atlaisvinkite vietą arba pakeiskite planą; Home Assistant persijungs pats.",
}
S["issues"]["home_claim_blocked"] = {
    "title": "WatchFor kol kas negalėjo sujungti šių namų stebėjimų",
    "description": "{reason}\n\nWatchFor nieko nekeitė: kiekvienas stebėjimas pasilieka savo WatchFor monitorių ir įspėja kaip anksčiau. Peržiūrėkite savo namus WatchFor ({url}); Home Assistant bandys dar kartą po kelių valandų.",
}
S["issues"]["home_unmerged"] = {
    "title": "Šie namai WatchFor nebėra vieni namai",
    "fix_flow": {
        "step": {
            "init": {
                "title": "Vėl sujungti stebėjimus į vienus namus?",
                "description": "{organization} namų WatchFor nebėra: jie buvo vėl išskaidyti į atskirus monitorius arba ištrinti. Jei išskaidyti, kiekvienas stebėjimas vėl praneša savo WatchFor monitoriui. Jei ištrinti, iš išorės šių namų niekas nestebi, kol vėl nesugrupuosite stebėjimų. Pateikite, kad jie vėl taptų vienais namais, arba ignoruokite, kad viskas liktų kaip yra.",
            }
        },
        "abort": {"failed": "Nepavyko: {error}"},
    },
}
S["config"]["step"]["package"]["description"] = "\n".join(
    "{plan_line}" if "{free_slots}" in _line else _line
    for _line in S["config"]["step"]["package"]["description"].split("\n")
)
S["config"]["step"]["package"]["data_description"]["device_health"] = (
    "Įspėja, kai įrenginiai atsijungia (nepasiekiami 15 min.) arba baterija nukrenta iki 20 % ar žemiau."
)
S["config"]["step"]["package"]["data_description"]["suggestions"] = (
    "Paruoštos patikros rastiems jutikliams."
)
S["config"]["create_entry"]["created_waiting"] = (
    "Visi jūsų plano namai jau užimti, todėl kol kas kiekviena patikra turi savo WatchFor monitorių, kaip anksčiau:\n{created}\n\nKai tik atsilaisvins vieta namams (pašalinkite vienus WatchFor › Namai arba pereikite į didesnį planą), jie patys taps vienais namais. Iki tol tai primins pastaba Nustatymai › Taisymai. [Kas išeina iš jūsų namų]({privacy_url}).\n\nJei Home Assistant dabar paprašys pavadinti įrenginius ir parinkti sritis, galite tiesiog spausti **Praleisti ir baigti**."
)
S["config"]["create_entry"]["created_home_paused"] = (
    "**{home}** yra WatchFor, bet namai ten **pristabdyti**: įspėjimai nesiunčiami, kol jų neatnaujinsite ([atverti namus]({home_url})). Iki tol tai primins Nustatymai › Taisymai.\n\n[Kas išeina iš jūsų namų]({privacy_url}).\n\nJei Home Assistant dabar paprašys pavadinti įrenginius ir parinkti sritis, galite tiesiog spausti **Praleisti ir baigti**."
)
S["config"]["error"]["homes_busy"] = (
    "WatchFor šiuo metu užimtas (per daug užklausų). Palaukite akimirką ir vėl spauskite Pateikti: niekas nebuvo sukurta du kartus."
)
S["issues"]["home_paused"] = {
    "title": "Jūsų WatchFor namai pristabdyti",
    "description": "{organization} namai WatchFor pristabdyti, todėl apie juos neįspėjama net tada, kai Home Assistant atsijungia. Home Assistant ir toliau siunčia ataskaitas. Atnaujinkite juos WatchFor ([atverti namus]({url})); istorija ir nustatymai išlieka.",
}
S["issues"]["home_too_many_checks"] = {
    "title": "Daugiau nei 64 patikros vieniems namams",
    "description": "WatchFor namai praneša daugiausia apie {limit} patikras, o šie turi {count}. Pirmosios {limit} patenka į namų ataskaitą; kitos {left} išlaiko savo WatchFor monitorių, jei jį turėjo, o kitaip iš išorės nestebimos. Pašalinkite kelias patikras per Konfigūruoti, kad viskas tilptų į namus.",
}
S["issues"]["new_safety_sensor"] = {
    "title": "Naujas jutiklis {sensor}: stebėti jį „{watch}“?",
    "fix_flow": {
        "step": {
            "init": {
                "title": "Stebėti {sensor}?",
                "description": "`{entity_id}` ką tik suporuotas ir panašus į saugumo stebėjimo „{watch}“ jutiklius. Pateikite, kad įtrauktumėte jį į šį stebėjimą, arba nekreipkite dėmesio, jei jo nereikia.",
            }
        },
        "abort": {
            "failed": "Nepavyko: {error}",
            "nothing_new": "Šio jutiklio ar stebėjimo nebėra.",
        },
    },
}

# 0.6.7: Repairs notes when WatchFor's answer or address can't be used.
S["issues"]["metrics_unavailable"] = {
    "title": "Nepavyksta nuskaityti WatchFor veikimo skaičių",
    "description": (
        "Home Assistant nepavyko nuskaityti iš WatchFor {organization} veikimo, atsako laiko ir galiojimo pabaigos skaičių: {error}\n\nVisa kita veikia toliau, o šie skaičiai lieka tokie, kokie buvo nuskaityti paskutinį kartą. Home Assistant bando iš naujo kas 5 minutes; šis pranešimas dings, kai pavyks."
    ),
}
S["issues"]["ping_refused"] = {
    "title": "Home Assistant nebesiunčia gyvybės signalo į WatchFor",
    "description": (
        "WatchFor davė {organization} gyvybės signalo adresą, kuris nėra WatchFor serveryje, su kuriuo nustatyta ši integracija ({server}), todėl Home Assistant ten nieko nesiuntė. Kol tai nesutvarkyta, WatchFor negauna iš šių namų nei gyvybės signalo, nei ataskaitos ir gali įspėti, kad jie neprisijungę.\n\nJei {server} yra teisingas serveris, pašalinkite WatchFor integraciją ir pridėkite ją iš naujo, kad WatchFor duotų naują adresą. Šis pranešimas dings, kai tik išeis gyvybės signalas."
    ),
}
S["issues"]["screenshot_refused"] = {
    "title": "Ekrano nuotrauka iš WatchFor neįkelta",
    "description": (
        "WatchFor davė Home Assistant {monitor} ekrano nuotraukos nuorodą, kuri nėra WatchFor saugykloje ({host}), todėl Home Assistant jos neatvėrė ir toliau rodo paskutinę nuotrauką. Šis pranešimas dings, kai įsikels nauja ekrano nuotrauka."
    ),
}
# 0.7: the sensors of the machine Home Assistant runs on.
S["entity"]["sensor"].update(
    {
        "host_cpu": {"name": "Procesorius"},
        "host_memory": {"name": "Atmintis"},
        "host_disk": {"name": "Diskas"},
        "host_disk_free": {"name": "Laisva vieta diske"},
        "host_database": {"name": "Duomenų bazės dydis"},
    }
)

# 0.7.0: one mode. Home Assistant connects to WatchFor only as a home: no
# monitor per watch, no claim, nothing deleted or re-created per watch.
S["config"]["step"]["api_key"]["description"] = (
    "Sukurkite raktą WatchFor: [Settings → API keys]({keys_url}). {scopes}\n\nNeturite WatchFor paskyros? [Susikurkite nemokamą]({signup_url})."
)
S["config"]["step"]["access"] = {
    "title": "Ką Home Assistant gali keisti WatchFor?",
    "description": "Tai galėsite pakeisti vėliau per Konfigūruoti (prisijungsite iš naujo).",
    "menu_options": {
        "access_write": "Skaityti + rašyti (rekomenduojama)",
        "access_home_only": "Skaityti + tik šie namai",
        "access_read": "Tik skaityti",
    },
    "menu_option_descriptions": {
        "access_write": "Šie namai, jūsų monitoriai, incidentai ir priežiūra: incidentus perimkite ir monitorius pristabdykite iš Home Assistant.",
        "access_home_only": "Mažiausiai teisių: Home Assistant keičia tik šiuos namus. Incidentus perimkite ir monitorius pristabdykite WatchFor.",
        "access_read": "Jūsų monitoriai Home Assistant, bet be namų WatchFor: iš išorės šių namų niekas nestebi.",
    },
}
S["config"]["error"].pop("plan_limit")
for _key in ("created", "created_partial", "created_waiting"):
    S["config"]["create_entry"].pop(_key)
S["config"]["create_entry"]["created_no_home"] = (
    "Funkcija WatchFor Homes jūsų organizacijai dar neprieinama, todėl WatchFor kol kas nestebi šių namų iš išorės. Jūsų patikros tikrinamos Home Assistant, o pastaba Nustatymai › Taisymai praneš, kai tai pasikeis; Home Assistant kartą per dieną paklausia WatchFor.\n\nDar sukurta:\n{created}\n\n[Atverti WatchFor]({dashboard_url}). [Kas išsiunčiama iš namų]({privacy_url}).\n\nJei Home Assistant dabar paprašys pavadinti prietaisus ir parinkti zonas, galite tiesiog paspausti **Praleisti ir baigti**."
)
S["config"]["create_entry"]["created_read_only"] = (
    "Jūsų WatchFor monitoriai dabar yra Home Assistant. Su tik skaitymo ryšiu WatchFor šių namų iš išorės nestebi.\n\n[Atverti WatchFor]({dashboard_url}). [Kas išsiunčiama iš namų]({privacy_url}).\n\nJei Home Assistant dabar paprašys pavadinti prietaisus ir parinkti zonas, galite tiesiog paspausti **Praleisti ir baigti**."
)
S["config"]["step"]["reauth_confirm"]["description"] = (
    "Baigėsi organizacijos {organization} prisijungimo prie WatchFor galiojimas. Prisijunkite iš naujo, kad monitoriai Home Assistant būtų atnaujinami. (Home Assistant tuo metu ir toliau siuntė ataskaitas WatchFor.)"
)
S["options"]["step"]["watch_confirm"]["description"] = (
    "**{preview}**\n\nŠiuo metu tikrinama: {count}. Išsaugojus ji bus įtraukta į šių namų patikras WatchFor."
)
S["options"]["step"]["watch_confirm_private"]["description"] = (
    "**{preview}**\n\nŠiuo metu tikrinama: {count}. Išsaugojus ji bus įtraukta į šių namų patikras WatchFor.\n\n🔒 Ši patikra apima asmenį, telefoną ar vietos jutiklį. WatchFor sužino tik tai, kad taisyklė suveikė, – niekada, kur kas nors yra."
)
S["options"]["step"]["presets"]["data"].pop("remove_mode")
S["options"]["step"]["presets"]["data_description"].pop("remove_mode")
for _key in ("silence_minutes",):
    S["options"]["step"]["advanced"]["data"].pop(_key)
    S["options"]["step"]["advanced"]["data_description"].pop(_key)
S["options"]["step"]["advanced"]["data_description"]["extra_tags"] = (
    "Pridedama prie patikrų iš išorės, kurias sukuria šis Home Assistant, pvz., kelių namų grupavimui."
)
S["options"]["step"]["advanced"]["data_description"]["remove_mode"] = (
    "Kas nutinka šiems namams ir patikroms iš išorės WatchFor."
)
S["options"]["step"]["gone"]["description"] = (
    "Jutiklis gali dingti iš Home Assistant: pašalinus prietaisą, pakeitus integraciją (ZHA → Zigbee2MQTT), pervadinus subjektą. Pervadintą jutiklį patikra seka savaime; kitais atvejais pasirinkite čia.\n\nNamų ataskaita nurodo dingusius jutiklius, kol pakeisite jutiklį, pašalinsite jį iš patikros arba leisite patikrai laukti jutiklio (tada WatchFor ji pristabdoma, istorija išsaugoma). Pasirinkus „Tik Home Assistant pranešimas“, patikra iš karto laukia jutiklio, o skiltyje „Taisymai“ jūsų paklausiama, ką daryti.\n\n{home_note}"
)
S["options"]["step"]["init"]["menu_options"]["access"] = "Prieiga"
S["options"]["step"]["init"]["menu_option_descriptions"]["access"] = (
    "Ką Home Assistant gali keisti WatchFor: skaityti + rašyti, tik šie namai arba tik skaityti."
)
S["options"]["step"]["access"] = {
    "title": "Prieiga",
    "description": "Dabar: **{current}**. Norėdami pakeisti, prisijunkite prie WatchFor iš naujo ir pasirinkite prieigą ten. Pateikite, kad pradėtumėte.",
}
S["options"]["abort"]["reauth_started"] = (
    "Home Assistant prašo vėl prisijungti prie WatchFor: atverkite pranešimą Nustatymuose."
)
S["options"]["error"].pop("plan_limit")
S["options"]["error"].pop("forbidden")
S["options"]["error"].pop("cannot_connect")
S["selector"]["watch_action"]["options"] = {
    "edit": "Keisti",
    "fix_sensors": "Sutvarkyti dingusius jutiklius",
    "remove": "Pašalinti",
}
S["selector"]["remove_mode"]["options"] = {
    "delete": "Ištrinti namus ir jų sukurtas patikras",
    "pause": "Pristabdyti namus (išsaugoti istoriją)",
    "keep": "Palikti veikiančius",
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
    "Visi patikros „{watch}“ jutikliai dingo iš Home Assistant, todėl ji laukia jutiklio: niekas netikrinama, WatchFor ji pristabdyta, istorija išsaugota."
)
_waiting["menu_options"] = {
    "pick": "Pasirinkti jutiklį…",
    "keep_waiting": "Toliau laukti (be priminimų)",
    "remove": "Pašalinti patikrą",
}
_waiting["menu_option_descriptions"]["pick"] = (
    "Nuo šiol patikra tikrins jį; WatchFor ji vėl veiks."
)
S["issues"]["new_sensor"]["fix_flow"]["step"]["init"]["description"] = (
    "`{entity_id}` atrodo kaip tas pats prietaisas, kurio laukia patikra. Naudoti jį? Patikra pradės jį tikrinti, o WatchFor ji vėl veiks."
)
S["issues"]["sensor_back"]["fix_flow"]["step"]["init"]["description"] = (
    "`{entity_id}` yra būtent tas jutiklis, kurio laukia patikra, ir jis vėl yra Home Assistant. Vėl jį tikrinti? Patikra pradės jį tikrinti, o WatchFor ji vėl veiks."
)
S["issues"]["home_waiting_for_slot"] = {
    "title": "Jūsų WatchFor namai laukia laisvos vietos",
    "description": "Organizacijos {organization} WatchFor plane nėra laisvos vietos namams, todėl WatchFor kol kas šių namų nestebi. Atlaisvinkite vietą arba pakeiskite planą; namai pradės veikti patys.",
}
S["issues"]["home_unmerged"] = {
    "title": "Šie namai pašalinti iš WatchFor",
    "fix_flow": {
        "step": {
            "init": {
                "title": "Vėl pridėti šiuos namus prie WatchFor?",
                "description": "{organization} namai pašalinti iš WatchFor, todėl jų iš išorės niekas nestebi. Pateikite, kad pridėtumėte juos vėl, arba ignoruokite, kad liktų nepridėti.",
            }
        },
        "abort": {"failed": "Nepavyko: {error}"},
    },
}
S["issues"]["home_too_many_checks"] = {
    "title": "Patikros, nesiunčiamos WatchFor: {count}",
    "description": "WatchFor namai turi daugiausia {limit} patikrų. Šios patikros viršija ribą ir nesiunčiamos WatchFor, todėl jų iš išorės niekas nestebi: {watches}.\n\nPašalinkite arba sujunkite patikras per Konfigūruoti, kad jos būtų siunčiamos.",
}
S["issues"]["homes_unavailable"] = {
    "title": "Funkcija WatchFor Homes jūsų organizacijai dar neprieinama",
    "description": "Funkcija WatchFor Homes organizacijai {organization} dar neprieinama, todėl WatchFor šių namų iš išorės nestebi. Jūsų patikros vis tiek tikrinamos Home Assistant, o jūsų monitoriai veikia toliau.\n\nKol ji taps prieinama, naudokite WatchFor for Home Assistant 0.6.x. Home Assistant kartą per dieną vėl paklausia WatchFor; ši pastaba dings, kai namai bus sukurti.",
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
    "title": "Funkcija WatchFor Homes jūsų organizacijai dar neprieinama",
    "description": "Funkcija WatchFor Homes organizacijai {organization} dar neprieinama, todėl WatchFor apie šias patikras jūsų neįspės. Kol ji taps prieinama, likite su 0.6.x – 0.7.0 sustabdo senus monitorius kiekvienai patikrai, ir jie imtų įspėti.\n\nJūsų patikros vis tiek tikrinamos Home Assistant, o jūsų monitoriai veikia toliau. Home Assistant kartą per dieną vėl paklausia WatchFor; ši pastaba dings, kai namai bus sukurti.",
}
S["config"]["create_entry"]["created_no_home"] = (
    "Funkcija WatchFor Homes jūsų organizacijai dar neprieinama, todėl WatchFor apie šias patikras jūsų neįspės. Kol ji taps prieinama, likite su 0.6.x – 0.7.0 sustabdo senus monitorius kiekvienai patikrai, ir jie imtų įspėti. Kai tai pasikeis, pasakys pastaba skiltyje Nustatymai › Taisymai.\n\nDar sukurta:\n{created}\n\n[Atidaryti WatchFor]({dashboard_url}). [Kas iškeliauja iš jūsų namų]({privacy_url}).\n\nJei Home Assistant dabar paprašys pavadinti prietaisus ir parinkti sritis, galite tiesiog spausti **Praleisti ir baigti**."
)
S["issues"]["home_blocked"] = {
    "title": "Šis WatchFor ryšys negali pridėti šių namų",
    "fix_flow": {
        "step": {
            "init": {
                "title": "Prisijungti prie WatchFor iš naujo?",
                "description": "WatchFor atsisakė pridėti organizacijos {organization} namus: {reason}\n\nTaip būna, kai prisijungęs narys nėra savininkas ar administratorius, kai raktas tik skaitymui arba kai rakto „tik šie namai“ sukurtas kitam Home Assistant. Patvirtinkite ir prisijunkite iš naujo (arba įklijuokite naują raktą) kaip savininkas ar administratorius. Home Assistant taip pat kartą per dieną paklausia dar kartą.",
            }
        },
        "abort": {"failed": "Nepavyko: {error}"},
    },
}
S["config"]["error"]["home_refused"] = (
    "WatchFor atsisakė pridėti šiuos namus: šis prisijungimas ar raktas negali pridėti namų (narys, kuris nėra savininkas ar administratorius, raktas tik skaitymui arba „tik šie namai“ raktas, sukurtas kitam Home Assistant). Prisijunkite kaip savininkas ar administratorius arba naudokite naują raktą."
)

# 0.7.0 QA: Homes availability told before the questions (a new install never
# hears about 0.6.x), a refusal at setup with WatchFor's reason and two ways
# on, a reconnect from Repairs that says why (never "expired").
S["config"]["step"]["homes_unavailable"] = {
    "title": "Funkcija WatchFor Homes dar neprieinama",
    "description": "Funkcija WatchFor Homes organizacijai {organization} dar neprieinama – jūsų patikros veikia Home Assistant, bet WatchFor apie jas jūsų įspėti negali.\n\nSąranką galite baigti dabar: Home Assistant kartą per dieną paklausia WatchFor ir prideda šiuos namus, kai funkcija Homes taps prieinama.",
}
S["config"]["step"]["home_refused"] = {
    "title": "WatchFor negali pridėti šių namų",
    "description": "WatchFor atsisakė pridėti šiuos namus: {reason}\n\nTaip būna, kai prisijungęs narys nėra savininkas ar administratorius, kai raktas tik skaitymui arba kai „tik šie namai“ raktas sukurtas kitam Home Assistant.",
    "menu_options": {
        "refused_finish": "Baigti be namų (Nustatymai › Taisymai pasiūlys prisijungti iš naujo)",
        "refused_back": "Grįžti ir prisijungti kaip savininkas ar administratorius",
    },
}
S["config"]["step"]["reauth_home"] = {
    "title": "Prisijunkite iš naujo, kad WatchFor galėtų pridėti šiuos namus",
    "description": "WatchFor atsisakė pridėti organizacijos {organization} namus: {reason}\n\nPrisijunkite iš naujo kaip organizacijos savininkas ar administratorius arba įklijuokite skaitymo ir rašymo raktą. Tuo metu jūsų patikros Home Assistant veikia toliau.",
}
_tail = S["config"]["create_entry"]["created_no_home"].split("\n\n", 1)[1]
S["config"]["create_entry"]["created_no_home"] = (
    "Funkcija WatchFor Homes jūsų organizacijai dar neprieinama – jūsų patikros veikia Home Assistant, bet WatchFor apie jas jūsų įspėti negali. Home Assistant kartą per dieną paklausia WatchFor ir prideda šiuos namus, kai funkcija Homes taps prieinama; tuo metu tai primena pastaba skiltyje Nustatymai › Taisymai."
    + "\n\n"
    + _tail
)
S["config"]["create_entry"]["created_home_blocked"] = (
    "Šių namų WatchFor nėra: WatchFor atsisakė juos pridėti ({reason}). Jūsų patikros veikia Home Assistant, bet WatchFor apie jas jūsų įspėti negali. Skiltyje Nustatymai › Taisymai galėsite prisijungti iš naujo kaip savininkas ar administratorius; Home Assistant taip pat kartą per dieną paklausia dar kartą."
    + "\n\n"
    + _tail
)
S["config"]["error"].pop("home_refused")
S["issues"]["homes_unavailable_new"] = {
    "title": "Funkcija WatchFor Homes jūsų organizacijai dar neprieinama",
    "description": "Funkcija WatchFor Homes organizacijai {organization} dar neprieinama – jūsų patikros veikia Home Assistant, bet WatchFor apie jas jūsų įspėti negali.\n\nHome Assistant kartą per dieną vėl paklausia WatchFor; ši pastaba dings, kai namai bus sukurti.",
}
S["issues"]["home_blocked"]["fix_flow"]["abort"]["reconnect_started"] = (
    "Prisijunkite iš naujo, kad WatchFor galėtų pridėti šiuos namus: atidarykite [WatchFor skiltyje Nustatymai › Įrenginiai ir paslaugos]({url}) ir ten užbaikite prisijungimą. Ši pastaba dings, kai namai bus pridėti."
)

# QA batch 2: Repairs' own Ignore (in the note's menu) is named, never a
# button this dialog doesn't have.
S["issues"]["home_unmerged"]["fix_flow"]["step"]["init"]["description"] = (
    "Organizacijos {organization} namai pašalinti iš WatchFor, todėl jų niekas nestebi iš išorės. Patvirtinkite, kad pridėtumėte juos iš naujo. Jei norite jų nepridėti, uždarykite šį langą ir skiltyje Nustatymai › Taisymai šios pastabos ⋮ meniu pasirinkite **Ignoruoti**."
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
    + "Įklijuokite organizacijos savininko ar administratoriaus skaitymo ir rašymo API raktą. Tada Home Assistant iškart vėl paklaus WatchFor.",
    "data": {"api_key": S["config"]["step"]["api_key"]["data"]["api_key"]},
}
_flow["error"] = {
    "invalid_auth": S["config"]["error"]["invalid_auth"],
    "cannot_connect": S["config"]["error"]["cannot_connect"],
    "wrong_organization": S["config"]["abort"]["wrong_organization"],
    "read_only": "Šis raktas skirtas tik skaitymui. Sukurkite skaitymo ir rašymo raktą kaip savininkas ar administratorius.",
}
_flow["abort"].pop("reconnect_started")
_flow["abort"]["reconnect_reconfigure"] = (
    "Prisijunkite iš naujo, kad WatchFor galėtų pridėti šiuos namus: atidarykite [WatchFor skiltyje Nustatymai › Įrenginiai ir paslaugos]({url}), pasirinkite ⋮ › **Perkonfigūruoti** ir prisijunkite kaip organizacijos savininkas ar administratorius."
)
S["config"]["step"].pop("reauth_home")

# 0.7.1: one set of checks for a watch (Configure and the dashboard's editor).
S["options"]["error"]["value_number"] = "Įveskite skaičių, pvz., 20 arba 4,5."
S["options"]["error"]["value_required"] = "Užpildykite šį lauką."
S["options"]["error"]["too_long"] = "Per ilga. Sutrumpinkite."

# 0.7.3: WatchFor no longer adds a dashboard itself (HACS review). Setup says
# how to add it, in Home Assistant's own words for the buttons.
_DASHBOARD_TIP = "**Jūsų WatchFor skydelis:** atidarykite [Nustatymai › Prietaisų skydeliai](/config/lovelace/dashboards), spauskite **Pridėti prietaisų skydelį**, pasirinkite **WatchFor** ir spauskite **Sukurti**. Jis susikuria pats iš šių namų."
for _step in (S["config"]["step"]["package"], S["options"]["step"]["monitors"]):
    _step["data"].pop("sidebar_dashboard")
    _step["data_description"].pop("sidebar_dashboard")
S["options"]["step"]["init"]["menu_option_descriptions"]["monitors"] = (
    "Kurie WatchFor monitoriai čia tampa prietaisais."
)
_visible = S["options"]["step"]["monitors"]["data_description"]
assert "šoninės juostos skydelyje" in _visible["monitors_visible_to"]
_visible["monitors_visible_to"] = _visible["monitors_visible_to"].replace(
    "šoninės juostos skydelyje", "WatchFor skydelyje"
)
for _key, _text in S["config"]["create_entry"].items():
    _head, _sep, _rest = _text.partition("\n\n")
    S["config"]["create_entry"][_key] = _head + "\n\n" + _DASHBOARD_TIP + _sep + _rest

if __name__ == "__main__":
    for _sensor in S["entity"]["sensor"].values():
        _sensor.pop("unit_of_measurement", None)
    en = json.loads((ROOT / "translations" / "en.json").read_text())
    problems = _check(en, S)
    if problems:
        raise SystemExit("\n".join(problems))
    (ROOT / "translations" / "lt.json").write_text(
        json.dumps(S, indent=2, ensure_ascii=False) + "\n"
    )
    print("ok lt")
