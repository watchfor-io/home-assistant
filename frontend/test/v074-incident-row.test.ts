import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import { compactDuration } from "../src/format";
import { heroWords } from "../src/hero-words";
import { LANGS, strings } from "../src/i18n";
import { incidentWhen } from "../src/incident-when";

// 0.7.4 (owner, item 4: B): an Open incidents row says how long its incident has been open ("open for 52 min"), as
// its watch's dialog says it (0.7.3, B1), never when it opened ("opened 17:18"); when it opened is on hover.
// 0.7.5: the incidents are rows of Needs attention; the same words there.
const now = Date.parse("2026-12-21T19:00:00Z");
const ago = (min: number) => new Date(now - min * 60_000).toISOString();
const plain = (s: string) => s.replace(/\u00a0/g, " ");

describe("0.7.4: an Open incidents row, how long it has been open", () => {
  it("the row uses the dialog's words (incidentWhen, open), never 'opened …'", () => {
    const src = readFileSync(fileURLToPath(new URL("../src/panel-card.ts", import.meta.url)), "utf8");
    const panel = src.slice(src.indexOf("private _naRow("), src.indexOf("private _problemSince("));
    expect(panel.length).toBeGreaterThan(1000);
    expect(panel).toContain("incidentWhen(inc.startedAt, null, this._now, this._lang, true)");
    expect(panel).not.toMatch(/\.opened\(/);
    // When it opened stays on hover.
    expect(panel).toMatch(/class="since" title=\$\{sinceAt !== null \? \(absoluteTime\(/);
  });

  it("English and Lithuanian, short and long", () => {
    const row = (min: number, lang: string) => plain(incidentWhen(ago(min), null, now, lang, true).text);
    expect(row(52, "en")).toBe("open for 52 min");
    expect(row(65, "en")).toBe("open for 1 h 5 min");
    expect(row(3 * 24 * 60 + 5, "en")).toBe("open for 3 d");
    expect(row(52, "lt")).toBe("atidarytas jau 52 min.");
    expect(row(65, "lt")).toBe("atidarytas jau 1 val. 5 min.");
  });

  it("every language: its own 'open for', the duration in it, never its 'opened'", () => {
    for (const lang of LANGS) {
      const w = incidentWhen(ago(52), null, now, lang, true);
      const dur = compactDuration(ago(52), now, strings(lang).durUnits)!;
      expect(w.text, lang).toBe(heroWords(lang).openFor(dur));
      expect(w.text, lang).toMatch(/52/);
      expect(w.text, lang).not.toBe(heroWords(lang).opened(dur));
    }
  });
});
