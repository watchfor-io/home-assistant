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
        { id: "alive", name: "Home Assistant online", state: "ok", monitor_id: "hb" },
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
    expect(k.monitors).toMatchObject({ up: 0, down: 1, warn: 1, paused: 1, total: 3 });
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
    expect(names("", "monitors")).toEqual(["A", "B", "C"]);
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
    expect(homeHealth([])).toEqual({ ok: 0, failing: 0, critical: 0, total: 0, worst: null, pending: [], waiting: [], paused: [] });
  });
  it("0.6.4: the counts agree and name what isn't checked yet", () => {
    // A watch not judged yet: "5 of 6 OK" never comes with "all OK".
    const waiting = { ...b.items.find((i) => i.kind === "watches" && i.watchState === "ok")!, name: "Zigbee coordinator", watchState: "unknown", severity: "neutral" } as Item;
    const h = homeHealth([...b.items, waiting]);
    expect(h.pending).toContain("Zigbee coordinator");
    // Waiting for a sensor and paused in WatchFor are counted, and named for what they are.
    const sensorless = { ...waiting, key: "w:smoke", name: "Smoke alarm", w: { ...(waiting as Extract<Item, { kind: "watches" }>).w, waiting: true } } as Item;
    const held = { ...waiting, key: "w:door", name: "Door open", w: { ...(waiting as Extract<Item, { kind: "watches" }>).w, paused_in_watchfor: true } } as Item;
    const h2 = homeHealth([...b.items, waiting, sensorless, held]);
    expect([h2.pending, h2.waiting, h2.paused]).toEqual([["Zigbee coordinator"], ["Smoke alarm"], ["Door open"]]);
    expect(h2.ok + h2.failing + h2.pending.length + h2.waiting.length + h2.paused.length).toBe(h2.total);
    expect([waiting, sensorless, held].map(notJudged)).toEqual(["pending", "waiting", "paused"]);
    expect(notJudged(b.items.find((i) => i.severity === "ok")!)).toBeNull();
    expect(waitingLabel("en", ["Smoke alarm"])).toBe("waiting for a sensor: Smoke alarm");
    expect(waitingLabel("de", ["A", "B", "C"])).toBe("wartet auf einen Sensor: 3");
    // The headline: no "waiting for first check" for a watch that waits for a sensor.
    const s = summarize([...b.items.filter((i) => i.severity === "ok"), waiting, sensorless, held], undefined, { tagsOrTypesFiltered: false }, t);
    expect(s.detail).toContain("1 waiting for first check (Zigbee coordinator)");
    expect(s.detail).toContain("waiting for a sensor: Smoke alarm");
    expect(s.detail).toContain("1 paused");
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
    expect(panelInFilter("attention", "incidents")).toBe(false);
    expect(panelInFilter("certificates", "expiring")).toBe(true);
    // A tile never filters its own domain down to nothing when the domain has items.
    for (const f of ["monitors", "hosts", "health", "ha"] as const) expect(visibleFor(b, "", f).keys!.size).toBeGreaterThan(0);
  });
});

describe("open incidents", () => {
  it("lists the integration's incidents, tied to the watch or monitor they are about", () => {
    const withList: StatusPayload = {
      entries: [
        {
          ...p.entries[0]!,
          watches: [{ id: "device_health", name: "Device health", state: "failing", monitor_id: "hb-dh", reason: "Low batteries (4): a 1 %, b 2 %, c 3 %, d 4 %" }],
          monitors: [...(p.entries[0]!.monitors ?? []), { id: "hb-dh", name: "Home · Device health", status: "down", type: "heartbeat", open_incident: { id: 9, acknowledged: true } }],
          incidents: [
            { id: 9, title: "Home · Device health: Problem reported", monitor_id: "hb-dh", acknowledged: true, started_at: "2026-12-12T09:00:00Z", severity: "warning" },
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
    expect(rows[1]!.source?.name).toBe("Device health");
    expect(rows[1]!.acknowledged).toBe(true);
    // The monitor B's incident isn't in the integration's list: still shown (older integrations).
    expect(rows[2]!.source?.name).toBe("B");
    const dh = base.items.find((i) => i.name === "Device health")!;
    expect(visibleFor(base, "", "incidents").keys!.has(dh.key)).toBe(true);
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
    expect(itemIncidents(base, api)).toEqual({ count: 2, ackedCount: 1, acked: false, title: "Shop API: Response time", ackTarget: 2, target: null, critical: true });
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


describe("recovering: reported OK, WatchFor is closing the incident", () => {
  const ago = (min: number) => new Date(Date.now() - min * 60_000).toISOString();
  const make = (okMinutesAgo: number | null, startedMinutesAgo = 10) =>
    baseFor(
      {
        entries: [
          {
            entry_id: "e",
            monitors: [
              { id: "hb", name: "Home · Device health", status: "degraded", in_home_assistant: false, open_incident: { id: 7, acknowledged: false, severity: "warning", started_at: ago(startedMinutesAgo) } },
            ],
            hosts: [],
            watches: [{ id: "device_health", name: "Device health", state: "ok", monitor_id: "hb", ok_reported_at: okMinutesAgo === null ? null : ago(okMinutesAgo) }],
            incidents: [{ id: 7, monitor_id: "hb", title: "Device health: Problem reported", acknowledged: false, severity: "warning", reason: "Low batteries (1): Mi 10 1 %", started_at: ago(startedMinutesAgo) }],
          },
        ],
      },
      { tags: [] },
      t,
      "en",
      "en",
    )!;
  const watch = (b: NonNullable<ReturnType<typeof make>>) => b.items.find((i) => i.kind === "watches")!;

  it("is calm while WatchFor closes the incident", () => {
    const b = make(1);
    expect(watch(b)).toMatchObject({ severity: "ok", recovering: true });
    expect(b.incidents[0]).toMatchObject({ recovering: true, reason: "Low batteries (1): Mi 10 1 %" });
    expect(pulseState(b)).toEqual({ state: "ok", ping: false });
  });

  it("needs a look when the incident stays open, or the OK came before it", () => {
    for (const b of [make(6), make(null), make(20, 10)]) {
      expect(watch(b)).toMatchObject({ severity: "warning", recovering: false });
      expect(b.incidents[0]!.recovering).toBe(false);
      expect(pulseState(b)).toEqual({ state: "warning", ping: true });
    }
  });
});

describe("incident colours follow WatchFor's severity", () => {
  it("a warning nobody acknowledged is amber, a critical one red", async () => {
    const { isCritical } = await import("../src/overview");
    expect(isCritical("warning")).toBe(false);
    expect(isCritical("critical")).toBe(true);
    // Older data without a severity stays red.
    expect(isCritical(null)).toBe(true);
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
