/*
 * 0.7.1: a watch whose checks are all turned off in WatchFor (Alerting) keeps its real colour (a wet leak sensor is
 * never grey) and says, wherever it shows a problem, that WatchFor won't alert on it: its Needs attention row, its
 * Home health tile and its details dialog. Administrators get the home's Alerting page to turn it on again. A neutral
 * note, never news of its own; nothing when the watch is fine. Texts in 9 languages.
 */

import { html, nothing, type TemplateResult } from "lit";
import { icon, ICONS } from "./icons";
import { gluedOnce } from "./nbsp";
import type { WatchItem } from "./model";
import type { WfEntry } from "./types";

export interface AlertsOffStrings {
  /** The note: "Alerts off in WatchFor". */
  note: string;
  /** Its link to the home's Alerting page (administrators). */
  turnOn: string;
}

const en: AlertsOffStrings = { note: "Alerts off in WatchFor", turnOn: "Turn on in WatchFor" };
const LANGS: Record<string, AlertsOffStrings> = {
  en,
  lt: { note: "WatchFor įspėjimai išjungti", turnOn: "Įjungti WatchFor" },
  de: { note: "Alarme in WatchFor aus", turnOn: "In WatchFor einschalten" },
  nl: { note: "Meldingen uit in WatchFor", turnOn: "Aanzetten in WatchFor" },
  fr: { note: "Alertes désactivées dans WatchFor", turnOn: "Activer dans WatchFor" },
  pl: { note: "Alerty wyłączone w WatchFor", turnOn: "Włącz w WatchFor" },
  es: { note: "Alertas desactivadas en WatchFor", turnOn: "Activar en WatchFor" },
  pt: { note: "Alertas desligados no WatchFor", turnOn: "Ligar no WatchFor" },
  "pt-BR": { note: "Alertas desativados no WatchFor", turnOn: "Ativar no WatchFor" },
};

export const ALERTS_OFF_LANGS = Object.keys(LANGS);

const glued = gluedOnce<AlertsOffStrings>();

export function alertsOffStrings(language: string | undefined): AlertsOffStrings {
  const code = (language ?? "en").toLowerCase();
  const exact = Object.keys(LANGS).find((k) => k.toLowerCase() === code);
  return glued(LANGS[exact ?? code.split("-")[0] ?? "en"] ?? en);
}

/** The note shows only on a problem (failing) of a watch WatchFor won't alert on; never when it is fine. */
export function showsAlertsOff(i: Pick<WatchItem, "w" | "watchState">): boolean {
  return i.w.alerts_off === true && i.watchState === "failing";
}

/** The home's Alerting page for this entry (the integration sends it to administrators only), else null. */
export function alertingUrl(entries: readonly WfEntry[] | undefined, entryId: string): string | null {
  const url = entries?.find((e) => e.entry_id === entryId)?.home?.alerting_url;
  return typeof url === "string" && /^https?:\/\//.test(url) ? url : null;
}

/** The link, when there is one: "Turn on in WatchFor" (a new tab). */
function turnOnLink(url: string | null, s: AlertsOffStrings, cls: string): TemplateResult | typeof nothing {
  return url ? html`<a class=${cls} href=${url} target="_blank" rel="noopener noreferrer">${s.turnOn}</a>` : nothing;
}

/** Needs attention: a neutral note under the row (the Home health notes' style). */
export function renderAlertsOffRow(url: string | null, s: AlertsOffStrings): TemplateResult {
  return html`<div class="hh-note tone-neutral alerts-off" role="note">
    ${icon(ICONS.bellOff)}
    <span class="hh-text"><span class="hh-title">${s.note}</span></span>
    ${turnOnLink(url, s, "btn text sm")}
  </div>`;
}

/** Details dialog, under "What's wrong": the same note, muted. */
export function renderAlertsOffNote(url: string | null, s: AlertsOffStrings): TemplateResult {
  return html`<div class="note blip alerts-off" role="note">
    ${icon(ICONS.bellOff, "icon sm")}<span>${s.note}</span>${turnOnLink(url, s, "turn-on")}
  </div>`;
}
