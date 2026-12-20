/*
 * Card texts for a watch that can't check (integration 0.7): every sensor it checks has been unavailable for a
 * while. Kept apart from i18n.ts (like gone-i18n.ts): a language missing a text falls back to English.
 */

import { isClockOnly } from "./format";
import { plural } from "./plural";
import { gluedOnce } from "./nbsp";

/** 0.7.2 QA final 4: "desde las 23:46" today, "desde el 20 dic, 23:46" with its date (as Needs attention says). */
const desdeEs = (time: string): string => (isClockOnly(time) ? `desde las ${time}` : `desde el ${time}`);
/** "desde as 23:46" today, "desde 20/12, 23:46" with its date. */
const desdePt = (time: string): string => (isClockOnly(time) ? `desde as ${time}` : `desde ${time}`);
/** "depuis 23:46" today, "depuis le 20 déc., 23:46" with its date. */
const depuisFr = (time: string): string => (isClockOnly(time) ? `depuis ${time}` : `depuis le ${time}`);

export interface CantCheckStrings {
  /** The headline for one watch: "Water leak can't check". */
  headOne(name: string): string;
  /** Beside other news, and on the Home health tile: "3 can't check". */
  count(n: number): string;
  /** The grouped line: "Water leak, Freezer too warm +1 can't check". */
  line(names: string): string;
  /** Why, for several watches. */
  why: string;
  /** Why, for one watch with `n` sensors. */
  whyOne(n: number): string;
  /** "since 23:46"; 0.7.2 QA final 4: before a date in its own form where the words need it ("desde el 20 dic, 23:46"). */
  since(time: string): string;
  /** A watch's tile in Home health. */
  state: string;
  /** In the watch's dialog: one sensor and since when. */
  sensorSince(name: string, time: string): string;
  /** 0.7.2 QA: its integration keeps it from reporting: "… is unavailable since 02:41: Zigbee2MQTT isn't running". */
  sensorSinceCause(name: string, time: string, cause: string): string;
  /** Ignore's menu when other watches check the same sensors: ignoring is for all of them ("… in all watches (2)"). */
  ignoreShared(sensors: number, watches: number): string;
  /** QA: Ignore names the sensor, with its watch as context ("Bathroom leak sensor in Water leak"). */
  sensorIn(sensors: string, watch: string): string;
  /** QA: after Ignore, the line names the sensor (with Undo). */
  ignoredUntilBack(sensors: string): string;
  ignoredFor24h(sensors: string): string;
  ignoredForGood(sensors: string, watch: string): string;
  /** QA: Ignored & paused, a mute with an end ("until 3:07 AM"), apart from "until back online". */
  groupMutedFor: string;
  /** QA 3, a watch's dialog: why it can't check ("sensor offline", never "Failing"). */
  offline(n: number): string;
  /** QA, Home health's line: "3 sensors unavailable" (more than two watches waiting on unavailable sensors). */
  unavailableCount(n: number): string;
  /** QA (safety), an alarm held while its sensor can't report: "Wet when last seen" (its last reading; "Alarm" without one). */
  heldLast(last: string | null): string;
  /** …"offline" (one sensor) or "2 offline"; "since 07:07" follows. */
  heldOffline(n: number): string;
  /** 0.7.1 QA: …online without a number ("nan", "inf"): "no reading" (one sensor) or "2 with no reading"; never "offline". */
  heldNoReading(n: number): string;
}

/** "wet" → "Wet" (a reading at the start of a line). */
const cap = (text: string): string => text.charAt(0).toUpperCase() + text.slice(1);

const en: CantCheckStrings = {
  headOne: (name) => `${name} can't check`,
  count: (n) => `${n} can't check`,
  line: (names) => `${names} can't check`,
  why: "their sensors are unavailable",
  whyOne: (n) => (n === 1 ? "its sensor is unavailable" : "its sensors are unavailable"),
  since: (time) => `since ${time}`,
  state: "Can't check",
  sensorSince: (name, time) => `${name} is unavailable since ${time}`,
  sensorSinceCause: (name, time, cause) => `${name} is unavailable since ${time}: ${cause} isn't running`,
  ignoreShared: (sensors, watches) => `Ignore ${sensors === 1 ? "this sensor" : "these sensors"} in all watches (${watches})`,
  sensorIn: (sensors, watch) => `${sensors} in ${watch}`,
  ignoredUntilBack: (sensors) => `${sensors} ignored until it's back`,
  ignoredFor24h: (sensors) => `${sensors} ignored for 24 hours`,
  ignoredForGood: (sensors, watch) => `${sensors} ignored — ${watch} has no sensors left to check`,
  groupMutedFor: "Ignored for 24 h",
  offline: (n) => (n === 1 ? "sensor offline" : "sensors offline"),
  unavailableCount: (n) => `${n} ${plural("en", n, { one: "sensor", other: "sensors" })} unavailable`,
  heldLast: (last) => (last ? `${cap(last)} when last seen` : "Alarm when last seen"),
  heldOffline: (n) => (n === 1 ? "offline" : `${n} offline`),
  heldNoReading: (n) => (n === 1 ? "no reading" : `${n} with no reading`),
};

const lt: CantCheckStrings = {
  headOne: (name) => `${name}: negalima patikrinti`,
  count: (n) => `${n} negalima patikrinti`,
  line: (names) => `${names}: negalima patikrinti`,
  why: "jų jutikliai nepasiekiami",
  whyOne: (n) => (n === 1 ? "jutiklis nepasiekiamas" : "jutikliai nepasiekiami"),
  since: (time) => `nuo ${time}`,
  state: "Negalima patikrinti",
  sensorSince: (name, time) => `${name} nepasiekiamas nuo ${time}`,
  sensorSinceCause: (name, time, cause) => `${name} nepasiekiamas nuo ${time}: ${cause} neveikia`,
  ignoreShared: (sensors, watches) => `Ignoruoti ${plural("lt", sensors, { one: "šį jutiklį", other: "šiuos jutiklius" })} visose patikrose (${watches})`,
  sensorIn: (sensors, watch) => `${sensors} (${watch})`,
  ignoredUntilBack: (sensors) => `${sensors}: ignoruojama, kol vėl veiks`,
  ignoredFor24h: (sensors) => `${sensors}: ignoruojama 24 valandas`,
  ignoredForGood: (sensors, watch) => `${sensors}: ignoruojama — patikrai „${watch}“ neliko jutiklių`,
  groupMutedFor: "Ignoruojama 24 val.",
  offline: (n) => (n === 1 ? "jutiklis be ryšio" : "jutikliai be ryšio"),
  unavailableCount: (n) => `${n} ${plural("lt", n, { one: "jutiklis nepasiekiamas", few: "jutikliai nepasiekiami", other: "jutiklių nepasiekiama" })}`,
  heldLast: (last) => `Paskutinį kartą: ${last ?? "aliarmas"}`,
  heldOffline: (n) => (n === 1 ? "be ryšio" : `${n} be ryšio`),
  heldNoReading: (n) => (n === 1 ? "be rodmens" : `${n} be rodmenų`),
};

const de: CantCheckStrings = {
  headOne: (name) => `${name} kann nicht prüfen`,
  count: (n) => `${n} ${plural("de", n, { one: "kann", other: "können" })} nicht prüfen`,
  line: (names) => `${names}: Prüfen nicht möglich`,
  why: "ihre Sensoren sind nicht verfügbar",
  whyOne: (n) => (n === 1 ? "sein Sensor ist nicht verfügbar" : "seine Sensoren sind nicht verfügbar"),
  since: (time) => `seit ${time}`,
  state: "Prüfen nicht möglich",
  sensorSince: (name, time) => `${name} ist seit ${time} nicht verfügbar`,
  sensorSinceCause: (name, time, cause) => `${name} ist seit ${time} nicht verfügbar: ${cause} läuft nicht`,
  ignoreShared: (sensors, watches) => `${sensors === 1 ? "Diesen Sensor" : "Diese Sensoren"} in allen Wächtern ignorieren (${watches})`,
  sensorIn: (sensors, watch) => `${sensors} in ${watch}`,
  ignoredUntilBack: (sensors) => `${sensors} ignoriert, bis er wieder da ist`,
  ignoredFor24h: (sensors) => `${sensors} 24 Stunden ignoriert`,
  ignoredForGood: (sensors, watch) => `${sensors} ignoriert — ${watch} hat keine Sensoren mehr zu prüfen`,
  groupMutedFor: "24 Std. ignoriert",
  offline: (n) => (n === 1 ? "Sensor offline" : "Sensoren offline"),
  unavailableCount: (n) => `${n} ${plural("de", n, { one: "Sensor", other: "Sensoren" })} nicht verfügbar`,
  heldLast: (last) => `Zuletzt: ${last ?? "Alarm"}`,
  heldOffline: (n) => (n === 1 ? "offline" : `${n} offline`),
  heldNoReading: (n) => (n === 1 ? "kein Messwert" : `${n} ohne Messwert`),
};

const nl: CantCheckStrings = {
  headOne: (name) => `${name} kan niet controleren`,
  count: (n) => `${n} ${plural("nl", n, { one: "kan", other: "kunnen" })} niet controleren`,
  line: (names) => `${names}: controleren lukt niet`,
  why: "hun sensoren zijn niet beschikbaar",
  whyOne: (n) => (n === 1 ? "de sensor is niet beschikbaar" : "de sensoren zijn niet beschikbaar"),
  since: (time) => `sinds ${time}`,
  state: "Kan niet controleren",
  sensorSince: (name, time) => `${name} is sinds ${time} niet beschikbaar`,
  sensorSinceCause: (name, time, cause) => `${name} is sinds ${time} niet beschikbaar: ${cause} draait niet`,
  ignoreShared: (sensors, watches) => `${sensors === 1 ? "Deze sensor" : "Deze sensoren"} in alle bewakingen negeren (${watches})`,
  sensorIn: (sensors, watch) => `${sensors} in ${watch}`,
  ignoredUntilBack: (sensors) => `${sensors} genegeerd tot hij terug is`,
  ignoredFor24h: (sensors) => `${sensors} 24 uur genegeerd`,
  ignoredForGood: (sensors, watch) => `${sensors} genegeerd — ${watch} heeft geen sensoren meer om te controleren`,
  groupMutedFor: "24 u genegeerd",
  offline: (n) => (n === 1 ? "sensor offline" : "sensoren offline"),
  unavailableCount: (n) => `${n} ${plural("nl", n, { one: "sensor", other: "sensoren" })} niet beschikbaar`,
  heldLast: (last) => `Laatst gezien: ${last ?? "alarm"}`,
  heldOffline: (n) => (n === 1 ? "offline" : `${n} offline`),
  heldNoReading: (n) => (n === 1 ? "geen meetwaarde" : `${n} zonder meetwaarde`),
};

const fr: CantCheckStrings = {
  headOne: (name) => `${name} ne peut pas vérifier`,
  count: (n) => `${n} ${plural("fr", n, { one: "ne peut", other: "ne peuvent" })} pas vérifier`,
  line: (names) => `${names} : vérification impossible`,
  why: "leurs capteurs sont indisponibles",
  whyOne: (n) => (n === 1 ? "son capteur est indisponible" : "ses capteurs sont indisponibles"),
  since: depuisFr,
  state: "Vérification impossible",
  sensorSince: (name, time) => `${name} est indisponible ${depuisFr(time)}`,
  sensorSinceCause: (name, time, cause) => `${name} est indisponible ${depuisFr(time)}\u00a0: ${cause} ne fonctionne pas`,
  ignoreShared: (sensors, watches) => `Ignorer ${plural("fr", sensors, { one: "ce capteur", other: "ces capteurs" })} dans toutes les surveillances (${watches})`,
  sensorIn: (sensors, watch) => `${sensors} dans ${watch}`,
  ignoredUntilBack: (sensors) => `${sensors} ignoré jusqu'à son retour`,
  ignoredFor24h: (sensors) => `${sensors} ignoré pendant 24 heures`,
  ignoredForGood: (sensors, watch) => `${sensors} ignoré — ${watch} n'a plus aucun capteur à vérifier`,
  groupMutedFor: "Ignorés pendant 24 h",
  offline: (n) => (n === 1 ? "capteur hors ligne" : "capteurs hors ligne"),
  unavailableCount: (n) => `${n} ${plural("fr", n, { one: "capteur indisponible", other: "capteurs indisponibles" })}`,
  heldLast: (last) => (last ? `${cap(last)} au dernier relevé` : "Alarme au dernier relevé"),
  heldOffline: (n) => (n === 1 ? "hors ligne" : `${n} hors ligne`),
  heldNoReading: (n) => (n === 1 ? "aucune mesure" : `${n} sans mesure`),
};

const pl: CantCheckStrings = {
  headOne: (name) => `${name}: nie można sprawdzić`,
  count: (n) => `${n} ${plural("pl", n, { one: "nie może", few: "nie mogą", other: "nie może" })} sprawdzać`,
  line: (names) => `${names}: nie można sprawdzić`,
  why: "ich czujniki są niedostępne",
  whyOne: (n) => (n === 1 ? "czujnik jest niedostępny" : "czujniki są niedostępne"),
  since: (time) => `od ${time}`,
  state: "Nie można sprawdzić",
  sensorSince: (name, time) => `${name}: niedostępny od ${time}`,
  sensorSinceCause: (name, time, cause) => `${name}: niedostępny od ${time}, ${cause} nie działa`,
  ignoreShared: (sensors, watches) => `Ignoruj ${sensors === 1 ? "ten czujnik" : "te czujniki"} we wszystkich obserwacjach (${watches})`,
  sensorIn: (sensors, watch) => `${sensors} w: ${watch}`,
  ignoredUntilBack: (sensors) => `${sensors}: ignorowany do powrotu`,
  ignoredFor24h: (sensors) => `${sensors}: ignorowany przez 24 godziny`,
  ignoredForGood: (sensors, watch) => `${sensors}: ignorowany — ${watch} nie ma już czujników do sprawdzenia`,
  groupMutedFor: "Ignorowane przez 24 h",
  offline: (n) => (n === 1 ? "czujnik offline" : "czujniki offline"),
  unavailableCount: (n) => `${n} ${plural("pl", n, { one: "czujnik niedostępny", few: "czujniki niedostępne", other: "czujników niedostępnych" })}`,
  heldLast: (last) => `Ostatnio: ${last ?? "alarm"}`,
  heldOffline: (n) => (n === 1 ? "offline" : `${n} offline`),
  heldNoReading: (n) => (n === 1 ? "brak odczytu" : `${n} bez odczytu`),
};

const es: CantCheckStrings = {
  headOne: (name) => `${name} no puede comprobar`,
  count: (n) => `${n} ${plural("es", n, { one: "no puede", other: "no pueden" })} comprobar`,
  line: (names) => `${names}: no se puede comprobar`,
  why: "sus sensores no están disponibles",
  whyOne: (n) => (n === 1 ? "su sensor no está disponible" : "sus sensores no están disponibles"),
  since: desdeEs,
  state: "No se puede comprobar",
  sensorSince: (name, time) => `${name} no está disponible ${desdeEs(time)}`,
  sensorSinceCause: (name, time, cause) => `${name} no está disponible ${desdeEs(time)}: ${cause} no está funcionando`,
  ignoreShared: (sensors, watches) => `Ignorar ${sensors === 1 ? "este sensor" : "estos sensores"} en todas las vigilancias (${watches})`,
  sensorIn: (sensors, watch) => `${sensors} en ${watch}`,
  ignoredUntilBack: (sensors) => `${sensors} ignorado hasta que vuelva`,
  ignoredFor24h: (sensors) => `${sensors} ignorado durante 24 horas`,
  ignoredForGood: (sensors, watch) => `${sensors} ignorado — a ${watch} no le quedan sensores que comprobar`,
  groupMutedFor: "Ignorados durante 24 h",
  offline: (n) => (n === 1 ? "sensor sin conexión" : "sensores sin conexión"),
  unavailableCount: (n) => `${n} ${plural("es", n, { one: "sensor no disponible", other: "sensores no disponibles" })}`,
  heldLast: (last) => (last ? `${cap(last)} la última vez` : "Alarma la última vez"),
  heldOffline: (n) => (n === 1 ? "sin conexión" : `${n} sin conexión`),
  heldNoReading: (n) => (n === 1 ? "sin lectura" : `${n} sin lectura`),
};

const pt: CantCheckStrings = {
  headOne: (name) => `${name} não consegue verificar`,
  count: (n) => `${n} ${plural("pt", n, { one: "não consegue", other: "não conseguem" })} verificar`,
  line: (names) => `${names}: sem verificação`,
  why: "os sensores estão indisponíveis",
  whyOne: (n) => (n === 1 ? "o sensor está indisponível" : "os sensores estão indisponíveis"),
  since: desdePt,
  state: "Sem verificação",
  sensorSince: (name, time) => `${name} está indisponível ${desdePt(time)}`,
  sensorSinceCause: (name, time, cause) => `${name} está indisponível ${desdePt(time)}: ${cause} não está em execução`,
  ignoreShared: (sensors, watches) => `Ignorar ${sensors === 1 ? "este sensor" : "estes sensores"} em todas as monitorizações (${watches})`,
  sensorIn: (sensors, watch) => `${sensors} em ${watch}`,
  ignoredUntilBack: (sensors) => `${sensors} ignorado até voltar`,
  ignoredFor24h: (sensors) => `${sensors} ignorado durante 24 horas`,
  ignoredForGood: (sensors, watch) => `${sensors} ignorado — ${watch} já não tem sensores para verificar`,
  groupMutedFor: "Ignorados durante 24 h",
  offline: (n) => (n === 1 ? "sensor sem ligação" : "sensores sem ligação"),
  unavailableCount: (n) => `${n} ${plural("pt", n, { one: "sensor indisponível", other: "sensores indisponíveis" })}`,
  heldLast: (last) => (last ? `${cap(last)} da última vez` : "Alarme da última vez"),
  heldOffline: (n) => (n === 1 ? "sem ligação" : `${n} sem ligação`),
  heldNoReading: (n) => (n === 1 ? "sem leitura" : `${n} sem leitura`),
};

const ptBR: CantCheckStrings = {
  ...pt,
  headOne: (name) => `${name} não consegue checar`,
  count: (n) => `${n} ${plural("pt-BR", n, { one: "não consegue", other: "não conseguem" })} checar`,
  line: (names) => `${names}: sem checagem`,
  since: (time) => `desde ${time}`,
  state: "Sem checagem",
  sensorSince: (name, time) => `${name} está indisponível desde ${time}`,
  sensorSinceCause: (name, time, cause) => `${name} está indisponível desde ${time}: ${cause} não está em execução`,
  ignoreShared: (sensors, watches) => `Ignorar ${plural("pt-BR", sensors, { one: "este sensor", other: "estes sensores" })} em todas as verificações (${watches})`,
  sensorIn: (sensors, watch) => `${sensors} em ${watch}`,
  ignoredUntilBack: (sensors) => `${sensors} ignorado até voltar`,
  ignoredFor24h: (sensors) => `${sensors} ignorado por 24 horas`,
  ignoredForGood: (sensors, watch) => `${sensors} ignorado — ${watch} não tem mais sensores para verificar`,
  groupMutedFor: "Ignorados por 24 h",
  offline: (n) => (n === 1 ? "sensor sem conexão" : "sensores sem conexão"),
  unavailableCount: (n) => `${n} ${plural("pt-BR", n, { one: "sensor indisponível", other: "sensores indisponíveis" })}`,
  heldLast: (last) => (last ? `${cap(last)} da última vez` : "Alarme da última vez"),
  heldOffline: (n) => (n === 1 ? "sem conexão" : `${n} sem conexão`),
  heldNoReading: (n) => (n === 1 ? "sem leitura" : `${n} sem leitura`),
};

export const CANT_CHECK_LANGS: Record<string, CantCheckStrings> = { en, lt, de, nl, fr, pl, es, pt, "pt-BR": ptBR };

/** The texts in `language` (its base language, else English). */

const glued = gluedOnce<CantCheckStrings>();
export function cantCheckStrings(language: string | undefined): CantCheckStrings {
  const code = (language ?? "en").toLowerCase();
  const exact = Object.keys(CANT_CHECK_LANGS).find((k) => k.toLowerCase() === code);
  return glued(CANT_CHECK_LANGS[exact ?? code.split("-")[0] ?? "en"] ?? en);
}
