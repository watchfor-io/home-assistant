// QA batch 10 (stage): "✓ 1 certificate · none expires within 30 days" while a second SSL monitor with no data was down
// with an open incident. The header counts it: "1 down" first, red, never the check mark; no data in grey words.
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import { certsHeader } from "../src/certs-header";
import { strings } from "../src/i18n";
import { baseFor } from "../src/overview";
import { statusWords } from "../src/status-words";
import type { StatusPayload, WfMonitor } from "../src/types";

const HERE = dirname(fileURLToPath(import.meta.url));
const real = JSON.parse(readFileSync(join(HERE, "../harness/fixtures/real/status.json"), "utf8")) as { result: StatusPayload };

/** The real payload, with the stage's case: a second SSL monitor, no expiry read, down with an open incident. */
function stage(extra: Partial<WfMonitor>[] = []): StatusPayload {
  const p = structuredClone(real.result);
  const e = p.entries[0]!;
  const ssl = e.monitors!.find((m) => m.type === "ssl")!;
  for (const [n, x] of extra.entries()) {
    e.monitors!.push({ ...structuredClone(ssl), id: `00000000-0000-4000-8000-0000000010${n}`, entity_id: `binary_sensor.extra_${n}_status`, ...x });
  }
  return p;
}

function header(p: StatusPayload, lang = "en") {
  const t = strings(lang);
  const b = baseFor(p, { tags: [] }, t, lang, lang)!;
  const down = (id: string | null) => b.items.some((i) => i.kind === "monitors" && i.id === id && i.status === "down");
  return certsHeader(b.expiries, b.unreported, down, b.expiryPending, t, statusWords(lang), lang);
}

const qa = {
  name: "qa071 cert",
  target: "qa071-cert.invalid",
  status: "down",
  ssl_days_left: null,
  open_incident: { id: 4343, url: null, title: "qa071 cert: Down", started_at: null, acknowledged: false, severity: "critical" },
} as Partial<WfMonitor>;

describe("Certificates & domains header (QA batch 10)", () => {
  it("the real payload alone: dated ones only, as before", () => {
    const p = stage();
    const h = header(p);
    expect(h.down).toBe(0);
    expect(h.text).not.toMatch(/down/);
  });

  it("a down SSL monitor with no data: '1 down' first, red, no check mark", () => {
    const h = header(stage([qa]));
    expect(h.down).toBe(1);
    expect(h.text).toMatch(/^1 down · /);
    expect(h.text).toMatch(/1 certificate · none expires within 30 days/);
    expect(h.tone).toBe("error");
    expect(h.ok).toBe(false);
  });

  it("in Lithuanian too", () => {
    const h = header(stage([qa]), "lt");
    expect(h.text).toMatch(/^1 neveikia · /);
    expect(h.ok).toBe(false);
  });

  it("no data and up: the grey words, no check mark, never red", () => {
    const h = header(stage([{ ...qa, status: "up", open_incident: null }]));
    expect(h.down).toBe(0);
    expect(h.noReport).toBe(1);
    expect(h.text).toMatch(/· no report yet: 1$/);
    expect(h.tone).toBe("neutral");
    expect(h.ok).toBe(false);
  });

  it("down and no data together: down first, then the rest, then the grey count", () => {
    const h = header(stage([qa, { ...qa, name: "second cert", target: "second.invalid", status: "up", open_incident: null }]));
    expect(h.text).toMatch(/^1 down · 1 certificate · none expires within 30 days · no report yet: 1$/);
  });

  it("a dated SSL monitor that is down counts too; an HTTP monitor's certificate (its site down) does not", () => {
    const p = stage([{ ...qa, name: "dated cert", target: "dated.invalid", ssl_days_left: 80 }]);
    expect(header(p).down).toBe(1);
    const q = structuredClone(real.result);
    const shop = q.entries[0]!.monitors!.find((m) => m.type === "http" && typeof m.ssl_days_left === "number")!;
    shop.status = "down";
    expect(header(q).down).toBe(0);
  });

  it("only no-data ones, none down: as before ('No report yet')", () => {
    const p = structuredClone(real.result);
    for (const m of p.entries[0]!.monitors!) m.ssl_days_left = null;
    const h = header(p);
    expect(h.text).toBe(statusWords("en").noReport);
    expect(h.ok).toBe(false);
  });
});
