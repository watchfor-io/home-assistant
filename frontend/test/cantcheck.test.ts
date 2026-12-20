import { describe, expect, it } from "vitest";
import { CANT_CHECK_AFTER_MS, cantCheck, cantCheckItems, cantCheckSince, cantNames, cantTone } from "../src/cant-check";
import { CANT_CHECK_LANGS, cantCheckStrings } from "../src/cant-check-i18n";
import { watchItem } from "../src/model";
import { homeHealth, hostCheckOf } from "../src/overview";
import type { WfEntry, WfWatch } from "../src/types";

const NOW = Date.parse("2026-12-18T20:00:00Z");
const ago = (min: number) => new Date(NOW - min * 60_000).toISOString();
const watch = (id: string, name: string, extra: Partial<WfWatch> = {}): WfWatch => ({ id, name, state: "ok", ...extra });
const unavailable = (min: number, n = 1): Partial<WfWatch> => ({
  state: "unknown",
  pending: "sensors_unavailable",
  cant_check: Array.from({ length: n }, (_, i) => ({ entity_id: `binary_sensor.s${i}`, name: `S${i}`, since: ago(min + i) })),
});
const items = (ws: WfWatch[]) => ws.map((w) => watchItem("e", w));

describe("a watch that can't check", () => {
  it("once its sensors have been unavailable a few minutes; never a failing, waiting or paused one", () => {
    expect(CANT_CHECK_AFTER_MS).toBe(5 * 60_000);
    expect(cantCheck(watch("a", "A", unavailable(6)), NOW)).toBe(true);
    expect(cantCheck(watch("a", "A", unavailable(4)), NOW)).toBe(false);
    // Still holding "OK" with WatchFor: it can't check all the same.
    expect(cantCheck(watch("a", "A", { ...unavailable(6), state: "ok" }), NOW)).toBe(true);
    expect(cantCheck(watch("a", "A", { ...unavailable(6), state: "failing" }), NOW)).toBe(false);
    expect(cantCheck(watch("a", "A", { ...unavailable(6), waiting: true }), NOW)).toBe(false);
    // Starting (nothing listed) or an older integration.
    expect(cantCheck(watch("a", "A", { state: "unknown", pending: "sensors_unavailable", cant_check: [] }), NOW)).toBe(false);
    expect(cantCheck(watch("a", "A"), NOW)).toBe(false);
    expect(cantCheckSince(watch("a", "A", unavailable(6, 3)))).toBe(NOW - 8 * 60_000);
    expect(cantCheckSince(watch("a", "A", { cant_check: [{ entity_id: "x", name: "X", since: null }] }))).toBeNull();
  });

  it("Safety watches first, then by name; amber with one, grey without", () => {
    const list = cantCheckItems(
      items([
        watch("f", "Freezer too warm", unavailable(12)),
        watch("w", "Water leak", { ...unavailable(9), safety: true }),
        watch("d", "Door or window left open", { ...unavailable(7), safety: true }),
        watch("ok", "Backups"),
      ]),
      NOW,
    );
    // Safety first, then the longest out (Water leak: 9 min; the door: 7).
    expect(list.map((i) => i.name)).toEqual(["Water leak", "Door or window left open", "Freezer too warm"]);
    expect(cantNames(list)).toBe("Water leak, Door or window left open +1");
    expect(cantNames(list, 1)).toBe("Water leak +2");
    expect(cantTone(list)).toBe("warning");
    // 0.7.2 QA final: amber whether or not a Safety one can't check (WatchFor opens its incident at once).
    expect(cantTone(list.slice(2))).toBe("warning");
    expect(cantTone([])).toBe("neutral");
  });
});

describe("Home health counts", () => {
  it("can't check: never OK, never 'waiting for first check'", () => {
    const h = homeHealth(
      items([
        watch("a", "A"),
        watch("b", "B", { ...unavailable(6), safety: true }),
        watch("c", "C", { ...unavailable(6), state: "ok" }),
        watch("d", "D", { state: "unknown", pending: "first_check" }),
      ]),
      { now: NOW },
    );
    expect([h.ok, h.total, h.cantCheck, h.cantSafety, h.pending]).toEqual([1, 4, ["B", "C"], 1, ["D"]]);
    expect(h.host).toBeNull();
  });

  it("the host when it is one of the home's checks", () => {
    const base = items([watch("a", "A")]);
    expect(homeHealth(base, { now: NOW, host: { status: "problem" } })).toMatchObject({ ok: 1, failing: 1, total: 2, host: "problem" });
    expect(homeHealth(base, { now: NOW, host: { status: "ok" } })).toMatchObject({ ok: 2, failing: 0, total: 2, host: "ok" });
    // QA 0.7.1: paused is no "can't read" (that one can't check: see hostCantRead).
    expect(homeHealth(base, { now: NOW, host: { status: "paused" } })).toMatchObject({ ok: 1, total: 2, host: "paused" });
    expect(homeHealth(base, { now: NOW, host: { status: "unknown" } })).toMatchObject({ ok: 1, total: 2, host: "unknown" });
    const entry = (check: boolean | null): WfEntry => ({ entry_id: "e", host: { source: "psutil", status: "problem", check } });
    expect(hostCheckOf([entry(true)])).toEqual({ status: "problem", first: false });
    expect(hostCheckOf([entry(false)])).toBeNull();
    expect(hostCheckOf([entry(null)])).toBeNull();
    expect(hostCheckOf([{ entry_id: "e" }])).toBeNull();
  });
});

describe("texts in every language", () => {
  it("each language says it, nothing empty, plurals and the base language", () => {
    for (const [lang, s] of Object.entries(CANT_CHECK_LANGS)) {
      for (const n of [1, 2, 5, 21]) {
        expect(s.count(n), lang).toContain(String(n));
        expect(s.whyOne(n).trim(), lang).not.toBe("");
      }
      for (const text of [s.headOne("X"), s.line("X"), s.since("19:02"), s.sensorSince("X", "19:02"), s.state, s.why]) expect(text.trim(), lang).not.toBe("");
    }
    expect(cantCheckStrings("en").line("Water leak +2")).toBe("Water leak +2 can't check");
    expect(cantCheckStrings("de").count(3)).toBe("3 können nicht prüfen");
    expect(cantCheckStrings("de").count(1)).toBe("1 kann nicht prüfen");
    expect(cantCheckStrings("pl").count(3)).toBe("3 nie mogą sprawdzać");
    expect(cantCheckStrings("pl").count(5)).toBe("5 nie może sprawdzać");
    expect(cantCheckStrings("de-AT").state).toBe("Prüfen nicht möglich");
    expect(cantCheckStrings("pt-BR").state).toBe("Sem checagem");
    expect(cantCheckStrings(undefined).state).toBe("Can't check");
    expect(cantCheckStrings("xx").state).toBe("Can't check");
  });
});

describe("Ignore and Ignored & paused", () => {
  it("the failing integration's menu, for a watch's sensors; their rows count again", async () => {
    const { sensorChoices, ignoreChoices } = await import("../src/ignore");
    const { cantIgnoreItem } = await import("../src/cant-check");
    const { goneStrings } = await import("../src/gone-i18n");
    const { strings } = await import("../src/i18n");
    const { silencedButton } = await import("../src/silenced");
    const [i] = items([watch("w", "Water leak", { ...unavailable(9, 2), safety: true })]);
    const x = cantIgnoreItem(i!);
    expect(x.sensorIds).toEqual(["binary_sensor.s0", "binary_sensor.s1"]);
    const g = goneStrings("en");
    const choices = sensorChoices(x, g);
    expect(choices.map((c) => c.changes)).toEqual([
      { snooze_sensor: ["binary_sensor.s0", "binary_sensor.s1"] },
      { snooze_sensor: ["binary_sensor.s0", "binary_sensor.s1"], snooze_hours: 24 },
      { ignore_sensor: ["binary_sensor.s0", "binary_sensor.s1"] },
    ]);
    // Named by its sensors (QA): what the line says after, with Undo.
    expect(x.name).toBe("S0, S1");
    expect(choices[0]!.done).toBe("S0, S1 — ignored until it's back");
    const named = sensorChoices(cantIgnoreItem(i!, cantCheckStrings("en")), g);
    expect(named.map((c) => c.done)).toEqual([
      "S0, S1 ignored until it's back",
      "S0, S1 ignored for 24 hours",
      "S0, S1 ignored — Water leak has no sensors left to check",
    ]);
    expect(sensorChoices({ ...x, sensorIds: [] }, g)).toEqual([]);
    const ctx = { admin: true, health: false, threshold: 20, integrations: {} };
    expect(ignoreChoices(x, ctx, strings("en"), g)).toHaveLength(3);
    expect(ignoreChoices(x, { ...ctx, admin: false }, strings("en"), g)).toEqual([]);
    expect(silencedButton("unsnooze_sensor")).toBe("stopIgnoring");
    expect(silencedButton("unignore_sensor")).toBe("countAgain");
  });
});

describe("a time that stays whole", () => {
  it("'since 23:56' never breaks; with a date only after its comma", async () => {
    const { keepTogether } = await import("../src/cant-check");
    expect(keepTogether("since 23:56")).toBe("since\u00a023:56");
    expect(keepTogether("seit 17. Dez., 22:49")).toBe("seit\u00a017.\u00a0Dez., 22:49");
  });
});

describe("Ignore for a sensor other watches check too", () => {
  it("says it is for all of them; otherwise the menu stays as it was", async () => {
    const { cantIgnoreCaption, cantSharedBy } = await import("../src/cant-check");
    const en = cantCheckStrings("en");
    const shared = (n: number) => ({ ...unavailable(9, 2), cant_check: [{ entity_id: "a", name: "A", since: ago(9), watches: n }, { entity_id: "b", name: "B", since: ago(9) }] });
    const [two] = items([watch("w", "Water leak", shared(2))]);
    expect(cantSharedBy(two!)).toBe(2);
    expect(cantIgnoreCaption(two!, en)).toBe("Ignore these sensors in all watches (2)");
    const [one] = items([watch("w", "Water leak", { ...unavailable(9), cant_check: [{ entity_id: "a", name: "A", since: ago(9), watches: 2 }] })]);
    expect(cantIgnoreCaption(one!, en)).toBe("Ignore this sensor in all watches (2)");
    const [alone] = items([watch("f", "Freezer", unavailable(12))]);
    expect(cantSharedBy(alone!)).toBe(1);
    // Only its own watch: the sensor, with the watch as context.
    expect(cantIgnoreCaption(alone!, en)).toBe("S0 in Freezer");
    expect(cantCheckStrings("lt").ignoreShared(1, 3)).toBe("Ignoruoti šį jutiklį visose patikrose (3)");
    expect(cantCheckStrings("de").ignoreShared(2, 2)).toBe("Diese Sensoren in allen Wächtern ignorieren (2)");
    for (const lang of Object.keys(CANT_CHECK_LANGS)) {
      for (const n of [1, 2]) expect(cantCheckStrings(lang).ignoreShared(n, 4), lang).toMatch(/\(4\)$/);
      expect(cantCheckStrings(lang).ignoreShared(1, 2), lang).not.toBe(cantCheckStrings(lang).ignoreShared(2, 2));
    }
  });
});
