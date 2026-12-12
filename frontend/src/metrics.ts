/* Formats the latest-check headline numbers (from `watchfor/latest`) for the detail dialog. */

import type { LatestMetric } from "./data";
import { formatPercent, formatResponseTime, relativeTime } from "./format";
import type { Strings } from "./i18n";

export interface MetricView {
  key: string;
  label: string;
  value: string;
  tone: "success" | "warning" | "error" | "neutral";
}

/** True is bad for these (an open relay, being on a blocklist, a missed ping, landing in spam). */
const TRUE_IS_BAD = new Set(["open_relay", "safe_browsing", "missed", "in_spam"]);

function ms(v: number, lang: string): string {
  // NTP offsets and the like are fractions of a millisecond and may be negative.
  if (Math.abs(v) < 10 && !Number.isInteger(v)) return `${v.toFixed(2)} ms`;
  const s = formatResponseTime(Math.abs(v), lang) ?? `${Math.round(Math.abs(v))} ms`;
  return v < 0 ? `−${s}` : s;
}

function bytes(v: number): string {
  if (v < 1024) return `${Math.round(v)} B`;
  if (v < 1024 * 1024) return `${(v / 1024).toFixed(v < 10 * 1024 ? 1 : 0)} KB`;
  return `${(v / 1024 / 1024).toFixed(1)} MB`;
}

export function formatMetric(m: LatestMetric, t: Strings, now: number, lang: string, numLoc?: string): MetricView {
  const label = t.metric[m.key] ?? m.key;
  const v = m.value;
  let value = "";
  let tone: MetricView["tone"] = "neutral";
  if (m.unit === "bool" && typeof v === "boolean") {
    const words = t.metricBool[m.key] ?? [t.yes, t.no];
    value = v ? words[0] : words[1];
    tone = v === TRUE_IS_BAD.has(m.key) ? "error" : "success";
  } else if (Array.isArray(v)) {
    value = v.length ? v.join(", ") : t.metricNone;
    if (m.key === "missing_open" || m.key === "unexpected_open" || m.key === "listed_on" || m.key === "threat_types") tone = v.length ? "error" : "success";
  } else if (typeof v === "number") {
    switch (m.unit) {
      case "ms":
        value = ms(v, lang);
        break;
      case "%":
        value = formatPercent(v, numLoc, lang) ?? String(v);
        break;
      case "ratio":
        value = formatPercent(v * 100, numLoc, lang) ?? String(v);
        break;
      case "score":
        value = String(Math.round(v * 100));
        tone = v >= 0.9 ? "success" : v >= 0.5 ? "warning" : "error";
        break;
      case "d":
        value = v < 0 ? t.expiredAgo(-v) : t.daysLeft(v);
        tone = v <= 7 ? "error" : v <= 30 ? "warning" : "success";
        break;
      case "bytes":
        value = bytes(v);
        break;
      case "unitless":
        value = v.toFixed(v < 1 ? 3 : 2).replace(/\.?0+$/, "") || "0";
        break;
      default:
        value = typeof m.of === "number" ? t.metricOf(v, m.of) : String(v);
    }
  } else if (m.unit === "timestamp") {
    value = relativeTime(String(v), now, t) ?? String(v);
  } else {
    value = String(v);
  }
  return { key: m.key, label, value, tone };
}
