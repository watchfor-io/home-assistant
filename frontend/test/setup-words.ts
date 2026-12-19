/* The card joins a number to its unit with a no-break space (src/nbsp.ts: "1 problem", "39 Min.", "just now"). Most
 * tests check a text's words and write them with plain spaces: for those, a no-break space in the text counts as a
 * space (toBe, toEqual and its kin, toMatch, toContain). An expectation that itself holds a no-break space (a string
 * with U+00A0, a regex that names \u00a0) is about the joints and is compared exactly, as before; so are
 * test/nbsp.test.ts's checks. Objects still compare by identity in toBe. */
import { expect } from "vitest";

const NB = "\u00a0";
const plain = (v: string): string => v.replace(/\u00a0/g, " ");
/** An expectation written with a no-break space (or a regex naming one) wants the joints exactly. */
const exact = (e: string | RegExp): boolean => (typeof e === "string" ? e.includes(NB) : /\u00a0|\\u00a0|\\xa0|\\u\{a0\}/i.test(e.source));
const same = (r: unknown, e: unknown): boolean => Object.is(r, e) || (typeof r === "string" && typeof e === "string" && !exact(e) && plain(r) === e);

expect.addEqualityTesters([
  (a: unknown, b: unknown) => {
    if (typeof a !== "string" || typeof b !== "string" || a === b) return undefined;
    if (a.includes(NB) && b.includes(NB)) return undefined;
    return plain(a) === plain(b);
  },
]);

expect.extend({
  toBe(received: unknown, expected: unknown) {
    return {
      pass: same(received, expected),
      message: () => `expected ${this.utils.printReceived(received)} ${this.isNot ? "not " : ""}to be ${this.utils.printExpected(expected)} // Object.is equality`,
      actual: received,
      expected,
    };
  },
  toMatch(received: unknown, expected: string | RegExp) {
    const text = String(received);
    const seen = exact(expected) ? text : plain(text);
    const pass = typeof expected === "string" ? seen.includes(expected) : new RegExp(expected.source, expected.flags.replace(/[gy]/g, "")).test(seen);
    return {
      pass,
      message: () => `expected ${this.utils.printReceived(received)} ${this.isNot ? "not " : ""}to match ${this.utils.printExpected(expected)}`,
      actual: received,
      expected,
    };
  },
  toContain(received: unknown, expected: unknown) {
    let pass: boolean;
    if (typeof received === "string") pass = typeof expected === "string" && (exact(expected) ? received : plain(received)).includes(expected);
    else if (received !== null && typeof received === "object" && Symbol.iterator in received) pass = [...(received as Iterable<unknown>)].some((x) => same(x, expected));
    else throw new TypeError(`toContain: ${this.utils.printReceived(received)} is not a string or a list`);
    return {
      pass,
      message: () => `expected ${this.utils.printReceived(received)} ${this.isNot ? "not " : ""}to contain ${this.utils.printExpected(expected)}`,
      actual: received,
      expected,
    };
  },
});
