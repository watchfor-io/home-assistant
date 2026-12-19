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

/** Absolute date-time for tooltips, honouring HA's 12/24 h preference. */
export function absoluteTime(
  value: string | number | null | undefined,
  locale: HassLocale | undefined,
): string | null {
  const ms = toMillis(value);
  if (ms === null) return null;
  const tf = locale?.time_format;
  const opts: Intl.DateTimeFormatOptions = { dateStyle: "medium", timeStyle: "short" };
  if (tf === "12") opts.hour12 = true;
  if (tf === "24") opts.hour12 = false;
  try {
    return new Intl.DateTimeFormat(locale?.language || undefined, opts).format(new Date(ms));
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

/** "19:42" (today), else "Dec 19, 19:42": a time in the user's time format (0.6.5: when a watch is judged). */
export function clockTime(value: string | number | null | undefined, locale: HassLocale | undefined, now = Date.now()): string | null {
  const ms = toMillis(value);
  if (ms === null) return null;
  const tf = locale?.time_format;
  const opts: Intl.DateTimeFormatOptions = { hour: "2-digit", minute: "2-digit" };
  if (tf === "12") opts.hour12 = true;
  if (tf === "24") opts.hour12 = false;
  if (new Date(ms).toDateString() !== new Date(now).toDateString()) {
    opts.month = "short";
    opts.day = "numeric";
  }
  try {
    return new Intl.DateTimeFormat(locale?.language || undefined, opts).format(new Date(ms));
  } catch {
    return new Date(ms).toISOString().slice(11, 16);
  }
}

/*
 * 0.7.2 (QA): the integration words a time in 24 hours ("(since 22:16)", "nuo 2026-12-18 22:16"), and WatchFor keeps
 * that text as an incident's reason. The card shows each such time in the user's time format, display only: what
 * WatchFor stores is never changed. "since" in each of the integration's languages; never a time already in 12 hours.
 */
const SINCE_TIME = /(?<![\p{L}\p{N}])(since|nuo|seit|sinds|depuis|od|desde) (?:(\d{4})-(\d{2})-(\d{2}) )?([01]\d|2[0-3]):([0-5]\d)(?![\p{N}:]|\s?[AaPp]\.?\s?[Mm](?![\p{L}]))/gu;

/** "Kitchen plug offline (since 22:16)" → "Kitchen plug offline (since 10:16 PM)" with a 12-hour profile. */
export function profileTimes(text: string, locale: HassLocale | undefined): string;
export function profileTimes(text: string | null | undefined, locale: HassLocale | undefined): string | null;
export function profileTimes(text: string | null | undefined, locale: HassLocale | undefined): string | null {
  if (text === null || text === undefined) return null;
  const tf = locale?.time_format;
  return text.replace(SINCE_TIME, (whole: string, word: string, y?: string, mo?: string, d?: string, h?: string, mi?: string) => {
    // A wall-clock time as the integration wrote it (Home Assistant's time zone): formatted as such, never moved.
    const opts: Intl.DateTimeFormatOptions = { hour: "2-digit", minute: "2-digit", timeZone: "UTC" };
    if (tf === "12") opts.hour12 = true;
    if (tf === "24") opts.hour12 = false;
    if (y) {
      opts.month = "short";
      opts.day = "numeric";
    }
    const at = new Date(Date.UTC(y ? Number(y) : 2000, y ? Number(mo) - 1 : 0, y ? Number(d) : 1, Number(h), Number(mi)));
    try {
      return `${word} ${new Intl.DateTimeFormat(locale?.language || undefined, opts).format(at)}`;
    } catch {
      return whole;
    }
  });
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

