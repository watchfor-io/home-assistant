import { describe, expect, it } from "vitest";
import { hostItem, monitorItem, watchItem, type Item } from "../src/model";
import { computeKpis, homeHealth, type Base } from "../src/overview";
import { attentionTone, certsTone, haTone, healthTone, hostsTone, incidentRowTone, incidentsTone, monitorsTone, sectionTone, watchesToLook } from "../src/section-tone";
import type { WfHost, WfMonitor, WfWatch } from "../src/types";

// 0.7.1: one rule for every section's header icon (and the hero's tiles): red critical, amber needs a look, green
// all OK, grey nothing to judge.
const NOW = Date.parse("2026-12-18T20:00:00Z");
const ago = (min: number) => new Date(NOW - min * 60_000).toISOString();
const w = (id: string, extra: Partial<WfWatch> = {}): Item => watchItem("e", { id, name: id, state: "ok", ...extra });
const m = (id: string, extra: Partial<WfMonitor> = {}): Item => monitorItem("e", { id, name: id, type: "http", status: "up", ...extra });
const h = (id: string, extra: Partial<WfHost> = {}): Item => hostItem("e", { id, name: id, status: "online", ...extra });
const cant = (safety = false): Partial<WfWatch> => ({ state: "unknown", pending: "sensors_unavailable", safety, cant_check: [{ entity_id: "binary_sensor.x", name: "X", since: ago(30) }] });
const kpis = (items: Item[]) => computeKpis({ items, entries: [], incidents: [], expiries: [], summary: { incidents: 0, acked: 0 } } as unknown as Base);
const health = (items: Item[], extra: { notSent?: number } = {}) => healthTone(homeHealth(items, { now: NOW }), { ...extra, look: watchesToLook(items) });

describe("one rule", () => {
  it("red over amber over grey (calm) over green; nothing judged is grey", () => {
    expect(sectionTone({ critical: 1, warning: 3, ok: 5 })).toBe("error");
    expect(sectionTone({ warning: 1, calm: 2, ok: 5 })).toBe("warning");
    expect(sectionTone({ calm: 1, ok: 5 })).toBe("neutral");
    expect(sectionTone({ ok: 5 })).toBe("success");
    expect(sectionTone({})).toBe("neutral");
  });
});

describe("Home health: the worst of its tiles", () => {
  it("green: every watch OK, or judged elsewhere (a schedule WatchFor checks: no \"checking\" that never ends)", () => {
    expect(health([w("a"), w("b")])).toBe("success");
    expect(health([w("a"), w("b", { state: "unknown", pending: "schedule" })])).toBe("success");
  });
  // QA 0.7.1 (f1-fresh-t2): one rule during the start hold. The hero's dot was grey ("checking") while Home health's
  // tile and header were green: grey everywhere while Home health is still checking, as the hero.
  it("grey while still checking: held after a start, the first check, sensors not back yet (a fresh install)", () => {
    // "grace": a check in its grace (the Zigbee bridge's wait, a "for N minutes" watch counting): the same rule. A
    // reason this card doesn't know yet is about to be judged too.
    for (const pending of ["starting", "first_check", "not_seen_yet", "sensors_unavailable", "zigbee_waiting", "grace", "a_new_reason", undefined]) {
      const items = [w("a"), w("b"), w("c", { state: "unknown", ...(pending ? { pending } : {}) })];
      expect(health(items), String(pending)).toBe("neutral");
      expect(healthTone(kpis(items).health), String(pending)).toBe("neutral");
    }
    // Worse still wins: a failing watch stays amber or red during the hold.
    expect(health([w("a", { state: "failing", severity: "warning" }), w("b", { state: "unknown", pending: "starting" })])).toBe("warning");
    expect(health([w("a", { state: "failing", severity: "critical" }), w("b", { state: "unknown", pending: "starting" })])).toBe("error");
    // After the hold: green again.
    expect(health([w("a"), w("b"), w("c")])).toBe("success");
  });
  it("amber: a warning, a watch OK with its incident still open or a sensor gone, a Safety watch that can't check, watches not sent", () => {
    expect(health([w("a"), w("b", { state: "failing", severity: "warning" })])).toBe("warning");
    expect(health([w("a"), w("b", {}), w("c", { sensors_gone: [{ entity_id: "sensor.x", name: "X" }] } as Partial<WfWatch>)])).toBe("warning");
    expect(health([w("a"), w("leak", cant(true))])).toBe("warning");
    expect(health([w("a")], { notSent: 2 })).toBe("warning");
  });
  it("amber: the host check over a limit", () => {
    expect(healthTone(homeHealth([w("a")], { now: NOW, host: { status: "problem" } }))).toBe("warning");
    expect(healthTone(homeHealth([w("a")], { now: NOW, host: { status: "ok" } }))).toBe("success");
  });
  // QA 0.7.1 (owner): a host it can't read can't check: grey (a system check), never green; worse still wins.
  it("grey: the host check it can't read; amber with a warning beside it", () => {
    expect(healthTone(homeHealth([w("a")], { now: NOW, host: { status: "unknown", first: false } }))).toBe("neutral");
    expect(healthTone(homeHealth([w("a"), w("b", { state: "failing", severity: "warning" })], { now: NOW, host: { status: "unknown", first: false } }))).toBe("warning");
    expect(attentionTone({ problems: 0, warnings: 0, cant: [], hostCant: true })).toBe("neutral");
    expect(attentionTone({ problems: 0, warnings: 1, cant: [], hostCant: true })).toBe("warning");
  });
  it("red: a critical watch failing", () => {
    expect(health([w("a"), w("b", { state: "failing", severity: "critical" }), w("c", { state: "failing", severity: "warning" })])).toBe("error");
  });
  it("grey: nothing to judge (not checked yet, held after a start); 0.7.2 QA final: any watch that can't check amber", () => {
    expect(health([w("a", { state: "unknown" }), w("b", { state: "unknown", pending: "starting" })])).toBe("neutral");
    expect(health([w("a"), w("freezer", cant(false))])).toBe("warning");
    expect(health([w("a"), w("leak", cant(true))])).toBe("warning");
  });
  it("the Home health tile above says the same", () => {
    const items = [w("a"), w("b", { state: "failing", severity: "warning" })];
    expect(healthTone(kpis(items).health)).toBe("warning");
  });
});

describe("Monitors: the worst of the in-scope monitors", () => {
  it("green all up, amber degraded or needing attention, red down, grey all paused or not checked yet", () => {
    expect(monitorsTone(kpis([m("a"), m("b")]).monitors)).toBe("success");
    expect(monitorsTone(kpis([m("a"), m("b", { status: "degraded" })]).monitors)).toBe("warning");
    expect(monitorsTone(kpis([m("a"), m("b", { ssl_days_left: 5 })]).monitors)).toBe("warning");
    expect(monitorsTone(kpis([m("a"), m("b", { status: "degraded" }), m("c", { status: "down" })]).monitors)).toBe("error");
    expect(monitorsTone(kpis([m("a", { status: "paused" }), m("b", { status: "paused" })]).monitors)).toBe("neutral");
    expect(monitorsTone(kpis([m("a", { status: "pending" })]).monitors)).toBe("neutral");
    expect(monitorsTone(kpis([]).monitors)).toBe("neutral");
    // A paused one beside others up: still green.
    expect(monitorsTone(kpis([m("a"), m("b", { status: "paused" })]).monitors)).toBe("success");
  });
});

describe("Servers", () => {
  it("green online, amber over a limit or degraded, red offline, grey none known", () => {
    expect(hostsTone(kpis([h("a"), h("b")]).hosts)).toBe("success");
    expect(hostsTone(kpis([h("a"), h("b", { disk_pct: 93 })]).hosts)).toBe("warning");
    expect(hostsTone(kpis([h("a"), h("b", { status: "degraded" })]).hosts)).toBe("warning");
    expect(hostsTone(kpis([h("a", { disk_pct: 93 }), h("b", { status: "offline" })]).hosts)).toBe("error");
    expect(hostsTone(kpis([h("a", { status: "paused" })]).hosts)).toBe("neutral");
    expect(kpis([h("a"), h("b", { cpu_pct: 97 })]).hosts).toMatchObject({ online: 2, offline: 0, warn: 1 });
  });
});

describe("Needs attention", () => {
  const cantList = (safety: boolean) => [watchItem("e", { id: "c", name: "C", state: "ok", ...cant(safety) })];
  it("green on all clear, amber with warnings only, red with anything critical", () => {
    expect(attentionTone({ problems: 0, warnings: 0, cant: [] })).toBe("success");
    expect(attentionTone({ problems: 0, warnings: 2, cant: [] })).toBe("warning");
    expect(attentionTone({ problems: 1, warnings: 2, cant: cantList(true) })).toBe("error");
  });
  it("watches that can't check only: amber, Safety or not (0.7.2 QA final; as their line)", () => {
    expect(attentionTone({ problems: 0, warnings: 0, cant: cantList(true) })).toBe("warning");
    expect(attentionTone({ problems: 0, warnings: 0, cant: cantList(false) })).toBe("warning");
    expect(attentionTone({ problems: 0, warnings: 1, cant: cantList(false) })).toBe("warning");
  });
  it("QA 0.7.1: grey while Home health is still checking (never a green \"All clear\"); worse still wins", () => {
    const checking = homeHealth([w("a"), w("b", { state: "unknown", pending: "sensors_unavailable" })], { now: NOW }).checking.length;
    expect(checking).toBe(1);
    expect(attentionTone({ problems: 0, warnings: 0, cant: [], checking })).toBe("neutral");
    expect(attentionTone({ problems: 0, warnings: 1, cant: [], checking })).toBe("warning");
    expect(attentionTone({ problems: 1, warnings: 0, cant: [], checking })).toBe("error");
    // After the hold.
    expect(attentionTone({ problems: 0, warnings: 0, cant: [], checking: 0 })).toBe("success");
  });
});

describe("Certificates & domains, Open incidents, Home Assistant", () => {
  it("certificates: the soonest decides; none is grey", () => {
    expect(certsTone([{ days: 90 }, { days: 41 }])).toBe("success");
    expect(certsTone([{ days: 90 }, { days: 21 }])).toBe("warning");
    expect(certsTone([{ days: 21 }, { days: 5 }])).toBe("error");
    expect(certsTone([{ days: -2 }])).toBe("error");
    expect(certsTone([])).toBe("neutral");
  });
  it("open incidents: red critical, amber warning, blue when someone is on all of them, green none", () => {
    expect(incidentsTone([])).toBe("success");
    expect(incidentsTone([{ acknowledged: false, severity: "warning" }])).toBe("warning");
    expect(incidentsTone([{ acknowledged: false, severity: "warning" }, { acknowledged: false, severity: "critical" }])).toBe("error");
    expect(incidentsTone([{ acknowledged: true, severity: "critical" }])).toBe("work");
    // Counts only (an older integration): unacknowledged is red.
    expect(incidentsTone([], { open: 2, acked: 1 })).toBe("error");
    expect(incidentsTone([], { open: 1, acked: 1 })).toBe("work");
  });
  // QA r8: a low battery comes as severity "info". As the history bars: missing or "critical" red, the rest amber.
  it.each([
    ["critical", "error"],
    ["warning", "warning"],
    ["info", "warning"],
    [null, "error"],
    [undefined, "error"],
    ["", "error"],
  ] as const)("severity %s: the tile, the header and the row are %s", (severity, tone) => {
    const r = { acknowledged: false, severity: severity ?? null };
    expect(incidentsTone([r], { open: 1, acked: 0 })).toBe(tone);
    expect(incidentsTone([r])).toBe(tone);
    expect(incidentRowTone({ acknowledged: false, severity })).toBe(tone);
    expect(incidentRowTone({ acknowledged: true, severity })).toBe("work");
    // With a warning beside it: the worst decides.
    expect(incidentsTone([r, { acknowledged: false, severity: "warning" }])).toBe(tone);
  });
  it("Home Assistant: online green, offline red, waiting for a slot amber, not watched grey", () => {
    expect(haTone("ok")).toBe("success");
    expect(haTone("failing")).toBe("error");
    expect(haTone("ok", true)).toBe("warning");
    expect(haTone("none")).toBe("neutral");
    expect(haTone("unknown")).toBe("neutral");
  });
});
