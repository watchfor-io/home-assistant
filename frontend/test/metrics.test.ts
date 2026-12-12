import { describe, expect, it } from "vitest";
import { strings } from "../src/i18n";
import { formatMetric } from "../src/metrics";

const en = strings("en");
const lt = strings("lt");
const now = Date.parse("2026-12-12T12:00:00Z");
const f = (m: Parameters<typeof formatMetric>[0], t = en) => formatMetric(m, t, now, t === en ? "en" : "lt", t === en ? "en" : "lt");

describe("latest-check numbers", () => {
  it("formats every unit", () => {
    expect(f({ key: "response_time", value: 182, unit: "ms" })).toMatchObject({ label: "Response time", value: "182 ms" });
    expect(f({ key: "offset", value: -0.123, unit: "ms" }).value).toBe("-0.12 ms");
    expect(f({ key: "offset", value: -1500, unit: "ms" }).value).toMatch(/^−1/);
    expect(f({ key: "packet_loss", value: 2, unit: "%" }).value).toBe("2%");
    expect(f({ key: "cache_hit_ratio", value: 0.87, unit: "ratio" }).value).toBe("87%");
    expect(f({ key: "performance", value: 0.91, unit: "score" })).toMatchObject({ value: "91", tone: "success" });
    expect(f({ key: "performance", value: 0.42, unit: "score" }).tone).toBe("error");
    expect(f({ key: "performance", value: 0.6, unit: "score" }).tone).toBe("warning");
    expect(f({ key: "ssl_certificate", value: 9, unit: "d" })).toMatchObject({ value: "9 days left", tone: "warning" });
    expect(f({ key: "ssl_certificate", value: 3, unit: "d" }).tone).toBe("error");
    expect(f({ key: "ssl_certificate", value: 60, unit: "d" }).tone).toBe("success");
    expect(f({ key: "domain_expiry", value: -2, unit: "d" }).value).toMatch(/2/);
    expect(f({ key: "size", value: 900, unit: "bytes" }).value).toBe("900 B");
    expect(f({ key: "size", value: 5000, unit: "bytes" }).value).toBe("4.9 KB");
    expect(f({ key: "size", value: 50_000, unit: "bytes" }).value).toBe("49 KB");
    expect(f({ key: "size", value: 5_000_000, unit: "bytes" }).value).toBe("4.8 MB");
    expect(f({ key: "cls", value: 0.04, unit: "unitless" }).value).toBe("0.04");
    expect(f({ key: "cls", value: 1.5, unit: "unitless" }).value).toBe("1.5");
    expect(f({ key: "cls", value: 0, unit: "unitless" }).value).toBe("0");
    // Web vitals: the acronym in the cell, the full translated name as its tooltip.
    expect(formatMetric({ key: "lcp", value: 1800, unit: "ms" }, strings("pl"), Date.now(), "pl", "pl")).toMatchObject({ label: "LCP", title: "Największe wyrenderowanie treści" });
    expect(f({ key: "inp", value: 120, unit: "ms" })).toMatchObject({ label: "INP", title: "Interaction to Next Paint" });
    expect(f({ key: "ttfb", value: 90, unit: "ms" }).title).toBeUndefined();
    // The user's number format: a decimal comma in German.
    expect(formatMetric({ key: "size", value: 5000, unit: "bytes" }, strings("de"), Date.now(), "de", "de").value).toBe("4,9 KB");
    expect(formatMetric({ key: "cls", value: 0.04, unit: "unitless" }, strings("de"), Date.now(), "de", "de").value).toBe("0,04");
    expect(formatMetric({ key: "offset", value: -0.123, unit: "ms" }, strings("de"), Date.now(), "de", "de").value).toBe("-0,12 ms");
    expect(f({ key: "players", value: 7, unit: "count", of: 20 }).value).toBe("7 of 20");
    expect(f({ key: "answers", value: 2, unit: "count" }).value).toBe("2");
    expect(f({ key: "last_ping", value: "2026-12-12T11:56:00Z", unit: "timestamp" }).value).toMatch(/4 min/);
    expect(f({ key: "last_ping", value: "not a time", unit: "timestamp" }).value).toBe("not a time");
    expect(f({ key: "rcode", value: "NOERROR", unit: "text" }).value).toBe("NOERROR");
    expect(f({ key: "nameservers", value: ["a", "b"], unit: "list" }).value).toBe("a, b");
  });
  it("says whether a yes is good or bad", () => {
    expect(f({ key: "tls", value: true, unit: "bool" })).toMatchObject({ value: "Yes", tone: "success" });
    expect(f({ key: "tls", value: false, unit: "bool" })).toMatchObject({ value: "No", tone: "error" });
    expect(f({ key: "open_relay", value: true, unit: "bool" })).toMatchObject({ value: "Open", tone: "error" });
    expect(f({ key: "open_relay", value: false, unit: "bool" })).toMatchObject({ value: "Closed", tone: "success" });
    expect(f({ key: "missing_open", value: [], unit: "list" })).toMatchObject({ value: "None", tone: "success" });
    expect(f({ key: "missing_open", value: ["443"], unit: "list" }).tone).toBe("error");
  });
  it("has a label for every key in both languages", () => {
    expect(Object.keys(lt.metric).sort()).toEqual(Object.keys(en.metric).sort());
    expect(Object.keys(lt.metricBool).sort()).toEqual(Object.keys(en.metricBool).sort());
    expect(f({ key: "something_new", value: 1, unit: "count" }).label).toBe("something_new");
    expect(f({ key: "tls", value: true, unit: "bool" }, lt).value).toBe("Taip");
  });
});
