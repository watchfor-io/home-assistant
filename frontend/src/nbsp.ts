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
