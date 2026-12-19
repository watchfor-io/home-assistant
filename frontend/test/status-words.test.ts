import { describe, expect, it } from "vitest";
import { pctText } from "../src/host";
import { strings } from "../src/i18n";
import { collectItems } from "../src/model";
import { groupStatus, STATUS_WORD_LANGS, statusWords } from "../src/status-words";
import type { StatusPayload, WfMonitor } from "../src/types";

/** A bare 0, 1 or dash where a status belongs (the owner's rule: never). */
const bare = (text: string) => /^\s*(0|1|—|–|-)\s*$/.test(text);
const M = (id: string, status: string, extra: Partial<WfMonitor> = {}): WfMonitor => ({ id, name: id, status, type: "http", ...extra });
const items = (monitors: WfMonitor[]) =>
  collectItems({ entries: [{ entry_id: "e", monitors }] } as StatusPayload, { show: ["monitors"], tags: [], monitorTypes: [], statusFilter: "all" });

describe("status words at a glance (0.7.1)", () => {
  it("9 languages, every word there, counts always with a word", () => {
    expect(STATUS_WORD_LANGS).toEqual(["en", "lt", "de", "nl", "fr", "pl", "es", "pt", "pt-BR"]);
    for (const lang of STATUS_WORD_LANGS) {
      const w = statusWords(lang);
      for (const v of [w.allOk, w.allUp, w.allOnline, w.noReport, w.notSent]) expect(v.trim().length, lang).toBeGreaterThan(2);
      for (const n of [1, 2, 5, 11, 21]) {
        expect(w.open(n), lang).toMatch(new RegExp(`^${n} \\S`));
        expect(w.servers(n), lang).toMatch(new RegExp(`^${n} \\S`));
      }
    }
    expect(statusWords("en").open(1)).toBe("1 open");
    expect(statusWords("lt").open(3)).toBe("3 atviri");
    expect(statusWords("pl").servers(5)).toBe("5 serwerów");
    expect(statusWords("de-AT").allOk).toBe("Alles OK");
    expect(statusWords(undefined).allOk).toBe("All OK");
  });

  const CASES: [string, WfMonitor[], string, Record<string, string>][] = [
    ["good: all up", [M("a", "up"), M("b", "up")], "success", { en: "All 2 up", lt: "Visi 2 veikia", de: "Alle 2 online" }],
    ["good: up and one paused (never 'all 3 up')", [M("a", "up"), M("b", "up"), M("c", "paused")], "success", { en: "All 2 up · 1 paused", lt: "Visi 2 veikia · pristabdyta: 1", de: "" }],
    // QA batch 8: one monitor, never a lone lower-case "up".
    ["good: the only one up", [M("a", "up")], "success", { en: "All up", lt: "Visi veikia", de: "Alle laufen" }],
    ["good: the only one up, one paused", [M("a", "up"), M("b", "paused")], "success", { en: "All up · 1 paused", lt: "", de: "" }],
    ["bad: a warning (amber, never red)", [M("a", "up"), M("b", "degraded")], "warning", { en: "1 needs attention", lt: "", de: "" }],
    ["bad: one down (red)", [M("a", "down"), M("b", "degraded")], "error", { en: "2 need attention", lt: "", de: "" }],
    ["no data: all paused", [M("a", "paused")], "neutral", { en: "1 paused", lt: "", de: "" }],
    ["no data: none checked yet", [M("a", "pending")], "neutral", { en: "", lt: "", de: "" }],
  ];
  it.each(CASES)("group header — %s", (_name, monitors, tone, want) => {
    for (const lang of ["en", "lt", "de"]) {
      const g = groupStatus(items(monitors), strings(lang), lang);
      expect(g.tone, `${lang}: ${g.text}`).toBe(tone);
      expect(bare(g.text), `${lang}: "${g.text}"`).toBe(false);
      expect(g.text.trim().length, lang).toBeGreaterThan(0);
      if (want[lang]) expect(g.text, lang).toBe(want[lang]);
    }
  });

  it("no reading is said in words, never '—'", () => {
    expect(pctText(null, "en", "en")).toBe("No report yet");
    expect(pctText(undefined, "lt", "lt")).toBe("Dar nėra duomenų");
    expect(pctText(null, "de", "de")).toBe("Noch keine Daten");
    expect(pctText(42, "en", "en")).toBe("42%");
  });
});
