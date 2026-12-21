/*
 * 0.7.3 (coordinator, one name per incident): WatchFor names an incident on one of the home's checks after its alert
 * rule, in the language of the day the rule was made ("Door or window left open" on a Lithuanian card). When the card
 * knows the check by its key, every place that shows the incident leads with the card's own words instead: the check's
 * label in the card's language for one of Device health's checks ("Senkančios baterijos"), else what happened (the
 * incident's reason, "Durų kontaktas: atidaryta"). The same words on the Open incidents row, the dialog's band, its
 * Recent incidents, the "Incident open" chip and the status card. WatchFor's title stays in the "Open in WatchFor"
 * link's tooltip. Monitors, hosts and an incident without a key the card knows keep WatchFor's title, as before.
 */

import { missedDeadline, missedLine } from "./deadline";
import type { WfIncident, WfWatch } from "./types";
import { watchDisplayName } from "./watch-names";

export type DeviceCheck = "devices_offline" | "batteries_low" | "batteries_critical";

/** Device health's checks, in the order the integration sends their keys and names (check_keys, check_names). */
export const DEVICE_CHECKS: readonly DeviceCheck[] = ["devices_offline", "batteries_low", "batteries_critical"];

const isCheck = (key: unknown): key is DeviceCheck => typeof key === "string" && (DEVICE_CHECKS as readonly string[]).includes(key);

/**
 * Which of Device health's checks an incident is about: by its check's key (WatchFor sends it), else by its rule's name
 * at the same place in the watch's check names (an older WatchFor). Null for any other watch or an unknown check.
 */
export function deviceCheckOf(w: Pick<WfWatch, "id" | "check_keys" | "check_names">, checkKey?: string | null, ruleName?: string | null): DeviceCheck | null {
  if (w.id !== "device_health") return null;
  if (checkKey) return isCheck(checkKey) ? checkKey : null;
  if (!ruleName) return null;
  const at = (w.check_names ?? []).indexOf(ruleName);
  if (at < 0) return null;
  const key = w.check_keys?.[at] ?? DEVICE_CHECKS[at];
  return isCheck(key) ? key : null;
}

/** Device health's checks in the card's own words (its counts: "23 prietaisai be ryšio", "3 batterijen bijna leeg"). */
const LABELS: Record<string, Record<DeviceCheck, string>> = {
  en: { devices_offline: "Devices offline", batteries_low: "Low batteries", batteries_critical: "Critical batteries" },
  lt: { devices_offline: "Prietaisai be ryšio", batteries_low: "Senkančios baterijos", batteries_critical: "Kritinės baterijos" },
  de: { devices_offline: "Geräte offline", batteries_low: "Schwache Batterien", batteries_critical: "Kritische Batterien" },
  nl: { devices_offline: "Apparaten offline", batteries_low: "Batterijen bijna leeg", batteries_critical: "Kritieke batterijen" },
  fr: { devices_offline: "Appareils hors ligne", batteries_low: "Batteries faibles", batteries_critical: "Batteries critiques" },
  pl: { devices_offline: "Urządzenia offline", batteries_low: "Słabe baterie", batteries_critical: "Krytyczne baterie" },
  es: { devices_offline: "Dispositivos sin conexión", batteries_low: "Baterías bajas", batteries_critical: "Baterías críticas" },
  pt: { devices_offline: "Dispositivos offline", batteries_low: "Baterias fracas", batteries_critical: "Baterias críticas" },
  "pt-BR": { devices_offline: "Dispositivos offline", batteries_low: "Baterias fracas", batteries_critical: "Baterias críticas" },
};

/** The languages it names them in (a test keeps them in step with the card's). */
export const DEVICE_CHECK_LANGS: readonly string[] = Object.keys(LABELS);

/** One of Device health's checks in the card's language. */
export function deviceCheckLabel(check: DeviceCheck, lang: string): string {
  const say = LABELS[lang] ?? LABELS[lang.split("-")[0] ?? ""] ?? LABELS.en!;
  return say[check];
}

/** What an incident leads with: the check's label, or what happened (its reason, times still to put in the profile's format). */
export interface IncidentLead {
  text: string;
  from: "label" | "reason";
}

/**
 * The card's words for an incident on one of the watch's checks, known by its key; null when the card doesn't know it
 * (no key, another watch's, an older WatchFor) or has nothing to say (no reason): WatchFor's title then.
 */
export function homeIncidentLead(
  w: Pick<WfWatch, "id" | "name" | "kind" | "check_keys" | "check_names" | "items">,
  checkKey: string | null | undefined,
  reason: string | null | undefined,
  lang: string,
  homeWords?: boolean | null,
  written?: Pick<WfIncident, "lang" | "missed_time"> | null,
): IncidentLead | null {
  if (!checkKey) return null;
  const device = deviceCheckOf(w, checkKey);
  if (device) return { text: deviceCheckLabel(device, lang), from: "label" };
  if (w.id === "device_health" || !(w.check_keys ?? []).includes(checkKey)) return null;
  // The home's own liveness ("alive": a missed heartbeat, reports that stopped): its reason is WatchFor's root cause, in
  // English ("No alive ping within the expected window"), so WatchFor's title stays.
  if (checkKey === "alive" || w.id === "alive") return null;
  // 0.7.3 QA: a "must happen by" watch's incident: the card's own words for the deadline it missed, open or closed,
  // also once the event happened ("Neįvyko iki 06:00"; the time put in the profile's format as any reason's), never the
  // integration's sentence in Home Assistant's language and 24 hours.
  if (written?.missed_time) return { text: missedLine(lang, written.missed_time), from: "reason" };
  // An older integration (no missed_time): while it is missed, the watch's own name (deadline.ts words it).
  if (missedDeadline(w) !== null) return null;
  // 0.7.3 QA: written in another language than the card's (Home Assistant in English, the profile in Lithuanian): the
  // check's name in the card's language, what happened under it, as Device health's checks.
  const base = (x: string) => x.toLowerCase().split("-")[0];
  if (written?.lang && base(written.lang) !== base(lang)) return { text: watchDisplayName(w, lang), from: "label" };
  // 0.7.3 review: not the home's own words (its sensors gone, WatchFor's fallback, a private home's counts): WatchFor's
  // fixed English, so its title in the card's language stays ("…: jutikliai dingo").
  if (homeWords === false) return null;
  const said = (reason ?? "").trim();
  return said ? { text: said, from: "reason" } : null;
}
