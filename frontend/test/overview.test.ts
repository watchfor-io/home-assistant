import { describe, expect, it } from "vitest";
import { strings } from "../src/i18n";
import { baseFor, computeKpis, homeHealth, kpiMatch, visibleFor } from "../src/overview";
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
    expect(names("", "monitors")).toEqual(["A", "B"]);
    expect(names("", "hosts")).toEqual(["h1", "h2"]);
    expect(names("", "ha")).toEqual(["Home Assistant online"]);
    expect(names("", "incidents")).toEqual(["B"]);
    expect(names("", "expiring")).toEqual(["A"]);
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
    expect(homeHealth([])).toEqual({ ok: 0, failing: 0, total: 0, worst: null });
  });
  it("watch details are precomputed", () => {
    const dh = b.items.find((i) => i.name === "Device health")!;
    expect(b.details.get(dh.key)?.counts.offline).toBe(3);
    expect(kpiMatch(dh, "health", new Set())).toBe(true);
  });
});
