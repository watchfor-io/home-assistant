/**
 * QA 0.7.1 (rc): what a watch's problem row says beside its name, in the watch's dialog and under its Needs attention
 * row. The integration sends state codes and its own English names; a row says words in the card's language.
 *
 * - A Backups or Zigbee coordinator row: its code in words ("Last backup 6 d ago", "Offline since 22:29"), never the
 *   code ("too_old", "no_entity" were printed as they came).
 * - A binary low battery (no level, `state` "low"): "Low", as a numeric one shows "12 %".
 * - Backups' row is named after its watch ("Backups", as the integration names it): the watch's name in the card's
 *   language ("Atsarginės kopijos"), as its tile.
 */
import { batteryStrings } from "./batteries";
import { codeWords, type DetailItem, type DetailWordsCtx } from "./groups";
import type { Strings } from "./i18n";
import { upperFirst } from "./item-phrase";
import type { WfWatch } from "./types";
import { watchDisplayName } from "./watch-names";

/** A Backups or Zigbee coordinator row's words, at the start of its own line; null for any other row. */
export function rowCodeWords(x: DetailItem, t: Strings, c: DetailWordsCtx & { lang: string }): string | null {
  const words = codeWords(x, t, c);
  return words ? upperFirst(words, c.lang) : null;
}

/** A battery row without a level: "Low" when the integration says it is low (a binary battery sensor). */
export function batteryRowWord(x: DetailItem, lang: string): string | null {
  return x.kind === "battery" && x.code === "low" && !x.value ? batteryStrings(lang).binaryLow : null;
}

/**
 * A row's name. Backups' own row carries its watch's name as the integration writes it ("Backups", in English in any
 * language): it reads as its tile does then (watchDisplayName). Any other name is the user's or Home Assistant's.
 */
export function rowName(x: Pick<DetailItem, "kind" | "name">, w: Pick<WfWatch, "id" | "name" | "kind">, lang: string): string {
  if (x.kind === "backup" && x.name.trim() !== "" && x.name.trim() === String(w.name ?? "").trim()) return watchDisplayName(w, lang);
  return x.name;
}
