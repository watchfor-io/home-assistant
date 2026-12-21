import type { HassLocale } from "./types";
import type { Strings } from "./i18n";
import { glue, NBSP, nb, phrase } from "./nbsp";

/** Parse an ISO 8601 string or epoch (s or ms) into epoch milliseconds; null when unusable. */
export function toMillis(value: string | number | null | undefined): number | null {
  if (value === null || value === undefined || value === "") return null;
  if (typeof value === "number") {
    if (!Number.isFinite(value)) return null;
    return value < 1e12 ? value * 1000 : value;
  }
  const ms = Date.parse(value);
  return Number.isNaN(ms) ? null : ms;
}

/** Human relative time ("just now", "5 min ago", "3 h ago", "2 d ago"); the number keeps its unit, "just now" whole. */
export function relativeTime(
  value: string | number | null | undefined,
  now: number,
  t: Strings,
): string | null {
  const ms = toMillis(value);
  if (ms === null) return null;
  const diff = now - ms;
  const abs = Math.abs(diff);
  if (abs < 45_000) return phrase(t.justNow);
  let n: number;
  let unit: "m" | "h" | "d";
  if (abs < 3_600_000) {
    n = Math.max(1, Math.round(abs / 60_000));
    unit = "m";
    if (n === 60) {
      n = 1;
      unit = "h";
    }
  } else if (abs < 86_400_000) {
    n = Math.round(abs / 3_600_000);
    unit = "h";
    if (n === 24) {
      n = 1;
      unit = "d";
    }
  } else {
    n = Math.round(abs / 86_400_000);
    unit = "d";
  }
  return glue(diff >= 0 ? t.ago(n, unit) : t.inFuture(n, unit));
}

/** Unit abbreviations for compact durations, from the card's language (Strings.durUnits). */
export type DurationUnits = { m: string; h: string; d: string };
const EN_UNITS: DurationUnits = { m: "min", h: "h", d: "d" };

/**
 * Duration since a timestamp in compact form: "12 min", "3 h", "2 d" (units in the card's language). One value, so
 * it never wraps inside ("3 h 5 min" stays whole; QA batch 9: "39 / Min.").
 */
export function compactDuration(value: string | number | null | undefined, now: number, u: DurationUnits = EN_UNITS): string | null {
  const ms = toMillis(value);
  if (ms === null) return null;
  const diff = Math.max(0, now - ms);
  if (diff < 60_000) return `<1${NBSP}${u.m}`;
  if (diff < 3_600_000) return nb(Math.floor(diff / 60_000), u.m);
  if (diff < 86_400_000) {
    const h = Math.floor(diff / 3_600_000);
    const m = Math.floor((diff % 3_600_000) / 60_000);
    return m && h < 10 ? `${nb(h, u.h)}${NBSP}${nb(m, u.m)}` : nb(h, u.h);
  }
  return nb(Math.floor(diff / 86_400_000), u.d);
}

/** Map HA's number_format setting to a BCP 47 locale for Intl. */
export function numberLocale(locale: HassLocale | undefined, fallbackLanguage = "en"): string | undefined {
  const language = locale?.language || fallbackLanguage;
  switch (locale?.number_format) {
    case "comma_decimal":
      return "en-US";
    case "decimal_comma":
      return "de-DE";
    case "space_comma":
      return "fr-FR";
    case "system":
      return undefined;
    case "none":
      return language;
    default:
      return language;
  }
}

const nfCache = new Map<string, Intl.NumberFormat>();
export function nf(locale: string | undefined, min: number, max: number, grouping = true): Intl.NumberFormat {
  const key = `${locale ?? ""}|${min}|${max}|${grouping}`;
  let f = nfCache.get(key);
  if (!f) {
    try {
      f = new Intl.NumberFormat(locale, {
        minimumFractionDigits: min,
        maximumFractionDigits: max,
        useGrouping: grouping,
      });
    } catch {
      f = new Intl.NumberFormat("en", { minimumFractionDigits: min, maximumFractionDigits: max });
    }
    nfCache.set(key, f);
  }
  return f;
}

/**
 * "182 ms", "1.8 s", "12 s". QA batch 8: never "0 ms": a check that took a fraction of a millisecond is "< 1 ms", and
 * exactly 0 is no reading (WatchFor sends 0 for a check without a response time, an SSL check's), so null.
 */
export function formatResponseTime(ms: number | null | undefined, locale?: string): string | null {
  if (ms === null || ms === undefined || !Number.isFinite(ms) || ms <= 0) return null;
  if (ms < 0.5) return `<${NBSP}${nb(1, "ms")}`;
  if (ms < 1000) return nb(Math.round(ms), "ms");
  const s = ms / 1000;
  return nb(nf(locale, 0, s < 10 ? 1 : 0).format(s), "s");
}

/** Languages that put a space before the percent sign (CLDR). */
const SPACE_BEFORE_PERCENT = new Set(["lt", "de", "fr", "fi", "sv", "nb", "no", "da", "cs", "sk", "pl", "ru", "uk", "es", "lv", "et"]);

export function percentSuffix(language: string | undefined): string {
  const base = (language || "en").split("-")[0]!.toLowerCase();
  return SPACE_BEFORE_PERCENT.has(base) ? " %" : "%";
}

/**
 * Uptime percentage, floored (never rounds 99.996 up to "100") with 2 decimals.
 * Exactly 100 prints as "100%".
 */
export function formatUptime(pct: number | null | undefined, locale?: string, language?: string): string | null {
  if (pct === null || pct === undefined || !Number.isFinite(pct)) return null;
  const clamped = Math.min(100, Math.max(0, pct));
  const suffix = percentSuffix(language ?? locale);
  if (clamped >= 100) return `100${suffix}`;
  const floored = Math.floor(clamped * 100) / 100;
  return `${nf(locale, 2, 2).format(floored)}${suffix}`;
}

/** Whole percent for resource usage: "94%"; QA batch 8: "< 1%" for a share that rounds to 0 but isn't (0 stays 0%). */
export function formatPercent(pct: number | null | undefined, locale?: string, language?: string): string | null {
  if (pct === null || pct === undefined || !Number.isFinite(pct)) return null;
  if (pct > 0 && pct < 0.5) return `<${NBSP}${nf(locale, 0, 0).format(1)}${percentSuffix(language ?? locale)}`;
  return `${nf(locale, 0, 0).format(Math.round(Math.min(100, Math.max(0, pct))))}${percentSuffix(language ?? locale)}`;
}

/**
 * The profile's 12/24-hour choice as Home Assistant reads it: "12" and "24" as set, "system" the browser's own format
 * (0.7.2 review), "language" (or none) the language's: undefined, Intl decides from the language.
 */
export function hour12Of(locale: Pick<HassLocale, "time_format"> | undefined): boolean | undefined {
  const tf = locale?.time_format;
  if (tf === "12") return true;
  if (tf === "24") return false;
  if (tf === "system") return new Intl.DateTimeFormat(undefined, { hour: "numeric" }).resolvedOptions().hour12 ?? false;
  return undefined;
}

/**
 * 0.7.3: the hour as Home Assistant writes it: "3:57 PM" in 12 hours (never "03:57 PM"), "07:00" in 24. `h12` from
 * hour12Of; undefined: the language's own clock decides.
 */
export function hourStyle(language: string | undefined, h12: boolean | undefined): "numeric" | "2-digit" {
  if (h12 !== undefined) return h12 ? "numeric" : "2-digit";
  const key = language ?? "";
  let twelve = HOUR12_BY_LANG.get(key);
  if (twelve === undefined) {
    try {
      twelve = new Intl.DateTimeFormat(language || undefined, { hour: "numeric" }).resolvedOptions().hour12 ?? false;
    } catch {
      twelve = false;
    }
    HOUR12_BY_LANG.set(key, twelve);
  }
  return twelve ? "numeric" : "2-digit";
}
const HOUR12_BY_LANG = new Map<string, boolean>();

/*
 * 0.7.2 QA: the profile's time zone, as Home Assistant reads it: "server" shows every time in Home Assistant's own zone,
 * "local" (the default) in the browser's. The integration writes the times in its texts in Home Assistant's zone. The
 * cards note both whenever Home Assistant hands them `hass` (one page, one profile).
 */
let zones: { server?: string; shown?: string } = {};

export function noteTimeZones(hass: { locale?: Pick<HassLocale, "time_zone">; config?: { time_zone?: string } } | undefined): void {
  const server = hass?.config?.time_zone || undefined;
  zones = { server, shown: hass?.locale?.time_zone === "server" ? server : undefined };
}

/** The zone times are shown in: Home Assistant's for a "server" profile, else undefined (the browser's). */
export function shownZone(): string | undefined {
  return zones.shown;
}

/** "2026-12-19": the day of an instant in a zone (undefined: the browser's). */
export function dayIn(ms: number, zone: string | undefined): string {
  try {
    return new Intl.DateTimeFormat("en-CA", { year: "numeric", month: "2-digit", day: "2-digit", timeZone: zone }).format(new Date(ms));
  } catch {
    return new Date(ms).toDateString();
  }
}

/** How far a zone's wall clock is ahead of UTC at an instant (ms). */
function zoneOffset(ms: number, zone: string): number {
  const parts = new Intl.DateTimeFormat("en-US", {
    timeZone: zone,
    hourCycle: "h23",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  }).formatToParts(new Date(ms));
  const part = (type: Intl.DateTimeFormatPartTypes) => Number(parts.find((p) => p.type === type)?.value ?? 0);
  return Date.UTC(part("year"), part("month") - 1, part("day"), part("hour"), part("minute"), part("second")) - Math.floor(ms / 1000) * 1000;
}

/**
 * The instant a wall-clock time in Home Assistant's zone stands for (as the integration writes it): with no day given,
 * today there. Without Home Assistant's zone known, the browser's.
 */
export function serverWallClock(hour: number, minute: number, now: number, day?: [number, number, number]): number {
  const zone = zones.server;
  if (!zone) {
    const d = day ? new Date(day[0], day[1] - 1, day[2]) : new Date(now);
    d.setHours(hour, minute, 0, 0);
    return d.getTime();
  }
  try {
    const [y, mo, d] = day ?? (dayIn(now, zone).split("-").map(Number) as [number, number, number]);
    const guess = Date.UTC(y, mo - 1, d, hour, minute);
    const first = guess - zoneOffset(guess, zone);
    return guess - zoneOffset(first, zone);
  } catch {
    return Date.UTC(2000, 0, 1, hour, minute);
  }
}

/** Round 3: leeway between the text an incident keeps being written and the incident's start (the report's way). */
const WRITTEN_SLACK_MS = 5 * 60_000;

/**
 * Round 3: the instant a date-less time in a stored text stands for (an incident's reason). The integration writes a
 * time without its date only on the day it writes it (describe.format_time): Home Assistant's day of `written`, or the
 * day before when that is later than `written` (a report sent just before midnight); never later than now.
 */
export function writtenWallClock(hour: number, minute: number, written: number, now: number): number {
  const [y, mo, d] = dayIn(written, zones.server).split("-").map(Number);
  if (y === undefined || mo === undefined || d === undefined || [y, mo, d].some((n) => !Number.isFinite(n))) return serverWallClock(hour, minute, now);
  const latest = Math.min(written + WRITTEN_SLACK_MS, now);
  let at = serverWallClock(hour, minute, now, [y, mo, d]);
  for (let back = 1; back <= 2 && at > latest; back++) {
    const day = new Date(Date.UTC(y, mo - 1, d - back));
    at = serverWallClock(hour, minute, now, [day.getUTCFullYear(), day.getUTCMonth() + 1, day.getUTCDate()]);
  }
  return at;
}

/** Absolute date-time for tooltips, honouring HA's 12/24 h preference and the profile's time zone. */
export function absoluteTime(
  value: string | number | null | undefined,
  locale: HassLocale | undefined,
): string | null {
  const ms = toMillis(value);
  if (ms === null) return null;
  const opts: Intl.DateTimeFormatOptions = { dateStyle: "medium", timeStyle: "short" };
  const h12 = hour12Of(locale);
  if (h12 !== undefined) opts.hour12 = h12;
  if (zones.shown) opts.timeZone = zones.shown;
  try {
    return timeGlue(new Intl.DateTimeFormat(locale?.language || undefined, opts).format(new Date(ms)));
  } catch {
    return new Date(ms).toISOString();
  }
}

/**
 * "iPhone", "eBike", "macOS": a first word that starts small and has a capital after it is a name, kept as it is (our
 * own words never start like that; 0.7.1 review).
 */
export function startsWithMixedCase(text: string): boolean {
  const first = text.split(/[\s:·,—–]/u, 1)[0] ?? "";
  return /^\p{Ll}/u.test(first) && /\p{Lu}/u.test(first.slice(1));
}

/** "checking after restart" → "Checking after restart" (the first letter, in the text's language); "iPhone" stays. */
export function capitalize(text: string): string {
  if (!text || startsWithMixedCase(text)) return text;
  return text.charAt(0).toLocaleUpperCase() + text.slice(1);
}

/**
 * "19:42" (today), else "Dec 19, 19:42": a time in the user's time format (0.6.5: when a watch is judged), in the
 * profile's time zone (0.7.2 QA).
 */
export function clockTime(value: string | number | null | undefined, locale: HassLocale | undefined, now = Date.now()): string | null {
  const ms = toMillis(value);
  if (ms === null) return null;
  const h12 = hour12Of(locale);
  const opts: Intl.DateTimeFormatOptions = { hour: hourStyle(locale?.language, h12), minute: "2-digit" };
  if (h12 !== undefined) opts.hour12 = h12;
  if (zones.shown) opts.timeZone = zones.shown;
  if (dayIn(ms, zones.shown) !== dayIn(now, zones.shown)) {
    opts.month = "short";
    opts.day = "numeric";
  }
  try {
    return timeGlue(new Intl.DateTimeFormat(locale?.language || undefined, opts).format(new Date(ms)));
  } catch {
    return new Date(ms).toISOString().slice(11, 16);
  }
}

/**
 * 0.7.2 QA final 4: a time as clockTime writes it for today, without a date ("23:46", "11:46 PM", "10:46 p. m.",
 * "10:46 popiet"). Words that take only a clock time (Spanish "desde las", Portuguese "desde as") take another form
 * before a date ("desde el 20 dic, 23:46"), as French "depuis le 20 déc., 23:46".
 */
export function isClockOnly(text: string): boolean {
  return /^\d{1,2}[:.]\d{2}(?:\s*[\p{L}.](?:[\p{L}.\s]*[\p{L}.])?)?$/u.test(text.trim());
}

/**
 * 0.7.3: a time after a word that takes only a clock time (es "a las", pt "às", fr "à", de "um", nl "om", pl "o") and
 * the word for one with its date (clockTime adds the day when it isn't today): "a las 07:00", "el 21 dic, 07:00".
 * `dated` may be "" (pl: the date alone).
 */
export function clockOr(time: string, clock: string, dated: string): string {
  const word = isClockOnly(time) ? clock : dated;
  return word ? `${word} ${time}` : time;
}

/*
 * 0.7.2 (QA): the integration words a time in 24 hours ("(since 22:16)", "nuo 2026-12-18 22:16", "judged from 22:31"),
 * and WatchFor keeps that text as an incident's reason. The card shows each such time in the user's time format,
 * display only: what WatchFor stores is never changed. 0.7.2 review: every time the integration wrote, not only after
 * "since" (a 24/12 mix otherwise); never one already in 12 hours, nor part of a longer number ("12:30:45", "1.12:30").
 * Round 2: only a time as the integration writes it, after its own words for one ("since", "nuo", "from", "(", …: the
 * words describe.py puts before a time, test_v072_profile_time_cues.py keeps them in step) or with its date; never
 * "Score 10:10" nor "16:10 display". A range ("12:00-13:00", "12:30/14:00") changes on both sides or on neither.
 */
const T24 = "([01]\\d|2[0-3]):([0-5]\\d)";
const TIME_24 = new RegExp(
  `(?<![\\p{L}\\p{N}:./-])(?:(\\d{4})-(\\d{2})-(\\d{2}) )?${T24}(?:(\\s?[-–/]\\s?)${T24})?(?![\\p{N}:]|[.,]\\d|\\s?[AaPp]\\.?\\s?[Mm](?![\\p{L}]))`,
  "gu",
);

/**
 * The words the integration puts right before a time it writes (describe.py), in its 9 languages. Round 3: a short
 * word ("o", "de", "um", "at") only with the word the integration writes before it ("najpóźniej o", "partir de"), so
 * "Programa de 16:10" in a sensor's reading stays; the Polish and Lithuanian "since" ("od", "nuo") stand alone.
 */
export const TIME_CUES: readonly string[] = [
  "aconteceu", "arrivé", "até", "avant", "back-up", "backup", "bem-sucedida", "bem-sucedido", "bis", "correcta",
  "depuis", "desde", "from", "gebeurd", "happened", "iki", "kopija", "nastąpiło", "nuo", "ocurrió", "od", "passiert",
  "réussie", "seit", "since", "sinds", "vanaf", "vóór", "vėliausiai", "zapasowa", "įvyko",
  "tardar a las", "até às", "até à", "back, at", "antes de las", "antes de la", "desde las", "expected by", "happen by", "máximo às",
  "najpóźniej o", "nastąpiło do", "oczekiwane do", "partir das", "partir de", "spätestens um", "tard à", "tardar às",
  "uiterlijk om", "wird ab",
];
const cuePattern = (cue: string) => cue.replace(/[.*+?^${}()|[\]\\]/g, "\\$&").replace(/ /g, "\\s+");
// 0.7.2 review (round 6): cues whose last word only takes a clock time (an article or "at": es "antes de las", pt "até
// às", "a partir das", fr "avant", "à", de "um", nl "om", pl "o"): a date there reads wrong ("antes de las 19 dic,
// 07:00"), so the time after them stays without one (the incident's row says the day it opened).
const CLOCK_ONLY = /(?:^|[\s(])(?:las|la|às|as|das|à|avant|um|om|o)\s?:?\s$/iu;
// French "depuis" right before the time (describe.py: "depuis {time}"), never "depuis le".
const DEPUIS = /(?:^|[\s(])depuis\s$/iu;
// The cue, a colon after it if any (French puts a space before it), a space; or "(".
const CUED = new RegExp(`(?:(?:^|[\\s(])(?:${TIME_CUES.map(cuePattern).join("|")})\\s?:?\\s|\\()$`, "iu");

/**
 * "1:58 AM" stays on one line: the time and its AM/PM never part (Chrome formats them with a plain space). A no-break
 * space, as wide as the plain one Home Assistant shows.
 */
export function timeGlue(text: string): string {
  return text.replace(/(\d{1,2}[:.]\d{2})[ \u202f](?=\p{L})/gu, "$1\u00a0");
}

/**
 * "Kitchen plug offline (since 22:16)" → "Kitchen plug offline (since 10:16 PM)" with a 12-hour profile. `keep`: names
 * in the text (a sensor called "Timer 07:00") stay as written. 0.7.2 QA: in the profile's time zone too, as the
 * card's own times are (Home Assistant's 23:58 in London is 01:58 for a "local" profile in Vilnius, the next day).
 * `written` (round 3): when a stored text was written (an incident's start), for a time it gives without its date.
 * Round 4: given at all, the text is a stored one: missing or unreadable, its date-less time is the latest one at or
 * before now (never tomorrow's). Left out (a watch's live words, "judged from 19:42"), it is today's, as before.
 */
export function profileTimes(text: string, locale: HassLocale | undefined, keep?: readonly string[], ...written: [written?: string | number | null]): string;
export function profileTimes(
  text: string | null | undefined,
  locale: HassLocale | undefined,
  keep?: readonly string[],
  ...written: [written?: string | number | null]
): string | null;
export function profileTimes(
  text: string | null | undefined,
  locale: HassLocale | undefined,
  keep: readonly string[] = [],
  ...written: [written?: string | number | null]
): string | null {
  if (text === null || text === undefined) return null;
  const kept: Array<[number, number]> = [];
  for (const name of keep) {
    if (!name) continue;
    for (let at = text.indexOf(name); at >= 0; at = text.indexOf(name, at + name.length)) kept.push([at, at + name.length]);
  }
  const h12 = hour12Of(locale);
  const now = Date.now();
  // Shown where it was written: Home Assistant's zone ("server", or the browser in the same zone), else moved.
  const moved = zones.server !== undefined && zones.shown === undefined && zones.server !== browserZone();
  const one = (h: string, mi: string, y?: string, mo?: string, d?: string, clockOnly = false): string | null => {
    const opts: Intl.DateTimeFormatOptions = { hour: hourStyle(locale?.language, h12), minute: "2-digit", timeZone: "UTC" };
    if (h12 !== undefined) opts.hour12 = h12;
    let at = new Date(Date.UTC(y ? Number(y) : 2000, y ? Number(mo) - 1 : 0, y ? Number(d) : 1, Number(h), Number(mi)));
    let dated = Boolean(y);
    // QA final: a stored text's time without its date (an incident's "(since 23:01)") also gets its day when that
    // isn't today, in the zone the card shows ("Dec 19, 11:01 PM", as "What's wrong" says it), moved or not.
    if (moved || (written.length > 0 && !y)) {
      // The instant it stands for, in the shown zone: dated when given one, or when it lands on another day. Round
      // 3: a stored text's time without its date lies on the day it was written (`written`), never after now.
      const day: [number, number, number] | undefined = y ? [Number(y), Number(mo), Number(d)] : undefined;
      const wrote = written.length ? (toMillis(written[0]) ?? now) : null;
      at = new Date(day || wrote === null ? serverWallClock(Number(h), Number(mi), now, day) : writtenWallClock(Number(h), Number(mi), wrote, now));
      opts.timeZone = zones.shown;
      dated ||= !clockOnly && dayIn(at.getTime(), zones.shown) !== dayIn(now, zones.shown);
    }
    if (dated) {
      opts.month = "short";
      opts.day = "numeric";
    }
    try {
      return timeGlue(new Intl.DateTimeFormat(locale?.language || undefined, opts).format(at));
    } catch {
      return null;
    }
  };
  return text.replace(
    TIME_24,
    (whole: string, y: string | undefined, mo: string | undefined, d: string | undefined, h: string, mi: string, sep: string | undefined, h2: string | undefined, mi2: string | undefined, offset: number) => {
      if (kept.some(([from, to]) => offset < to && offset + whole.length > from)) return whole;
      const before = text.slice(Math.max(0, offset - 24), offset);
      if (!y && !CUED.test(before)) return whole;
      const clockOnly = CLOCK_ONLY.test(before);
      const one1 = one(h, mi, y, mo, d, clockOnly);
      if (one1 === null) return whole;
      // 0.7.3: French "depuis 23:46" with its date is "depuis le 20 déc., 23:46" (as cant-check-i18n.ts says it).
      const first = DEPUIS.test(before) && !isClockOnly(one1) ? `le ${one1}` : one1;
      if (sep === undefined || h2 === undefined || mi2 === undefined) return first;
      const second = one(h2, mi2, y, mo, d, clockOnly);
      return second === null ? whole : `${first}${sep}${second}`;
    },
  );
}

/** The browser's own time zone ("Europe/Vilnius"). */
function browserZone(): string | undefined {
  try {
    return new Intl.DateTimeFormat().resolvedOptions().timeZone;
  } catch {
    return undefined;
  }
}

/** A short date label ("Dec 11") for uptime-bar tooltips. */
export function shortDate(isoDate: string, language: string | undefined): string {
  const ms = Date.parse(`${isoDate}T12:00:00`);
  if (Number.isNaN(ms)) return isoDate;
  try {
    return new Intl.DateTimeFormat(language || undefined, { month: "short", day: "numeric" }).format(new Date(ms));
  } catch {
    return isoDate;
  }
}

/** A date with the year ("Dec 11, 2027") for expiry dates. */
export function longDate(isoDate: string, language: string | undefined): string {
  const ms = Date.parse(`${isoDate}T12:00:00`);
  if (Number.isNaN(ms)) return isoDate;
  try {
    return new Intl.DateTimeFormat(language || undefined, { year: "numeric", month: "short", day: "numeric" }).format(new Date(ms));
  } catch {
    return isoDate;
  }
}

/** Monitor types whose `target` is a ping URL/token — never shown. */
const SECRET_TARGET_TYPES = new Set(["heartbeat", "cron", "push"]);

/** Host-part of a URL target for a compact secondary line; leaves non-URLs untouched. */
export function prettyTarget(target: string | null | undefined, type?: string | null): string | null {
  if (!target) return null;
  if (type && SECRET_TARGET_TYPES.has(type.toLowerCase())) return null;
  if (/^\/p\//.test(target.trim())) return null;
  const trimmed = target.trim();
  if (/^[a-z][a-z0-9+.-]*:\/\//i.test(trimmed)) {
    try {
      const u = new URL(trimmed);
      const path = u.pathname === "/" ? "" : u.pathname;
      return `${u.host}${path}`.slice(0, 80);
    } catch {
      return trimmed.slice(0, 80);
    }
  }
  return trimmed.slice(0, 80);
}

/** A monitor's latest time, worded as a run for browser/Playwright journeys ("run 19 s"). */
export function checkTime(m: { type?: string | null; response_time_ms?: number | null }, t: { runFor(d: string): string }, locale?: string): string | null {
  const s = formatResponseTime(m.response_time_ms, locale);
  if (!s) return null;
  const type = String(m.type ?? "").toLowerCase();
  return type === "browser" || type === "playwright" ? t.runFor(s) : s;
}

