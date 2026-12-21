/*
 * 0.7.4 known items, as the card shows them. The payloads are what the integration sends
 * (test/fixtures/v074-known.json, written by tests/test_v074_known_card.py).
 */
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import { goneStrings } from "../src/gone-i18n";
import { LANGS, strings } from "../src/i18n";
import { collectItems, type FilterOptions, summarize } from "../src/model";
import { baseFor, itemIncidents } from "../src/overview";
import { watchStateWord } from "../src/pending";
import type { StatusPayload, WfWatch } from "../src/types";

const RAW = JSON.parse(readFileSync(fileURLToPath(new URL("./fixtures/v074-known.json", import.meta.url)), "utf8")) as Record<string, unknown>;
const FIXTURES = RAW as Record<string, Record<string, WfWatch>>;
const TWO_SERVERS = RAW.two_servers as StatusPayload;

const payloadOf = (watch: WfWatch): StatusPayload => ({ entries: [{ entry_id: "entry-1", watches: [watch] }] });

/** The status card's headline, its issue line and the row's word, as the card builds them. */
function card(watch: WfWatch, lang: string) {
  const t = strings(lang);
  const payload = payloadOf(watch);
  const opts: FilterOptions = { show: ["monitors", "hosts", "watches"], tags: [], monitorTypes: [], statusFilter: "all", language: lang };
  const items = collectItems(payload, opts);
  const [item] = items;
  if (!item || item.kind !== "watches") throw new Error("no watch");
  const summary = summarize(items, payload, { tagsOrTypesFiltered: false }, t, lang, lang);
  return { t, item, summary, row: watchStateWord(item.w, item.watchState, t, goneStrings(lang), item.severity) };
}

describe("0.7.4: the status card's headline says the row's word", () => {
  const { low, critical } = FIXTURES.device_health_battery!;

  it("a low battery (a warning): 'Device health: warning', never 'Device health failing'", () => {
    const { summary, row } = card(low!, "en");
    expect(summary.tone).toBe("warning");
    expect(row).toBe("Warning");
    expect(summary.headline).toBe("Device health: warning");
    expect(summary.headline).not.toMatch(/failing/i);
  });

  it.each(LANGS)("%s: the headline and the row say the same word for a warning", (lang) => {
    const { t, item, summary, row } = card(low!, lang);
    expect(row).toBe(t.severityWarning);
    expect(summary.headline).toBe(t.issueWarning(item.name));
    expect(summary.headline.toLocaleLowerCase(lang)).toContain(t.severityWarning.toLocaleLowerCase(lang));
    expect(summary.headline).not.toBe(t.issueFailing(item.name));
  });

  it.each(LANGS)("%s: a critical one is a problem, its issue line failing as its row", (lang) => {
    const { t, item, summary, row } = card(critical!, lang);
    expect(summary.tone).toBe("error");
    expect(row).toBe(t.watchState.failing);
    expect(summary.headline).toBe(t.problems(1));
    expect(summary.issues).toEqual([t.issueFailing(item.name)]);
  });
});

describe("0.7.4: two entries on different WatchFor servers, the same incident number", () => {
  const t = strings("en");
  const b = baseFor(TWO_SERVERS, { tags: [] }, t, "en", "en")!;
  const apis = b.items.filter((i) => i.kind === "monitors" && i.id === "mon_api");

  it("both incidents are listed, each its own row (its entry and its number)", () => {
    expect(TWO_SERVERS.entries!.map((e) => e.incidents!.map((x) => x.id))).toEqual([[101], [101]]);
    expect(b.incidents.map((r) => r.key).sort()).toEqual(["entry-cloud|101", "entry-self|101"]);
  });

  it("each row's chip shows its own entry's incident, never the other server's", () => {
    expect(apis.map((i) => i.entryId).sort()).toEqual(["entry-cloud", "entry-self"]);
    for (const i of apis) {
      const inc = itemIncidents(b, i)!;
      const row = b.incidents.find((r) => r.key === inc.show)!;
      // The row Open incidents marks with data-inc=row.key (panel-card.ts) is this entry's.
      expect(row.entryId).toBe(i.entryId);
      expect(row.url).toContain(i.entryId === "entry-self" ? "watchfor.example.net" : "watchfor.io");
    }
    expect(new Set(apis.map((i) => itemIncidents(b, i)!.show)).size).toBe(2);
  });
});
