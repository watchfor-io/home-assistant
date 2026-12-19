/*
 * Card texts for System health's two 0.7.2 rows: an integration logging far more errors than usual, and an app
 * (Home Assistant 2026's name for an add-on) that should run but is stopped. Their state and what to do come from
 * the integration in Home Assistant's language; here: the counts, Ignore's choices and Ignored & paused.
 * Kept apart from i18n.ts (like cant-check-i18n.ts): a language missing a text falls back to English.
 */

import { gluedOnce, nb } from "./nbsp";
import { plural } from "./plural";

export type SystemKind = "error_spike" | "addon_stopped";

/** Ignored & paused: an integration's error log (the row's own icon comes from the integration). */
export const ERRORS_ICON = "mdi:text-box-remove-outline";

export interface SystemStrings {
  /** "1 error spike" / "2 apps stopped": the heading and the tiles' line. */
  count(kind: SystemKind, n: number): string;
  /** Ignore an error spike until its errors are back to normal (released by itself). */
  ignoreUntilCalm: string;
  ignoreUntilCalmSub: string;
  ghostUntilCalm(name: string): string;
  /** Ignore a stopped app until it runs again (released by itself). */
  ignoreUntilRunning: string;
  ignoreUntilRunningSub: string;
  ghostUntilRunning(name: string): string;
  /** Ignored & paused: when the mute ends. */
  untilCalm: string;
  untilRunning: string;
  /** The app's own page in Home Assistant (Settings › Apps). */
  openApp: string;
}

const en: SystemStrings = {
  count: (k, n) =>
    k === "error_spike" ? nb(n, plural("en", n, { one: "error spike", other: "error spikes" })) : `${nb(n, plural("en", n, { one: "app", other: "apps" }))} stopped`,
  ignoreUntilCalm: "Until it calms down",
  ignoreUntilCalmSub: "Counts again once its errors are back to normal",
  ghostUntilCalm: (name) => `${name} — ignored until it calms down`,
  ignoreUntilRunning: "Until it runs again",
  ignoreUntilRunningSub: "Counts again once it's running",
  ghostUntilRunning: (name) => `${name} — ignored until it runs again`,
  untilCalm: "until it calms down",
  untilRunning: "until it runs again",
  openApp: "Open app",
};

const lt: SystemStrings = {
  count: (k, n) =>
    k === "error_spike"
      ? nb(n, plural("lt", n, { one: "klaidų šuolis", few: "klaidų šuoliai", other: "klaidų šuolių" }))
      : nb(n, plural("lt", n, { one: "programėlė sustabdyta", few: "programėlės sustabdytos", other: "programėlių sustabdyta" })),
  ignoreUntilCalm: "Kol nurims",
  ignoreUntilCalmSub: "Vėl skaičiuojama, kai klaidų bus tiek, kiek įprasta",
  ghostUntilCalm: (name) => `${name} — ignoruojama, kol nurims`,
  ignoreUntilRunning: "Kol vėl veiks",
  ignoreUntilRunningSub: "Vėl skaičiuojama, kai tik pasileis",
  ghostUntilRunning: (name) => `${name} — ignoruojama, kol vėl veiks`,
  untilCalm: "kol nurims",
  untilRunning: "kol vėl veiks",
  openApp: "Atidaryti programėlę",
};

const de: SystemStrings = {
  count: (k, n) =>
    k === "error_spike" ? nb(n, plural("de", n, { one: "Fehlerspitze", other: "Fehlerspitzen" })) : `${nb(n, plural("de", n, { one: "App", other: "Apps" }))} gestoppt`,
  ignoreUntilCalm: "Bis es sich beruhigt",
  ignoreUntilCalmSub: "Zählt wieder, sobald die Fehler wieder normal sind",
  ghostUntilCalm: (name) => `${name} — ignoriert, bis es sich beruhigt`,
  ignoreUntilRunning: "Bis sie wieder läuft",
  ignoreUntilRunningSub: "Zählt wieder, sobald sie läuft",
  ghostUntilRunning: (name) => `${name} — ignoriert, bis sie wieder läuft`,
  untilCalm: "bis es sich beruhigt",
  untilRunning: "bis sie wieder läuft",
  openApp: "App öffnen",
};

const nl: SystemStrings = {
  count: (k, n) =>
    k === "error_spike" ? nb(n, plural("nl", n, { one: "foutpiek", other: "foutpieken" })) : `${nb(n, plural("nl", n, { one: "app", other: "apps" }))} gestopt`,
  ignoreUntilCalm: "Tot het weer rustig is",
  ignoreUntilCalmSub: "Telt weer mee zodra de fouten weer normaal zijn",
  ghostUntilCalm: (name) => `${name} — genegeerd tot het weer rustig is`,
  ignoreUntilRunning: "Tot hij weer draait",
  ignoreUntilRunningSub: "Telt weer mee zodra hij draait",
  ghostUntilRunning: (name) => `${name} — genegeerd tot hij weer draait`,
  untilCalm: "tot het weer rustig is",
  untilRunning: "tot hij weer draait",
  openApp: "App openen",
};

const fr: SystemStrings = {
  count: (k, n) =>
    k === "error_spike"
      ? nb(n, plural("fr", n, { one: "pic d’erreurs", other: "pics d’erreurs" }))
      : nb(n, plural("fr", n, { one: "application arrêtée", other: "applications arrêtées" })),
  ignoreUntilCalm: "Jusqu’à ce que ça se calme",
  ignoreUntilCalmSub: "Compte à nouveau dès que les erreurs reviennent à la normale",
  ghostUntilCalm: (name) => `${name} — ignoré jusqu’à ce que ça se calme`,
  ignoreUntilRunning: "Jusqu’à ce qu’elle redémarre",
  ignoreUntilRunningSub: "Compte à nouveau dès qu’elle tourne",
  ghostUntilRunning: (name) => `${name} — ignorée jusqu’à ce qu’elle redémarre`,
  untilCalm: "jusqu’à ce que ça se calme",
  untilRunning: "jusqu’à ce qu’elle redémarre",
  openApp: "Ouvrir l’application",
};

const pl: SystemStrings = {
  count: (k, n) =>
    k === "error_spike"
      ? nb(n, plural("pl", n, { one: "skok błędów", few: "skoki błędów", many: "skoków błędów", other: "skoku błędów" }))
      : nb(n, plural("pl", n, { one: "aplikacja zatrzymana", few: "aplikacje zatrzymane", many: "aplikacji zatrzymanych", other: "aplikacji zatrzymanej" })),
  ignoreUntilCalm: "Aż się uspokoi",
  ignoreUntilCalmSub: "Liczy się znowu, gdy błędów będzie tyle co zwykle",
  ghostUntilCalm: (name) => `${name} — ignorowane, aż się uspokoi`,
  ignoreUntilRunning: "Aż znowu zadziała",
  ignoreUntilRunningSub: "Liczy się znowu, gdy tylko się uruchomi",
  ghostUntilRunning: (name) => `${name} — ignorowana, aż znowu zadziała`,
  untilCalm: "aż się uspokoi",
  untilRunning: "aż znowu zadziała",
  openApp: "Otwórz aplikację",
};

const es: SystemStrings = {
  count: (k, n) =>
    k === "error_spike"
      ? nb(n, plural("es", n, { one: "pico de errores", other: "picos de errores" }))
      : nb(n, plural("es", n, { one: "aplicación detenida", other: "aplicaciones detenidas" })),
  ignoreUntilCalm: "Hasta que se calme",
  ignoreUntilCalmSub: "Vuelve a contar cuando los errores vuelvan a lo normal",
  ghostUntilCalm: (name) => `${name} — ignorado hasta que se calme`,
  ignoreUntilRunning: "Hasta que vuelva a funcionar",
  ignoreUntilRunningSub: "Vuelve a contar en cuanto funcione",
  ghostUntilRunning: (name) => `${name} — ignorada hasta que vuelva a funcionar`,
  untilCalm: "hasta que se calme",
  untilRunning: "hasta que vuelva a funcionar",
  openApp: "Abrir aplicación",
};

const pt: SystemStrings = {
  count: (k, n) =>
    k === "error_spike"
      ? nb(n, plural("pt", n, { one: "pico de erros", other: "picos de erros" }))
      : nb(n, plural("pt", n, { one: "aplicativo parado", other: "aplicativos parados" })),
  ignoreUntilCalm: "Até acalmar",
  ignoreUntilCalmSub: "Volta a contar quando os erros voltarem ao normal",
  ghostUntilCalm: (name) => `${name} — ignorado até acalmar`,
  ignoreUntilRunning: "Até voltar a correr",
  ignoreUntilRunningSub: "Volta a contar assim que estiver a correr",
  ghostUntilRunning: (name) => `${name} — ignorado até voltar a correr`,
  untilCalm: "até acalmar",
  untilRunning: "até voltar a correr",
  openApp: "Abrir aplicativo",
};

const ptBR: SystemStrings = {
  ...pt,
  count: (k, n) =>
    k === "error_spike"
      ? nb(n, plural("pt-BR", n, { one: "pico de erros", other: "picos de erros" }))
      : nb(n, plural("pt-BR", n, { one: "aplicativo parado", other: "aplicativos parados" })),
  ignoreUntilRunning: "Até voltar a funcionar",
  ignoreUntilRunningSub: "Volta a contar assim que estiver funcionando",
  ghostUntilRunning: (name) => `${name} — ignorado até voltar a funcionar`,
  untilRunning: "até voltar a funcionar",
};

export const SYSTEM_LANGS: Record<string, SystemStrings> = { en, lt, de, nl, fr, pl, es, pt, "pt-BR": ptBR };

/** Each table glued once (nbsp.ts): a count never splits from its words. */
const glued = gluedOnce<SystemStrings>();

/** The texts in `language` (its base language, else English). */
export function systemStrings(language: string | undefined): SystemStrings {
  const code = (language ?? "en").toLowerCase();
  const exact = Object.keys(SYSTEM_LANGS).find((k) => k.toLowerCase() === code);
  return glued(SYSTEM_LANGS[exact ?? code.split("-")[0] ?? "en"] ?? en);
}

/** A System health row of 0.7.2 (its own count words and Ignore). */
export function isSystemKind(kind: string | null | undefined): kind is SystemKind {
  return kind === "error_spike" || kind === "addon_stopped";
}
