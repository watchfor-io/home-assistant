/* Formats the latest-check headline numbers (from `watchfor/latest`) for the detail dialog. */

import type { LatestMetric } from "./data";
import { formatPercent, formatResponseTime, nf, relativeTime } from "./format";
import { nb } from "./nbsp";
import type { Strings } from "./i18n";

export interface MetricView {
  key: string;
  label: string;
  /** The full name when the label is an acronym (shown as a tooltip). */
  title?: string;
  value: string;
  tone: "success" | "warning" | "error" | "neutral";
}

// Web-vitals cells show the acronym every web developer knows; the full (translated) name is the tooltip.
const ACRONYMS: Record<string, string> = { lcp: "LCP", cls: "CLS", inp: "INP", tbt: "TBT" };
const FULL_NAMES: Record<string, string> = { inp: "Interaction to Next Paint" };

/** True is bad for these (an open relay, being on a blocklist, a missed ping, landing in spam). */
const TRUE_IS_BAD = new Set(["open_relay", "safe_browsing", "missed", "in_spam"]);

// Numbers in the user's number format ("4,2 KB" in German); English when none is known.
function fixed(v: number, min: number, max: number, numLoc: string | undefined): string {
  return nf(numLoc ?? "en", min, max, false).format(v);
}

function ms(v: number, lang: string, numLoc?: string): string {
  // NTP offsets and the like are fractions of a millisecond and may be negative.
  if (Math.abs(v) < 10 && !Number.isInteger(v)) return nb(fixed(v, 2, 2, numLoc), "ms");
  const s = formatResponseTime(Math.abs(v), lang) ?? nb(Math.round(Math.abs(v)), "ms");
  return v < 0 ? `−${s}` : s;
}

function bytes(v: number, numLoc?: string): string {
  if (v < 1024) return nb(Math.round(v), "B");
  if (v < 1024 * 1024) {
    const d = v < 10 * 1024 ? 1 : 0;
    return nb(fixed(v / 1024, d, d, numLoc), "KB");
  }
  return nb(fixed(v / 1024 / 1024, 1, 1, numLoc), "MB");
}

export function formatMetric(m: LatestMetric, t: Strings, now: number, lang: string, numLoc?: string): MetricView {
  const full = t.metric[m.key] ?? FULL_NAMES[m.key] ?? m.key;
  const acronym = Object.prototype.hasOwnProperty.call(ACRONYMS, m.key) ? ACRONYMS[m.key] : undefined;
  const label = acronym ?? full;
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
        value = ms(v, lang, numLoc);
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
        value = v <= 0 ? t.expiredAgo(-v) : t.daysLeft(v);
        tone = v <= 7 ? "error" : v <= 30 ? "warning" : "success";
        break;
      case "bytes":
        value = bytes(v, numLoc);
        break;
      case "unitless":
        value = fixed(v, 0, v < 1 ? 3 : 2, numLoc);
        break;
      default:
        value = typeof m.of === "number" ? t.metricOf(v, m.of) : String(v);
    }
  } else if (m.unit === "timestamp") {
    value = relativeTime(String(v), now, t) ?? String(v);
  } else {
    value = String(v);
  }
  return acronym ? { key: m.key, label, title: full, value, tone } : { key: m.key, label, value, tone };
}
