import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { daysFromIncidents, dayTone, downsample, historyDays, historySeries, sparkGeometry } from "../src/charts";
import { fetchHistory, historyRefreshIn, POLL_INTERVAL_MS, RELEASE_GRACE_MS, resetHistoryCache, StatusSource, type SourceSnapshot } from "../src/data";
import { buildDashboard } from "../src/dashboard";
import type { HomeAssistant, StatusPayload } from "../src/types";

// Minimal document for the visibility handling in data.ts (tests run in node).
const listeners = new Map<string, () => void>();
(globalThis as unknown as { document: unknown }).document = {
  visibilityState: "visible",
  addEventListener: (t: string, f: () => void) => listeners.set(t, f),
  removeEventListener: (t: string) => listeners.delete(t),
};

const P: StatusPayload = { entries: [{ entry_id: "e", monitors: [{ id: "m", name: "M", status: "up" }] }] };

function fakeHass(opts: { subscribe?: "ok" | "unknown" | "error"; callWS?: "ok" | "unknown" | "error"; subscribeOkFrom?: number }) {
  const calls = { subscribe: 0, unsub: 0, callWS: 0 };
  let push: ((p: StatusPayload) => void) | undefined;
  const events = new Map<string, () => void>();
  const hass = {
    connection: {
      addEventListener: (e: string, cb: () => void) => events.set(e, cb),
      removeEventListener: (e: string) => events.delete(e),
      subscribeMessage: (cb: (p: StatusPayload) => void) => {
        calls.subscribe++;
        const ok = opts.subscribeOkFrom !== undefined && calls.subscribe >= opts.subscribeOkFrom;
        if (!ok && opts.subscribe === "unknown") return Promise.reject({ code: "unknown_command", message: "Unknown command." });
        if (opts.subscribe === "error") return Promise.reject({ code: "x", message: "boom" });
        push = cb;
        return Promise.resolve(() => {
          calls.unsub++;
        });
      },
    },
    callWS: () => {
      calls.callWS++;
      if (opts.callWS === "unknown") return Promise.reject({ code: "unknown_command", message: "Unknown command." });
      if (opts.callWS === "error") return Promise.reject({ code: "x", message: "API down" });
      return Promise.resolve(P);
    },
    callService: () => Promise.resolve(),
    states: {},
  } as unknown as HomeAssistant;
  return { hass, calls, push: (p: StatusPayload) => push?.(p), fire: (e: string) => events.get(e)?.(), events };
}

const flush = async () => {
  for (let i = 0; i < 5; i++) await Promise.resolve();
};

describe("StatusSource", () => {
  beforeEach(() => vi.useFakeTimers());
  afterEach(() => vi.useRealTimers());

  it("uses the subscription and never polls while it works", async () => {
    const f = fakeHass({ subscribe: "ok" });
    const src = new StatusSource(f.hass);
    const seen: SourceSnapshot[] = [];
    const off = src.add((s) => seen.push(s));
    await flush();
    f.push(P);
    expect(seen.at(-1)?.status).toBe("ready");
    expect(seen.at(-1)?.mode).toBe("subscribe");
    vi.advanceTimersByTime(POLL_INTERVAL_MS * 10);
    expect(f.calls.callWS).toBe(0);
    off();
  });

  it("shares one subscription between cards and releases it after the grace period", async () => {
    const f = fakeHass({ subscribe: "ok" });
    const src = new StatusSource(f.hass);
    const a = src.add(() => undefined);
    const b = src.add(() => undefined);
    await flush();
    expect(f.calls.subscribe).toBe(1);
    a();
    b();
    expect(src.isRunning).toBe(true);
    // A card re-attaching within the grace period keeps the same subscription.
    vi.advanceTimersByTime(RELEASE_GRACE_MS / 2);
    const c = src.add(() => undefined);
    vi.advanceTimersByTime(RELEASE_GRACE_MS * 2);
    expect(f.calls.unsub).toBe(0);
    c();
    vi.advanceTimersByTime(RELEASE_GRACE_MS + 1);
    await flush();
    expect(src.isRunning).toBe(false);
    expect(f.calls.unsub).toBe(1);
  });

  it("falls back to polling every 30 s and stops with the last card", async () => {
    const f = fakeHass({ subscribe: "unknown", callWS: "ok" });
    const src = new StatusSource(f.hass);
    const seen: SourceSnapshot[] = [];
    const off = src.add((s) => seen.push(s));
    await flush();
    expect(f.calls.callWS).toBe(1);
    expect(seen.at(-1)).toMatchObject({ status: "ready", mode: "poll" });
    await vi.advanceTimersByTimeAsync(POLL_INTERVAL_MS);
    expect(f.calls.callWS).toBe(2);
    off();
    await vi.advanceTimersByTimeAsync(RELEASE_GRACE_MS + 1);
    const before = f.calls.callWS;
    await vi.advanceTimersByTimeAsync(POLL_INTERVAL_MS * 5);
    expect(f.calls.callWS).toBe(before);
  });

  it("re-subscribes after Home Assistant reconnects", async () => {
    const f = fakeHass({ subscribe: "ok" });
    const src = new StatusSource(f.hass);
    const off = src.add(() => undefined);
    await flush();
    expect(f.calls.subscribe).toBe(1);
    f.fire("ready");
    await flush();
    expect(f.calls.subscribe).toBe(2);
    expect(f.calls.unsub).toBe(1);
    off();
    await vi.advanceTimersByTimeAsync(RELEASE_GRACE_MS + 1);
    expect(f.events.has("ready")).toBe(false);
  });

  it("polling tries to get the subscription back and then stops polling", async () => {
    const f = fakeHass({ subscribe: "unknown", callWS: "ok", subscribeOkFrom: 2 });
    const src = new StatusSource(f.hass);
    const seen: SourceSnapshot[] = [];
    src.add((s) => seen.push(s));
    await flush();
    await vi.advanceTimersByTimeAsync(POLL_INTERVAL_MS * 4);
    await flush();
    expect(f.calls.subscribe).toBe(2);
    const polls = f.calls.callWS;
    f.push(P);
    expect(seen.at(-1)?.mode).toBe("subscribe");
    await vi.advanceTimersByTimeAsync(POLL_INTERVAL_MS * 5);
    expect(f.calls.callWS).toBe(polls);
  });

  it("reports not set up when the integration has no websocket commands", async () => {
    const f = fakeHass({ subscribe: "unknown", callWS: "unknown" });
    const src = new StatusSource(f.hass);
    const seen: SourceSnapshot[] = [];
    src.add((s) => seen.push(s));
    await flush();
    expect(seen.at(-1)?.status).toBe("not_set_up");
  });

  it("reports an error (with message) when the API fails before any data", async () => {
    const f = fakeHass({ subscribe: "error", callWS: "error" });
    const src = new StatusSource(f.hass);
    const seen: SourceSnapshot[] = [];
    src.add((s) => seen.push(s));
    await flush();
    expect(seen.at(-1)).toMatchObject({ status: "error", error: "API down" });
  });

  it("an empty entries list means not set up", async () => {
    const f = fakeHass({ subscribe: "ok" });
    const src = new StatusSource(f.hass);
    const seen: SourceSnapshot[] = [];
    src.add((s) => seen.push(s));
    await flush();
    f.push({ entries: [] });
    expect(seen.at(-1)?.status).toBe("not_set_up");
  });

  it("one broken listener does not stop the others", async () => {
    const f = fakeHass({ subscribe: "ok" });
    const src = new StatusSource(f.hass);
    const seen: SourceSnapshot[] = [];
    const spy = vi.spyOn(console, "error").mockImplementation(() => undefined);
    src.add((s) => {
      if (s.data) throw new Error("bad card");
    });
    src.add((s) => seen.push(s));
    await flush();
    f.push(P);
    expect(seen.at(-1)?.status).toBe("ready");
    spy.mockRestore();
  });
});

describe("history cache", () => {
  beforeEach(() => resetHistoryCache());

  it("de-duplicates in-flight requests and caches results", async () => {
    let n = 0;
    const hass = { callWS: () => (n++, Promise.resolve({ monitor_id: "m", response_time: [] })) } as unknown as HomeAssistant;
    await Promise.all([fetchHistory(hass, "m"), fetchHistory(hass, "m")]);
    await fetchHistory(hass, "m");
    expect(n).toBe(1);
  });

  it("keys by range and backs off when the integration is rate limited", async () => {
    let n = 0;
    const answers = [
      { monitor_id: "m", range: "24h", points: [{ t: 1, avg_ms: 5 }] },
      { monitor_id: "m", range: "30d", error: "rate_limited", retry_after: 30 },
    ];
    const hass = { callWS: () => Promise.resolve(answers[n++]) } as unknown as HomeAssistant;
    const a = await fetchHistory(hass, "m", undefined, "24h");
    const b = await fetchHistory(hass, "m", undefined, "30d");
    expect(historySeries(a)).toHaveLength(1);
    expect(b).toBeNull();
    expect(historyRefreshIn("m", "30d")).toBeGreaterThan(20_000);
    expect(historyRefreshIn("m", "30d")).toBeLessThanOrEqual(30_000);
    expect(await fetchHistory(hass, "m", undefined, "30d")).toBeNull();
    expect(n).toBe(2);
  });

  it("stops asking after unknown_command", async () => {
    let n = 0;
    const hass = { callWS: () => (n++, Promise.reject({ code: "unknown_command" })) } as unknown as HomeAssistant;
    expect(await fetchHistory(hass, "a")).toBeNull();
    expect(await fetchHistory(hass, "b")).toBeNull();
    expect(n).toBe(1);
  });
});

describe("charts", () => {
  it("downsample averages buckets and keeps gaps", () => {
    const pts = Array.from({ length: 10 }, (_, i) => ({ t: i, avg_ms: i < 2 ? null : i }));
    expect(downsample(pts, 20)).toHaveLength(10);
    const d = downsample(pts, 5);
    expect(d).toHaveLength(5);
    expect(d[0]).toBeNull();
    expect(d[1]).toBe(2.5);
  });
  it("sparkGeometry splits segments on gaps", () => {
    const g = sparkGeometry([1, 2, null, 3, 4], 100, 20);
    expect(g?.line.match(/M/g)).toHaveLength(2);
    expect(g?.last).toBe(4);
    expect(sparkGeometry([1], 100, 20)).toBeNull();
    expect(sparkGeometry([5, 5, 5], 100, 20)).not.toBeNull();
  });
  it("daysFromIncidents clips and merges overlapping incidents", () => {
    const now = new Date(2026, 11, 11, 12, 0, 0).getTime();
    const dayStart = new Date(2026, 11, 10, 0, 0, 0).getTime();
    const days = daysFromIncidents(
      [
        { started_at: dayStart + 3_600_000, resolved_at: dayStart + 2 * 3_600_000 },
        { started_at: dayStart + 1.5 * 3_600_000, resolved_at: dayStart + 2.5 * 3_600_000 },
      ],
      now,
      30,
    );
    expect(days).toHaveLength(30);
    const y = days[28]!;
    expect(y.date).toBe("2026-12-10");
    expect(y.downtime_ms).toBe(1.5 * 3_600_000);
    expect(y.incidents).toBe(2);
    expect(y.uptime_pct).toBeCloseTo(100 - (1.5 / 24) * 100, 5);
    expect(days[29]!.uptime_pct).toBe(100);
    const since = daysFromIncidents([], now, 30, now - 2 * 86_400_000);
    expect(since[0]!.uptime_pct).toBeNull();
  });
  it("historyDays reads server bars, days or incidents", () => {
    const now = Date.parse("2026-12-11T22:00:00Z");
    const bars = Array.from({ length: 30 }, (_, i) => ({
      start: new Date(now - (30 - i) * 86_400_000).toISOString(),
      status: i === 29 ? "down" : i === 10 ? "degraded" : "up",
      uptime_pct: i === 29 ? 98.4 : 100,
      downtime_s: i === 29 ? 1382 : 0,
    }));
    const d = historyDays({ monitor_id: "m", bars }, now)!;
    expect(d).toHaveLength(30);
    expect(dayTone(d[29]!.uptime_pct, d[29]!.status)).toBe("major");
    expect(dayTone(d[10]!.uptime_pct, d[10]!.status)).toBe("minor");
    expect(dayTone(d[0]!.uptime_pct, d[0]!.status)).toBe("ok");
    expect(historyDays({ monitor_id: "m", days: [{ date: "2026-12-11", uptime_pct: 100 }] }, now)).toHaveLength(1);
    expect(historyDays({ monitor_id: "m", incidents: [] }, now)).toHaveLength(30);
    expect(historyDays(null, now)).toBeNull();
    expect(historySeries({ monitor_id: "m", points: [] })).toBeNull();
  });
  it("day tones", () => {
    expect(dayTone(100)).toBe("ok");
    expect(dayTone(99.5)).toBe("minor");
    expect(dayTone(90)).toBe("major");
    expect(dayTone(null)).toBe("none");
  });
});

describe("dashboard strategy (v2)", () => {
  const p = (n: number, extra: Partial<StatusPayload["entries"][number]> = {}): StatusPayload => ({
    entries: [
      {
        entry_id: "e",
        monitors: [
          ...Array.from({ length: n }, (_, i) => ({ id: `w${i}`, name: `Web ${i}`, status: "up", type: "http", tags: i % 2 ? ["a"] : [] })),
          { id: "hb", name: "HA online", status: "up", type: "heartbeat" },
          { id: "ping", name: "Router", status: "up", type: "icmp" },
        ],
        hosts: [{ id: "h", name: "NAS", status: "up" }],
        watches: [{ id: "w", name: "Online", state: "ok" }],
        ...extra,
      },
    ],
  });
  const view = (cfg: ReturnType<typeof buildDashboard>, i = 0) => cfg.views[i] as { path: string; max_columns: number; sections: { column_span: number; cards: Record<string, unknown>[] }[] };
  const parts = (cfg: ReturnType<typeof buildDashboard>, i = 0) => view(cfg, i).sections.flatMap((s) => s.cards.map((c) => (c.part === "row" ? `row:${(c.parts as string[]).join("+")}` : c.part)));

  it("builds hero, Needs attention, Home health, monitors, servers on a 4-column full-width view", () => {
    const cfg = buildDashboard({ type: "custom:watchfor" }, p(3), "en");
    // 0.6.4: Ignored & paused has no card of its own (a line in Home health's footer, reviewed in a dialog).
    // 0.7.5 (owner): one Needs attention block with its open incidents in it, full width; Home health under it.
    expect(parts(cfg)).toEqual(["hero", "attention", "watches", "monitors", "hosts"]);
    expect(view(cfg).max_columns).toBe(4);
    expect(view(cfg).sections.every((s) => s.column_span === 4)).toBe(true);
    expect(cfg.views).toHaveLength(1);
  });
  it("adds certificates (panel + view) when SSL/domain data exists", () => {
    const cfg = buildDashboard({ type: "custom:watchfor" }, p(2, { monitors: [{ id: "c", name: "Cert", status: "up", type: "ssl", ssl_days_left: 9 }] }), "en");
    expect(parts(cfg)).toContain("row:hosts+certificates");
    const row = view(cfg).sections.flatMap((s) => s.cards).find((c) => c.part === "row" && (c.parts as string[]).includes("certificates"));
    expect(row).toMatchObject({ limit: 6, view_all_path: "certificates" });
    expect(view(cfg, 1).path).toBe("certificates");
    expect(parts(cfg, 1)).toEqual(["certificates"]);
  });
  it("keeps v0.1 section names working and passes the tag filter to every panel", () => {
    const cfg = buildDashboard({ type: "custom:watchfor", sections: ["websites", "servers"], tags: ["a"] }, p(4), "lt");
    expect(parts(cfg)).toEqual(["hero", "monitors", "hosts"]);
    expect(view(cfg).sections.flatMap((s) => s.cards).every((c) => (c.tags as string[])?.[0] === "a")).toBe(true);
  });
  it("shows the hero (set-up hint) when not connected", () => {
    const cfg = buildDashboard({ type: "custom:watchfor" }, undefined, "en");
    expect(view(cfg).sections.flatMap((s) => s.cards)).toEqual([{ type: "custom:watchfor-panel-card", part: "hero" }]);
  });
});
