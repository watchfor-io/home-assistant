// QA batch 9 (real HA, owner rule "no ragged wraps"): a number never ends a line with its unit on the next ("just /
// now", "1 / min ago", "1 / problem", "39 / Min."). These look at the raw characters: a regex's verdict, or an
// expectation written with the no-break space itself (compared exactly; see test/setup-words.ts).
import { describe, expect, it } from "vitest";
import { alertsOffStrings } from "../src/alerts-off";
import { batteryStrings } from "../src/batteries";
import { cantCheckStrings } from "../src/cant-check-i18n";
import { compactDuration, formatPercent, formatResponseTime, formatUptime, relativeTime } from "../src/format";
import { goneStrings } from "../src/gone-i18n";
import { heroWords } from "../src/hero-words";
import { homeWatchStrings } from "../src/home-watch";
import { gbText, holdText, memUsedText } from "../src/host";
import { hostStrings } from "../src/host-i18n";
import { LANGS, strings } from "../src/i18n";
import { glue, glueDict, NBSP } from "../src/nbsp";
import { otherHomesText } from "../src/other-homes";
import { rateText, sizeText } from "../src/server-charts";
import { serverStrings } from "../src/server-i18n";
import { statusWords } from "../src/status-words";
import { systemStrings } from "../src/system-i18n";
import { withValue } from "../src/watch-edit";
import { editorStrings } from "../src/watch-editor-i18n";

const NOW = Date.UTC(2026, 11, 19, 12, 0, 0);
/** A plain space between a digit and the word, unit or sign after it: the joint that may break. */
const LOOSE = /\d (?=[\p{L}%°])/u;
const ago = (ms: number) => NOW - ms;

/** Every string table the card reads, by its accessor, in `lang`. */
const tables = (lang: string): [string, object][] => [
  ["strings", strings(lang)],
  ["hostStrings", hostStrings(lang)],
  ["serverStrings", serverStrings(lang)],
  ["goneStrings", goneStrings(lang)],
  ["editorStrings", editorStrings(lang)],
  ["cantCheckStrings", cantCheckStrings(lang)],
  ["statusWords", statusWords(lang)],
  ["batteryStrings", batteryStrings(lang)],
  ["homeWatchStrings", homeWatchStrings(lang)],
  ["heroWords", heroWords(lang)],
  ["alertsOffStrings", alertsOffStrings(lang)],
  ["systemStrings", systemStrings(lang)],
];

/** Every text a table gives: its words, and each function called with counts (0, 1, 2, 5, 21, 39). */
function texts(table: object, path = ""): [string, string][] {
  const out: [string, string][] = [];
  for (const [k, v] of Object.entries(table)) {
    const at = `${path}${k}`;
    if (typeof v === "string") out.push([at, v]);
    else if (typeof v === "function") {
      for (const n of [0, 1, 2, 5, 21, 39]) {
        let r: unknown;
        try {
          r = (v as (...a: unknown[]) => unknown)(...Array.from({ length: Math.max(1, v.length) }, () => n));
        } catch {
          continue; // wants something other than a number
        }
        if (typeof r === "string") out.push([`${at}(${n})`, r]);
        else if (Array.isArray(r)) for (const x of r) if (typeof x === "string") out.push([`${at}(${n})`, x]);
      }
    } else if (v && typeof v === "object" && !Array.isArray(v)) out.push(...texts(v, `${at}.`));
  }
  return out;
}

describe("a number keeps its unit (QA batch 9)", () => {
  it("joins a number to the word, unit or sign after it, and nothing else", () => {
    expect(glue("1 problem")).toBe(`1${NBSP}problem`);
    expect(glue("2 problems need attention")).toBe(`2${NBSP}problems need attention`);
    expect(glue("vor 39 Min.")).toBe(`vor 39${NBSP}Min.`);
    expect(glue("94 %")).toBe(`94${NBSP}%`);
    expect(glue("< 1 ms")).toBe(`<${NBSP}1${NBSP}ms`);
    expect(glue("21 °C")).toBe(`21${NBSP}°C`);
    // Words alone, a time, a number before a sign or another number: as they were.
    expect(glue("All good")).toBe("All good");
    expect(glue("since 13:15")).toBe("since 13:15");
    expect(glue("9 / 12")).toBe("9 / 12");
    // A locale's own joint (U+202F before PM) stays.
    expect(glue("1:15 PM")).toBe("1:15 PM");
  });

  it("the four QA cases, in English, Lithuanian and German", () => {
    const en = strings("en");
    const lt = strings("lt");
    const de = strings("de");
    expect(relativeTime(ago(5_000), NOW, en)).toBe(`just${NBSP}now`);
    expect(relativeTime(ago(5_000), NOW, lt)).toBe(`ką${NBSP}tik`);
    expect(relativeTime(ago(5_000), NOW, de)).toBe(`gerade${NBSP}eben`);
    expect(relativeTime(ago(60_000), NOW, en)).toBe(`1${NBSP}min ago`);
    expect(LOOSE.test(relativeTime(ago(60_000), NOW, lt)!)).toBe(false);
    expect(relativeTime(ago(60_000), NOW, de)).toMatch(/1 Min\./);
    expect(en.problems(1)).toBe(`1${NBSP}problem`);
    expect(lt.problems(1)).toMatch(/^1 \p{L}/u);
    expect(de.problems(1)).toBe(`1${NBSP}Problem`);
    expect(compactDuration(ago(39 * 60_000), NOW, de.durUnits)).toBe(`39${NBSP}Min.`);
    expect(compactDuration(ago(39 * 60_000), NOW, lt.durUnits)).toBe(`39${NBSP}min.`);
    expect(compactDuration(ago(39 * 60_000), NOW, en.durUnits)).toBe(`39${NBSP}min`);
  });

  it("in every language: relative times, compact durations, and 'just now' whole", () => {
    for (const lang of LANGS) {
      const t = strings(lang);
      const just = relativeTime(ago(5_000), NOW, t)!;
      expect(just.includes(" "), `${lang}: "${just}"`).toBe(false);
      expect(just.replace(/ /g, " "), lang).toBe(t.justNow.replace(/ /g, " "));
      for (const ms of [60_000, 39 * 60_000, 3 * 3_600_000, 2 * 86_400_000]) {
        for (const at of [ago(ms), NOW + ms]) {
          const rel = relativeTime(at, NOW, t)!;
          expect(LOOSE.test(rel), `${lang}: "${rel}"`).toBe(false);
          expect(rel, lang).toMatch(/\d \S/);
        }
        // A compact duration is one value: no plain space anywhere ("3 h 5 min").
        const dur = compactDuration(ago(ms + 5 * 60_000), NOW, t.durUnits)!;
        expect(dur.includes(" "), `${lang}: "${dur}"`).toBe(false);
      }
      expect(compactDuration(ago(10_000), NOW, t.durUnits)!.includes(" ")).toBe(false);
    }
  });

  it("in every language: every count in every string table", () => {
    let seen = 0;
    for (const lang of LANGS) {
      for (const [name, table] of tables(lang)) {
        for (const [key, text] of texts(table)) {
          seen++;
          expect(LOOSE.test(text), `${lang} ${name}.${key}: "${text}"`).toBe(false);
        }
      }
      const other = otherHomesText(lang, 2);
      expect(LOOSE.test(other), `${lang} otherHomesText: "${other}"`).toBe(false);
    }
    expect(seen).toBeGreaterThan(5000);
  });

  it("only the number's joint: the rest of a sentence still wraps", () => {
    const line = otherHomesText("en", 2);
    expect(line.split(NBSP)).toHaveLength(2);
    expect(line).toMatch(/^2 other homes in this organization have problems$/);
    expect(strings("en").pending(2)).toMatch(/^2 waiting for first check$/);
  });

  it("the user's words stay as typed (a name with a number in it)", () => {
    const en = strings("en");
    expect(en.issueDown("Shelf 2 sensor")).toBe("Shelf 2 sensor down");
    expect(en.issueDown("Shelf 2 sensor").includes(NBSP)).toBe(false);
    // The table's own words around a name are still joined.
    const t = glueDict({ f: (name: string, n: number) => `${name}: ${n} problems` });
    expect(t.f("Rack 3 fan", 2)).toBe(`Rack 3 fan: 2${NBSP}problems`);
  });

  it("the tables are made once and keep their functions' arity", () => {
    expect(strings("en")).toBe(strings("en"));
    expect(hostStrings("de")).toBe(hostStrings("de"));
    expect(goneStrings("lt")).toBe(goneStrings("lt"));
    expect(strings("en").problems.length).toBe(1);
    expect(strings("en").ago.length).toBe(2);
  });

  it("the tests' own rule (setup-words.ts): words compare with plain spaces, a joint written out compares exactly", () => {
    expect(`1${NBSP}problem`).toBe("1 problem");
    expect(`1${NBSP}problem`).toMatch(/^1 problem$/);
    expect([`1${NBSP}problem`]).toEqual(["1 problem"]);
    expect("1 problem").not.toBe(`1${NBSP}problem`);
    expect("1 problem").not.toMatch(/^1\u00a0problem$/);
    expect({ a: 1 }).not.toBe({ a: 1 });
  });

  it("the host dialog's memory line names its unit once (\"3.3 of 8 GB used\", never \"3.3 GB of 8 GB\")", () => {
    const GIB = 1024 ** 3;
    const line = (lang: string) => memUsedText(3.3 * GIB, 8 * GIB, hostStrings(lang), lang);
    expect(line("en")).toBe(`3.3${NBSP}of 8${NBSP}GB used`);
    expect(line("lt")).toBe(`naudojama 3,3${NBSP}iš 8${NBSP}GB`);
    expect(line("de")).toBe(`3,3${NBSP}von 8${NBSP}GB belegt`);
    for (const lang of LANGS) expect(line(lang).match(/GB/g), lang).toHaveLength(1);
    expect(memUsedText(0.01 * GIB, 8 * GIB, hostStrings("en"), "en")).toBe(`<${NBSP}0.1${NBSP}of 8${NBSP}GB used`);
    expect(memUsedText(null, 8 * GIB, hostStrings("en"), "en")).toBe("");
    expect(memUsedText(3 * GIB, 0, hostStrings("en"), "en")).toBe("");
  });

  it("text built around a joined value keeps its joint (the editor's condition: \"below 20 %\")", () => {
    expect(withValue("a number drops below…", `20${NBSP}%`)).toBe(`a number drops below 20${NBSP}%`);
    expect(withValue("ein Wert unter … fällt", `20${NBSP}°C`)).toBe(`ein Wert unter 20${NBSP}°C fällt`);
    expect(withValue("the state is…", "on")).toBe("the state is on");
  });

  it("sizes, times, rates and percentages", () => {
    expect(formatResponseTime(182)).toBe(`182${NBSP}ms`);
    expect(formatResponseTime(1800, "en")).toBe(`1.8${NBSP}s`);
    expect(formatResponseTime(0.3)).toBe(`<${NBSP}1${NBSP}ms`);
    expect(formatPercent(94, "lt", "lt")).toBe(`94${NBSP}%`);
    expect(formatUptime(99.5, "de", "de")).toBe(`99,50${NBSP}%`);
    expect(gbText(31 * 1024 ** 3, "en")).toBe(`31${NBSP}GB`);
    expect(gbText(1024 ** 2, "en")).toBe(`<${NBSP}0.1${NBSP}GB`);
    expect(holdText(90 * 60)).toBe(`1${NBSP}h${NBSP}30${NBSP}min`);
    expect(sizeText(640 * 1024 ** 2, "en")).toBe(`640${NBSP}MB`);
    expect(rateText(1500, "en")).toBe(`1.5${NBSP}kB/s`);
  });
});
