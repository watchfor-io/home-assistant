import { describe, expect, it } from "vitest";
import { watchDetails } from "../src/groups";
import { collectItems } from "../src/model";
import { buildIndex, highlightRanges, matchingItemKeys, parseQuery, search } from "../src/search";
import type { StatusPayload } from "../src/types";

const p: StatusPayload = {
  entries: [
    {
      entry_id: "e",
      monitors: [
        { id: "shop", name: "Shop", status: "up", type: "http", target: "https://shop.example.com", ssl_days_left: 9, response_time_ms: 412, tags: ["web", "Store"] },
        { id: "api", name: "Shop API", status: "down", type: "api", target: "https://api.example.com/health", response_time_ms: null, open_incident: { id: 1, title: "API down", acknowledged: true } },
        { id: "dns", name: "DNS", status: "up", type: "dns", target: "example.com", response_time_ms: 21 },
        { id: "game", name: "Minecraft", status: "paused", type: "game", target: "play.example.com" },
        { id: "hb", name: "HA · Device health", status: "down", type: "heartbeat" },
      ],
      hosts: [{ id: "nas", name: "home-nas", status: "online", cpu_pct: 93 }],
      watches: [
        { id: "device_health", name: "Device health", state: "failing", monitor_id: "hb", reason: "Offline devices (2): Garage LED strip unavailable (since 09:00), Porch light unavailable (since 09:01)" },
      ],
    },
  ],
};
const items = collectItems(p, { show: ["monitors", "hosts", "watches"], tags: [], monitorTypes: [], statusFilter: "all" });
const details = new Map(items.filter((i) => i.kind === "watches").map((i) => [i.key, i.kind === "watches" ? watchDetails(i.w, Date.now()) : null]));
const docs = buildIndex(items, details, (g) => g);
const names = (q: string) => [...(matchingItemKeys(docs, parseQuery(q)) ?? [])].map((k) => items.find((i) => i.key === k)!.name).sort();

describe("query parsing", () => {
  it("splits words, status words, comparisons, tags and types", () => {
    const q = parseQuery("  Shop  down ssl < 14 tag:web type:http is:incident uptime>=99,5 ");
    expect(q.words).toEqual(["shop"]);
    expect(q.status).toEqual(["problem", "incident"]);
    expect(q.cmp).toEqual([
      { field: "ssl", op: "<", value: 14 },
      { field: "uptime", op: ">=", value: 99.5 },
    ]);
    expect(q.tags).toEqual(["web"]);
    expect(q.types).toEqual(["http"]);
    expect(parseQuery("   ").empty).toBe(true);
  });
});

describe("matching", () => {
  it("free text across name, target, type and tags", () => {
    expect(names("shop")).toEqual(["Shop", "Shop API"]);
    expect(names("example.com")).toEqual(["DNS", "Minecraft", "Shop", "Shop API"]);
    expect(names("store")).toEqual(["Shop"]);
  });
  it("status words (EN + LT) and comparisons", () => {
    expect(names("down")).toEqual(["Device health", "Shop API"]);
    expect(names("neveikia")).toEqual(["Device health", "Shop API"]);
    expect(names("paused")).toEqual(["Minecraft"]);
    expect(names("ssl<14")).toEqual(["Shop"]);
    expect(names("ssl < 5")).toEqual([]);
    expect(names("cpu>90")).toEqual(["home-nas"]);
    expect(names("rt>400")).toEqual(["Shop"]);
    expect(names("incident")).toEqual(["Shop API"]);
    expect(names("problems")).toEqual(["Device health", "Shop", "Shop API", "home-nas"]);
  });
  it("finds the HA devices behind a watch and maps them to the watch", () => {
    expect(names("porch")).toEqual(["Device health"]);
    const r = search(docs, parseQuery("porch"));
    expect(r[0]?.doc.device?.name).toBe("Porch light");
  });
  it("ranks name prefix first", () => {
    const r = search(docs, parseQuery("shop"));
    expect(r.map((x) => x.doc.name).slice(0, 2)).toEqual(["Shop API", "Shop"]);
  });
  it("stays fast with 600 items", () => {
    const big: StatusPayload = {
      entries: [{ entry_id: "b", monitors: Array.from({ length: 600 }, (_, i) => ({ id: `m${i}`, name: `Store ${i}`, status: i % 50 ? "up" : "down", type: "http", target: `https://s${i}.example.net` })) }],
    };
    const its = collectItems(big, { show: ["monitors"], tags: [], monitorTypes: [], statusFilter: "all" });
    const t0 = performance.now();
    const idx = buildIndex(its, new Map(), (g) => g);
    for (let i = 0; i < 50; i++) search(idx, parseQuery(`store ${i} down`));
    expect(performance.now() - t0).toBeLessThan(250);
  });
});

describe("highlight", () => {
  it("merges overlapping ranges", () => {
    expect(highlightRanges("Shop API shop", parseQuery("shop sho"))).toEqual([
      [0, 4],
      [9, 13],
    ]);
    expect(highlightRanges("DNS", parseQuery("down"))).toEqual([]);
  });
});
