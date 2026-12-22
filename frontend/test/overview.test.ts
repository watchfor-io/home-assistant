import { describe, expect, it } from "vitest";
import { strings } from "../src/i18n";
import { baseFor, collectIncidents, computeKpis, FILTER_PANELS, homeHealth, itemIncidents, kpiMatch, panelInFilter, pulseState, stillFailing, visibleFor } from "../src/overview";
import { heroAttached, heroCount, heroDetached, resetViewState, viewState } from "../src/viewstate";
import { notJudged, pendingLabel, summarize, waitingLabel, type Item } from "../src/model";
import type { StatusPayload } from "../src/types";

const t = strings("en");
const p: StatusPayload = {
  entries: [
    {
      entry_id: "e",
      open_incidents: 1,
      monitors: [
        { id: "a", name: "A", status: "up", type: "http", ssl_days_left: 9 },
        { id: "b", name: "B", status: "down", type: "http", open_incident: { id: 1, acknowledged: true } },
        { id: "c", name: "C", status: "paused", type: "dns" },
        { id: "hb", name: "HB", status: "up", type: "heartbeat" },
      ],
      hosts: [
        { id: "h1", name: "h1", status: "online" },
        { id: "h2", name: "h2", status: "offline" },
      ],
      watches: [
        { id: "alive", name: "Home Assistant online", state: "ok" },
        { id: "device_health", name: "Device health", state: "failing", reason: "Offline devices (3): x unavailable (since 09:00), y unavailable (since 09:00), z unavailable (since 09:00)" },
        { id: "water", name: "Water leak", state: "ok" },
      ],
    },
  ],
};

describe("overview model", () => {
  const b = baseFor(p, { tags: [] }, t, "en", "en")!;
  it("is computed once per payload + scope", () => {
    expect(baseFor(p, { tags: [] }, t, "en", "en")).toBe(b);
    expect(baseFor(p, { tags: ["x"] }, t, "en", "en")).not.toBe(b);
    expect(baseFor(undefined, { tags: [] }, t, "en", "en")).toBeNull();
  });
  it("KPIs", () => {
    const k = computeKpis(b);
    expect(k.ha.state).toBe("ok");
    expect(k.health).toMatchObject({ ok: 2, failing: 1, total: 3 });
    expect(k.health.worst?.name).toBe("Device health");
    expect(k.monitors).toMatchObject({ up: 1, down: 1, warn: 1, paused: 1, total: 4 });
    expect(k.hosts).toMatchObject({ online: 1, offline: 1, total: 2 });
    expect(k.incidents).toEqual({ open: 1, acked: 1 });
    expect(k.expiring?.days).toBe(9);
  });
  it("KPI filters and search combine", () => {
    const names = (q: string, f: Parameters<typeof visibleFor>[2]) => {
      const v = visibleFor(b, q, f);
      return v.keys ? b.items.filter((i) => v.keys!.has(i.key)).map((i) => i.name) : null;
    };
    expect(names("", null)).toBeNull();
    // A tile shows its whole domain, problems or not.
    expect(names("", "monitors")).toEqual(["A", "B", "C", "HB"]);
    expect(names("", "hosts")).toEqual(["h1", "h2"]);
    expect(names("", "ha")).toEqual(["Home Assistant online"]);
    expect(names("", "incidents")).toEqual(["B"]);
    // "Expiring soon" opens the certificates panel; no monitor/watch/server rows.
    expect(names("", "expiring")).toEqual([]);
    expect(names("water", "health")).toEqual(["Water leak"]);
    expect(names("zzz", null)).toEqual([]);
    expect(visibleFor(b, "", "hosts")).toBe(visibleFor(b, "", "hosts"));
  });
  it("Home health: the KPI tile and the panel count the same watches", () => {
    // The panel shows every watch (Home Assistant online too) and the KPI filter selects every watch.
    const shown = b.items.filter((i) => kpiMatch(i, "health", new Set()));
    const h = homeHealth(b.items);
    expect(h).toEqual(computeKpis(b).health);
    expect(h.total).toBe(shown.length);
    expect(t.kpiHealthOk(h.ok, h.total)).toBe("2 of 3 OK");
    // The worst watch is a real problem, not "Home Assistant online".
    const alive = b.items.find((i) => i.name === "Home Assistant online")!;
    const failingAlive = { ...alive, watchState: "failing" } as typeof alive;
    expect(homeHealth([failingAlive, ...b.items.filter((i) => i !== alive)]).worst?.name).toBe("Device health");
    expect(homeHealth([failingAlive]).worst?.name).toBe("Home Assistant online");
    expect(homeHealth([])).toEqual({ ok: 0, failing: 0, critical: 0, total: 0, worst: null, pending: [], waiting: [], checking: [], cantCheck: [], cantSafety: 0, host: null });
  });
  it("0.6.4: the counts agree and name what isn't checked yet", () => {
    // A watch not judged yet: "5 of 6 OK" never comes with "all OK".
    const waiting = { ...b.items.find((i) => i.kind === "watches" && i.watchState === "ok")!, name: "Zigbee coordinator", watchState: "unknown", severity: "neutral" } as Item;
    const h = homeHealth([...b.items, waiting]);
    expect(h.pending).toContain("Zigbee coordinator");
    // Waiting for a sensor is counted, and named for what it is.
    const sensorless = { ...waiting, key: "w:smoke", name: "Smoke alarm", w: { ...(waiting as Extract<Item, { kind: "watches" }>).w, waiting: true } } as Item;
    const h2 = homeHealth([...b.items, waiting, sensorless]);
    expect([h2.pending, h2.waiting]).toEqual([["Zigbee coordinator"], ["Smoke alarm"]]);
    expect(h2.ok + h2.failing + h2.pending.length + h2.waiting.length).toBe(h2.total);
    expect([waiting, sensorless].map(notJudged)).toEqual(["pending", "waiting"]);
    expect(notJudged(b.items.find((i) => i.severity === "ok")!)).toBeNull();
    expect(waitingLabel("en", ["Smoke alarm"])).toBe("waiting for a sensor: Smoke alarm");
    expect(waitingLabel("de", ["A", "B", "C"])).toBe("wartet auf einen Sensor: 3");
    // The headline: no "waiting for first check" for a watch that waits for a sensor.
    const s = summarize([...b.items.filter((i) => i.severity === "ok"), waiting, sensorless], undefined, { tagsOrTypesFiltered: false }, t);
    expect(s.detail).toContain("1 waiting for first check (Zigbee coordinator)");
    expect(s.detail).toContain("waiting for a sensor: Smoke alarm");
    expect(h.ok + h.failing + h.pending.length).toBe(h.total);
    // A monitor not checked yet: counted apart from "up".
    const mon = b.items.find((i) => i.kind === "monitors")!;
    const fresh = { ...mon, key: "monitors:fresh", id: "fresh", name: "New API", severity: "neutral" } as Item;
    const k = computeKpis({ ...b, items: [...b.items, fresh] });
    expect(k.monitors.pending).toEqual(["New API"]);
    expect(k.monitors.up + k.monitors.down + k.monitors.warn + k.monitors.paused + k.monitors.pending.length).toBe(k.monitors.total);
    // Which ones, when there are one or two; the count alone beyond that.
    expect(pendingLabel(t, ["New API"])).toBe("1 waiting for first check (New API)");
    expect(pendingLabel(t, ["A", "B"])).toBe("2 waiting for first check (A, B)");
    expect(pendingLabel(t, ["A", "B", "C"])).toBe("3 waiting for first check");
  });
  it("watch details are precomputed", () => {
    const dh = b.items.find((i) => i.name === "Device health")!;
    expect(b.details.get(dh.key)?.counts.offline).toBe(3);
    expect(kpiMatch(dh, "health", new Set())).toBe(true);
  });
  it("every tile keeps its own panels and hides the rest", () => {
    expect(FILTER_PANELS.monitors).toEqual(["attention", "monitors"]);
    expect(panelInFilter("monitors", null)).toBe(true);
    expect(panelInFilter("hosts", "monitors")).toBe(false);
    expect(panelInFilter("watches", "ha")).toBe(true);
    expect(panelInFilter("incidents", "incidents")).toBe(true);
    // 0.7.5: Needs attention lists the open incidents (only them under this tile).
    expect(panelInFilter("attention", "incidents")).toBe(true);
    expect(panelInFilter("watches", "incidents")).toBe(false);
    expect(panelInFilter("certificates", "expiring")).toBe(true);
    // A tile never filters its own domain down to nothing when the domain has items.
    for (const f of ["monitors", "hosts", "health", "ha"] as const) expect(visibleFor(b, "", f).keys!.size).toBeGreaterThan(0);
  });
});

describe("open incidents", () => {
  it("lists the integration's incidents, tied to the monitor they are about (a home's: its own monitor)", () => {
    const withList: StatusPayload = {
      entries: [
        {
          ...p.entries[0]!,
          watches: [{ id: "device_health", name: "Device health", state: "failing", reason: "Low batteries (4): a 1 %, b 2 %, c 3 %, d 4 %" }],
          monitors: [...(p.entries[0]!.monitors ?? []), { id: "home", name: "Home", status: "up", type: "home", open_incident: { id: 9, acknowledged: true } }],
          incidents: [
            { id: 9, title: "Device health", monitor_id: "home", acknowledged: true, started_at: "2026-12-12T09:00:00Z", severity: "warning" },
            { id: 10, title: "Payments API: Down", monitor_id: "elsewhere", acknowledged: false, started_at: "2026-12-12T10:00:00Z", severity: "critical", url: "https://watchfor.io/x" },
          ],
        },
      ],
    };
    const base = baseFor(withList, { tags: [] }, t, "en", "en")!;
    const rows = base.incidents;
    // Unacknowledged first.
    expect(rows.map((r) => r.id)).toEqual([10, 9, 1]);
    expect(rows[0]!.source).toBeNull();
    expect(rows[1]!.source?.name).toBe("Home");
    expect(rows[1]!.acknowledged).toBe(true);
    // The monitor B's incident isn't in the integration's list: still shown (older integrations).
    expect(rows[2]!.source?.name).toBe("B");
    // A watch is no incident's source (0.7): the home monitor is.
    const dh = base.items.find((i) => i.name === "Device health")!;
    expect(visibleFor(base, "", "incidents").keys!.has(dh.key)).toBe(false);
    expect(itemIncidents(base, dh)).toBeNull();
  });
  it("falls back to the incidents items carry", () => {
    const base = baseFor(p, { tags: [] }, t, "en", "en")!;
    const rows = collectIncidents(p, base.items);
    expect(rows).toHaveLength(1);
    expect(rows[0]).toMatchObject({ id: 1, acknowledged: true, title: "B" });
  });
});

describe("status pulse (WatchFor's rules)", () => {
  const make = (entry: Partial<StatusPayload["entries"][number]>) =>
    baseFor({ entries: [{ entry_id: "e", monitors: [], hosts: [], watches: [], ...entry }] }, { tags: [] }, t, "en", "en")!;
  it("red while something is wrong and nobody acknowledged it", () => {
    expect(pulseState(make({ monitors: [{ id: "a", name: "A", status: "down" }] }))).toEqual({ state: "problem", ping: true });
    expect(pulseState(make({ monitors: [{ id: "a", name: "A", status: "up" }], incidents: [{ id: 1, acknowledged: false, severity: "critical" }] })).state).toBe("problem");
  });
  it("amber for warnings (pinging) and for expiries within 30 days (calm)", () => {
    expect(pulseState(make({ monitors: [{ id: "a", name: "A", status: "degraded" }] }))).toEqual({ state: "warning", ping: true });
    expect(pulseState(make({ monitors: [{ id: "a", name: "A", status: "up", type: "ssl", ssl_days_left: 30 }] }))).toEqual({ state: "warning", ping: false });
  });
  it("blue when every open incident is acknowledged", () => {
    const base = make({ monitors: [{ id: "a", name: "A", status: "down", open_incident: { id: 1, acknowledged: true } }] });
    expect(pulseState(base)).toEqual({ state: "acked", ping: false });
  });
  it("green when all clear, grey with nothing to show or no connection", () => {
    expect(pulseState(make({ monitors: [{ id: "a", name: "A", status: "up" }] }))).toEqual({ state: "ok", ping: false });
    expect(pulseState(make({ monitors: [{ id: "a", name: "A", status: "paused" }] })).state).toBe("none");
    expect(pulseState(make({}))).toEqual({ state: "none", ping: false });
    expect(pulseState(make({ monitors: [{ id: "a", name: "A", status: "up" }] }), false).state).toBe("none");
  });
});

describe("certificates still being read", () => {
  it("adds up what every entry is still reading", () => {
    const base = baseFor({ entries: [{ entry_id: "a", monitors: [], expiry_pending: 4 }, { entry_id: "b", monitors: [], expiry_pending: 2 }] }, { tags: [] }, t, "en", "en")!;
    expect(base.expiryPending).toBe(6);
    expect(baseFor({ entries: [{ entry_id: "a", monitors: [] }] }, { tags: [] }, t, "en", "en")!.expiryPending).toBe(0);
  });
});

describe("several open incidents on one monitor (one per alert rule)", () => {
  const two: StatusPayload = {
    entries: [
      {
        entry_id: "e",
        monitors: [{ id: "api", name: "Shop API", status: "down", open_incident: { id: 1, acknowledged: true, title: "Shop API: Status code" } }],
        incidents: [
          { id: 1, title: "Shop API: Status code", monitor_id: "api", acknowledged: true, started_at: "2026-12-12T10:00:00Z", severity: "critical" },
          { id: 2, title: "Shop API: Response time", monitor_id: "api", acknowledged: false, started_at: "2026-12-12T11:00:00Z", severity: "critical" },
        ],
      },
    ],
  };
  const base = baseFor(two, { tags: [] }, t, "en", "en")!;
  const api = base.items.find((i) => i.name === "Shop API")!;
  it("counts all of them and acts on the one nobody acknowledged", () => {
    expect(itemIncidents(base, api)).toEqual({ count: 2, ackedCount: 1, acked: false, title: "Shop API: Response time", wfTitle: "Shop API: Response time", startedAt: "2026-12-12T11:00:00Z", ackTarget: 2, target: null, critical: true, show: "e|2" });
  });
  it("never calls the item acknowledged while one isn't, and the pulse stays red", () => {
    expect(pulseState(base)).toEqual({ state: "problem", ping: true });
  });
  it("one incident: Resolve targets it; acknowledged: nothing to acknowledge", () => {
    const one = baseFor({ entries: [{ ...two.entries[0]!, incidents: [two.entries[0]!.incidents![0]!] }] }, { tags: [] }, t, "en", "en")!;
    const item = one.items.find((i) => i.name === "Shop API")!;
    expect(itemIncidents(one, item)).toMatchObject({ count: 1, acked: true, ackTarget: null, target: 1 });
  });
  it("falls back to the item's own incident and knows when nothing is open", () => {
    const own = baseFor({ entries: [{ entry_id: "e", monitors: two.entries[0]!.monitors }] }, { tags: [] }, t, "en", "en")!;
    const item = own.items.find((i) => i.name === "Shop API")!;
    expect(itemIncidents({ incidents: [] }, item)).toMatchObject({ count: 1, acked: true, target: 1 });
    const up = own.items.find((i) => i.name === "Shop API")!;
    if (up.kind !== "monitors") throw new Error("expected a monitor");
    expect(itemIncidents({ incidents: [] }, { ...up, m: { ...up.m, open_incident: null } })).toBeNull();
  });
  it("knows whether the check is still failing (for the Resolve warning)", () => {
    expect(stillFailing(api)).toBe(true);
    const all = baseFor(p, { tags: [] }, t, "en", "en")!;
    expect(all.items.filter(stillFailing).map((i) => i.name).sort()).toEqual(all.items.filter((i) => i.severity === "problem" || i.status === "degraded").map((i) => i.name).sort());
  });
});

describe("tile filters stay on the page that set them", () => {
  it("clears when the last headline leaves", () => {
    resetViewState();
    heroAttached();
    heroAttached();
    viewState.set({ filter: "hosts", query: "x" });
    heroDetached();
    expect(viewState.state.filter).toBe("hosts");
    heroDetached();
    expect(viewState.state).toEqual({ query: "", filter: null });
    heroDetached();
    expect(heroCount()).toBe(0);
  });
});


describe("incident colours follow WatchFor's severity", () => {
  it("a warning nobody acknowledged is amber, a critical one red", async () => {
    const { isCritical } = await import("../src/overview");
    expect(isCritical("warning")).toBe(false);
    expect(isCritical("critical")).toBe(true);
    // Older data without a severity stays red.
    expect(isCritical(null)).toBe(true);
    expect(isCritical(undefined)).toBe(true);
    expect(isCritical("")).toBe(true);
    // QA r8: a low battery is "info": amber, like a warning (the history bars: only "critical" is down).
    expect(isCritical("info")).toBe(false);
    expect(isCritical("something new")).toBe(false);
    const make = (severity: string) =>
      baseFor(
        {
          entries: [
            {
              entry_id: "e",
              monitors: [{ id: "hb", name: "Garage", status: "degraded", open_incident: { id: 3, acknowledged: false, severity } }],
              incidents: [{ id: 3, monitor_id: "hb", title: "Garage: run failed", acknowledged: false, severity }],
            },
          ],
        },
        { tags: [] },
        t,
        "en",
        "en",
      )!;
    const warn = make("warning");
    expect(itemIncidents(warn, warn.items[0]!)!.critical).toBe(false);
    expect(pulseState(warn).state).toBe("warning");
    const crit = make("critical");
    expect(itemIncidents(crit, crit.items[0]!)!.critical).toBe(true);
    expect(pulseState(crit).state).toBe("problem");
    // Every severity: the item's chip and the hero's pulse (its words: "Problem" only when red).
    for (const [severity, red] of [["critical", true], ["warning", false], ["info", false], ["", true]] as const) {
      const b = make(severity);
      expect(itemIncidents(b, b.items[0]!)!.critical, severity).toBe(red);
      expect(pulseState(b).state, severity).toBe(red ? "problem" : "warning");
      expect(t.pulse[pulseState(b).state], severity).toBe(red ? "Problem" : "Needs attention");
    }
  });
});

describe("resolved from this browser (the after-Resolve note)", () => {
  it("is remembered for 12 hours per item", async () => {
    const { markResolved, resolvedRecently, resetResolved } = await import("../src/viewstate");
    resetResolved();
    const at = Date.parse("2026-12-12T15:06:00Z");
    expect(resolvedRecently("e:w:device_health", at)).toBe(false);
    markResolved("e:w:device_health", at);
    expect(resolvedRecently("e:w:device_health", at + 60_000)).toBe(true);
    expect(resolvedRecently("e:w:backups", at + 60_000)).toBe(false);
    expect(resolvedRecently("e:w:device_health", at + 13 * 3600_000)).toBe(false);
    // Works without browser storage too (kept for the session).
    markResolved("e:w:backups", at + 13 * 3600_000);
    expect(resolvedRecently("e:w:backups", at + 13 * 3600_000)).toBe(true);
    resetResolved();
  });
});
