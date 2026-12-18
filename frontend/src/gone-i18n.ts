/*
 * Card texts for sensors gone from Home Assistant and the Zigbee2MQTT Availability tip (integration 0.5.0).
 * Kept apart from i18n.ts so a language missing a text falls back to English instead of failing the build.
 */

import { plural } from "./plural";

export interface GoneStrings {
  notInHa: string;
  goneLine(name: string): string;
  goneSummary(n: number): string;
  unprotected: { leak: string; smoke: string };
  goneSame(name: string, candidate: string): string;
  goneMaybe(candidate: string): string;
  use: string;
  replace: string;
  remove: string;
  wait: string;
  pickTitle(name: string): string;
  pickNone: string;
  showAll: string;
  cancel: string;
  saved: string;
  failed: string;
  repairsHint: string;
  waitingTitle: string;
  waitingBody: string;
  waitingFor(names: string): string;
  pickSensor: string;
  pausedTitle: string;
  pausedBody: string;
  turnedOff: string;
  stopWatching: string;
  cantReport(integration: string, n: number): string;
  cantReportOff(integration: string, n: number): string;
  sensorsGone(n: number): string;
  pausedNoIncidents: string;
  stateWaiting: string;
  statePaused: string;
  z2mTitle: string;
  z2mBody(n: number): string;
  z2mTurnOn: string;
  z2mInZ2m: string;
  z2mNotNow: string;
  z2mConfirmTitle: string;
  z2mConfirmBody(hours: number): string;
  z2mRestartTitle: string;
  z2mRestartBody: string;
  z2mRestartNow: string;
  z2mLater: string;
  z2mTurnedOn: string;
  z2mRestarting: string;
  z2mFailed(error: string): string;
  silencedTitle: string;
  silencedTip: string;
  groupMuted: string;
  groupIgnored: string;
  groupWaiting: string;
  groupPaused: string;
  stopIgnoring: string;
  countAgain: string;
  resume: string;
  since(when: string): string;
  by(name: string): string;
  pausedFor(duration: string): string;
  stillOffline(days: number): string;
  notCountedMedia: string;
  showAllN(n: number): string;
  /** 0.6.4: Home health's footer line and the Review dialog. */
  ignoredOrPaused(n: number): string;
  chooseSensors: string;
  unnamedDevice(short: string): string;
  showLess: string;
  resumeTitle(name: string): string;
  resumeBody: string;
  reminder(n: number): string;
  review: string;
  reminderDismiss: string;
}

const en: GoneStrings = {
  notInHa: "no longer in Home Assistant",
  goneLine: (name) => `${name} is no longer in Home Assistant (deleted, renamed or re-paired). WatchFor stopped checking it.`,
  goneSummary: (n) => (n === 1 ? "A sensor is no longer in Home Assistant" : `${n} sensors are no longer in Home Assistant`),
  unprotected: {
    leak: "Nothing is watching for water leaks there now.",
    smoke: "Nothing is watching for smoke, gas or CO there now.",
  },
  goneSame: (name, candidate) => `Looks like you re-paired ${name}: use ${candidate}?`,
  goneMaybe: (candidate) => `Maybe ${candidate} took its place?`,
  use: "Use it",
  replace: "Replace…",
  remove: "Remove from this watch",
  wait: "Wait for a sensor",
  pickTitle: (name) => `Replace ${name} with`,
  pickNone: "No sensor of the same kind yet. Pair the new one, then come back, or let the watch wait for it.",
  showAll: "Show all of this kind",
  cancel: "Cancel",
  saved: "Saved. The watch restarts with it.",
  failed: "Couldn't change the watch",
  repairsHint: "The same choices are in Settings › Repairs.",
  waitingTitle: "Waiting for a sensor",
  waitingBody: "This watch has no sensor right now. Its WatchFor monitor is paused, its history kept. Pair a sensor and pick it here: the watch starts checking at once.",
  waitingFor: (names) => `It waits to replace: ${names}`,
  pickSensor: "Pick a sensor…",
  pausedTitle: "Paused in WatchFor",
  pausedBody: "Home Assistant sends nothing until you resume this monitor in WatchFor.",
  turnedOff: "You turned this sensor off. Stop watching it?",
  stopWatching: "Stop watching it",
  cantReport: (integration, n) => `${integration} isn't running, so ${n} ${n === 1 ? "sensor" : "sensors"} can't report`,
  cantReportOff: (integration, n) => `${integration} is turned off, so ${n} ${n === 1 ? "sensor" : "sensors"} can't report`,
  sensorsGone: (n) => `${n} ${n === 1 ? "sensor" : "sensors"} gone`,
  pausedNoIncidents: "Paused in WatchFor: no incidents until it's resumed.",
  stateWaiting: "Waiting for a sensor",
  statePaused: "Paused in WatchFor",
  z2mTitle: "Zigbee2MQTT Availability",
  z2mBody: (n) =>
    `Zigbee2MQTT doesn't report when a battery sensor goes silent, so a dead leak sensor would still look OK (${n} ${n === 1 ? "sensor here depends" : "sensors here depend"} on it). Turn on Availability?`,
  z2mTurnOn: "Turn on",
  z2mInZ2m: "I'll do it in Zigbee2MQTT",
  z2mNotNow: "Not now",
  z2mConfirmTitle: "Turn on Availability in Zigbee2MQTT?",
  z2mConfirmBody: (hours) =>
    `A device that stops reporting then shows as unavailable, and your watches notice it. Battery devices that check in rarely may show as offline after about ${hours} hours; you can change that time in Zigbee2MQTT (Settings › Availability). Zigbee2MQTT needs a restart for this to take effect.`,
  z2mRestartTitle: "Zigbee2MQTT needs a restart",
  z2mRestartBody: "Availability takes effect after a restart (about 30 s without Zigbee). WatchFor treats it as planned: no alerts, no announcements.",
  z2mRestartNow: "Restart now",
  z2mLater: "Later",
  z2mTurnedOn: "Availability is on. It takes effect when Zigbee2MQTT restarts.",
  z2mRestarting: "Zigbee2MQTT is restarting. Devices come back in about 30 s.",
  z2mFailed: (error) => `Zigbee2MQTT didn't accept it: ${error}`,
  silencedTitle: "Ignored & paused",
  silencedTip: "Everything silenced, so nothing is forgotten: muted until back online, ignored for good, waiting for a sensor, paused in WatchFor.",
  groupMuted: "Muted until back online",
  groupIgnored: "Ignored for good",
  groupWaiting: "Waiting for a sensor",
  groupPaused: "Paused in WatchFor",
  stopIgnoring: "Stop ignoring",
  countAgain: "Count it again",
  resume: "Resume",
  since: (when) => when,
  by: (name) => `by ${name}`,
  pausedFor: (duration) => `paused ${duration}`,
  stillOffline: (days) => `Still offline after ${days} days: remove it or fix it?`,
  notCountedMedia: "TV, speaker or console, not counted",
  showAllN: (n) => `Show all ${n}`,
  ignoredOrPaused: (n) => `${n} ignored or paused`,
  chooseSensors: "Choose sensors",
  unnamedDevice: (short) => `Unnamed device (${short})`,
  showLess: "Show less",
  resumeTitle: (name) => `Resume ${name}?`,
  resumeBody: "WatchFor checks it again and alerts as before.",
  reminder: (n) => (n === 1 ? "1 thing has been silenced for a while" : `${n} things have been silenced for a while`),
  review: "Review",
  reminderDismiss: "Hide until something changes",
};

const lt: GoneStrings = {
  notInHa: "nebėra Home Assistant",
  goneLine: (name) => `${name} nebėra Home Assistant (ištrintas, pervadintas arba iš naujo susietas). WatchFor jo nebetikrina.`,
  goneSummary: (n) => (n === 1 ? "Jutiklio nebėra Home Assistant" : `${n} ${plural("lt", n, { one: "jutiklio", few: "jutiklių", many: "jutiklių", other: "jutiklių" })} nebėra Home Assistant`),
  unprotected: {
    leak: "Dabar ten niekas nestebi vandens nuotėkio.",
    smoke: "Dabar ten niekas nestebi dūmų, dujų ar CO.",
  },
  goneSame: (name, candidate) => `Atrodo, ${name} susiejote iš naujo: naudoti ${candidate}?`,
  goneMaybe: (candidate) => `Gal jo vietą užėmė ${candidate}?`,
  use: "Naudoti",
  replace: "Pakeisti…",
  remove: "Pašalinti iš patikros",
  wait: "Laukti jutiklio",
  pickTitle: (name) => `Kuo pakeisti ${name}`,
  pickNone: "Tokio pat tipo jutiklio dar nėra. Susiekite naują ir grįžkite arba palikite patikrą jo laukti.",
  showAll: "Rodyti visus šio tipo",
  cancel: "Atšaukti",
  saved: "Išsaugota. Patikra paleidžiama iš naujo.",
  failed: "Nepavyko pakeisti patikros",
  repairsHint: "Tie patys pasirinkimai yra Nustatymai › Remontai.",
  waitingTitle: "Laukiama jutiklio",
  waitingBody: "Ši patikra dabar neturi jutiklio. Jos WatchFor monitorius pristabdytas, istorija išsaugota. Susiekite jutiklį ir pasirinkite jį čia: patikra iškart pradės tikrinti.",
  waitingFor: (names) => `Laukia, kuo pakeisti: ${names}`,
  pickSensor: "Pasirinkti jutiklį…",
  pausedTitle: "Pristabdyta WatchFor",
  pausedBody: "Home Assistant nieko nesiunčia, kol šio monitoriaus netęsite WatchFor.",
  turnedOff: "Šį jutiklį išjungėte. Nebestebėti jo?",
  stopWatching: "Nebestebėti",
  cantReport: (integration, n) => `${integration} neveikia, todėl ${n} ${plural("lt", n, { one: "jutiklis negali", few: "jutikliai negali", many: "jutiklių negali", other: "jutiklių negali" })} pranešti`,
  cantReportOff: (integration, n) => `${integration} išjungta, todėl ${n} ${plural("lt", n, { one: "jutiklis negali", few: "jutikliai negali", many: "jutiklių negali", other: "jutiklių negali" })} pranešti`,
  sensorsGone: (n) => `${plural("lt", n, { one: "dingo", few: "dingo", many: "dingo", other: "dingo" })} ${n} ${plural("lt", n, { one: "jutiklis", few: "jutikliai", many: "jutiklių", other: "jutiklių" })}`,
  pausedNoIncidents: "Pristabdyta WatchFor: incidentų nebus, kol netęsite.",
  stateWaiting: "Laukiama jutiklio",
  statePaused: "Pristabdyta WatchFor",
  z2mTitle: "Zigbee2MQTT pasiekiamumas",
  z2mBody: (n) =>
    `Zigbee2MQTT nepraneša, kai baterinis jutiklis nutyla, todėl išsikrovęs nuotėkio jutiklis vis tiek atrodytų gerai (nuo to priklauso ${n} ${plural("lt", n, { one: "jutiklis", few: "jutikliai", many: "jutiklių", other: "jutiklių" })}). Įjungti pasiekiamumą (Availability)?`,
  z2mTurnOn: "Įjungti",
  z2mInZ2m: "Padarysiu Zigbee2MQTT",
  z2mNotNow: "Ne dabar",
  z2mConfirmTitle: "Įjungti pasiekiamumą Zigbee2MQTT?",
  z2mConfirmBody: (hours) =>
    `Tada nustojęs pranešti prietaisas rodomas kaip nepasiekiamas, ir patikros tai pastebi. Retai prisijungiantys bateriniai prietaisai gali būti rodomi atsijungę maždaug po ${hours} val.; šį laiką galima pakeisti Zigbee2MQTT (Settings › Availability). Kad pakeitimas įsigaliotų, Zigbee2MQTT reikia paleisti iš naujo.`,
  z2mRestartTitle: "Zigbee2MQTT reikia paleisti iš naujo",
  z2mRestartBody: "Pasiekiamumas įsigalios po paleidimo iš naujo (apie 30 s be Zigbee). WatchFor tai laiko planuotu: jokių įspėjimų ir pranešimų garsiakalbiu.",
  z2mRestartNow: "Paleisti iš naujo dabar",
  z2mLater: "Vėliau",
  z2mTurnedOn: "Pasiekiamumas įjungtas. Įsigalios, kai Zigbee2MQTT bus paleistas iš naujo.",
  z2mRestarting: "Zigbee2MQTT paleidžiamas iš naujo. Prietaisai grįš maždaug po 30 s.",
  z2mFailed: (error) => `Zigbee2MQTT nepriėmė: ${error}`,
  silencedTitle: "Ignoruojama ir pristabdyta",
  silencedTip: "Viskas, kas nutildyta, kad nieko nepamirštumėte: nutildyta, kol vėl prisijungs, ignoruojama visam laikui, laukiama jutiklio, pristabdyta WatchFor.",
  groupMuted: "Nutildyta, kol vėl prisijungs",
  groupIgnored: "Ignoruojama visam laikui",
  groupWaiting: "Laukiama jutiklio",
  groupPaused: "Pristabdyta WatchFor",
  stopIgnoring: "Nebeignoruoti",
  countAgain: "Vėl skaičiuoti",
  resume: "Tęsti",
  since: (when) => when,
  by: (name) => `nutildė ${name}`,
  pausedFor: (duration) => `pristabdyta ${duration}`,
  stillOffline: (days) => `Vis dar atsijungęs po ${days} d.: pašalinti ar sutvarkyti?`,
  notCountedMedia: "Televizorius, garsiakalbis ar konsolė, neskaičiuojama",
  showAllN: (n) => `Rodyti visus (${n})`,
  ignoredOrPaused: (n) => `${n} ${plural("lt", n, { one: "ignoruojamas ar pristabdytas", few: "ignoruojami ar pristabdyti", many: "ignoruojamų ar pristabdytų", other: "ignoruojamų ar pristabdytų" })}`,
  chooseSensors: "Pasirinkti jutiklius",
  unnamedDevice: (short) => `Įrenginys be pavadinimo (${short})`,
  showLess: "Rodyti mažiau",
  resumeTitle: (name) => `Tęsti ${name}?`,
  resumeBody: "WatchFor vėl tikrins ir įspės kaip anksčiau.",
  reminder: (n) => `${n} ${plural("lt", n, { one: "dalykas nutildytas", few: "dalykai nutildyti", many: "dalykų nutildyta", other: "dalykų nutildyta" })} jau seniai`,
  review: "Peržiūrėti",
  reminderDismiss: "Slėpti, kol kas nors pasikeis",
};

// German: "du", watch = Wächter, Availability = Verfügbarkeit (Zigbee2MQTT's own German label, as in strings_de.py).
const de: GoneStrings = {
  notInHa: "nicht mehr in Home Assistant",
  goneLine: (name) => `${name} ist nicht mehr in Home Assistant (gelöscht, umbenannt oder neu gekoppelt). WatchFor prüft den Sensor nicht mehr.`,
  goneSummary: (n) => plural("de", n, { one: "Ein Sensor ist nicht mehr in Home Assistant", other: `${n} Sensoren sind nicht mehr in Home Assistant` }),
  unprotected: {
    leak: "Dort achtet jetzt nichts mehr auf Wasserlecks.",
    smoke: "Dort achtet jetzt nichts mehr auf Rauch, Gas oder CO.",
  },
  goneSame: (name, candidate) => `Sieht so aus, als hättest du ${name} neu gekoppelt: ${candidate} verwenden?`,
  goneMaybe: (candidate) => `Hat vielleicht ${candidate} seinen Platz eingenommen?`,
  use: "Verwenden",
  replace: "Ersetzen…",
  remove: "Aus diesem Wächter entfernen",
  wait: "Auf einen Sensor warten",
  pickTitle: (name) => `${name} ersetzen durch`,
  pickNone: "Noch kein Sensor derselben Art. Kopple den neuen und komm dann zurück, oder lass den Wächter auf ihn warten.",
  showAll: "Alle dieser Art anzeigen",
  cancel: "Abbrechen",
  saved: "Gespeichert. Der Wächter startet neu.",
  failed: "Der Wächter konnte nicht geändert werden",
  repairsHint: "Dieselbe Auswahl findest du unter Einstellungen › Reparaturen.",
  waitingTitle: "Wartet auf einen Sensor",
  waitingBody: "Dieser Wächter hat gerade keinen Sensor. Sein WatchFor-Monitor ist pausiert, der Verlauf bleibt erhalten. Kopple einen Sensor und wähle ihn hier: Der Wächter beginnt sofort zu prüfen.",
  waitingFor: (names) => `Wartet auf Ersatz für: ${names}`,
  pickSensor: "Sensor wählen…",
  pausedTitle: "In WatchFor pausiert",
  pausedBody: "Home Assistant sendet nichts, bis du diesen Monitor in WatchFor fortsetzt.",
  turnedOff: "Du hast diesen Sensor deaktiviert. Nicht mehr überwachen?",
  stopWatching: "Nicht mehr überwachen",
  cantReport: (integration, n) => `${integration} läuft nicht, daher ${plural("de", n, { one: `kann ${n} Sensor`, other: `können ${n} Sensoren` })} nichts melden`,
  cantReportOff: (integration, n) => `${integration} ist ausgeschaltet, daher ${plural("de", n, { one: `kann ${n} Sensor`, other: `können ${n} Sensoren` })} nichts melden`,
  sensorsGone: (n) => `${n} ${plural("de", n, { one: "Sensor fehlt", other: "Sensoren fehlen" })}`,
  pausedNoIncidents: "In WatchFor pausiert: keine Vorfälle, bis der Monitor fortgesetzt wird.",
  stateWaiting: "Wartet auf einen Sensor",
  statePaused: "In WatchFor pausiert",
  z2mTitle: "Verfügbarkeit in Zigbee2MQTT",
  z2mBody: (n) =>
    `Zigbee2MQTT meldet nicht, wenn ein Batteriesensor verstummt – ein ausgefallener Wassermelder sähe also weiter in Ordnung aus (${n} ${plural("de", n, { one: "Sensor hier hängt", other: "Sensoren hier hängen" })} davon ab). Verfügbarkeit einschalten?`,
  z2mTurnOn: "Einschalten",
  z2mInZ2m: "Ich mache das in Zigbee2MQTT",
  z2mNotNow: "Nicht jetzt",
  z2mConfirmTitle: "Verfügbarkeit in Zigbee2MQTT einschalten?",
  z2mConfirmBody: (hours) =>
    `Dann wird ein Gerät, das sich nicht mehr meldet, als nicht verfügbar angezeigt, und deine Wächter bemerken es. Batteriegeräte, die sich selten melden, können nach etwa ${hours} ${plural("de", hours, { one: "Stunde", other: "Stunden" })} als offline erscheinen; diese Zeit kannst du in Zigbee2MQTT ändern (Einstellungen › Verfügbarkeit). Damit das wirkt, muss Zigbee2MQTT neu starten.`,
  z2mRestartTitle: "Zigbee2MQTT muss neu starten",
  z2mRestartBody: "Die Verfügbarkeit wirkt nach einem Neustart (etwa 30 s ohne Zigbee). WatchFor behandelt das als geplant: keine Alarme, keine Durchsagen.",
  z2mRestartNow: "Jetzt neu starten",
  z2mLater: "Später",
  z2mTurnedOn: "Die Verfügbarkeit ist eingeschaltet. Sie wirkt, sobald Zigbee2MQTT neu startet.",
  z2mRestarting: "Zigbee2MQTT startet neu. Die Geräte sind in etwa 30 s wieder da.",
  z2mFailed: (error) => `Zigbee2MQTT hat es nicht angenommen: ${error}`,
  silencedTitle: "Ignoriert & pausiert",
  silencedTip: "Alles Stummgeschaltete, damit nichts vergessen wird: stummgeschaltet, bis wieder online, dauerhaft ignoriert, warten auf einen Sensor, in WatchFor pausiert.",
  groupMuted: "Stummgeschaltet, bis wieder online",
  groupIgnored: "Dauerhaft ignoriert",
  groupWaiting: "Warten auf einen Sensor",
  groupPaused: "In WatchFor pausiert",
  stopIgnoring: "Nicht mehr ignorieren",
  countAgain: "Wieder zählen",
  resume: "Fortsetzen",
  // `when` is the card's relative time ("vor 3 Tagen"): "seit 3 Tagen" reads right, "gerade eben" stays as it is.
  since: (when) => when.replace(/^vor /, "seit "),
  by: (name) => `von ${name}`,
  pausedFor: (duration) => `seit ${duration} pausiert`,
  stillOffline: (days) => `Nach ${days} ${plural("de", days, { one: "Tag", other: "Tagen" })} immer noch offline: entfernen oder reparieren?`,
  notCountedMedia: "Fernseher, Lautsprecher oder Konsole, nicht gezählt",
  showAllN: (n) => `Alle ${n} anzeigen`,
  ignoredOrPaused: (n) => `${n} ignoriert oder pausiert`,
  chooseSensors: "Sensoren wählen",
  unnamedDevice: (short) => `Unbenanntes Gerät (${short})`,
  showLess: "Weniger anzeigen",
  resumeTitle: (name) => `${name} fortsetzen?`,
  resumeBody: "WatchFor prüft ihn wieder und alarmiert wie zuvor.",
  reminder: (n) => `${n} ${plural("de", n, { one: "Eintrag ist", other: "Einträge sind" })} schon länger stummgeschaltet`,
  review: "Ansehen",
  reminderDismiss: "Ausblenden, bis sich etwas ändert",
};

// Dutch: "je", watch = bewaking, Availability = Beschikbaarheid (as in strings_nl.py).
const nl: GoneStrings = {
  notInHa: "niet meer in Home Assistant",
  goneLine: (name) => `${name} staat niet meer in Home Assistant (verwijderd, hernoemd of opnieuw gekoppeld). WatchFor controleert de sensor niet meer.`,
  goneSummary: (n) => plural("nl", n, { one: "Een sensor staat niet meer in Home Assistant", other: `${n} sensoren staan niet meer in Home Assistant` }),
  unprotected: {
    leak: "Daar let nu niets meer op waterlekken.",
    smoke: "Daar let nu niets meer op rook, gas of CO.",
  },
  goneSame: (name, candidate) => `Het lijkt erop dat je ${name} opnieuw hebt gekoppeld: ${candidate} gebruiken?`,
  goneMaybe: (candidate) => `Heeft ${candidate} misschien zijn plaats ingenomen?`,
  use: "Gebruiken",
  replace: "Vervangen…",
  remove: "Uit deze bewaking verwijderen",
  wait: "Wachten op een sensor",
  pickTitle: (name) => `${name} vervangen door`,
  pickNone: "Nog geen sensor van dezelfde soort. Koppel de nieuwe en kom dan terug, of laat de bewaking erop wachten.",
  showAll: "Alle van deze soort tonen",
  cancel: "Annuleren",
  saved: "Opgeslagen. De bewaking start opnieuw.",
  failed: "Kon de bewaking niet wijzigen",
  repairsHint: "Dezelfde keuzes staan in Instellingen › Reparaties.",
  waitingTitle: "Wacht op een sensor",
  waitingBody: "Deze bewaking heeft nu geen sensor. Haar WatchFor-monitor is gepauzeerd, de geschiedenis blijft bewaard. Koppel een sensor en kies hem hier: de bewaking begint meteen te controleren.",
  waitingFor: (names) => `Wacht op vervanging van: ${names}`,
  pickSensor: "Kies een sensor…",
  pausedTitle: "Gepauzeerd in WatchFor",
  pausedBody: "Home Assistant stuurt niets tot je deze monitor in WatchFor hervat.",
  turnedOff: "Je hebt deze sensor uitgeschakeld. Niet meer bewaken?",
  stopWatching: "Niet meer bewaken",
  cantReport: (integration, n) => `${integration} draait niet, dus ${n} ${plural("nl", n, { one: "sensor kan", other: "sensoren kunnen" })} niets melden`,
  cantReportOff: (integration, n) => `${integration} staat uit, dus ${n} ${plural("nl", n, { one: "sensor kan", other: "sensoren kunnen" })} niets melden`,
  sensorsGone: (n) => `${n} ${plural("nl", n, { one: "sensor weg", other: "sensoren weg" })}`,
  pausedNoIncidents: "Gepauzeerd in WatchFor: geen incidenten tot de monitor wordt hervat.",
  stateWaiting: "Wacht op een sensor",
  statePaused: "Gepauzeerd in WatchFor",
  z2mTitle: "Beschikbaarheid in Zigbee2MQTT",
  z2mBody: (n) =>
    `Zigbee2MQTT meldt niet wanneer een sensor op batterij stil wordt, dus een dode lekmelder zou er nog steeds goed uitzien (${n} ${plural("nl", n, { one: "sensor hier hangt", other: "sensoren hier hangen" })} hiervan af). Beschikbaarheid aanzetten?`,
  z2mTurnOn: "Aanzetten",
  z2mInZ2m: "Ik doe het in Zigbee2MQTT",
  z2mNotNow: "Nu niet",
  z2mConfirmTitle: "Beschikbaarheid aanzetten in Zigbee2MQTT?",
  z2mConfirmBody: (hours) =>
    `Een apparaat dat niets meer meldt, wordt dan als niet beschikbaar getoond, en je bewakingen merken het op. Apparaten op batterij die zich zelden melden, kunnen na ongeveer ${hours} uur als offline verschijnen; die tijd kun je in Zigbee2MQTT wijzigen (Instellingen › Beschikbaarheid). Zigbee2MQTT moet hiervoor opnieuw opstarten.`,
  z2mRestartTitle: "Zigbee2MQTT moet opnieuw opstarten",
  z2mRestartBody: "Beschikbaarheid werkt na een herstart (ongeveer 30 s zonder Zigbee). WatchFor behandelt dat als gepland: geen meldingen, geen aankondigingen.",
  z2mRestartNow: "Nu opnieuw opstarten",
  z2mLater: "Later",
  z2mTurnedOn: "Beschikbaarheid staat aan. Het werkt zodra Zigbee2MQTT opnieuw opstart.",
  z2mRestarting: "Zigbee2MQTT start opnieuw op. Apparaten zijn over ongeveer 30 s terug.",
  z2mFailed: (error) => `Zigbee2MQTT heeft het niet geaccepteerd: ${error}`,
  silencedTitle: "Genegeerd en gepauzeerd",
  silencedTip: "Alles wat gedempt is, zodat niets vergeten wordt: gedempt tot weer online, voorgoed genegeerd, wachten op een sensor, gepauzeerd in WatchFor.",
  groupMuted: "Gedempt tot weer online",
  groupIgnored: "Voorgoed genegeerd",
  groupWaiting: "Wachten op een sensor",
  groupPaused: "Gepauzeerd in WatchFor",
  stopIgnoring: "Niet meer negeren",
  countAgain: "Weer meetellen",
  resume: "Hervatten",
  // `when` is the card's relative time ("3 dagen geleden"), complete on its own.
  since: (when) => when,
  by: (name) => `door ${name}`,
  pausedFor: (duration) => `al ${duration} gepauzeerd`,
  stillOffline: (days) => `Na ${days} ${plural("nl", days, { one: "dag", other: "dagen" })} nog steeds offline: verwijderen of repareren?`,
  notCountedMedia: "Tv, speaker of console, niet meegeteld",
  showAllN: (n) => `Alle ${n} tonen`,
  ignoredOrPaused: (n) => `${n} genegeerd of gepauzeerd`,
  chooseSensors: "Sensoren kiezen",
  unnamedDevice: (short) => `Naamloos apparaat (${short})`,
  showLess: "Minder tonen",
  resumeTitle: (name) => `${name} hervatten?`,
  resumeBody: "WatchFor controleert hem weer en waarschuwt zoals voorheen.",
  reminder: (n) => `${n} ${plural("nl", n, { one: "item is", other: "items zijn" })} al een tijdje gedempt`,
  review: "Bekijken",
  reminderDismiss: "Verbergen tot er iets verandert",
};

// French: "vous", watch = surveillance, Availability = disponibilité (as in strings_fr.py); no-break space before : ; ?
const fr: GoneStrings = {
  notInHa: "plus dans Home Assistant",
  goneLine: (name) => `${name} n'est plus dans Home Assistant (supprimé, renommé ou réappairé). WatchFor a cessé de le vérifier.`,
  goneSummary: (n) => plural("fr", n, { one: "Un capteur n'est plus dans Home Assistant", other: `${n} capteurs ne sont plus dans Home Assistant` }),
  unprotected: {
    leak: "Plus rien n'y surveille les fuites d'eau.",
    smoke: "Plus rien n'y surveille la fumée, le gaz ou le CO.",
  },
  goneSame: (name, candidate) => `Il semble que vous ayez réappairé ${name} : utiliser ${candidate} ?`,
  goneMaybe: (candidate) => `Peut-être que ${candidate} a pris sa place ?`,
  use: "L'utiliser",
  replace: "Remplacer…",
  remove: "Retirer de cette surveillance",
  wait: "Attendre un capteur",
  pickTitle: (name) => `Remplacer ${name} par`,
  pickNone: "Aucun capteur du même type pour l'instant. Appairez le nouveau puis revenez, ou laissez la surveillance l'attendre.",
  showAll: "Afficher tous ceux de ce type",
  cancel: "Annuler",
  saved: "Enregistré. La surveillance redémarre.",
  failed: "Impossible de modifier la surveillance",
  repairsHint: "Les mêmes choix se trouvent dans Paramètres › Corrections.",
  waitingTitle: "En attente d'un capteur",
  waitingBody: "Cette surveillance n'a aucun capteur pour le moment. Son moniteur WatchFor est en pause, son historique conservé. Appairez un capteur et choisissez-le ici : la surveillance commence aussitôt à vérifier.",
  waitingFor: (names) => `En attente d'un remplaçant pour : ${names}`,
  pickSensor: "Choisir un capteur…",
  pausedTitle: "En pause dans WatchFor",
  pausedBody: "Home Assistant n'envoie rien tant que vous ne reprenez pas ce moniteur dans WatchFor.",
  turnedOff: "Vous avez désactivé ce capteur. Ne plus le surveiller ?",
  stopWatching: "Ne plus le surveiller",
  cantReport: (integration, n) => `${integration} ne fonctionne pas : ${n} ${plural("fr", n, { one: "capteur ne peut", other: "capteurs ne peuvent" })} pas communiquer`,
  cantReportOff: (integration, n) => `${integration} est désactivée : ${n} ${plural("fr", n, { one: "capteur ne peut", other: "capteurs ne peuvent" })} pas communiquer`,
  sensorsGone: (n) => `${n} ${plural("fr", n, { one: "capteur disparu", other: "capteurs disparus" })}`,
  pausedNoIncidents: "En pause dans WatchFor : aucun incident tant que le moniteur n'est pas repris.",
  stateWaiting: "En attente d'un capteur",
  statePaused: "En pause dans WatchFor",
  z2mTitle: "Disponibilité dans Zigbee2MQTT",
  z2mBody: (n) =>
    `Zigbee2MQTT ne signale pas quand un capteur sur pile se tait : un détecteur de fuite à plat semblerait donc toujours OK (${n} ${plural("fr", n, { one: "capteur ici en dépend", other: "capteurs ici en dépendent" })}). Activer la disponibilité ?`,
  z2mTurnOn: "Activer",
  z2mInZ2m: "Je le ferai dans Zigbee2MQTT",
  z2mNotNow: "Pas maintenant",
  z2mConfirmTitle: "Activer la disponibilité dans Zigbee2MQTT ?",
  z2mConfirmBody: (hours) =>
    `Un appareil qui ne donne plus de nouvelles apparaît alors comme indisponible, et vos surveillances le remarquent. Les appareils sur pile qui se manifestent rarement peuvent apparaître hors ligne au bout d'environ ${hours} ${plural("fr", hours, { one: "heure", other: "heures" })} ; vous pouvez changer ce délai dans Zigbee2MQTT (Paramètres › Disponibilité). Zigbee2MQTT doit redémarrer pour que cela prenne effet.`,
  z2mRestartTitle: "Zigbee2MQTT doit redémarrer",
  z2mRestartBody: "La disponibilité prend effet après un redémarrage (environ 30 s sans Zigbee). WatchFor considère ce redémarrage comme planifié : ni alerte, ni annonce.",
  z2mRestartNow: "Redémarrer maintenant",
  z2mLater: "Plus tard",
  z2mTurnedOn: "La disponibilité est activée. Elle prendra effet au redémarrage de Zigbee2MQTT.",
  z2mRestarting: "Zigbee2MQTT redémarre. Les appareils reviennent dans environ 30 s.",
  z2mFailed: (error) => `Zigbee2MQTT ne l'a pas accepté : ${error}`,
  silencedTitle: "Ignorés et en pause",
  silencedTip: "Tout ce qui est en sourdine, pour ne rien oublier : en sourdine jusqu'au retour en ligne, ignorés définitivement, en attente d'un capteur, en pause dans WatchFor.",
  groupMuted: "En sourdine jusqu'au retour en ligne",
  groupIgnored: "Ignorés définitivement",
  groupWaiting: "En attente d'un capteur",
  groupPaused: "En pause dans WatchFor",
  stopIgnoring: "Ne plus ignorer",
  countAgain: "Compter à nouveau",
  resume: "Reprendre",
  // `when` is the card's relative time ("il y a 3 j"): "depuis 3 j" reads right, "à l'instant" stays as it is.
  since: (when) => when.replace(/^il y a /, "depuis "),
  by: (name) => `par ${name}`,
  pausedFor: (duration) => `en pause depuis ${duration}`,
  stillOffline: (days) => `Toujours hors ligne après ${days} ${plural("fr", days, { one: "jour", other: "jours" })} : le retirer ou le réparer ?`,
  notCountedMedia: "Téléviseur, enceinte ou console, non compté",
  showAllN: (n) => `Tout afficher (${n})`,
  ignoredOrPaused: (n) => `${n} ${plural("fr", n, { one: "ignoré ou en pause", other: "ignorés ou en pause" })}`,
  chooseSensors: "Choisir des capteurs",
  unnamedDevice: (short) => `Appareil sans nom (${short})`,
  showLess: "Afficher moins",
  resumeTitle: (name) => `Reprendre ${name} ?`,
  resumeBody: "WatchFor le vérifie de nouveau et alerte comme avant.",
  reminder: (n) => `${n} ${plural("fr", n, { one: "élément est", other: "éléments sont" })} en sourdine depuis un moment`,
  review: "Voir",
  reminderDismiss: "Masquer jusqu'au prochain changement",
};

// Polish: "ty", watch = obserwacja, Availability = dostępność (as in strings_pl.py). Counts: one / few / many.
const pl: GoneStrings = {
  notInHa: "nie ma już w Home Assistant",
  goneLine: (name) => `Czujnik ${name} zniknął z Home Assistant (usunięty, przemianowany lub ponownie sparowany). WatchFor przestał go sprawdzać.`,
  goneSummary: (n) =>
    plural("pl", n, {
      one: "Czujnik zniknął z Home Assistant",
      few: `${n} czujniki zniknęły z Home Assistant`,
      many: `${n} czujników zniknęło z Home Assistant`,
      other: `${n} czujników zniknęło z Home Assistant`,
    }),
  unprotected: {
    leak: "Nic tam teraz nie pilnuje wycieków wody.",
    smoke: "Nic tam teraz nie pilnuje dymu, gazu ani CO.",
  },
  goneSame: (name, candidate) => `Wygląda na to, że czujnik ${name} został ponownie sparowany: użyć ${candidate}?`,
  goneMaybe: (candidate) => `Może ${candidate} zajmuje teraz jego miejsce?`,
  use: "Użyj",
  replace: "Zastąp…",
  remove: "Usuń z tej obserwacji",
  wait: "Czekaj na czujnik",
  pickTitle: (name) => `Czym zastąpić czujnik ${name}`,
  pickNone: "Nie ma jeszcze czujnika tego samego rodzaju. Sparuj nowy i wróć tutaj albo pozwól obserwacji na niego czekać.",
  showAll: "Pokaż wszystkie tego rodzaju",
  cancel: "Anuluj",
  saved: "Zapisano. Obserwacja uruchamia się ponownie.",
  failed: "Nie udało się zmienić obserwacji",
  repairsHint: "Te same opcje znajdziesz w Ustawienia › Problemy.",
  waitingTitle: "Oczekiwanie na czujnik",
  waitingBody: "Ta obserwacja nie ma teraz czujnika. Jej monitor WatchFor jest wstrzymany, historia zachowana. Sparuj czujnik i wybierz go tutaj: obserwacja od razu zacznie sprawdzać.",
  waitingFor: (names) => `Czeka na zamiennik dla: ${names}`,
  pickSensor: "Wybierz czujnik…",
  pausedTitle: "Wstrzymano w WatchFor",
  pausedBody: "Home Assistant nic nie wysyła, dopóki nie wznowisz tego monitora w WatchFor.",
  turnedOff: "Ten czujnik został wyłączony. Przestać go obserwować?",
  stopWatching: "Przestań obserwować",
  cantReport: (integration, n) =>
    `${integration} nie działa, więc ${n} ${plural("pl", n, { one: "czujnik nie może", few: "czujniki nie mogą", many: "czujników nie może", other: "czujników nie może" })} się zgłaszać`,
  cantReportOff: (integration, n) =>
    `${integration} jest wyłączona, więc ${n} ${plural("pl", n, { one: "czujnik nie może", few: "czujniki nie mogą", many: "czujników nie może", other: "czujników nie może" })} się zgłaszać`,
  sensorsGone: (n) =>
    `${n} ${plural("pl", n, { one: "czujnik zniknął", few: "czujniki zniknęły", many: "czujników zniknęło", other: "czujników zniknęło" })}`,
  pausedNoIncidents: "Wstrzymano w WatchFor: brak incydentów, dopóki monitor nie zostanie wznowiony.",
  stateWaiting: "Czeka na czujnik",
  statePaused: "Wstrzymano w WatchFor",
  z2mTitle: "Dostępność w Zigbee2MQTT",
  z2mBody: (n) =>
    `Zigbee2MQTT nie zgłasza, gdy czujnik na baterie milknie, więc martwy czujnik zalania nadal wyglądałby na sprawny (${n} ${plural("pl", n, { one: "czujnik tutaj zależy", few: "czujniki tutaj zależą", many: "czujników tutaj zależy", other: "czujników tutaj zależy" })} od tego). Włączyć dostępność?`,
  z2mTurnOn: "Włącz",
  z2mInZ2m: "Zrobię to w Zigbee2MQTT",
  z2mNotNow: "Nie teraz",
  z2mConfirmTitle: "Włączyć dostępność w Zigbee2MQTT?",
  z2mConfirmBody: (hours) =>
    `Urządzenie, które przestaje się zgłaszać, będzie wtedy widoczne jako niedostępne, a twoje obserwacje to zauważą. Urządzenia na baterie, które rzadko się zgłaszają, mogą pojawić się jako offline po około ${hours} godz.; ten czas możesz zmienić w Zigbee2MQTT (Ustawienia › Dostępność). Aby to zadziałało, Zigbee2MQTT trzeba uruchomić ponownie.`,
  z2mRestartTitle: "Zigbee2MQTT wymaga ponownego uruchomienia",
  z2mRestartBody: "Dostępność zadziała po ponownym uruchomieniu (ok. 30 s bez Zigbee). WatchFor traktuje to jako zaplanowane: bez alertów, bez komunikatów głosowych.",
  z2mRestartNow: "Uruchom ponownie teraz",
  z2mLater: "Później",
  z2mTurnedOn: "Dostępność jest włączona. Zadziała po ponownym uruchomieniu Zigbee2MQTT.",
  z2mRestarting: "Zigbee2MQTT uruchamia się ponownie. Urządzenia wrócą za ok. 30 s.",
  z2mFailed: (error) => `Zigbee2MQTT tego nie przyjął: ${error}`,
  silencedTitle: "Ignorowane i wstrzymane",
  silencedTip: "Wszystko, co wyciszone, żeby nic nie umknęło: wyciszone do powrotu online, ignorowane na stałe, oczekiwanie na czujnik, wstrzymane w WatchFor.",
  groupMuted: "Wyciszone do powrotu online",
  groupIgnored: "Ignorowane na stałe",
  groupWaiting: "Oczekiwanie na czujnik",
  groupPaused: "Wstrzymane w WatchFor",
  stopIgnoring: "Przestań ignorować",
  countAgain: "Licz ponownie",
  resume: "Wznów",
  // `when` is the card's relative time ("3 dni temu"), complete on its own.
  since: (when) => when,
  by: (name) => `przez użytkownika ${name}`,
  pausedFor: (duration) => `wstrzymany od ${duration}`,
  stillOffline: (days) =>
    `Nadal offline po ${days} ${plural("pl", days, { one: "dniu", few: "dniach", many: "dniach", other: "dniach" })}: usunąć czy naprawić?`,
  notCountedMedia: "Telewizor, głośnik lub konsola, nie liczy się",
  showAllN: (n) => `Pokaż wszystkie (${n})`,
  ignoredOrPaused: (n) => `${n} ${plural("pl", n, { one: "ignorowany lub wstrzymany", few: "ignorowane lub wstrzymane", many: "ignorowanych lub wstrzymanych", other: "ignorowanych lub wstrzymanych" })}`,
  chooseSensors: "Wybierz czujniki",
  unnamedDevice: (short) => `Urządzenie bez nazwy (${short})`,
  showLess: "Pokaż mniej",
  resumeTitle: (name) => `Wznowić ${name}?`,
  resumeBody: "WatchFor znów będzie go sprawdzać i wysyłać alerty jak wcześniej.",
  reminder: (n) =>
    `${n} ${plural("pl", n, { one: "element jest wyciszony", few: "elementy są wyciszone", many: "elementów jest wyciszonych", other: "elementów jest wyciszonych" })} od dłuższego czasu`,
  review: "Przejrzyj",
  reminderDismiss: "Ukryj, dopóki coś się nie zmieni",
};

// Spanish: "tú", watch = vigilancia, Availability = disponibilidad (as in strings_es.py).
const es: GoneStrings = {
  notInHa: "ya no está en Home Assistant",
  goneLine: (name) => `${name} ya no está en Home Assistant (eliminado, renombrado o vuelto a emparejar). WatchFor ha dejado de comprobarlo.`,
  goneSummary: (n) => plural("es", n, { one: "Un sensor ya no está en Home Assistant", other: `${n} sensores ya no están en Home Assistant` }),
  unprotected: {
    leak: "Ahora nada vigila allí las fugas de agua.",
    smoke: "Ahora nada vigila allí el humo, el gas ni el CO.",
  },
  goneSame: (name, candidate) => `Parece que has vuelto a emparejar ${name}: ¿usar ${candidate}?`,
  goneMaybe: (candidate) => `¿Quizá ${candidate} ha ocupado su lugar?`,
  use: "Usarlo",
  replace: "Sustituir…",
  remove: "Quitar de esta vigilancia",
  wait: "Esperar a un sensor",
  pickTitle: (name) => `Sustituir ${name} por`,
  pickNone: "Aún no hay ningún sensor del mismo tipo. Empareja el nuevo y vuelve, o deja que la vigilancia lo espere.",
  showAll: "Mostrar todos los de este tipo",
  cancel: "Cancelar",
  saved: "Guardado. La vigilancia se reinicia.",
  failed: "No se ha podido cambiar la vigilancia",
  repairsHint: "Tienes las mismas opciones en Configuración › Reparaciones.",
  waitingTitle: "A la espera de un sensor",
  waitingBody: "Esta vigilancia no tiene ningún sensor ahora mismo. Su monitor de WatchFor está en pausa y el historial se conserva. Empareja un sensor y elígelo aquí: la vigilancia empieza a comprobar al momento.",
  waitingFor: (names) => `Espera un sustituto para: ${names}`,
  pickSensor: "Elegir un sensor…",
  pausedTitle: "En pausa en WatchFor",
  pausedBody: "Home Assistant no envía nada hasta que reanudes este monitor en WatchFor.",
  turnedOff: "Has desactivado este sensor. ¿Dejar de vigilarlo?",
  stopWatching: "Dejar de vigilarlo",
  cantReport: (integration, n) => `${integration} no está funcionando, así que ${n} ${plural("es", n, { one: "sensor no puede", other: "sensores no pueden" })} informar`,
  cantReportOff: (integration, n) => `${integration} está desactivada, así que ${n} ${plural("es", n, { one: "sensor no puede", other: "sensores no pueden" })} informar`,
  sensorsGone: (n) => `${n} ${plural("es", n, { one: "sensor desaparecido", other: "sensores desaparecidos" })}`,
  pausedNoIncidents: "En pausa en WatchFor: no habrá incidentes hasta que se reanude.",
  stateWaiting: "A la espera de un sensor",
  statePaused: "En pausa en WatchFor",
  z2mTitle: "Disponibilidad en Zigbee2MQTT",
  z2mBody: (n) =>
    `Zigbee2MQTT no avisa cuando un sensor de batería deja de dar señales, así que un sensor de fugas agotado seguiría pareciendo correcto (${n} ${plural("es", n, { one: "sensor de aquí depende", other: "sensores de aquí dependen" })} de esto). ¿Activar la disponibilidad?`,
  z2mTurnOn: "Activar",
  z2mInZ2m: "Lo haré en Zigbee2MQTT",
  z2mNotNow: "Ahora no",
  z2mConfirmTitle: "¿Activar la disponibilidad en Zigbee2MQTT?",
  z2mConfirmBody: (hours) =>
    `Así, un dispositivo que deja de informar aparece como no disponible y tus vigilancias lo notan. Los dispositivos de batería que se comunican pocas veces pueden aparecer sin conexión tras aproximadamente ${hours} ${plural("es", hours, { one: "hora", other: "horas" })}; puedes cambiar ese tiempo en Zigbee2MQTT (Ajustes › Disponibilidad). Zigbee2MQTT tiene que reiniciarse para que esto surta efecto.`,
  z2mRestartTitle: "Zigbee2MQTT tiene que reiniciarse",
  z2mRestartBody: "La disponibilidad surte efecto tras un reinicio (unos 30 s sin Zigbee). WatchFor lo trata como algo planificado: sin avisos ni anuncios por altavoz.",
  z2mRestartNow: "Reiniciar ahora",
  z2mLater: "Más tarde",
  z2mTurnedOn: "La disponibilidad está activada. Surtirá efecto cuando Zigbee2MQTT se reinicie.",
  z2mRestarting: "Zigbee2MQTT se está reiniciando. Los dispositivos vuelven en unos 30 s.",
  z2mFailed: (error) => `Zigbee2MQTT no lo ha aceptado: ${error}`,
  silencedTitle: "Ignorados y en pausa",
  silencedTip: "Todo lo silenciado, para que nada se olvide: silenciados hasta volver a conectarse, ignorados para siempre, a la espera de un sensor, en pausa en WatchFor.",
  groupMuted: "Silenciados hasta volver a conectarse",
  groupIgnored: "Ignorados para siempre",
  groupWaiting: "A la espera de un sensor",
  groupPaused: "En pausa en WatchFor",
  stopIgnoring: "Dejar de ignorar",
  countAgain: "Volver a contarlo",
  resume: "Reanudar",
  // `when` is the card's relative time ("hace 3 d"): "desde hace 3 d" reads right, "ahora" stays as it is.
  since: (when) => when.replace(/^hace /, "desde hace "),
  by: (name) => `por ${name}`,
  pausedFor: (duration) => `en pausa desde hace ${duration}`,
  stillOffline: (days) => `Sigue sin conexión tras ${days} ${plural("es", days, { one: "día", other: "días" })}: ¿quitarlo o arreglarlo?`,
  notCountedMedia: "Televisor, altavoz o consola, no se cuenta",
  showAllN: (n) => `Mostrar todo (${n})`,
  ignoredOrPaused: (n) => `${n} ${plural("es", n, { one: "ignorado o en pausa", other: "ignorados o en pausa" })}`,
  chooseSensors: "Elegir sensores",
  unnamedDevice: (short) => `Dispositivo sin nombre (${short})`,
  showLess: "Mostrar menos",
  resumeTitle: (name) => `¿Reanudar ${name}?`,
  resumeBody: "WatchFor vuelve a comprobarlo y avisa como antes.",
  reminder: (n) => `${n} ${plural("es", n, { one: "elemento lleva tiempo silenciado", other: "elementos llevan tiempo silenciados" })}`,
  review: "Revisar",
  reminderDismiss: "Ocultar hasta que algo cambie",
};

// European Portuguese: neutral 3rd person, watch = monitorização, Availability = disponibilidade (as in strings_pt.py).
const pt: GoneStrings = {
  notInHa: "já não existe no Home Assistant",
  goneLine: (name) => `${name} já não está no Home Assistant (eliminado, mudou de nome ou foi emparelhado de novo). O WatchFor deixou de o verificar.`,
  goneSummary: (n) => plural("pt", n, { one: "Um sensor já não está no Home Assistant", other: `${n} sensores já não estão no Home Assistant` }),
  unprotected: {
    leak: "Agora nada vigia fugas de água nesse local.",
    smoke: "Agora nada vigia fumo, gás ou CO nesse local.",
  },
  goneSame: (name, candidate) => `Parece que emparelhou ${name} de novo: usar ${candidate}?`,
  goneMaybe: (candidate) => `Será que ${candidate} ficou no lugar dele?`,
  use: "Usar",
  replace: "Substituir…",
  remove: "Remover desta monitorização",
  wait: "Aguardar um sensor",
  pickTitle: (name) => `Substituir ${name} por`,
  pickNone: "Ainda não há nenhum sensor do mesmo tipo. Emparelhe o novo e volte, ou deixe a monitorização aguardá-lo.",
  showAll: "Mostrar todos deste tipo",
  cancel: "Cancelar",
  saved: "Guardado. A monitorização reinicia.",
  failed: "Não foi possível alterar a monitorização",
  repairsHint: "As mesmas opções estão em Configuração › Correções.",
  waitingTitle: "A aguardar um sensor",
  waitingBody: "Esta monitorização não tem nenhum sensor neste momento. O respetivo monitor do WatchFor está em pausa, com o histórico guardado. Emparelhe um sensor e escolha-o aqui: a monitorização começa logo a verificar.",
  waitingFor: (names) => `Aguarda um substituto para: ${names}`,
  pickSensor: "Escolher um sensor…",
  pausedTitle: "Em pausa no WatchFor",
  pausedBody: "O Home Assistant não envia nada até retomar este monitor no WatchFor.",
  turnedOff: "Desativou este sensor. Deixar de o monitorizar?",
  stopWatching: "Deixar de monitorizar",
  cantReport: (integration, n) =>
    `${integration} não está a funcionar, por isso ${n} ${plural("pt", n, { one: "sensor não consegue", other: "sensores não conseguem" })} comunicar`,
  cantReportOff: (integration, n) =>
    `${integration} está desligada, por isso ${n} ${plural("pt", n, { one: "sensor não consegue", other: "sensores não conseguem" })} comunicar`,
  sensorsGone: (n) => `${n} ${plural("pt", n, { one: "sensor desaparecido", other: "sensores desaparecidos" })}`,
  pausedNoIncidents: "Em pausa no WatchFor: sem incidentes até o monitor ser retomado.",
  stateWaiting: "A aguardar um sensor",
  statePaused: "Em pausa no WatchFor",
  z2mTitle: "Disponibilidade no Zigbee2MQTT",
  z2mBody: (n) =>
    `O Zigbee2MQTT não avisa quando um sensor a bateria deixa de comunicar, por isso um sensor de fugas sem bateria continuaria a parecer OK (${n} ${plural("pt", n, { one: "sensor aqui depende", other: "sensores aqui dependem" })} disto). Ativar a disponibilidade?`,
  z2mTurnOn: "Ativar",
  z2mInZ2m: "Trato disso no Zigbee2MQTT",
  z2mNotNow: "Agora não",
  z2mConfirmTitle: "Ativar a disponibilidade no Zigbee2MQTT?",
  z2mConfirmBody: (hours) =>
    `Assim, um dispositivo que deixa de comunicar aparece como indisponível e as suas monitorizações dão por isso. Os dispositivos a bateria que comunicam raramente podem aparecer offline ao fim de cerca de ${hours} ${plural("pt", hours, { one: "hora", other: "horas" })}; pode alterar esse tempo no Zigbee2MQTT (Definições › Disponibilidade). O Zigbee2MQTT precisa de reiniciar para que isto tenha efeito.`,
  z2mRestartTitle: "O Zigbee2MQTT precisa de reiniciar",
  z2mRestartBody: "A disponibilidade tem efeito depois de reiniciar (cerca de 30 s sem Zigbee). O WatchFor trata isto como planeado: sem alertas, sem anúncios de voz.",
  z2mRestartNow: "Reiniciar agora",
  z2mLater: "Mais tarde",
  z2mTurnedOn: "A disponibilidade está ativada. Passa a ter efeito quando o Zigbee2MQTT reiniciar.",
  z2mRestarting: "O Zigbee2MQTT está a reiniciar. Os dispositivos voltam dentro de cerca de 30 s.",
  z2mFailed: (error) => `O Zigbee2MQTT não aceitou: ${error}`,
  silencedTitle: "Ignorados e em pausa",
  silencedTip: "Tudo o que está silenciado, para nada ficar esquecido: silenciados até voltarem a ficar online, ignorados de vez, a aguardar um sensor, em pausa no WatchFor.",
  groupMuted: "Silenciados até voltarem a ficar online",
  groupIgnored: "Ignorados de vez",
  groupWaiting: "A aguardar um sensor",
  groupPaused: "Em pausa no WatchFor",
  stopIgnoring: "Deixar de ignorar",
  countAgain: "Voltar a contabilizar",
  resume: "Retomar",
  // `when` is the card's relative time ("há 3 dias"): "desde há 3 dias" reads right, "agora" stays as it is.
  since: (when) => when.replace(/^há /, "desde há "),
  by: (name) => `por ${name}`,
  pausedFor: (duration) => `em pausa há ${duration}`,
  stillOffline: (days) => `Continua offline após ${days} ${plural("pt", days, { one: "dia", other: "dias" })}: remover ou corrigir?`,
  notCountedMedia: "Televisor, coluna ou consola, não contabilizado",
  showAllN: (n) => `Mostrar todos (${n})`,
  ignoredOrPaused: (n) => `${n} ${plural("pt", n, { one: "ignorado ou em pausa", other: "ignorados ou em pausa" })}`,
  chooseSensors: "Escolher sensores",
  unnamedDevice: (short) => `Dispositivo sem nome (${short})`,
  showLess: "Mostrar menos",
  resumeTitle: (name) => `Retomar ${name}?`,
  resumeBody: "O WatchFor volta a verificá-lo e alerta como antes.",
  reminder: (n) => `${n} ${plural("pt", n, { one: "elemento está silenciado", other: "elementos estão silenciados" })} há algum tempo`,
  review: "Rever",
  reminderDismiss: "Ocultar até algo mudar",
};

// Brazilian Portuguese: "você", watch = verificação, Availability = disponibilidade (as in strings_pt_br.py).
const ptBR: GoneStrings = {
  notInHa: "não existe mais no Home Assistant",
  goneLine: (name) => `${name} não está mais no Home Assistant (excluído, renomeado ou pareado de novo). O WatchFor parou de monitorá-lo.`,
  goneSummary: (n) => plural("pt-BR", n, { one: "Um sensor não está mais no Home Assistant", other: `${n} sensores não estão mais no Home Assistant` }),
  unprotected: {
    leak: "Agora nada está vigiando vazamentos de água ali.",
    smoke: "Agora nada está vigiando fumaça, gás ou CO ali.",
  },
  goneSame: (name, candidate) => `Parece que você pareou ${name} de novo: usar ${candidate}?`,
  goneMaybe: (candidate) => `Será que ${candidate} ficou no lugar dele?`,
  use: "Usar",
  replace: "Substituir…",
  remove: "Remover desta verificação",
  wait: "Aguardar um sensor",
  pickTitle: (name) => `Substituir ${name} por`,
  pickNone: "Ainda não há sensor do mesmo tipo. Pareie o novo e volte, ou deixe a verificação aguardar por ele.",
  showAll: "Mostrar todos deste tipo",
  cancel: "Cancelar",
  saved: "Salvo. A verificação reinicia.",
  failed: "Não foi possível alterar a verificação",
  repairsHint: "As mesmas opções estão em Configurações › Reparos.",
  waitingTitle: "Aguardando um sensor",
  waitingBody: "Esta verificação está sem sensor no momento. O monitor do WatchFor dela está pausado, com o histórico mantido. Pareie um sensor e escolha-o aqui: a verificação começa a monitorar na hora.",
  waitingFor: (names) => `Aguarda um substituto para: ${names}`,
  pickSensor: "Escolher um sensor…",
  pausedTitle: "Em pausa no WatchFor",
  pausedBody: "O Home Assistant não envia nada até você retomar este monitor no WatchFor.",
  turnedOff: "Você desativou este sensor. Parar de monitorá-lo?",
  stopWatching: "Parar de monitorar",
  cantReport: (integration, n) =>
    `${integration} não está em execução, então ${n} ${plural("pt-BR", n, { one: "sensor não consegue", other: "sensores não conseguem" })} se comunicar`,
  cantReportOff: (integration, n) =>
    `${integration} está desligada, então ${n} ${plural("pt-BR", n, { one: "sensor não consegue", other: "sensores não conseguem" })} se comunicar`,
  sensorsGone: (n) => `${n} ${plural("pt-BR", n, { one: "sensor sumiu", other: "sensores sumiram" })}`,
  pausedNoIncidents: "Em pausa no WatchFor: nenhum incidente até o monitor ser retomado.",
  stateWaiting: "Aguardando um sensor",
  statePaused: "Em pausa no WatchFor",
  z2mTitle: "Disponibilidade no Zigbee2MQTT",
  z2mBody: (n) =>
    `O Zigbee2MQTT não avisa quando um sensor a bateria fica em silêncio, então um sensor de vazamento sem bateria continuaria parecendo OK (${n} ${plural("pt-BR", n, { one: "sensor aqui depende", other: "sensores aqui dependem" })} disso). Ativar a disponibilidade?`,
  z2mTurnOn: "Ativar",
  z2mInZ2m: "Vou fazer isso no Zigbee2MQTT",
  z2mNotNow: "Agora não",
  z2mConfirmTitle: "Ativar a disponibilidade no Zigbee2MQTT?",
  z2mConfirmBody: (hours) =>
    `Assim, um dispositivo que para de se comunicar aparece como indisponível, e suas verificações percebem isso. Dispositivos a bateria que se comunicam raramente podem aparecer offline depois de cerca de ${hours} ${plural("pt-BR", hours, { one: "hora", other: "horas" })}; você pode mudar esse tempo no Zigbee2MQTT (Configurações › Disponibilidade). O Zigbee2MQTT precisa ser reiniciado para isso valer.`,
  z2mRestartTitle: "O Zigbee2MQTT precisa ser reiniciado",
  z2mRestartBody: "A disponibilidade passa a valer depois de reiniciar (cerca de 30 s sem Zigbee). O WatchFor trata isso como planejado: sem alertas, sem anúncios por voz.",
  z2mRestartNow: "Reiniciar agora",
  z2mLater: "Depois",
  z2mTurnedOn: "A disponibilidade está ativada. Passa a valer quando o Zigbee2MQTT reiniciar.",
  z2mRestarting: "O Zigbee2MQTT está reiniciando. Os dispositivos voltam em cerca de 30 s.",
  z2mFailed: (error) => `O Zigbee2MQTT não aceitou: ${error}`,
  silencedTitle: "Ignorados e pausados",
  silencedTip: "Tudo o que está silenciado, para nada ser esquecido: silenciados até voltarem a ficar online, ignorados de vez, aguardando um sensor, em pausa no WatchFor.",
  groupMuted: "Silenciados até voltarem a ficar online",
  groupIgnored: "Ignorados de vez",
  groupWaiting: "Aguardando um sensor",
  groupPaused: "Em pausa no WatchFor",
  stopIgnoring: "Parar de ignorar",
  countAgain: "Contar de novo",
  resume: "Retomar",
  // `when` is the card's relative time ("há 3 dias"), complete on its own.
  since: (when) => when,
  by: (name) => `por ${name}`,
  pausedFor: (duration) => `pausado há ${duration}`,
  stillOffline: (days) => `Ainda offline após ${days} ${plural("pt-BR", days, { one: "dia", other: "dias" })}: remover ou corrigir?`,
  notCountedMedia: "TV, alto-falante ou console, não contado",
  showAllN: (n) => `Mostrar todos (${n})`,
  ignoredOrPaused: (n) => `${n} ${plural("pt-BR", n, { one: "ignorado ou pausado", other: "ignorados ou pausados" })}`,
  chooseSensors: "Escolher sensores",
  unnamedDevice: (short) => `Dispositivo sem nome (${short})`,
  showLess: "Mostrar menos",
  resumeTitle: (name) => `Retomar ${name}?`,
  resumeBody: "O WatchFor volta a monitorá-lo e a alertar como antes.",
  reminder: (n) => `${n} ${plural("pt-BR", n, { one: "item está silenciado", other: "itens estão silenciados" })} há algum tempo`,
  review: "Revisar",
  reminderDismiss: "Ocultar até algo mudar",
};

const LANGS: Record<string, Partial<GoneStrings>> = { en, lt, de, nl, fr, pl, es, pt, "pt-BR": ptBR };

/** The texts in `language` (base language, then English, key by key). */
export function goneStrings(language: string | undefined): GoneStrings {
  const code = (language ?? "en").toLowerCase();
  const exact = Object.keys(LANGS).find((k) => k.toLowerCase() === code);
  const base = LANGS[exact ?? code.split("-")[0] ?? "en"] ?? {};
  return { ...en, ...base };
}
