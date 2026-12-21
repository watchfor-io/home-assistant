/*
 * 0.7.3 (QA 2026-12-20): a watch whose event didn't happen by its time ("Did not happen by 07:00"). The integration
 * writes that sentence in Home Assistant's language and in 24 hours; a Spanish card showed "Did not happen by 20 dic,
 * 23:57". The card words it itself, in the user's language and time format, from the missed time it sends (its row of
 * kind "event_missing", ``since``). Words that take only a clock time before it (es "antes de las", pt "até às", fr
 * "avant") take another form before a date ("antes del 20 dic, 23:57", "avant le 20 déc., 23:57"), as
 * cant-check-i18n.ts does (isClockOnly).
 */

import { isClockOnly } from "./format";
import { NBSP } from "./nbsp";
import type { WfWatch } from "./types";

/** The missed time of a failing watch's deadline row, or null when it has none. */
export function missedDeadline(w: Pick<WfWatch, "items">): string | number | null {
  const row = (w.items ?? []).find((x) => !!x && x.kind === "event_missing" && x.since !== null && x.since !== undefined);
  return row?.since ?? null;
}

/** 0.7.3 review: one o'clock takes the singular article (es "antes de la 1:00", pt "até à 1:00"). */
const oneOClock = (time: string): boolean => /^0?1[:.\s]/.test(time.trim());

const MISSED: Record<string, (time: string) => string> = {
  en: (time) => `Did not happen by ${time}`,
  lt: (time) => `Neįvyko iki ${time}`,
  de: (time) => `Bis ${time} nicht passiert`,
  nl: (time) => `Niet gebeurd vóór ${time}`,
  fr: (time) => (isClockOnly(time) ? `Pas arrivé avant ${time}` : `Pas arrivé avant le ${time}`),
  pl: (time) => `Nie nastąpiło do ${time}`,
  es: (time) => (isClockOnly(time) ? `No ocurrió antes de ${oneOClock(time) ? "la" : "las"} ${time}` : `No ocurrió antes del ${time}`),
  pt: (time) => (isClockOnly(time) ? `Não aconteceu até ${oneOClock(time) ? "à" : "às"} ${time}` : `Não aconteceu até ${time}`),
  "pt-BR": (time) => `Não aconteceu até ${time}`,
};

/** "Did not happen by 7:00 AM", in the card's language; `time` as clockTime gives it (with its day when not today). */
export function missedLine(lang: string, time: string): string {
  const say = MISSED[lang] ?? MISSED[lang.split("-")[0] ?? ""] ?? MISSED.en!;
  // The time stays whole on a narrow tile ("antes del / 20 dic, 07:00", never "20 / dic, 07:00"); the language's
  // choice of words reads the plain text.
  const kept = time.replace(/ /g, NBSP);
  return say(time).replace(time, kept);
}

/** The languages it speaks (a test keeps them in step with the card's). */
export const MISSED_LANGS: readonly string[] = Object.keys(MISSED);
