import { describe, expect, it } from "vitest";
import { watchDetails } from "../src/groups";
import { collectItems } from "../src/model";
import { type Lang, strings } from "../src/i18n";
import { buildIndex, CMP_FIELDS_BY_LANG, highlightRanges, matchingItemKeys, parseQuery, search, STATUS_WORDS_BY_LANG } from "../src/search";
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
      ],
      hosts: [{ id: "nas", name: "home-nas", status: "online", cpu_pct: 93 }],
      watches: [
        { id: "device_health", name: "Device health", state: "failing", reason: "Offline devices (2): Garage LED strip unavailable (since 09:00), Porch light unavailable (since 09:01)" },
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

describe("search words in every language", () => {
  const LANGS: Lang[] = ["en", "lt", "de", "nl", "fr", "pl", "es", "pt", "pt-BR"];
  it("each language has status and field words", () => {
    for (const lang of LANGS) {
      expect(Object.keys(STATUS_WORDS_BY_LANG[lang] ?? {}).length, lang).toBeGreaterThan(5);
      expect(Object.keys(CMP_FIELDS_BY_LANG[lang] ?? {}).length, lang).toBeGreaterThan(0);
    }
  });
  it("the card's search hint works as typed: a status word, then a comparison", () => {
    for (const lang of LANGS) {
      const parts = strings(lang).searchHint.replace(/^[^:]*:\s*/, "").split("·").map((p) => p.trim());
      expect(parseQuery(parts[0]!).status, `${lang}: ${parts[0]}`).toHaveLength(1);
      expect(parseQuery(parts[1]!).cmp, `${lang}: ${parts[1]}`).toHaveLength(1);
    }
  });
  it("a word means the same thing in every language", () => {
    const seen = new Map<string, string>();
    for (const [lang, words] of Object.entries(STATUS_WORDS_BY_LANG)) {
      for (const [word, status] of Object.entries(words)) {
        const before = seen.get(word);
        if (before) expect(before.split(":")[1], `${word} (${before.split(":")[0]} vs ${lang})`).toBe(status);
        else seen.set(word, `${lang}:${status}`);
        expect(word, `${lang}: ${word}`).toBe(word.toLowerCase());
        expect(word, `${lang}: ${word}`).toBe(word.trim().replace(/\s+/g, " "));
      }
    }
  });
  it("finds watches, servers and devices by their word in any language", () => {
    const docs = buildIndex(items, details, (g) => g);
    for (const word of ["patikra", "wächter", "surveillance", "monitorização", "monitorizações", "serwery", "servidor", "prietaisas", "gerät"]) {
      expect(search(docs, parseQuery(word)).length, word).toBeGreaterThan(0);
    }
    // Whole words only: "monitor" is not part of a watch just because Portuguese calls a watch "monitorização".
    expect(search(docs, parseQuery("monitor"), 50).filter((r) => r.doc.type === "watch")).toEqual([]);
  });
  it("status labels of several words work as typed", () => {
    expect(parseQuery("hors ligne").status).toEqual(["problem"]);
    expect(parseQuery("Hors ligne").words).toEqual([]);
    expect(parseQuery("en ligne garage").status).toEqual(["ok"]);
    expect(parseQuery("en ligne garage").words).toEqual(["garage"]);
    expect(parseQuery("fora do ar").status).toEqual(["problem"]);
    expect(parseQuery("piano ar").status).toEqual([]);
  });
  it("words that are names on every JavaScript object stay plain words", () => {
    for (const word of ["constructor", "tostring", "valueof", "__proto__", "hasownproperty"]) {
      const q = parseQuery(word);
      expect(q.status, word).toEqual([]);
      expect(q.words, word).toEqual([word]);
      expect(parseQuery(`${word}<5`).cmp, word).toEqual([]);
    }
  });
  it("field words in other alphabets compare too", () => {
    expect(parseQuery("sertifikatas<14").cmp).toEqual([{ field: "ssl", op: "<", value: 14 }]);
  });
});

// QA (real HA): the Batteries view is a result for "batteries" (first) and for a battery device's name; then a watch
// or device that has the name ("Freezer", "Hallway motion") comes first.
describe("the Batteries view among the results", async () => {
  const { batteryRows, batterySearch, batteryStrings } = await import("../src/batteries");
  const { withBatteriesView } = await import("../src/search");
  const home: StatusPayload = {
    entries: [
      {
        entry_id: "e",
        watches: [
          {
            id: "device_health",
            name: "Device health",
            kind: "preset",
            state: "failing",
            severity: "warning",
            reason: "Low batteries (1): Hallway motion 15 %",
            problems: 1,
            items: [{ kind: "battery", name: "Hallway motion", value: 15, unit: "%", entity_id: "sensor.hallway_motion_battery", device_id: "dev-hallway-motion" }],
            batteries: [
              { entity_id: "sensor.hallway_motion_battery", device_id: "dev-hallway-motion", name: "Hallway motion", area: "Hallway", level: 15, binary: false, low: null, status: "low", last_changed: null, safety: false },
              { entity_id: "sensor.freezer_thermometer_battery", device_id: "dev-freezer-thermometer", name: "Freezer thermometer", area: "Kitchen", level: 80, binary: false, low: null, status: "ok", last_changed: null, safety: false },
            ],
          },
          { id: "freezer", name: "Freezer too warm", kind: "custom", state: "ok", reason: null },
          { id: "system_health", name: "System health", kind: "preset", state: "ok", reason: null },
        ],
      },
    ],
  } as unknown as StatusPayload;
  const its = collectItems(home, { show: ["monitors", "hosts", "watches"], tags: [], monitorTypes: [], statusFilter: "all" });
  const det = new Map(its.filter((i) => i.kind === "watches").map((i) => [i.key, i.kind === "watches" ? watchDetails(i.w, Date.now()) : null]));
  const idx = buildIndex(its, det, (g) => g);
  const rows = batteryRows(home.entries!, (e, id) => `${e}:w:${id}`);
  const s = batteryStrings("en");
  const dh = its.find((i) => i.kind === "watches" && i.id === "device_health")!;
  // As the panel builds it.
  const results = (query: string) => {
    const q = parseQuery(query);
    const hit = batterySearch(rows, query, s);
    const view = hit ? { doc: { ...idx.find((d) => d.item === dh)!, key: "batteries", item: dh, name: s.title, batteries: { query: hit.query, count: rows.length, low: 1 } }, score: Number.POSITIVE_INFINITY } : null;
    return withBatteriesView(search(idx, q, 8), view, q, 8).map((r) => (r.doc.key === "batteries" ? "[Batteries]" : r.doc.name));
  };

  it("'batteries': the view first", () => {
    expect(results("batteries")[0]).toBe("[Batteries]");
    expect(results("batt")[0]).toBe("[Batteries]");
  });
  it("'Freezer': the Freezer watch first, then the view (its thermometer's battery)", () => {
    expect(results("Freezer")).toEqual(["Freezer too warm", "[Batteries]"]);
  });
  it("'Hallway motion': the device itself first, then the view, then the watch it is in", () => {
    const r = results("Hallway motion");
    expect(r[0]).toBe("Hallway motion");
    expect(r.indexOf("[Batteries]")).toBe(1);
    expect(r.slice(2)).toContain("Device health");
  });
  it("no view: the results as they were; never more than the limit", () => {
    expect(results("System")).toEqual(["System health"]);
    const q = parseQuery("e");
    const many = Array.from({ length: 8 }, (_, n) => ({ doc: { ...idx[0]!, key: `k${n}`, name: `e${n}`, nameLc: `e${n}` }, score: 1 }));
    expect(withBatteriesView(many, null, q, 8)).toHaveLength(8);
    expect(withBatteriesView(many, { doc: { ...idx[0]!, key: "batteries", batteries: { query: "", count: 1, low: 0 } }, score: 0 }, q, 8)[0]!.doc.key).toBe("batteries");
  });
});
