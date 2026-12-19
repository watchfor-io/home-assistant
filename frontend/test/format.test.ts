import { describe, expect, it } from "vitest";
import {
  absoluteTime,
  compactDuration,
  formatPercent,
  checkTime,
  longDate,
  formatResponseTime,
  formatUptime,
  numberLocale,
  prettyTarget,
  relativeTime,
  toMillis,
} from "../src/format";
import { strings } from "../src/i18n";

const en = strings("en");
const lt = strings("lt");
const NOW = Date.parse("2026-12-11T22:00:00Z");

describe("toMillis", () => {
  it("parses ISO strings and epochs", () => {
    expect(toMillis("2026-12-11T22:00:00Z")).toBe(NOW);
    expect(toMillis(NOW / 1000)).toBe(NOW);
    expect(toMillis(NOW)).toBe(NOW);
  });
  it("returns null for junk", () => {
    expect(toMillis(null)).toBeNull();
    expect(toMillis(undefined)).toBeNull();
    expect(toMillis("")).toBeNull();
    expect(toMillis("not a date")).toBeNull();
    expect(toMillis(Number.NaN)).toBeNull();
  });
});

describe("relativeTime", () => {
  it("formats English", () => {
    expect(relativeTime(NOW - 10_000, NOW, en)).toBe("just now");
    expect(relativeTime(NOW - 5 * 60_000, NOW, en)).toBe("5 min ago");
    expect(relativeTime(NOW - 59.8 * 60_000, NOW, en)).toBe("1 h ago");
    expect(relativeTime(NOW - 3 * 3_600_000, NOW, en)).toBe("3 h ago");
    expect(relativeTime(NOW - 23.9 * 3_600_000, NOW, en)).toBe("1 d ago");
    expect(relativeTime(NOW - 2 * 86_400_000, NOW, en)).toBe("2 d ago");
    expect(relativeTime(NOW + 10 * 60_000, NOW, en)).toBe("in 10 min");
  });
  it("formats Lithuanian", () => {
    expect(relativeTime(NOW - 10_000, NOW, lt)).toBe("ką tik");
    expect(relativeTime(NOW - 5 * 60_000, NOW, lt)).toBe("prieš 5 min.");
    expect(relativeTime(NOW - 3 * 3_600_000, NOW, lt)).toBe("prieš 3 val.");
  });
  it("returns null without a timestamp", () => {
    expect(relativeTime(null, NOW, en)).toBeNull();
  });
});

describe("compactDuration", () => {
  it("is short and stable", () => {
    expect(compactDuration(NOW - 30_000, NOW)).toBe("<1 min");
    expect(compactDuration(NOW - 23 * 60_000, NOW)).toBe("23 min");
    expect(compactDuration(NOW - (2 * 60 + 5) * 60_000, NOW)).toBe("2 h 5 min");
    expect(compactDuration(NOW - 12 * 3_600_000, NOW)).toBe("12 h");
    expect(compactDuration(NOW - 3 * 86_400_000, NOW)).toBe("3 d");
    expect(compactDuration(NOW + 60_000, NOW)).toBe("<1 min");
  });
});

describe("numbers", () => {
  it("response time", () => {
    expect(formatResponseTime(182.4, "en")).toBe("182 ms");
    expect(formatResponseTime(1840, "en")).toBe("1.8 s");
    expect(formatResponseTime(1840, "lt")).toBe("1,8 s");
    expect(formatResponseTime(12_400, "en")).toBe("12 s");
    expect(formatResponseTime(null, "en")).toBeNull();
    expect(formatResponseTime(-1, "en")).toBeNull();
    // QA batch 8: never "0 ms" (0 is no reading; a fraction of a millisecond is under one).
    expect(formatResponseTime(0, "en")).toBeNull();
    expect(formatResponseTime(0.3, "en")).toBe("< 1 ms");
    expect(formatResponseTime(0.6, "en")).toBe("1 ms");
  });
  it("uptime never rounds up to 100", () => {
    expect(formatUptime(99.996, "en", "en")).toBe("99.99%");
    expect(formatUptime(100, "en", "en")).toBe("100%");
    expect(formatUptime(99.41, "en", "en")).toBe("99.41%");
    expect(formatUptime(99.5, "lt", "lt")).toBe("99,50 %");
    expect(formatUptime(120, "en", "en")).toBe("100%");
    expect(formatUptime(null)).toBeNull();
  });
  it("percent", () => {
    expect(formatPercent(93.6, "en", "en")).toBe("94%");
    expect(formatPercent(93.6, "lt", "lt")).toBe("94 %");
    expect(formatPercent(undefined)).toBeNull();
    // QA batch 8: a share that rounds to 0 but isn't says so; a real 0 stays.
    expect(formatPercent(0.3, "en", "en")).toBe("< 1%");
    // QA batch 9: "< 1 %" never wraps, its sign joined to its number too.
    expect(formatPercent(0.3, "lt", "lt")).toBe("<\u00a01\u00a0%");
    expect(formatPercent(0, "en", "en")).toBe("0%");
  });
  it("maps HA number formats", () => {
    expect(numberLocale({ language: "lt", number_format: "comma_decimal" })).toBe("en-US");
    expect(numberLocale({ language: "en", number_format: "decimal_comma" })).toBe("de-DE");
    expect(numberLocale({ language: "lt", number_format: "language" })).toBe("lt");
    expect(numberLocale({ language: "en", number_format: "system" })).toBeUndefined();
    expect(numberLocale(undefined)).toBe("en");
  });
  it("absolute time honours 24 h", () => {
    const s = absoluteTime(NOW, { language: "en", time_format: "24" });
    expect(s).toMatch(/\d{2}:\d{2}/);
    expect(s).not.toMatch(/PM|AM/);
  });
});

describe("prettyTarget", () => {
  it("shortens URLs", () => {
    expect(prettyTarget("https://maplestreet.example/")).toBe("maplestreet.example");
    expect(prettyTarget("https://api.example.net/v1/health")).toBe("api.example.net/v1/health");
    expect(prettyTarget("mail.example.net:587")).toBe("mail.example.net:587");
    expect(prettyTarget(null)).toBeNull();
    // Heartbeat ping paths are credentials: never shown.
    expect(prettyTarget("/p/40d8404a-aa63-4593", "heartbeat")).toBeNull();
    expect(prettyTarget("/p/40d8404a-aa63-4593")).toBeNull();
    expect(prettyTarget("https://ingest.watchfor.io/p/abc", "cron")).toBeNull();
  });
});

describe("longDate", () => {
  it("keeps the year for expiry dates", () => {
    expect(longDate("2027-07-12", "en")).toBe("Jul 12, 2027");
    expect(longDate("2027-07-12", "lt")).toMatch(/2027/);
    expect(longDate("not a date", "en")).toBe("not a date");
    expect(longDate("2027-07-12", "xx-invalid-@@")).toBe("2027-07-12");
  });
});

describe("checkTime", () => {
  const t = { runFor: (d: string) => `run ${d}` };
  it("words a browser or Playwright time as a run", () => {
    expect(checkTime({ type: "http", response_time_ms: 182 }, t)).toBe("182 ms");
    expect(checkTime({ type: "browser", response_time_ms: 19_000 }, t)).toMatch(/^run 19/);
    expect(checkTime({ type: "playwright", response_time_ms: null }, t)).toBeNull();
  });
});
