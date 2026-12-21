/* A number keeps its unit (QA batch 9, the owner's rule "no ragged wraps"): a count, a duration, a size or a relative
 * time never ends a line with its unit on the next ("1 / problem", "39 / Min.", "1 / min ago"), and "just now" never
 * splits. The joint is a no-break space (U+00A0); text from a locale's own Intl formatter keeps what it has (U+202F in
 * French numbers, before "PM"), as this only ever replaces a plain space.
 *
 * Only that joint: the words of a sentence still wrap where they like ("2 problems need / attention" is fine).
 *
 * Every string table the card reads goes through glueDict() at its accessor (strings(), hostStrings(), …), so a count
 * function needs no care of its own, in any language, now or later (restart-i18n.ts joins its own with its nb()). The
 * formatters (format.ts, sizes, rates, hold times) join theirs with nb(). A function's text arguments with letters
 * and spaces (a monitor's or a device's name) are the user's words and are left exactly as they are. */

export const NBSP = " ";

/** "5" and "min" → "5 min" joined: a number and its unit. */
export function nb(n: number | string, unit: string): string {
  return `${n}${NBSP}${unit}`;
}

/**
 * Join every number in a text to the word, unit or sign after it ("3 h ago" → "3 h ago", "94 %" → "94 %"), and
 * a leading "< " or "≤ " to its number ("< 1 ms"). Spaces between words stay as they are. `keep` names the places
 * (string offsets) to leave alone; the text keeps its length.
 */
export function glue(text: string, keep?: (at: number) => boolean): string {
  if (!/\d/.test(text)) return text;
  const join = (spaces: string, at: number) => (keep?.(at) ? spaces : NBSP.repeat(spaces.length));
  return text
    .replace(/(\d)( +)(?=[\p{L}%°])/gu, (_m, d: string, sp: string, at: number) => d + join(sp, at + 1))
    .replace(/([<>≤≥~])( )(?=\d)/g, (_m, c: string, sp: string, at: number) => c + join(sp, at + 1));
}

/**
 * Text that leaves the card as data (an automation's name and description, stored by Home Assistant and typed into
 * search): plain spaces, never the display's no-break ones.
 */
export function plain(text: string): string {
  return text.replace(/[\u00a0\u202f]/g, " ");
}

/**
 * 0.7.3 (QA, es): a "·" between parts of a line stays with the words before it ("fuera ·"), so no line is the dot alone
 * nor starts with one. Display only; the text reads the same.
 */
export function dotGlue(text: string): string {
  return text.replace(/ · /g, `${NBSP}· `);
}

/** A short phrase that is one thing ("just now", "à l'instant"): every space in it no-break. */
export function phrase(text: string): string {
  return text.replace(/ /g, NBSP);
}

/** Keys whose text is one phrase, never split ("just now" and its kin). */
const PHRASES = new Set(["justNow"]);

const LETTER = /\p{L}/u;

/**
 * A function's result, glued, but never inside the arguments it was given that hold the user's words (a name like
 * "Shelf 2 sensor" stays as typed): only an argument with letters and a space can hold a joint of its own.
 */
function glueResult(out: string, args: readonly unknown[]): string {
  if (!/\d/.test(out)) return out;
  const ranges: [number, number][] = [];
  for (const a of args) {
    if (typeof a !== "string" || !a.includes(" ") || !LETTER.test(a)) continue;
    for (let i = out.indexOf(a); i >= 0; i = out.indexOf(a, i + 1)) ranges.push([i, i + a.length]);
  }
  return ranges.length ? glue(out, (at) => ranges.some(([s, e]) => at >= s && at < e)) : glue(out);
}

function glueValue(key: string, v: unknown): unknown {
  if (typeof v === "string") return PHRASES.has(key) ? phrase(v) : glue(v);
  if (typeof v === "function") {
    const fn = v as (...args: unknown[]) => unknown;
    const wrapped = function (this: unknown, ...args: unknown[]): unknown {
      const r = fn.apply(this, args);
      if (typeof r === "string") return glueResult(r, args);
      if (Array.isArray(r)) return r.map((x) => (typeof x === "string" ? glueResult(x, args) : x));
      return r;
    };
    // Same arity as the original (callers and tests read it).
    Object.defineProperty(wrapped, "length", { value: fn.length });
    return wrapped;
  }
  if (Array.isArray(v)) return v.map((x) => glueValue(key, x));
  if (v && typeof v === "object" && Object.getPrototypeOf(v) === Object.prototype) return glueDict(v as Record<string, unknown>);
  return v;
}

/** A string table with every count, duration and "just now" in it joined (see the top of this file). */
export function glueDict<T extends object>(dict: T): T {
  const out: Record<string, unknown> = {};
  for (const [k, v] of Object.entries(dict)) out[k] = glueValue(k, v);
  return out as T;
}

/** glueDict() once per table: the accessors hand out the same object every time, as before. */
export function gluedOnce<T extends object>(): (dict: T) => T {
  const done = new WeakMap<T, T>();
  return (dict) => {
    let g = done.get(dict);
    if (!g) {
      g = glueDict(dict);
      done.set(dict, g);
    }
    return g;
  };
}

/*
 * QA batch 10 (real HA, 390 px): text the integration or WatchFor sends ("Freezer thermometer: -5 °C", a watch's
 * reason, an item's reading, an incident's reason) wrapped as "-5 / °C". glueText() joins a reading to its unit
 * there, at render time only: the text the card sends anywhere stays plain (plain()), and nothing glued is stored.
 *
 * Narrower than glue(): only a number (signed, decimal, comma decimal: "-5", "−5", "3.3", "1,5") followed by a unit
 * from this list or "%" — never a number and any word, so a name keeps its spaces ("Room 101 Sensor"). Never inside a
 * URL, never inside the names given.
 */
const UNITS = [
  "°C", "°F", "°", "%", "‰",
  "ppm", "ppb", "µg/m³", "μg/m³", "mg/m³", "m³/h", "m³", "L/min", "mL", "ml",
  "dBm", "dB", "lx", "lm", "UV",
  "MWh", "kWh", "Wh", "kVAh", "kVA", "VA", "MW", "kW", "W", "kV", "mV", "V", "mA", "Ah", "mAh",
  "GHz", "MHz", "kHz", "Hz", "rpm",
  "hPa", "kPa", "Pa", "mbar", "bar", "psi", "inHg", "mmHg",
  "km/h", "m/s", "mph", "mm/h", "mm", "cm", "km",
  "kg",
  "TiB", "GiB", "MiB", "KiB", "TB", "GB", "MB", "kB", "KB",
  "Gbit/s", "Mbit/s", "kbit/s", "Gbps", "Mbps", "kbps", "GB/s", "MB/s", "kB/s", "B/s",
  "ms", "µs", "μs", "min", "h", "d", "s",
];
const escape = (u: string) => u.replace(/[.*+?^${}()|[\]\\/]/g, "\\$&");
// Longest first, so "kWh" is never read as "kW"; a unit ends where a word or a number would go on ("5 sensors" is
// not "5 s"). The number starts a token: not after a letter, a digit, or a URL's or a decimal's punctuation.
const READING = new RegExp(
  String.raw`(?<![\p{L}\p{N}_/:=#?&.,@])([-−+]?\d+(?:[.,]\d+)*)( +)(?=(?:${[...UNITS].sort((a, b) => b.length - a.length).map(escape).join("|")})(?![\p{L}\p{N}]))`,
  "gu",
);
const URL_LIKE = /\b[a-z][a-z0-9+.-]*:\/\/\S+|\bwww\.\S+/giu;

/**
 * Text from Home Assistant or WatchFor, for display: each reading joined to its unit with a no-break space
 * ("Freezer thermometer: -5 °C" → "-5 °C" never wraps). `names` (a sensor's, a device's) are left exactly as they are.
 */
export function glueText(text: string, names?: readonly (string | null | undefined)[]): string;
export function glueText(text: string | null | undefined, names?: readonly (string | null | undefined)[]): string | null;
export function glueText(text: string | null | undefined, names: readonly (string | null | undefined)[] = []): string | null {
  if (text === null || text === undefined) return null;
  if (!/\d +\S/.test(text)) return text;
  const keep: [number, number][] = [];
  for (const m of text.matchAll(URL_LIKE)) keep.push([m.index, m.index + m[0].length]);
  for (const n of names) {
    if (!n || !/\d/.test(n)) continue;
    for (let i = text.indexOf(n); i >= 0; i = text.indexOf(n, i + 1)) keep.push([i, i + n.length]);
  }
  return text.replace(READING, (m: string, num: string, sp: string, at: number) =>
    keep.some(([s, e]) => at < e && at + m.length > s) ? m : num + NBSP.repeat(sp.length),
  );
}
