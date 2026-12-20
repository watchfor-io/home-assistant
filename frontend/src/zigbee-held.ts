/*
 * 0.7.2 (QA): while a Zigbee coordinator can't speak (Zigbee2MQTT Bridge offline, ZHA not running), what it hides keeps
 * its last verdict: Device health's devices, a watch's sensors. One muted line says so in the card's language, wherever
 * the held verdict shows (the watch's dialog, its Needs attention row): "Zigbee2MQTT Bridge offline: 5 devices not
 * checked" (0.7.2 QA: no "last known state shown", which promised a value the card doesn't show; in the dialog it is
 * the one line about it). The integration sends the coordinator's name and the count (`zigbee_held`), past
 * the coordinator's 2-minute grace only. Kept apart from i18n.ts (like restart-i18n.ts): a language missing falls back
 * to English.
 */

import { glueText } from "./nbsp";
import { type Forms, plural } from "./plural";
import type { WfWatch, WfZigbeeHeld } from "./types";

type Unit = WfZigbeeHeld["unit"];

interface HeldWords {
  /** 0.7.2 QA: a watch otherwise OK, some of it held: "Not checked: 6 of 7 (Zigbee2MQTT Bridge offline)". */
  of(n: number, total: number, names: string): string;
  /** "Zigbee2MQTT Bridge offline: 5 devices not checked" (`what`: from `what`). */
  line(name: string, what: string): string;
  /** "5 devices not checked", "1 sensor not checked": the count with its noun, agreeing. */
  what: Record<Unit, Forms>;
}

/** The count and its noun stay together where the line wraps. */
const NB = " ";

const en: HeldWords = {
  of: (n, total, names) => `Not checked: ${n} of ${total} (${names} offline)`,
  line: (name, what) => `${name} offline: ${what}`,
  what: {
    devices: { one: `{n}${NB}device not checked`, other: `{n}${NB}devices not checked` },
    sensors: { one: `{n}${NB}sensor not checked`, other: `{n}${NB}sensors not checked` },
  },
};

const lt: HeldWords = {
  of: (n, total, names) => `Netikrinama: ${n} iš ${total} (${names} – nėra ryšio)`,
  line: (name, what) => `${name} – nėra ryšio: ${what}`,
  what: {
    devices: { one: `{n}${NB}prietaisas netikrinamas`, few: `{n}${NB}prietaisai netikrinami`, other: `{n}${NB}prietaisų netikrinama` },
    sensors: { one: `{n}${NB}jutiklis netikrinamas`, few: `{n}${NB}jutikliai netikrinami`, other: `{n}${NB}jutiklių netikrinama` },
  },
};

const de: HeldWords = {
  of: (n, total, names) => `Nicht geprüft: ${n} von ${total} (${names} offline)`,
  line: (name, what) => `${name} offline: ${what}`,
  what: {
    devices: { one: `{n}${NB}Gerät nicht geprüft`, other: `{n}${NB}Geräte nicht geprüft` },
    sensors: { one: `{n}${NB}Sensor nicht geprüft`, other: `{n}${NB}Sensoren nicht geprüft` },
  },
};

const nl: HeldWords = {
  of: (n, total, names) => `Niet gecontroleerd: ${n} van ${total} (${names} offline)`,
  line: (name, what) => `${name} offline: ${what}`,
  what: {
    devices: { one: `{n}${NB}apparaat niet gecontroleerd`, other: `{n}${NB}apparaten niet gecontroleerd` },
    sensors: { one: `{n}${NB}sensor niet gecontroleerd`, other: `{n}${NB}sensoren niet gecontroleerd` },
  },
};

const fr: HeldWords = {
  of: (n, total, names) => `Non vérifiés${NB}: ${n} sur ${total} (${names} hors ligne)`,
  line: (name, what) => `${name} hors ligne${NB}: ${what}`,
  what: {
    devices: { one: `{n}${NB}appareil non vérifié`, other: `{n}${NB}appareils non vérifiés` },
    sensors: { one: `{n}${NB}capteur non vérifié`, other: `{n}${NB}capteurs non vérifiés` },
  },
};

const pl: HeldWords = {
  of: (n, total, names) => `Niesprawdzone: ${n} z ${total} (${names} offline)`,
  line: (name, what) => `${name} offline: ${what}`,
  what: {
    devices: { one: `{n}${NB}urządzenie niesprawdzone`, few: `{n}${NB}urządzenia niesprawdzone`, other: `{n}${NB}urządzeń niesprawdzonych` },
    sensors: { one: `{n}${NB}czujnik niesprawdzony`, few: `{n}${NB}czujniki niesprawdzone`, other: `{n}${NB}czujników niesprawdzonych` },
  },
};

const es: HeldWords = {
  of: (n, total, names) => `Sin comprobar: ${n} de ${total} (${names} sin conexión)`,
  line: (name, what) => `${name} sin conexión: ${what}`,
  what: {
    devices: { one: `{n}${NB}dispositivo sin comprobar`, other: `{n}${NB}dispositivos sin comprobar` },
    sensors: { one: `{n}${NB}sensor sin comprobar`, other: `{n}${NB}sensores sin comprobar` },
  },
};

const pt: HeldWords = {
  of: (n, total, names) => `Não verificados: ${n} de ${total} (${names} offline)`,
  line: (name, what) => `${name} offline: ${what}`,
  what: {
    devices: { one: `{n}${NB}dispositivo não verificado`, other: `{n}${NB}dispositivos não verificados` },
    sensors: { one: `{n}${NB}sensor não verificado`, other: `{n}${NB}sensores não verificados` },
  },
};

const ptBR: HeldWords = {
  of: (n, total, names) => `Não verificados: ${n} de ${total} (${names} offline)`,
  line: (name, what) => `${name} offline: ${what}`,
  what: pt.what,
};

export const ZIGBEE_HELD_LANGS: Record<string, HeldWords> = { en, lt, de, nl, fr, pl, es, pt, "pt-BR": ptBR };

function wordsFor(language: string | undefined): [string, HeldWords] {
  const code = (language ?? "en").toLowerCase();
  const exact = Object.keys(ZIGBEE_HELD_LANGS).find((k) => k.toLowerCase() === code);
  const key = exact ?? code.split("-")[0] ?? "en";
  const words = ZIGBEE_HELD_LANGS[key];
  return words ? [key, words] : ["en", en];
}

/**
 * The muted line for a watch whose verdicts a Zigbee coordinator's absence holds, in `lang` (one per coordinator,
 * joined with " · "); null when nothing is held. Readings and names as glueText leaves them.
 */
export function zigbeeHeldLine(w: Pick<WfWatch, "zigbee_held"> | null | undefined, lang: string | undefined): string | null {
  const held = (w?.zigbee_held ?? []).filter((x) => !!x?.name && Number.isFinite(x.count) && x.count > 0);
  if (!held.length) return null;
  const [code, words] = wordsFor(lang);
  const text = held
    .map((x) => words.line(x.name, plural(code, x.count, words.what[x.unit === "sensors" ? "sensors" : "devices"]).replace("{n}", String(x.count))))
    .join(" · ");
  return glueText(text, held.map((x) => x.name));
}

/**
 * 0.7.2 QA: the state of a watch otherwise OK with some of what it watches held by a Zigbee coordinator away: "Not
 * checked: 6 of 7 (Zigbee2MQTT Bridge offline)", shown neutral, never a green "OK" over what isn't checked. Null when
 * nothing is held or the total isn't known (an older integration).
 */
export function zigbeeHeldState(w: Pick<WfWatch, "zigbee_held" | "zigbee_total"> | null | undefined, lang: string | undefined): string | null {
  const held = (w?.zigbee_held ?? []).filter((x) => !!x?.name && Number.isFinite(x.count) && x.count > 0);
  const total = w?.zigbee_total;
  if (!held.length || typeof total !== "number" || !Number.isFinite(total)) return null;
  const n = held.reduce((sum, x) => sum + x.count, 0);
  if (total < n) return null;
  const [, words] = wordsFor(lang);
  const names = held.map((x) => x.name);
  return glueText(words.of(n, total, names.join(", ")), names);
}
