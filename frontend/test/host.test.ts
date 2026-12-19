import { describe, expect, it } from "vitest";
import { barTone, dbText, gbText, holdText, hostMatches, hostNeedsAttention, hostNumbers, hostProblemShort,
  hostProblemSub, hostProblemText, hostViewOf, tileTone, verdictOf } from "../src/host";
import { linePath, peakOf, statPoints } from "../src/host-dialog";
import { HOST_LANGS, hostStrings } from "../src/host-i18n";
import { hostChanges, hostDraft, hostDraftDirty, hostDraftValid, type HostSettings } from "../src/host-settings";
import type { HomeAssistant, WfEntry, WfHaHost } from "../src/types";

const GIB = 1024 ** 3;
const host = (extra: Partial<WfHaHost> = {}): WfHaHost => ({
  source: "psutil",
  unavailable: null,
  enabled: true,
  status: "ok",
  installation: "Home Assistant Container",
  hardware_page: null,
  limits: { cpu_pct: 90, cpu_for_s: 900, mem_pct: 90, mem_for_s: 900, disk_pct: 90, disk_free_min_bytes: 2 * GIB, db_max_bytes: null },
  verdicts: { host_cpu: "ok", host_memory: "ok", host_disk: "ok" },
  reading: { cpu_pct: 12.4, mem_pct: 41.3, disk_pct: 63.2, disk_free_bytes: 11.4 * GIB, disk_total_bytes: 31 * GIB, mem_used_bytes: 3.3 * GIB, mem_total_bytes: 8 * GIB, db_bytes: 1.2 * GIB, sampled_at: "2026-12-18T10:00:00Z" },
  sensors: { host_cpu: "sensor.cpu", host_memory: "sensor.mem", host_disk: "sensor.disk", host_disk_free: "sensor.free", host_database: "sensor.db" },
  ...extra,
});
const entry = (h: WfHaHost | null, id = "e1"): WfEntry => ({ entry_id: id, host: h });
const hass = (states: Record<string, [string, string?]>): HomeAssistant =>
  ({
    states: Object.fromEntries(Object.entries(states).map(([id, [state, unit]]) => [id, { entity_id: id, state, attributes: unit ? { unit_of_measurement: unit } : {} }])),
  }) as unknown as HomeAssistant;

describe("the numbers", () => {
  it("come from the sensors as they change, else from the last reading", () => {
    const n = hostNumbers(host(), hass({ "sensor.cpu": ["57.4"], "sensor.free": ["2.5", "GiB"], "sensor.db": ["1300", "MB"], "sensor.mem": ["unavailable"] }));
    expect(n.cpu).toBe(57.4);
    expect(n.diskFree).toBe(2.5 * GIB);
    expect(n.db).toBe(1.3e9);
    // An unavailable sensor: the reading.
    expect(n.mem).toBe(41.3);
    expect(n.memUsed).toBeCloseTo(0.413 * 8 * GIB);
    // A unit nobody knows: the reading.
    expect(hostNumbers(host(), hass({ "sensor.free": ["2.5", "furlongs"] })).diskFree).toBe(11.4 * GIB);
    const bare = hostNumbers(host({ reading: null, sensors: null }));
    expect(bare.cpu).toBeNull();
    expect(bare.memUsed).toBeNull();
  });

  it("the first entry with a source; none without one", () => {
    expect(hostViewOf([entry(null), entry(host({ source: null }))])).toBeNull();
    const v = hostViewOf([entry(null, "a"), entry(host(), "b")])!;
    expect(v.entryId).toBe("b");
    expect(v.key).toBe("b:ha-host");
    expect(v.problems).toEqual([]);
    expect(hostViewOf([entry(host({ status: null, verdicts: null }))])!.status).toBe("unknown");
  });
});

describe("verdicts and words", () => {
  const disk = host({ status: "problem", verdicts: { host_cpu: "over", host_memory: "ok", host_disk: "problem" }, reading: { ...host().reading!, disk_pct: 92.3, disk_free_bytes: 2.4 * GIB } });
  const hs = hostStrings("en");

  it("a crossed limit needs attention; past it, not yet", () => {
    const v = hostViewOf([entry(disk)])!;
    expect(hostNeedsAttention(v)).toBe(true);
    expect(verdictOf(v, "host_cpu")).toBe("over");
    expect(verdictOf(v, "host_database")).toBe("ok");
    expect(barTone(v, "host_cpu", 12)).toBe("warning");
    expect(barTone(v, "host_memory", 41)).toBe("success");
    expect(barTone(v, "host_memory", null)).toBe("neutral");
    expect(tileTone(v)).toBe("warning");
    // QA 2: the limit it crossed, the free space with it.
    expect(hostProblemText(v, hs)).toBe("Disk 92% full — over your 90% limit (2.4 GB free)");
    expect(hostProblemSub(v, hs)).toBe("Home Assistant host");
    // QA: the tiles' short form. QA 0.7.1 (batch 9, one phrase): the hero's words without the free space, never other
    // words ("Disk 92% — over its limit").
    expect(hostProblemShort(v, hs)).toBe("Disk 92% full — over your 90% limit");
    expect(hostProblemShort(v, hostStrings("de"), "de", "de").replace(/\s/g, " ")).toBe("Datenträger zu 92 % voll — über deiner Grenze von 90 %");
    expect(hostNeedsAttention(hostViewOf([entry({ ...disk, enabled: false })]))).toBe(false);
    expect(tileTone(hostViewOf([entry({ ...disk, enabled: false })])!)).toBe("neutral");
    expect(tileTone(hostViewOf([entry(host({ unavailable: "error" }))])!)).toBe("neutral");
    expect(tileTone(hostViewOf([entry(host())])!)).toBe("success");
    expect(tileTone(hostViewOf([entry(host({ status: "unknown" }))])!)).toBe("neutral");
    expect(hostNeedsAttention(null)).toBe(false);
  });

  it("every kind in plain words, each with the limit it crossed", () => {
    const all = hostViewOf([entry(host({ status: "problem", verdicts: { host_cpu: "problem", host_memory: "problem", host_disk: "ok", host_database: "problem" } }))])!;
    expect(hostProblemText(all, hs)).toBe("CPU at 12% — over your 90% limit · Memory at 41% — over your 90% limit · Database 1.2 GB");
    expect(hostProblemSub(all, hs)).toBe("Home Assistant host");
    expect(hostProblemText(all, hostStrings("de"), "de", "de").replace(/\s/g, " ")).toBe("CPU bei 12 % — über deiner Grenze von 90 % · Arbeitsspeicher bei 41 % — über deiner Grenze von 90 % · Datenbank 1,2 GB");
  });

  it("GB and hold times", () => {
    expect(gbText(2.4 * GIB)).toBe("2.4 GB");
    expect(gbText(31 * GIB)).toBe("31 GB");
    expect(gbText(230 * GIB)).toBe("230 GB");
    expect(gbText(null)).toBe("—");
    expect(gbText(Number.NaN)).toBe("—");
    // QA batch 8: never "0 GB" for something that is there; the database below a gigabyte in words.
    expect(gbText(0.02 * GIB)).toBe("< 0.1 GB");
    expect(gbText(0.02 * GIB, "lt")).toBe("< 0,1 GB");
    expect(gbText(0)).toBe("0 GB");
    expect(dbText(40e6, hostStrings("en"))).toBe("under 1 GB");
    expect(dbText(0.9 * GIB, hostStrings("de"))).toBe("unter 1 GB");
    expect(dbText(2.4 * GIB, hostStrings("en"))).toBe("2.4 GB");
    expect(dbText(null, hostStrings("en"))).toBe("—");
    for (const [lang, strs] of Object.entries(HOST_LANGS)) {
      const said = hostStrings(lang).dbSize(dbText(40e6, hostStrings(lang)));
      expect(said, lang).not.toMatch(/(^|\s)0([.,]0)? ?GB/);
      expect(strs.underOneGb ?? hostStrings(lang).underOneGb, lang).toMatch(/1 GB/);
    }
    expect([0, 30, 900, 3600, 5400].map(holdText)).toEqual(["", "1 min", "15 min", "1 h", "1 h 30 min"]);
  });

  it("search finds it by its words", () => {
    const v = hostViewOf([entry(disk)])!;
    expect(hostMatches(v, [], hs)).toBe(true);
    expect(hostMatches(v, ["disk"], hs)).toBe(true);
    expect(hostMatches(v, ["host", "ram"], hs)).toBe(true);
    expect(hostMatches(v, ["kitchen"], hs)).toBe(false);
  });
});

describe("the dialog's lines", () => {
  it("statistics rows → points, the peak and a 0–100 line with gaps", () => {
    const now = Date.parse("2026-12-18T12:00:00Z");
    const pts = statPoints([
      { start: now - 3_600_000, mean: 10, max: 12 },
      { start: new Date(now - 3_300_000).toISOString(), mean: 20, max: 38 },
      { start: (now - 600_000) / 1000, mean: 15, max: null },
      { start: "nope", mean: 1 },
      { start: now - 2 * 86_400_000, mean: 99, max: 99 },
      { start: now - 60_000, mean: null, max: null },
    ]);
    expect(pts).toHaveLength(5);
    expect(statPoints(null)).toEqual([]);
    const peak = peakOf(pts.slice(1));
    expect(peak).toEqual({ value: 38, at: now - 3_300_000 });
    expect(peakOf([])).toBeNull();
    const d = linePath(pts, now);
    // Two pieces (a 45-minute gap), the out-of-range and empty points left out.
    expect(d.match(/M/g)).toHaveLength(2);
    expect(d.split(/[ML]/).filter(Boolean)).toHaveLength(3);
    expect(linePath([], now)).toBe("");
  });
});

describe("Settings › Host limits", () => {
  const data: HostSettings = { enabled: true, available: true, cpu_pct: 90, cpu_for_min: 15, mem_pct: 90, mem_for_min: 15, disk_pct: 90, disk_free_min_gb: 2, db_max_gb: null, db_bytes: 1.2 * GIB };

  it("a draft, its checks and the change it sends", () => {
    const d = hostDraft(data);
    expect(d.db_on).toBe(false);
    expect(d.db_max_gb).toBe(3);
    expect(hostDraft({ ...data, db_bytes: null }).db_max_gb).toBe(2);
    expect(hostDraft({ ...data, db_max_gb: 7 }).db_on).toBe(true);
    expect(hostDraftValid(d)).toBe(true);
    expect(hostDraftValid({ ...d, disk_pct: 100 })).toBe(false);
    expect(hostDraftValid({ ...d, cpu_for_min: 1.5 })).toBe(false);
    // The database's size counts only with its switch on.
    expect(hostDraftValid({ ...d, db_max_gb: 0 })).toBe(true);
    expect(hostDraftValid({ ...d, db_on: true, db_max_gb: 0 })).toBe(false);
    expect(hostDraftDirty(d, d)).toBe(false);
    expect(hostDraftDirty({ ...d, db_max_gb: 9 }, d)).toBe(false);
    expect(hostDraftDirty({ ...d, db_on: true }, d)).toBe(true);
    expect(hostDraftDirty({ ...d, cpu_pct: 80 }, d)).toBe(true);
    expect(hostChanges({ ...d, cpu_pct: 80 })).toEqual({
      host_resources: { enabled: true, cpu_pct: 80, cpu_for_min: 15, mem_pct: 90, mem_for_min: 15, disk_pct: 90, disk_free_min_gb: 2, db_max_gb: null },
    });
    expect((hostChanges({ ...d, db_on: true, db_max_gb: 4 }).host_resources as Record<string, unknown>).db_max_gb).toBe(4);
  });
});

describe("texts in every language", () => {
  it("each language says everything English says, nothing empty", () => {
    const en = hostStrings("en");
    for (const [lang, dict] of Object.entries(HOST_LANGS)) {
      const s = hostStrings(lang);
      for (const key of Object.keys(en) as (keyof typeof en)[]) {
        const v = s[key];
        const text = typeof v === "function" ? (v as (...a: string[]) => string)("X", "Y") : v;
        expect(text.trim(), `${lang}.${key}`).not.toBe("");
      }
      // Every language but English brings its own words.
      if (lang !== "en") expect(Object.keys(dict).length, lang).toBeGreaterThan(30);
    }
    expect(hostStrings("de-CH").tile).toBe("Host");
    expect(hostStrings("pt-BR").database).toBe("Banco de dados");
    expect(hostStrings(undefined).tile).toBe("Host");
  });
});
