/*
 * Card texts for a watch held after a restart (integration 0.7.1): the hold ends as soon as everything it reads that
 * reported before the restart is back, so the card counts what is back ("9 of 12 devices back") instead of a fixed
 * time. Kept apart from i18n.ts (like gone-i18n.ts): a language missing a text falls back to English.
 */

import { clockOr } from "./format";
import { plural } from "./plural";

/** What the hold waits for (the integration's `back_unit`); anything else reads as devices. */
export type BackUnit = "devices" | "sensors";

export interface RestartStrings {
  /** On its tile and in Home health: "checking after restart · 9 of 12 devices back" (capitalised where it starts a line). */
  checkingBack(back: number, total: number, unit: BackUnit): string;
  /** Its dialog: judged once they are all back, and the latest time (none: left out). */
  pendBack(name: string, back: number, total: number, unit: BackUnit, time: string | null): string;
  /** QA: its dialog with nothing to wait for (0 of 0): judged in a moment, never "0 of 0" (the tile: "checking after restart"). */
  pendSoon(name: string, time: string | null): string;
  /**
   * 0.7.1 QA (one rule with the start's hold): bad, but not alerting yet by design (the Zigbee bridge's 2 min, a
   * watch's "for 10 minutes"): grey, "checking Zigbee2MQTT Bridge — offline, waiting 2 min" (capitalised where it
   * starts a line); `what` null: how it reads isn't known (private) or not the same for all.
   */
  graceLine(name: string, what: string | null, minutes: number): string;
  /** Its dialog: when WatchFor alerts if it still reads so (`time` null: in how many minutes). */
  pendGrace(name: string, what: string | null, minutes: number, time: string | null): string;
  /**
   * 0.7.4: its dialog for apps that should start at boot and are stopped (System health said "OK" for their 20
   * minutes): "Paradox Alarm Interface hasn't started yet (it should start at boot). If it's still stopped at 15:56,
   * WatchFor alerts." `started`: seen running since Home Assistant started (then "is stopped"); `count`: how many.
   */
  pendApp(name: string, count: number, started: boolean, minutes: number, time: string | null): string;
}

/** "9 of 12" stays on one line where the line wraps. */
const nb = (text: string): string => text.replace(/ /g, "\u00a0");

const en: RestartStrings = {
  checkingBack: (back, total, unit) =>
    `checking after restart · ${nb(`${back} of ${total}`)} ${plural("en", total, unit === "sensors" ? { one: "sensor", other: "sensors" } : { one: "device", other: "devices" })} back`,
  pendBack: (name, back, total, unit, time) =>
    `Home Assistant just restarted. ${name} is judged as soon as the ${unit === "sensors" ? "sensors that reported" : "devices that were online"} before are back (${back} of ${total} so far)${time ? `, at ${time} at the latest` : ""}.`,
  pendSoon: (name, time) =>
    `Home Assistant just restarted. ${name} is judged in a moment${time ? `, at ${time} at the latest` : ""}.`,
  graceLine: (name, what, minutes) => `checking ${name}${what ? ` — ${what},` : " —"} waiting ${nb(`${minutes} min`)}`,
  pendGrace: (name, what, minutes, time) =>
    `Checking ${name}${what ? ` — ${what}` : ""}. If it still is ${time ? `at ${time}` : `in ${nb(`${minutes} min`)}`}, WatchFor alerts.`,
  pendApp: (name, count, started, minutes, time) => {
    const one = count <= 1;
    const at = time ? `at ${time}` : `in ${nb(`${minutes} min`)}`;
    const now = started ? (one ? "is stopped" : "are stopped") : one ? "hasn't started yet" : "haven't started yet";
    return `${name} ${now} (${one ? "it" : "they"} should start at boot). If ${one ? "it's" : "they're"} still stopped ${at}, WatchFor alerts.`;
  },
};

const lt: RestartStrings = {
  checkingBack: (back, total, unit) =>
    `tikrinama po paleidimo · grįžo ${nb(`${back} iš ${total}`)} ${plural("lt", total, unit === "sensors" ? { one: "jutiklio", other: "jutiklių" } : { one: "prietaiso", other: "prietaisų" })}`,
  pendBack: (name, back, total, unit, time) =>
    `Home Assistant ką tik paleistas iš naujo. „${name}“ bus vertinama, kai grįš visi prieš tai veikę ${unit === "sensors" ? "jutikliai" : "prietaisai"} (kol kas ${back} iš ${total})${time ? `, vėliausiai ${time}` : ""}.`,
  pendSoon: (name, time) =>
    `Home Assistant ką tik paleistas iš naujo. „${name}“ bus vertinama netrukus${time ? `, vėliausiai ${time}` : ""}.`,
  graceLine: (name, what, minutes) => `tikrinama: ${name}${what ? ` – ${what},` : " –"} laukiama ${nb(`${minutes} min.`)}`,
  pendGrace: (name, what, minutes, time) =>
    `Tikrinama: ${name}${what ? ` – ${what}` : ""}. Jei taip bus ir ${time ?? `po ${nb(`${minutes} min.`)}`}, WatchFor įspės.`,
  pendApp: (name, count, started, minutes, time) => {
    const one = count <= 1;
    const at = time ?? `po ${nb(`${minutes} min.`)}`;
    const now = started ? (one ? "sustabdyta" : "sustabdytos") : "dar nepasileido";
    return `${name} ${now} (${one ? "ji turėtų" : "jos turėtų"} pasileisti kartu su sistema). Jei ${at} ${one ? "ji vis dar bus sustabdyta" : "jos vis dar bus sustabdytos"}, WatchFor įspės.`;
  },
};

const de: RestartStrings = {
  checkingBack: (back, total, unit) =>
    `Prüfung nach Neustart · ${nb(`${back} von ${total}`)} ${plural("de", total, unit === "sensors" ? { one: "Sensor", other: "Sensoren" } : { one: "Gerät", other: "Geräten" })} zurück`,
  pendBack: (name, back, total, unit, time) =>
    `Home Assistant wurde gerade neu gestartet. ${name} wird bewertet, sobald die ${unit === "sensors" ? "Sensoren, die vorher gemeldet haben" : "Geräte, die vorher online waren"}, zurück sind (bisher ${back} von ${total})${time ? `, spätestens ${clockOr(time, "um", "am")}` : ""}.`,
  pendSoon: (name, time) =>
    `Home Assistant wurde gerade neu gestartet. ${name} wird gleich bewertet${time ? `, spätestens ${clockOr(time, "um", "am")}` : ""}.`,
  graceLine: (name, what, minutes) => `wird geprüft: ${name}${what ? ` — ${what},` : " —"} ${nb(`${minutes} Min.`)} Wartezeit`,
  pendGrace: (name, what, minutes, time) =>
    `Wird geprüft: ${name}${what ? ` — ${what}` : ""}. Ist es ${time ? clockOr(time, "um", "am") : `in ${nb(`${minutes} Min.`)}`} noch so, alarmiert WatchFor.`,
  pendApp: (name, count, started, minutes, time) => {
    const one = count <= 1;
    const at = time ? clockOr(time, "um", "am") : `in ${nb(`${minutes} Min.`)}`;
    const now = started ? (one ? "ist gestoppt" : "sind gestoppt") : one ? "ist noch nicht gestartet" : "sind noch nicht gestartet";
    return `${name} ${now} (${one ? "sollte" : "sollten"} beim Systemstart starten). ${one ? "Ist sie" : "Sind sie"} ${at} noch gestoppt, alarmiert WatchFor.`;
  },
};

const nl: RestartStrings = {
  checkingBack: (back, total, unit) =>
    `controle na herstart · ${nb(`${back} van ${total}`)} ${plural("nl", total, unit === "sensors" ? { one: "sensor", other: "sensoren" } : { one: "apparaat", other: "apparaten" })} terug`,
  pendBack: (name, back, total, unit, time) =>
    `Home Assistant is net opnieuw gestart. ${name} wordt beoordeeld zodra de ${unit === "sensors" ? "sensoren die eerder meldden" : "apparaten die eerder online waren"} terug zijn (tot nu toe ${back} van ${total})${time ? `, uiterlijk ${clockOr(time, "om", "op")}` : ""}.`,
  pendSoon: (name, time) =>
    `Home Assistant is net opnieuw gestart. ${name} wordt zo meteen beoordeeld${time ? `, uiterlijk ${clockOr(time, "om", "op")}` : ""}.`,
  graceLine: (name, what, minutes) => `controle: ${name}${what ? ` — ${what},` : " —"} ${nb(`${minutes} min`)} wachten`,
  pendGrace: (name, what, minutes, time) =>
    `Controle: ${name}${what ? ` — ${what}` : ""}. Is het ${time ? clockOr(time, "om", "op") : `over ${nb(`${minutes} min`)}`} nog zo, dan waarschuwt WatchFor.`,
  pendApp: (name, count, started, minutes, time) => {
    const one = count <= 1;
    const at = time ? clockOr(time, "om", "op") : `over ${nb(`${minutes} min`)}`;
    const now = started ? (one ? "is gestopt" : "zijn gestopt") : one ? "is nog niet gestart" : "zijn nog niet gestart";
    return `${name} ${now} (${one ? "hoort" : "horen"} bij het opstarten te starten). ${one ? "Is hij" : "Zijn ze"} ${at} nog gestopt, dan waarschuwt WatchFor.`;
  },
};

const fr: RestartStrings = {
  checkingBack: (back, total, unit) =>
    `vérification après redémarrage · ${nb(`${back} ${plural("fr", back, unit === "sensors" ? { one: "capteur", other: "capteurs" } : { one: "appareil", other: "appareils" })}`)} ${nb(`sur ${total}`)} de retour`,
  pendBack: (name, back, total, unit, time) =>
    `Home Assistant vient de redémarrer. ${name} est évalué dès que les ${unit === "sensors" ? "capteurs qui envoyaient des mesures" : "appareils qui étaient en ligne"} avant sont de retour (${back} sur ${total} pour l'instant)${time ? `, au plus tard ${clockOr(time, "à", "le")}` : ""}.`,
  pendSoon: (name, time) =>
    `Home Assistant vient de redémarrer. ${name} est évalué dans un instant${time ? `, au plus tard ${clockOr(time, "à", "le")}` : ""}.`,
  graceLine: (name, what, minutes) => `vérification de ${name}${what ? ` — ${what},` : " —"} attente de ${nb(`${minutes} min`)}`,
  pendGrace: (name, what, minutes, time) =>
    `Vérification de ${name}${what ? ` — ${what}` : ""}. Si c'est toujours le cas ${time ? clockOr(time, "à", "le") : `dans ${nb(`${minutes} min`)}`}, WatchFor alerte.`,
  pendApp: (name, count, started, minutes, time) => {
    const one = count <= 1;
    const at = time ? clockOr(time, "à", "le") : `dans ${nb(`${minutes} min`)}`;
    const now = started ? (one ? "est arrêtée" : "sont arrêtées") : one ? "n'a pas encore démarré" : "n'ont pas encore démarré";
    return `${name} ${now} (${one ? "elle devrait" : "elles devraient"} démarrer avec le système). Si ${one ? "elle est" : "elles sont"} toujours ${one ? "arrêtée" : "arrêtées"} ${at}, WatchFor alerte.`;
  },
};

const pl: RestartStrings = {
  checkingBack: (back, total, unit) =>
    `sprawdzanie po restarcie · ${nb(`${back} z ${total}`)} ${plural("pl", total, unit === "sensors" ? { one: "czujnika", other: "czujników" } : { one: "urządzenia", other: "urządzeń" })} już działa`,
  pendBack: (name, back, total, unit, time) =>
    `Home Assistant właśnie się zrestartował. ${name} będzie oceniany, gdy wrócą ${unit === "sensors" ? "czujniki, które wcześniej przesyłały odczyty" : "urządzenia, które wcześniej były online"} (na razie ${back} z ${total})${time ? `, najpóźniej ${clockOr(time, "o", "")}` : ""}.`,
  pendSoon: (name, time) =>
    `Home Assistant właśnie się zrestartował. ${name} będzie oceniany za chwilę${time ? `, najpóźniej ${clockOr(time, "o", "")}` : ""}.`,
  graceLine: (name, what, minutes) => `sprawdzanie: ${name}${what ? ` — ${what},` : " —"} czekanie ${nb(`${minutes} min`)}`,
  pendGrace: (name, what, minutes, time) =>
    `Sprawdzanie: ${name}${what ? ` — ${what}` : ""}. Jeśli ${time ? clockOr(time, "o", "") : `za ${nb(`${minutes} min`)}`} nadal tak będzie, WatchFor zaalarmuje.`,
  pendApp: (name, count, started, minutes, time) => {
    const one = count <= 1;
    const at = time ? clockOr(time, "o", "") : `za ${nb(`${minutes} min`)}`;
    const now = started ? (one ? "jest zatrzymana" : "są zatrzymane") : one ? "jeszcze się nie uruchomiła" : "jeszcze się nie uruchomiły";
    return `${name}: ${now} (${one ? "powinna" : "powinny"} uruchamiać się przy starcie systemu). Jeśli ${at} ${one ? "nadal będzie zatrzymana" : "nadal będą zatrzymane"}, WatchFor zaalarmuje.`;
  },
};

const es: RestartStrings = {
  checkingBack: (back, total, unit) =>
    `comprobando tras el reinicio · ${nb(`${back} de ${total}`)} ${plural("es", total, unit === "sensors" ? { one: "sensor", other: "sensores" } : { one: "dispositivo", other: "dispositivos" })} de vuelta`,
  pendBack: (name, back, total, unit, time) =>
    `Home Assistant acaba de reiniciarse. ${name} se evalúa en cuanto vuelvan los ${unit === "sensors" ? "sensores que informaban" : "dispositivos que estaban en línea"} antes (${back} de ${total} por ahora)${time ? `, a más tardar ${clockOr(time, "a las", "el")}` : ""}.`,
  pendSoon: (name, time) =>
    `Home Assistant acaba de reiniciarse. ${name} se evalúa en un momento${time ? `, a más tardar ${clockOr(time, "a las", "el")}` : ""}.`,
  graceLine: (name, what, minutes) => `comprobando ${name}${what ? ` — ${what},` : " —"} esperando ${nb(`${minutes} min`)}`,
  pendGrace: (name, what, minutes, time) =>
    `Comprobando ${name}${what ? ` — ${what}` : ""}. Si sigue así ${time ? clockOr(time, "a las", "el") : `en ${nb(`${minutes} min`)}`}, WatchFor avisa.`,
  pendApp: (name, count, started, minutes, time) => {
    const one = count <= 1;
    const at = time ? clockOr(time, "a las", "el") : `en ${nb(`${minutes} min`)}`;
    const now = started ? (one ? "está detenida" : "están detenidas") : one ? "aún no se ha iniciado" : "aún no se han iniciado";
    return `${name} ${now} (${one ? "debería" : "deberían"} iniciarse con el sistema). Si ${one ? "sigue detenida" : "siguen detenidas"} ${at}, WatchFor avisa.`;
  },
};

const pt: RestartStrings = {
  checkingBack: (back, total, unit) =>
    `a verificar após o reinício · ${nb(`${back} de ${total}`)} ${plural("pt", total, unit === "sensors" ? { one: "sensor", other: "sensores" } : { one: "dispositivo", other: "dispositivos" })} de volta`,
  pendBack: (name, back, total, unit, time) =>
    `O Home Assistant acabou de reiniciar. ${name} é avaliado assim que voltarem os ${unit === "sensors" ? "sensores que comunicavam" : "dispositivos que estavam online"} antes (${back} de ${total} até agora)${time ? `, o mais tardar ${clockOr(time, "às", "a")}` : ""}.`,
  pendSoon: (name, time) =>
    `O Home Assistant acabou de reiniciar. ${name} é avaliado dentro de momentos${time ? `, o mais tardar ${clockOr(time, "às", "a")}` : ""}.`,
  graceLine: (name, what, minutes) => `a verificar ${name}${what ? ` — ${what},` : " —"} a aguardar ${nb(`${minutes} min`)}`,
  pendGrace: (name, what, minutes, time) =>
    `A verificar ${name}${what ? ` — ${what}` : ""}. Se continuar assim ${time ? clockOr(time, "às", "a") : `daqui a ${nb(`${minutes} min`)}`}, o WatchFor alerta.`,
  pendApp: (name, count, started, minutes, time) => {
    const one = count <= 1;
    const at = time ? clockOr(time, "às", "a") : `daqui a ${nb(`${minutes} min`)}`;
    const now = started ? (one ? "está parada" : "estão paradas") : one ? "ainda não arrancou" : "ainda não arrancaram";
    return `${name} ${now} (${one ? "devia" : "deviam"} iniciar com o sistema). Se ${one ? "continuar parada" : "continuarem paradas"} ${at}, o WatchFor alerta.`;
  },
};

const ptBR: RestartStrings = {
  checkingBack: (back, total, unit) =>
    `verificando após o reinício · ${nb(`${back} de ${total}`)} ${plural("pt-BR", total, unit === "sensors" ? { one: "sensor", other: "sensores" } : { one: "dispositivo", other: "dispositivos" })} de volta`,
  pendBack: (name, back, total, unit, time) =>
    `O Home Assistant acabou de reiniciar. ${name} é avaliado assim que voltarem os ${unit === "sensors" ? "sensores que enviavam leituras" : "dispositivos que estavam online"} antes (${back} de ${total} até agora)${time ? `, no máximo ${clockOr(time, "às", "em")}` : ""}.`,
  pendSoon: (name, time) =>
    `O Home Assistant acabou de reiniciar. ${name} é avaliado em instantes${time ? `, no máximo ${clockOr(time, "às", "em")}` : ""}.`,
  graceLine: (name, what, minutes) => `verificando ${name}${what ? ` — ${what},` : " —"} aguardando ${nb(`${minutes} min`)}`,
  pendGrace: (name, what, minutes, time) =>
    `Verificando ${name}${what ? ` — ${what}` : ""}. Se continuar assim ${time ? clockOr(time, "às", "em") : `em ${nb(`${minutes} min`)}`}, o WatchFor alerta.`,
  pendApp: (name, count, started, minutes, time) => {
    const one = count <= 1;
    const at = time ? clockOr(time, "às", "em") : `em ${nb(`${minutes} min`)}`;
    const now = started ? (one ? "está parado" : "estão parados") : one ? "ainda não iniciou" : "ainda não iniciaram";
    return `${name} ${now} (${one ? "deveria" : "deveriam"} iniciar com o sistema). Se ${one ? "continuar parado" : "continuarem parados"} ${at}, o WatchFor alerta.`;
  },
};

export const RESTART_LANGS: Record<string, RestartStrings> = { en, lt, de, nl, fr, pl, es, pt, "pt-BR": ptBR };

/** The texts in `language` (its base language, else English). */
export function restartStrings(language: string | undefined): RestartStrings {
  const code = (language ?? "en").toLowerCase();
  const exact = Object.keys(RESTART_LANGS).find((k) => k.toLowerCase() === code);
  return RESTART_LANGS[exact ?? code.split("-")[0] ?? "en"] ?? en;
}
