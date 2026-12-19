/*
 * Card texts for a watch held after a restart (integration 0.7.1): the hold ends as soon as everything it reads that
 * reported before the restart is back, so the card counts what is back ("9 of 12 devices back") instead of a fixed
 * time. Kept apart from i18n.ts (like gone-i18n.ts): a language missing a text falls back to English.
 */

import { plural } from "./plural";

/** What the hold waits for (the integration's `back_unit`); anything else reads as devices. */
export type BackUnit = "devices" | "sensors";

export interface RestartStrings {
  /** On its tile and in Home health: "checking after restart · 9 of 12 devices back" (capitalised where it starts a line). */
  checkingBack(back: number, total: number, unit: BackUnit): string;
  /** Its dialog: judged once they are all back, and the latest time (none: left out). */
  pendBack(name: string, back: number, total: number, unit: BackUnit, time: string | null): string;
}

/** "9 of 12" stays on one line where the line wraps. */
const nb = (text: string): string => text.replace(/ /g, "\u00a0");

const en: RestartStrings = {
  checkingBack: (back, total, unit) =>
    `checking after restart · ${nb(`${back} of ${total}`)} ${plural("en", total, unit === "sensors" ? { one: "sensor", other: "sensors" } : { one: "device", other: "devices" })} back`,
  pendBack: (name, back, total, unit, time) =>
    `Home Assistant just restarted. ${name} is judged as soon as the ${unit === "sensors" ? "sensors that reported" : "devices that were online"} before are back (${back} of ${total} so far)${time ? `, at ${time} at the latest` : ""}.`,
};

const lt: RestartStrings = {
  checkingBack: (back, total, unit) =>
    `tikrinama po paleidimo · grįžo ${nb(`${back} iš ${total}`)} ${plural("lt", total, unit === "sensors" ? { one: "jutiklio", other: "jutiklių" } : { one: "prietaiso", other: "prietaisų" })}`,
  pendBack: (name, back, total, unit, time) =>
    `Home Assistant ką tik paleistas iš naujo. „${name}“ bus vertinama, kai grįš visi prieš tai veikę ${unit === "sensors" ? "jutikliai" : "prietaisai"} (kol kas ${back} iš ${total})${time ? `, vėliausiai ${time}` : ""}.`,
};

const de: RestartStrings = {
  checkingBack: (back, total, unit) =>
    `Prüfung nach Neustart · ${nb(`${back} von ${total}`)} ${plural("de", total, unit === "sensors" ? { one: "Sensor", other: "Sensoren" } : { one: "Gerät", other: "Geräten" })} zurück`,
  pendBack: (name, back, total, unit, time) =>
    `Home Assistant wurde gerade neu gestartet. ${name} wird bewertet, sobald die ${unit === "sensors" ? "Sensoren, die vorher gemeldet haben" : "Geräte, die vorher online waren"}, zurück sind (bisher ${back} von ${total})${time ? `, spätestens um ${time}` : ""}.`,
};

const nl: RestartStrings = {
  checkingBack: (back, total, unit) =>
    `controle na herstart · ${nb(`${back} van ${total}`)} ${plural("nl", total, unit === "sensors" ? { one: "sensor", other: "sensoren" } : { one: "apparaat", other: "apparaten" })} terug`,
  pendBack: (name, back, total, unit, time) =>
    `Home Assistant is net opnieuw gestart. ${name} wordt beoordeeld zodra de ${unit === "sensors" ? "sensoren die eerder meldden" : "apparaten die eerder online waren"} terug zijn (tot nu toe ${back} van ${total})${time ? `, uiterlijk om ${time}` : ""}.`,
};

const fr: RestartStrings = {
  checkingBack: (back, total, unit) =>
    `vérification après redémarrage · ${nb(`${back} ${plural("fr", back, unit === "sensors" ? { one: "capteur", other: "capteurs" } : { one: "appareil", other: "appareils" })}`)} ${nb(`sur ${total}`)} de retour`,
  pendBack: (name, back, total, unit, time) =>
    `Home Assistant vient de redémarrer. ${name} est évalué dès que les ${unit === "sensors" ? "capteurs qui envoyaient des mesures" : "appareils qui étaient en ligne"} avant sont de retour (${back} sur ${total} pour l'instant)${time ? `, au plus tard à ${time}` : ""}.`,
};

const pl: RestartStrings = {
  checkingBack: (back, total, unit) =>
    `sprawdzanie po restarcie · ${nb(`${back} z ${total}`)} ${plural("pl", total, unit === "sensors" ? { one: "czujnika", other: "czujników" } : { one: "urządzenia", other: "urządzeń" })} już działa`,
  pendBack: (name, back, total, unit, time) =>
    `Home Assistant właśnie się zrestartował. ${name} będzie oceniany, gdy wrócą ${unit === "sensors" ? "czujniki, które wcześniej przesyłały odczyty" : "urządzenia, które wcześniej były online"} (na razie ${back} z ${total})${time ? `, najpóźniej o ${time}` : ""}.`,
};

const es: RestartStrings = {
  checkingBack: (back, total, unit) =>
    `comprobando tras el reinicio · ${nb(`${back} de ${total}`)} ${plural("es", total, unit === "sensors" ? { one: "sensor", other: "sensores" } : { one: "dispositivo", other: "dispositivos" })} de vuelta`,
  pendBack: (name, back, total, unit, time) =>
    `Home Assistant acaba de reiniciarse. ${name} se evalúa en cuanto vuelvan los ${unit === "sensors" ? "sensores que informaban" : "dispositivos que estaban en línea"} antes (${back} de ${total} por ahora)${time ? `, a más tardar a las ${time}` : ""}.`,
};

const pt: RestartStrings = {
  checkingBack: (back, total, unit) =>
    `a verificar após o reinício · ${nb(`${back} de ${total}`)} ${plural("pt", total, unit === "sensors" ? { one: "sensor", other: "sensores" } : { one: "dispositivo", other: "dispositivos" })} de volta`,
  pendBack: (name, back, total, unit, time) =>
    `O Home Assistant acabou de reiniciar. ${name} é avaliado assim que voltarem os ${unit === "sensors" ? "sensores que comunicavam" : "dispositivos que estavam online"} antes (${back} de ${total} até agora)${time ? `, o mais tardar às ${time}` : ""}.`,
};

const ptBR: RestartStrings = {
  checkingBack: (back, total, unit) =>
    `verificando após o reinício · ${nb(`${back} de ${total}`)} ${plural("pt-BR", total, unit === "sensors" ? { one: "sensor", other: "sensores" } : { one: "dispositivo", other: "dispositivos" })} de volta`,
  pendBack: (name, back, total, unit, time) =>
    `O Home Assistant acabou de reiniciar. ${name} é avaliado assim que voltarem os ${unit === "sensors" ? "sensores que enviavam leituras" : "dispositivos que estavam online"} antes (${back} de ${total} até agora)${time ? `, no máximo às ${time}` : ""}.`,
};

export const RESTART_LANGS: Record<string, RestartStrings> = { en, lt, de, nl, fr, pl, es, pt, "pt-BR": ptBR };

/** The texts in `language` (its base language, else English). */
export function restartStrings(language: string | undefined): RestartStrings {
  const code = (language ?? "en").toLowerCase();
  const exact = Object.keys(RESTART_LANGS).find((k) => k.toLowerCase() === code);
  return RESTART_LANGS[exact ?? code.split("-")[0] ?? "en"] ?? en;
}
