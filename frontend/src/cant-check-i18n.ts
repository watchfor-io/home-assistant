/*
 * Card texts for a watch that can't check (integration 0.7): every sensor it checks has been unavailable for a
 * while. Kept apart from i18n.ts (like gone-i18n.ts): a language missing a text falls back to English.
 */

import { plural } from "./plural";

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
  since(time: string): string;
  /** A watch's tile in Home health. */
  state: string;
  /** In the watch's dialog: one sensor and since when. */
  sensorSince(name: string, time: string): string;
  /** Ignore's menu when other watches check the same sensors: ignoring is for all of them ("… in all watches (2)"). */
  ignoreShared(sensors: number, watches: number): string;
}

const en: CantCheckStrings = {
  headOne: (name) => `${name} can't check`,
  count: (n) => `${n} can't check`,
  line: (names) => `${names} can't check`,
  why: "their sensors are unavailable",
  whyOne: (n) => (n === 1 ? "its sensor is unavailable" : "its sensors are unavailable"),
  since: (time) => `since ${time}`,
  state: "Can't check",
  sensorSince: (name, time) => `${name} is unavailable since ${time}`,
  ignoreShared: (sensors, watches) => `Ignore ${sensors === 1 ? "this sensor" : "these sensors"} in all watches (${watches})`,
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
  ignoreShared: (sensors, watches) => `Ignoruoti ${plural("lt", sensors, { one: "šį jutiklį", other: "šiuos jutiklius" })} visose patikrose (${watches})`,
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
  ignoreShared: (sensors, watches) => `${sensors === 1 ? "Diesen Sensor" : "Diese Sensoren"} in allen Wächtern ignorieren (${watches})`,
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
  ignoreShared: (sensors, watches) => `${sensors === 1 ? "Deze sensor" : "Deze sensoren"} in alle bewakingen negeren (${watches})`,
};

const fr: CantCheckStrings = {
  headOne: (name) => `${name} ne peut pas vérifier`,
  count: (n) => `${n} ${plural("fr", n, { one: "ne peut", other: "ne peuvent" })} pas vérifier`,
  line: (names) => `${names} : vérification impossible`,
  why: "leurs capteurs sont indisponibles",
  whyOne: (n) => (n === 1 ? "son capteur est indisponible" : "ses capteurs sont indisponibles"),
  since: (time) => `depuis ${time}`,
  state: "Vérification impossible",
  sensorSince: (name, time) => `${name} est indisponible depuis ${time}`,
  ignoreShared: (sensors, watches) => `Ignorer ${plural("fr", sensors, { one: "ce capteur", other: "ces capteurs" })} dans toutes les surveillances (${watches})`,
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
  ignoreShared: (sensors, watches) => `Ignoruj ${sensors === 1 ? "ten czujnik" : "te czujniki"} we wszystkich obserwacjach (${watches})`,
};

const es: CantCheckStrings = {
  headOne: (name) => `${name} no puede comprobar`,
  count: (n) => `${n} ${plural("es", n, { one: "no puede", other: "no pueden" })} comprobar`,
  line: (names) => `${names}: no se puede comprobar`,
  why: "sus sensores no están disponibles",
  whyOne: (n) => (n === 1 ? "su sensor no está disponible" : "sus sensores no están disponibles"),
  since: (time) => `desde las ${time}`,
  state: "No se puede comprobar",
  sensorSince: (name, time) => `${name} no está disponible desde las ${time}`,
  ignoreShared: (sensors, watches) => `Ignorar ${sensors === 1 ? "este sensor" : "estos sensores"} en todas las vigilancias (${watches})`,
};

const pt: CantCheckStrings = {
  headOne: (name) => `${name} não consegue verificar`,
  count: (n) => `${n} ${plural("pt", n, { one: "não consegue", other: "não conseguem" })} verificar`,
  line: (names) => `${names}: sem verificação`,
  why: "os sensores estão indisponíveis",
  whyOne: (n) => (n === 1 ? "o sensor está indisponível" : "os sensores estão indisponíveis"),
  since: (time) => `desde as ${time}`,
  state: "Sem verificação",
  sensorSince: (name, time) => `${name} está indisponível desde as ${time}`,
  ignoreShared: (sensors, watches) => `Ignorar ${sensors === 1 ? "este sensor" : "estes sensores"} em todas as monitorizações (${watches})`,
};

const ptBR: CantCheckStrings = {
  ...pt,
  headOne: (name) => `${name} não consegue checar`,
  count: (n) => `${n} ${plural("pt-BR", n, { one: "não consegue", other: "não conseguem" })} checar`,
  line: (names) => `${names}: sem checagem`,
  since: (time) => `desde ${time}`,
  state: "Sem checagem",
  sensorSince: (name, time) => `${name} está indisponível desde ${time}`,
  ignoreShared: (sensors, watches) => `Ignorar ${plural("pt-BR", sensors, { one: "este sensor", other: "estes sensores" })} em todas as verificações (${watches})`,
};

export const CANT_CHECK_LANGS: Record<string, CantCheckStrings> = { en, lt, de, nl, fr, pl, es, pt, "pt-BR": ptBR };

/** The texts in `language` (its base language, else English). */
export function cantCheckStrings(language: string | undefined): CantCheckStrings {
  const code = (language ?? "en").toLowerCase();
  const exact = Object.keys(CANT_CHECK_LANGS).find((k) => k.toLowerCase() === code);
  return CANT_CHECK_LANGS[exact ?? code.split("-")[0] ?? "en"] ?? en;
}
