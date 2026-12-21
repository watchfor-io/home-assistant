/*
 * QA 0.7.1 (owner rule, batch 9): one item, one phrase. What is wrong with a watch, a server or a monitor is worded
 * here once, and every place that names it reads it: the hero, the Home health tile, its Needs attention row, its Open
 * incidents row and its own tile in Home health. Only the length may differ: `long` everywhere, `short` on the Home
 * health tile, a trim of the same words (the times dropped), never other facts. The real HA showed "Door or window
 * left open — closed when last seen · offline since 03:57 PM" in the hero beside "…: 1 offline" on the tile.
 *
 * "Alerts off in WatchFor" stays a note of its own beside the phrase (alerts-off.ts), never part of it.
 */

import { cantCheck, cantCheckSince, heldLine, keepTogether, type HeldWord } from "./cant-check";
import { profileTimes, startsWithMixedCase } from "./format";
import { cantCheckStrings } from "./cant-check-i18n";
import { goneStrings } from "./gone-i18n";
import { missedDeadline, missedLine } from "./deadline";
import { detailSummary, ownWatchReason, type WatchDetails } from "./groups";
import { withoutRepeatedNoun } from "./hero-words";
import { hostProblemShort, hostProblemText, type HostView } from "./host";
import type { HostStrings } from "./host-i18n";
import type { Strings } from "./i18n";
import { closingWords, hostReason, type Item, type MonitorItem, type WatchItem } from "./model";
import { glueText } from "./nbsp";
import { graceLine, startingRowLine } from "./pending";
import type { HassLocale, WfWatch } from "./types";
import { notSeenYet } from "./watch-names";

/** Which words an item has, in this order for a watch (the first that applies). */
// "check": one of Device health's checks on its own incident's row (check-phrase.ts, QA P3-8).
// "missed": a deadline missed, its time in the words (deadline.ts).
export type PhraseKind = "cant" | "closing" | "held" | "grace" | "starting" | "missed" | "own" | "counts" | "gone" | "said" | "server" | "monitor" | "host" | "check" | "none";

export interface ItemPhrase {
  kind: PhraseKind;
  /** The whole phrase, mid-sentence ("closed when last seen · offline since 03:57 PM"); "" when there is nothing to say. */
  long: string;
  /** The same words for the Home health tile, its times dropped ("closed when last seen · offline"). */
  short: string;
  /**
   * 0.7.1 review: it starts with a name (a sensor's, a device's, as its user wrote it) or a line the integration wrote:
   * shown as it is, never re-cased ("iPhone battery: low" became "IPhone battery: low" at the start of a row).
   */
  named?: true;
}

export interface PhraseCtx {
  t: Strings;
  lang: string;
  now: number;
  /** The number locale (the user's profile). */
  numLoc?: string | undefined;
  /** The watches' detail lines (Base.details), by item key. */
  details?: ReadonlyMap<string, WatchDetails | null> | undefined;
  /** A clock time in the user's locale ("03:57 PM", "15:57"); null when not known. */
  time: (value: string | number | null) => string | null;
  /** A held alarm's reading in the user's language (heldWordFor), else the integration's word. */
  heldWord?: HeldWord | undefined;
  /** The user's locale (its clock format), for "Checks again at 19:42". */
  locale?: HassLocale | undefined;
}

/** Where an item's phrase shows. The Home health tile summarizes, so it reads the short one; the rest the long one. */
export type PhraseSurface = "hero" | "healthTile" | "attentionRow" | "incidentRow" | "watchTile";
export const PHRASE_SURFACES: readonly PhraseSurface[] = ["hero", "healthTile", "attentionRow", "incidentRow", "watchTile"];

const same = (kind: PhraseKind, text: string): ItemPhrase => ({ kind, long: text, short: text });
/** Words that start with a name or are the integration's own, kept as they are (`named`). */
const asWritten = (kind: PhraseKind, text: string): ItemPhrase => ({ kind, long: text, short: text, named: true });

/** "Closed when last seen" → "closed when last seen" mid-sentence; "OK", "CPU" and names in capitals stay. */
export function lowerFirst(text: string, lang?: string): string {
  if (!text) return text;
  const second = text.charAt(1);
  if (second && second === second.toLocaleUpperCase(lang) && second !== second.toLocaleLowerCase(lang)) return text;
  return text.charAt(0).toLocaleLowerCase(lang) + text.slice(1);
}

/**
 * At the start of a line (a watch's tile): "Closed when last seen · offline since 03:57 PM". Only for our own words:
 * a phrase that starts with a name says so (`named`, phraseOn); a name like "iPhone" is kept here too.
 */
export function upperFirst(text: string, lang?: string): string {
  if (!text || startsWithMixedCase(text)) return text;
  return text.charAt(0).toLocaleUpperCase(lang) + text.slice(1);
}

function watchPhrase(i: WatchItem, c: PhraseCtx): ItemPhrase {
  const w = i.w;
  const cs = cantCheckStrings(c.lang);
  const g = goneStrings(c.lang);
  // Its sensors unavailable for a while: it can't check ("Can't check · since 23:56"), never "OK".
  if (cantCheck(w, c.now)) {
    const at = c.time(cantCheckSince(w));
    return { kind: "cant", long: [cs.state, at ? keepTogether(cs.since(at)) : null].filter(Boolean).join(" · "), short: cs.state };
  }
  // OK again, its incident still open: what happens next ("OK again — closing the incident").
  const closing = closingWords(i, g);
  if (closing) return same("closing", closing);
  // A held alarm (safety): its last reading, and that the sensor can't report; never "1 offline".
  const held = heldLine(w, cs, (iso) => c.time(iso), c.heldWord);
  if (held) {
    const short = heldLine(w, cs, () => null, c.heldWord) ?? held;
    return { kind: "held", long: lowerFirst(held, c.lang), short: lowerFirst(short, c.lang) };
  }
  // Bad, not alerting yet: "checking Zigbee2MQTT Bridge — offline, waiting 2 min".
  const grace = i.watchState === "unknown" ? graceLine(w, c.lang, c.now) : null;
  if (grace) return same("grace", grace);
  // QA 0.7.1 (batch 9): held after a restart: the tile's words in the user's language ("checking after restart · 0 of
  // 5 devices back"), never the integration's sentence.
  const starting = startingRowLine(w, g, c.lang, c.locale, c.now);
  if (starting) return same("starting", lowerFirst(starting, c.lang));
  // 0.7.3: a deadline missed, in the user's words and time format ("Did not happen by 7:00 AM"), never the
  // integration's sentence in Home Assistant's language.
  const missed = i.watchState === "failing" ? missedDeadline(w) : null;
  const missedAt = missed !== null ? c.time(missed) : null;
  if (missedAt) return same("missed", missedLine(c.lang, missedAt));
  // A watch of your own says what its sensors say ("Hall door Contact: open"), never its count: the integration's
  // line, each sensor by its name first ("iPhone battery: low"), so never re-cased.
  // 0.7.3 (time-format sweep): the integration's times in the profile's format ("since 10:16 PM"), names as written.
  const own = ownWatchReason(w);
  if (own) return asWritten("own", inProfile(own, w, c));
  // A preset counts ("23 devices offline · 3 low batteries"), or says what its state code means ("last backup failed",
  // "Zigbee2MQTT Bridge offline since 18:59"; the Home health tile without the time).
  const d = c.details?.get(i.key) ?? null;
  const counts = d ? detailSummary(d, c.t, { now: c.now, lang: c.lang, time: (ms) => c.time(ms) }) : "";
  if (counts) {
    const short = detailSummary(d!, c.t, { now: c.now, lang: c.lang });
    // It starts with a coordinator's name ("Zigbee2MQTT Bridge offline"): as written, never re-cased.
    const named = d!.items.length > 0 && d!.items.every((x) => x.kind === "coordinator") && counts.startsWith(d!.items[0]!.name);
    return named ? { kind: "counts", long: counts, short, named: true } : { kind: "counts", long: counts, short };
  }
  const gone = w.sensors_gone?.length ?? 0;
  if (gone) return same("gone", g.goneSummary(gone));
  // What the card can word itself in the user's language before the integration's sentence (its own, as written: it
  // may start with a device's name).
  const ours = notSeenYet(w, c.lang);
  if (ours) return same("said", ours);
  const said = w.reason?.trim();
  return said ? asWritten("said", inProfile(said, w, c)) : same("none", "");
}

/** The integration's line with its times in the profile's format; as written when the card has no profile (tests). */
function inProfile(text: string, w: WfWatch, c: PhraseCtx): string {
  return c.locale ? profileTimes(text, c.locale, watchNames(w)) : text;
}

function monitorPhrase(i: MonitorItem, t: Strings): string {
  const ssl = i.sslWarn && typeof i.m.ssl_days_left === "number" ? t.sslDays(i.m.ssl_days_left) : null;
  // "Up" isn't the news beside a certificate warning (0.6.5).
  return [i.severity === "warning" && i.status === "up" && ssl ? null : (t.status[i.status] ?? i.status), ssl].filter(Boolean).join(" · ");
}

/** The names a watch's words may hold (its own, its sensors', its devices'): glueText() leaves them as written. */
export function watchNames(w: WfWatch): string[] {
  const named = (list: readonly { name?: string | null }[] | null | undefined) => (list ?? []).map((x) => x.name ?? "");
  return [
    w.name,
    w.grace_name ?? "",
    ...(w.pending_sensors ?? []),
    ...named(w.items),
    ...named(w.alarm_offline),
    ...named(w.sensors_off),
    ...named(w.cant_report),
    ...named(w.waiting_for),
    ...named(w.cant_check),
    ...named(w.batteries),
  ].filter(Boolean);
}

/**
 * QA batch 10: a watch's words may quote the integration's reading ("Freezer thermometer: -5 °C"): each reading keeps
 * its unit on the line ("-5 / °C" wrapped at 390 px), its names as written. Display only.
 */
function glued(p: ItemPhrase, names: readonly string[]): ItemPhrase {
  return { ...p, long: glueText(p.long, names), short: glueText(p.short, names) };
}

/** What is wrong with an item, in a few words, long and short. */
export function itemPhrase(i: Item, c: PhraseCtx): ItemPhrase {
  if (i.kind === "watches") return glued(watchPhrase(i, c), watchNames(i.w));
  // QA 0.7.1: a server as its own row says it ("CPU 97%"), never "Online" for one listed for its CPU.
  if (i.kind === "hosts") return same("server", hostReason(i, c.t, c.numLoc, c.lang));
  return same("monitor", monitorPhrase(i, c.t));
}

/** The phrase as `surface` shows it: the Home health tile the short one, a watch's tile at the start of its line. */
export function phraseOn(surface: PhraseSurface, p: ItemPhrase, lang?: string): string {
  if (surface === "healthTile") return p.short;
  // A row or a tile starts a line of its own: a capital ("Closed when last seen · offline since 03:57 PM"); the
  // headline has it mid-sentence ("Door or window left open — closed when last seen …"). One that starts with a name
  // stays as written everywhere ("iPhone battery: low", "eBike: unavailable"; 0.7.1 review).
  if (surface === "hero" || p.named) return p.long;
  return upperFirst(p.long, lang);
}

/** An item named with its phrase, as the hero and the Home health tile say it: "Door or window left open — …". */
export function namedPhrase(name: string, what: string): string {
  // QA: never the same noun twice ("… certificate — certificate expires …").
  return what ? `${withoutRepeatedNoun(name, what)} — ${what}` : name;
}

/**
 * Home Assistant's own host over a limit: "Disk 92% full — over your 90% limit (2.4 GB free)" in the hero and Needs
 * attention; the same without the free space on the tiles ("Disk 92% full — over your 90% limit").
 */
export function hostPhrase(view: HostView, hs: HostStrings, numLoc?: string, lang?: string): ItemPhrase {
  return { kind: "host", long: hostProblemText(view, hs, numLoc, lang), short: hostProblemShort(view, hs, numLoc, lang) };
}

/**
 * The contract: the short phrase is the long one trimmed, never other words. Each of its parts (" · ") is the start of
 * the long one's part at the same place, and the long one has at least as many parts.
 */
export function isTrimOf(short: string, long: string): boolean {
  if (!short) return true;
  const s = short.split(" · ");
  const l = long.split(" · ");
  return s.length <= l.length && s.every((part, n) => (l[n] ?? "").startsWith(part));
}
