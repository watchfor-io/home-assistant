import { describe, expect, it } from "vitest";
import { formatPercent } from "../src/format";
import { DAY_MS, linePath, seriesPath, type StatPoint } from "../src/host-chart";
import { linePath as dialogLinePath, peakOf, statPoints } from "../src/host-dialog";
import { hostStrings } from "../src/host-i18n";
import { LANGS } from "../src/i18n";
import {
  finePct,
  loadText,
  nearestIndex,
  pctTone,
  peakOfLine,
  rateText,
  serverModel,
  sizeText,
  toLine,
  type RawPoint,
  type ServerChartsPayload,
} from "../src/server-charts";
import { SERVER_LANGS, serverStrings, type ServerStrings } from "../src/server-i18n";

const T0 = 1_766_145_600; // seconds
const at = (i: number, step = 300): number => T0 + i * step;
const pts = (values: (number | null)[], step = 300): RawPoint[] =>
  values.flatMap((v, i) => (v === null ? [] : [[at(i, step), v] as RawPoint]));
const payload = (series: ServerChartsPayload["series"], extra: Partial<ServerChartsPayload> = {}): ServerChartsPayload => ({
  host_id: "h",
  range: "24h",
  step_s: 300,
  from: new Date(T0 * 1000).toISOString(),
  to: new Date((T0 + 86_400) * 1000).toISOString(),
  series,
  ...extra,
});

describe("a server's chart model", () => {
  it("reads WatchFor's points (seconds → ms), finite only, oldest first, the highest sample when sent", () => {
    const raw = [[at(2), 5, 9], [at(1), 4], ["x", 1], [at(3), Number.NaN], [at(4)], null, [at(5), 6, "x"]] as unknown as RawPoint[];
    expect(toLine(raw)).toEqual([
      { t: at(1) * 1000, v: 4, hi: null },
      { t: at(2) * 1000, v: 5, hi: 9 },
      { t: at(5) * 1000, v: 6, hi: null },
    ]);
    expect(toLine(null)).toEqual([]);
  });

  it("the peak is the highest bucket and its time (the first of equals)", () => {
    const line = toLine(pts([12, 78, 30, 78, 5]));
    expect(peakOfLine(line)).toEqual({ value: 78, at: at(1) * 1000 });
    expect(peakOfLine([])).toBeNull();
  });

  it("with WatchFor's highest samples (www #604), the peaks are theirs: a short spike the average hides", () => {
    const tri = (values: [number, number][]): RawPoint[] => values.map(([v, hi], i) => [at(i), v, hi]);
    const m = serverModel(
      payload({
        cpu: tri([
          [5, 6],
          [12, 97],
          [30, 41],
        ]),
        iowait: tri([
          [0.5, 1],
          [1, 12],
          [2, 3],
        ]),
        mem: pts([40, 41]),
        disks: [{ mount: "/", points: tri([[70, 70.4]]) }],
        net_rx: tri([
          [1000, 9000],
          [500, 600],
        ]),
        net_tx: tri([
          [10, 70],
          [20, 30],
        ]),
      }),
      "24h",
      0,
    );
    const by = Object.fromEntries(m.charts.map((c) => [c.key, c]));
    // The average's top is 30% at the third bucket; the highest sample, 97% in the second.
    expect(by.cpu!.peak).toEqual({ value: 97, at: at(1) * 1000 });
    expect(by.cpu!.last).toEqual({ t: at(2) * 1000, v: 30, hi: 41 });
    expect(by.cpu!.iowait?.get(at(1) * 1000)).toEqual({ t: at(1) * 1000, v: 1, hi: 12 });
    // Without them (memory here, an older WatchFor anywhere): the averages, as before.
    expect(by.mem!.peak).toEqual({ value: 41, at: at(1) * 1000 });
    expect(by["disk:/"]!.peak?.value).toBe(70.4);
    // The network: in + out by bucket, the highest added up.
    expect(by.net!.points).toEqual([
      { t: at(0) * 1000, v: 1010, hi: 9070 },
      { t: at(1) * 1000, v: 520, hi: 630 },
    ]);
    expect(by.net!.peak).toEqual({ value: 9070, at: at(0) * 1000 });
    // A part without its highest: the sum's is unknown, its average still counts.
    const mixed = serverModel(payload({ net_rx: tri([[1000, 9000]]), net_tx: pts([10]) }), "24h", 0).charts.find((c) => c.key === "net")!;
    expect(mixed.points).toEqual([{ t: at(0) * 1000, v: 1010, hi: null }]);
    expect(mixed.peak).toEqual({ value: 1010, at: at(0) * 1000 });
  });

  it("a gap breaks the line: two missing buckets start a new piece", () => {
    const m = serverModel(payload({ cpu: pts([10, 11, null, 12, null, null, null, 14, 15]) }), "24h", 0);
    expect(m.gapMs).toBe(900_000);
    const cpu = m.charts[0]!;
    const d = seriesPath(cpu.points, m.from, m.span, cpu.max, m.gapMs);
    // One missing bucket stays one piece; three missing ones break it.
    expect(d.match(/M/g)).toHaveLength(2);
    expect(d.split(/[ML]/).filter(Boolean)).toHaveLength(5);
    // Before the range: left out; nothing: no line.
    expect(seriesPath([{ t: m.from - 1, v: 50 }], m.from, m.span, 100, m.gapMs)).toBe("");
    expect(seriesPath([], m.from, m.span, 100, m.gapMs)).toBe("");
    // 7 days: half-hour buckets, a gap is 90 minutes.
    expect(serverModel(payload({ cpu: [] }, { step_s: 1800, range: "7d" }), "7d", 0).gapMs).toBe(5_400_000);
    expect(serverModel(payload({ cpu: [] }, { step_s: null }), "7d", 0).gapMs).toBe(5_400_000);
  });

  it("disks: one chart per mount, the fullest now first", () => {
    const m = serverModel(
      payload({
        cpu: pts([5]),
        mem: pts([40]),
        disks: [
          { mount: "/boot", points: pts([22, 22]) },
          { mount: "/", points: pts([91, 94.5]) },
          { mount: "/srv/media", points: pts([99, 61]) },
          { mount: "/b", points: pts([61, 61]) },
          { mount: "", points: pts([100]) },
        ],
      }),
      "24h",
      0,
    );
    expect(m.charts.map((c) => c.key)).toEqual(["cpu", "mem", "disk:/", "disk:/srv/media", "disk:/b", "disk:/boot"]);
    const media = m.charts.find((c) => c.key === "disk:/srv/media")!;
    expect(media.mount).toBe("/srv/media");
    expect(media.last?.v).toBe(61);
    expect(media.peak).toEqual({ value: 99, at: at(0) * 1000 });
    expect(media.max).toBe(100);
  });

  it("a metric an older agent doesn't send says so; load and network only when sent", () => {
    const m = serverModel(payload({ cpu: pts([23, 25]), mem: null, load: null, net_rx: null, net_tx: null, disks: [] }), "24h", 0);
    expect(m.charts.map((c) => [c.key, c.missing])).toEqual([
      ["cpu", false],
      ["mem", true],
      ["disk", true],
    ]);
    expect(m.empty).toBe(false);
    // An answer without anything in the range: no data yet.
    expect(serverModel(payload({ cpu: [], mem: [], disks: [] }), "24h", 0).empty).toBe(true);
    expect(serverModel(payload(null), "24h", 0).empty).toBe(true);
  });

  it("load, memory's swap, CPU's I/O wait and the network (in + out, by bucket)", () => {
    const m = serverModel(
      payload({
        cpu: pts([10, 90]),
        iowait: pts([0.4, 9]),
        mem: pts([41]),
        swap: pts([0, 125_829_120]),
        load: pts([0.4, 3.5]),
        net_rx: pts([1000, 12_000_000]),
        net_tx: pts([200, null, 300]),
        disks: [{ mount: "/", points: pts([33]) }],
      }),
      "24h",
      0,
    );
    const by = Object.fromEntries(m.charts.map((c) => [c.key, c]));
    expect(by.cpu!.iowait?.get(at(1) * 1000)?.v).toBe(9);
    expect(by.mem!.swap).toBe(125_829_120);
    expect(by.load!.kind).toBe("load");
    expect(by.load!.max).toBeCloseTo(4.2);
    const net = by.net!;
    expect(net.points.map((p) => p.v)).toEqual([1200, 12_000_000, 300]);
    expect(net.peak).toEqual({ value: 12_000_000, at: at(1) * 1000 });
    expect(net.rx?.get(at(1) * 1000)).toBe(12_000_000);
    expect(net.tx?.get(at(2) * 1000)).toBe(300);
    // A quiet network keeps a scale (never 0).
    const quiet = serverModel(payload({ net_rx: pts([0, 0]) }), "24h", 0).charts.find((c) => c.key === "net")!;
    expect(quiet.max).toBe(1024);
    // No swap row: nothing said about swap.
    expect(serverModel(payload({ mem: pts([1]) }), "24h", 0).charts[1]!.swap).toBeUndefined();
  });

  it("the range: WatchFor's from, else 24 hours (or 7 days) before its to or now", () => {
    expect(serverModel(payload({}), "24h", 0).from).toBe(T0 * 1000);
    const now = Date.parse("2026-12-19T12:00:00Z");
    const m = serverModel({ host_id: "h", range: "7d", series: {} }, "7d", now);
    expect(m.from).toBe(now - 7 * DAY_MS);
    expect(m.span).toBe(7 * DAY_MS);
  });

  it("a tooltip finds the nearest bucket", () => {
    const line = toLine(pts([1, 2, null, 4]));
    expect(nearestIndex(line, at(0) * 1000 - 5)).toBe(0);
    expect(nearestIndex(line, at(1) * 1000 + 100_000)).toBe(1);
    expect(nearestIndex(line, at(2) * 1000 + 1)).toBe(2);
    expect(nearestIndex(line, at(9) * 1000)).toBe(2);
    expect(nearestIndex([], 0)).toBe(-1);
  });

  it("numbers: rates, sizes, load, a fine percentage and the tones", () => {
    expect(rateText(512)).toBe("512 B/s");
    expect(rateText(12_345, "en")).toBe("12.3 kB/s");
    expect(rateText(1_234_567, "de")).toBe("1,2 MB/s");
    expect(rateText(456_000_000, "en")).toBe("456 MB/s");
    expect(rateText(-5)).toBe("0 B/s");
    expect(sizeText(125_829_120, "en")).toBe("120 MB");
    expect(sizeText(5 * 1024 ** 2, "en")).toBe("5 MB");
    expect(sizeText(1.5 * 1024 ** 3, "lt")).toBe("1,5 GB");
    expect(sizeText(200 * 1024 ** 3, "en")).toBe("200 GB");
    expect(loadText(0.4, "en")).toBe("0.40");
    expect(finePct(0.84, "en", "en")).toBe("0.8%");
    // QA batch 8: never a bare "0" for something that is there.
    expect(finePct(0.02, "en", "en")).toBe("< 0.1%");
    expect(finePct(0, "en", "en")).toBe("0%");
    expect(sizeText(20_000, "en")).toBe("< 0.1 MB");
    expect(finePct(12.4, "de", "de")).toBe(formatPercent(12, "de", "de"));
    expect(pctTone(50, false)).toBe("success");
    expect(pctTone(90, false)).toBe("warning");
    expect(pctTone(95, false)).toBe("error");
    expect(pctTone(99, true)).toBe("neutral");
    expect(pctTone(null, false)).toBe("neutral");
  });
});

describe("the Home Assistant host dialog draws with the same parts", () => {
  it("its 24-hour line is the shared one (0–100 %, a 20-minute gap breaks it)", () => {
    const now = Date.parse("2026-12-18T12:00:00Z");
    const rows: StatPoint[] = statPoints([
      { start: now - 3_600_000, mean: 10, max: 12 },
      { start: now - 3_300_000, mean: 20, max: 38 },
      { start: now - 600_000, mean: 15, max: null },
    ]);
    expect(dialogLinePath).toBe(linePath);
    expect(linePath(rows, now)).toBe(
      seriesPath(
        rows.map((p) => ({ t: p.start, v: p.mean })),
        now - DAY_MS,
        DAY_MS,
        100,
        20 * 60_000,
      ),
    );
    // As 0.7.0 drew it.
    expect(linePath(rows, now)).toBe("M287.5,38.0L288.5,34.0M297.9,36.0");
    expect(peakOf(rows)).toEqual({ value: 38, at: now - 3_300_000 });
  });
});

describe("server texts in every language", () => {
  it("each of the nine languages says everything, nothing empty", () => {
    expect(Object.keys(SERVER_LANGS).sort()).toEqual([...LANGS].sort());
    const keys = Object.keys(SERVER_LANGS.en!) as (keyof ServerStrings)[];
    for (const lang of LANGS) {
      const s = serverStrings(lang);
      expect(Object.keys(s).sort(), lang).toEqual([...keys].sort());
      for (const key of keys) {
        const v = s[key];
        const text = typeof v === "function" ? (v as (...a: (string | number)[]) => string)("X", "Y") : v;
        expect(text.trim(), `${lang}.${key}`).not.toBe("");
      }
      expect(s.notSent("0.6.1"), lang).toContain("0.6.1");
      expect(s.notSent(null), lang).not.toContain("null");
      expect(s.offlineSince("07:33"), lang).toContain("07:33");
      expect(s.rateLimited(20), lang).toContain("20");
      expect(s.inOut("1 kB/s", "2 kB/s"), lang).toMatch(/1 kB\/s.*2 kB\/s/);
      expect(s.tipAvg("31%"), lang).toContain("31%");
      expect(s.tipHighest("99%"), lang).toContain("99%");
      // The metric names and "peak … at …" are the Home Assistant host dialog's.
      expect(hostStrings(lang).peak("78%", "14:05"), lang).toMatch(/78%.*14:05/);
      // Every language but English brings its own words.
      if (lang !== "en") expect(s.loadError, lang).not.toBe(SERVER_LANGS.en!.loadError);
    }
  });

  it("Lithuanian and German", () => {
    const lt = serverStrings("lt");
    expect(lt.last24h).toBe("Paskutinės 24 valandos");
    expect(lt.offlineSince("07:33")).toBe("Atsijungęs nuo 07:33. Rodomos paskutinės jo reikšmės.");
    expect(hostStrings("lt").peak("78 %", "14:05")).toBe("daugiausia 78 % 14:05");
    const de = serverStrings("de-AT");
    expect(de.last7d).toBe("Letzte 7 Tage");
    expect(de.almostFull).toBe("Fast voll");
    expect(hostStrings("de").disk).toBe("Datenträger");
    expect(serverStrings("pt-BR").loading).toBe("Lendo os gráficos…");
    expect(serverStrings("pt").loading).toBe("A ler os gráficos…");
    expect(`${lt.tipAvg("31 %")} · ${lt.tipHighest("99 %")}`).toBe("vidutiniškai 31 % · daugiausia 99 %");
    expect(de.tipHighest("99 %")).toBe("Spitze 99 %");
    expect(serverStrings(undefined).last24h).toBe("Last 24 hours");
    expect(serverStrings("xx").last24h).toBe("Last 24 hours");
  });
});
