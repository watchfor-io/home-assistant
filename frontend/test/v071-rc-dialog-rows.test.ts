/**
 * QA 0.7.1 (rc), the watch's dialog, rendered (its "What's wrong" block, `_watchItems`), as text:
 *
 * - P2-A: a Backups or Zigbee coordinator row printed its state code ("not_set_up", "too_old", "offline",
 *   "no_entity"), untranslated in every language. Every code of both, in every language: no row shows a code, each
 *   says its words.
 * - P3: a binary low battery's row said nothing (a numeric one says "12 %"): "Low", in every language.
 * - P3: Backups' row kept the integration's English name ("Backups" in Lithuanian): the watch's name, as its tile.
 *
 * The rows come from harness/real-shapes.js (the payloads the integration sends). No DOM here (vitest runs in node):
 * Lit's template is flattened to what shows (attribute and property bindings are not text).
 */
import { afterAll, beforeAll, describe, expect, it, vi } from "vitest";
import { batteryStrings } from "../src/batteries";
import { clockTime, relativeTime } from "../src/format";
import { strings } from "../src/i18n";
import { upperFirst } from "../src/item-phrase";
import type { Item } from "../src/model";
import { baseFor } from "../src/overview";
import type { StatusPayload, WfMonitor, WfWatch } from "../src/types";
import { watchDisplayName } from "../src/watch-names";

const NOW = Date.parse("2026-12-19T15:30:00Z");
const LANGS = ["en", "lt", "de", "nl", "fr", "pl", "es", "pt", "pt-BR"] as const;
const SNAKE = /\b[a-z]+_[a-z_]+\b/;
/** The rows are read as text (a no-break space as a space): so are the words they should say. */
const plain = (v: string) => v.replace(/[\u00a0\u202f]/g, " ");

type Shapes = {
  BACKUP_CODES: string[];
  ZIGBEE_CODES: string[];
  realBackupWatch: (code: string, lang: string, now: number) => Partial<WfWatch>;
  realZigbeeWatch: (code: string, lang: string, now: number) => Partial<WfWatch>;
};
type Detail = { hass: unknown; _item: Item | null; _watchItems: (w: WfWatch, now: number, lang: string) => unknown };
let shapes: Shapes;
let Detail: new () => Detail;
const REAL_SHAPES = "../harness/real-shapes.js";

beforeAll(async () => {
  vi.useFakeTimers();
  vi.setSystemTime(NOW);
  shapes = (await import(REAL_SHAPES)) as Shapes;
  Detail = (await import("../src/detail")).WatchforDetail as unknown as new () => Detail;
});
afterAll(() => {
  vi.useRealTimers();
});

/** What a Lit template shows, as HTML text: a value inside a tag (an attribute, a property, a listener) shows nothing. */
function flat(v: unknown, out: string[] = []): string[] {
  if (v === null || v === undefined || typeof v === "symbol" || typeof v === "boolean" || typeof v === "function") return out;
  if (Array.isArray(v)) {
    for (const x of v) flat(x, out);
    return out;
  }
  if (typeof v === "object") {
    const t = v as { strings?: readonly string[]; values?: unknown[]; _$litType$?: unknown };
    if (t._$litType$ !== undefined && t.strings && t.values) {
      t.strings.forEach((s, n) => {
        out.push(s);
        if (n >= t.values!.length) return;
        const sofar = out.join("");
        const inTag = sofar.lastIndexOf("<") > sofar.lastIndexOf(">");
        if (!inTag) flat(t.values![n], out);
      });
    }
    return out;
  }
  out.push(String(v).replace(/</g, "&lt;"));
  return out;
}

const text = (html: string) => html.replace(/<[^>]*>/g, " ").replace(/&lt;/g, "<").replace(/[\s  ]+/g, " ").trim();
const part = (li: string, cls: string) => {
  const m = li.match(new RegExp(`<(?:span|button) class="${cls}"[^>]*>([\\s\\S]*?)</(?:span|button)>`));
  return m ? text(m[1]!) : null;
};

/** The block's heading and its rows: name ("n") and what it says ("s"). */
function render(w: WfWatch, lang: string): { h3: string; rows: { cls: string; n: string | null; s: string | null; all: string }[] } {
  const payload: StatusPayload = {
    entries: [{ entry_id: "e1", updated_at: new Date(NOW).toISOString(), home: { state: "active", monitor_id: "home" }, monitors: [{ id: "home", name: "Maple Street", type: "home", status: "up" } as WfMonitor], hosts: [], watches: [w], incidents: [] }],
  };
  const b = baseFor(payload, { tags: [] }, strings(lang), lang, lang)!;
  const item = b.items.find((x) => x.kind === "watches" && x.w.id === w.id)!;
  const el = new Detail();
  el.hass = { language: lang, locale: { language: lang, time_format: "24", number_format: "language" }, user: { is_admin: true }, states: {}, config: { time_zone: "UTC" } };
  el._item = item;
  const html = flat(el._watchItems(w, NOW, lang)).join("");
  const rows = [...html.matchAll(/<li\b([^>]*)>([\s\S]*?)<\/li>/g)].map((m) => ({ cls: /class="([^"]*)"/.exec(m[1]!)?.[1] ?? "", n: part(m[2]!, "n"), s: part(m[2]!, "s"), all: text(m[2]!) }));
  return { h3: text(/<h3>([\s\S]*?)<\/h3>/.exec(html)?.[1] ?? ""), rows };
}

const backups = (code: string, lang: string): WfWatch => ({ id: "backups", name: "Backups", kind: "preset", ...shapes.realBackupWatch(code, lang, NOW) }) as WfWatch;
const zigbee = (code: string, lang: string): WfWatch => ({ id: "zigbee", name: "Zigbee coordinator", kind: "preset", ...shapes.realZigbeeWatch(code, lang, NOW) }) as WfWatch;
const time = (lang: string, ms: number) => clockTime(ms, { language: lang, time_format: "24" } as never, NOW);

describe("P2-A: a Backups or Zigbee coordinator row never shows its state code, in any language", () => {
  for (const lang of LANGS) {
    it(`${lang}: Backups × 4 codes`, () => {
      const t = strings(lang);
      for (const code of shapes.BACKUP_CODES) {
        const w = backups(code, lang);
        const { h3, rows } = render(w, lang);
        expect(rows.length, code).toBe(1);
        const r = rows[0]!;
        // Never the code, nor any snake_case word; the heading neither.
        for (const s of [r.all, h3]) expect(s, `${lang}/${code}`).not.toMatch(SNAKE);
        expect((r.s ?? "").toLowerCase(), code).not.toBe(code);
        // Its words, as the heading's, at the start of the line.
        const since = Date.parse(String((w.items?.[0] as { since?: string }).since ?? ""));
        const words = { not_set_up: t.backupNotSetUp, never: t.backupNever, failed: t.backupFailed, too_old: t.lastBackup(relativeTime(since, NOW, t) ?? "") }[code]!;
        expect(r.s, `${lang}/${code}`).toBe(plain(upperFirst(words, lang)));
        expect(h3, `${lang}/${code}`).toContain(plain(words));
        // P3: under the watch's name in the card's language, as its tile.
        expect(r.n, `${lang}/${code}`).toBe(watchDisplayName(w, lang));
      }
    });

    it(`${lang}: Zigbee coordinator × 6 codes`, () => {
      const t = strings(lang);
      const said: Record<string, (n: string) => string> = {
        offline: t.coordinatorOffline,
        unavailable: t.coordinatorUnavailable,
        mqtt_not_loaded: t.coordinatorMqttNotLoaded,
        no_entity: t.coordinatorNoEntity,
        not_loaded: t.coordinatorNotLoaded,
        repair: t.coordinatorRepair,
      };
      for (const code of shapes.ZIGBEE_CODES) {
        const w = zigbee(code, lang);
        const row = w.items![0]! as { name: string; since?: string };
        const { h3, rows } = render(w, lang);
        expect(rows.length, code).toBe(1);
        const r = rows[0]!;
        for (const s of [r.all, h3]) expect(s, `${lang}/${code}`).not.toMatch(SNAKE);
        expect((r.s ?? "").toLowerCase(), code).not.toBe(code);
        // Its words less its name (beside them), then since when where the row has a time (every code but repair).
        const full = said[code]!(row.name);
        const bare = plain(upperFirst(full.slice(row.name.length).replace(/^\s*:\s*|^\s+/, ""), lang));
        expect(r.n, code).toBe(row.name);
        expect(r.s!.startsWith(bare), `${lang}/${code}: '${r.s}' starts with '${bare}'`).toBe(true);
        if (row.since) expect(r.s!.endsWith(time(lang, Date.parse(row.since))!.replace(/[  ]/g, " ")), `${lang}/${code}: '${r.s}'`).toBe(true);
        else expect(r.s).toBe(bare);
        expect(h3, `${lang}/${code}`).toContain(plain(full));
      }
    });
  }
});

describe("P3: a binary low battery says 'Low', in every language", () => {
  for (const lang of LANGS) {
    it(lang, () => {
      // watches.py: a binary battery sensor on: kind battery, state "low", no level.
      const w = {
        id: "device_health",
        name: "Device health",
        kind: "preset",
        state: "failing",
        severity: "warning",
        reason: "Hall door: battery low",
        problems: 2,
        items: [
          { kind: "battery", ok: false, name: "Hall door", state: "low", since: new Date(NOW - 30 * 60_000).toISOString(), entity_id: "binary_sensor.hall_door_battery_low" },
          { kind: "battery", ok: false, name: "Kitchen motion", value: 12, unit: "%", since: new Date(NOW - 30 * 60_000).toISOString(), entity_id: "sensor.kitchen_motion_battery", threshold: 20 },
        ],
      } as unknown as WfWatch;
      const { rows } = render(w, lang);
      const binary = rows.find((r) => r.n === "Hall door");
      const numeric = rows.find((r) => r.n === "Kitchen motion");
      expect(binary?.s).toBe(plain(batteryStrings(lang).binaryLow));
      // A numeric one as before: its level.
      expect(numeric?.s).toBe("12 %");
    });
  }
});

describe("P3: Backups' row under its watch's name (EN/LT/DE); any other name as it is", () => {
  for (const [lang, name] of [
    ["en", "Backups"],
    ["lt", "Atsarginės kopijos"],
    ["de", watchDisplayName({ id: "backups", name: "Backups", kind: "preset" }, "de")],
  ] as const) {
    it(`${lang}: '${name}'`, () => {
      // Lithuanian has its own word; German says "Backups" too.
      if (lang === "lt") expect(name).not.toBe("Backups");
      const { rows } = render(backups("failed", lang), lang);
      expect(rows[0]!.n).toBe(name);
    });
  }
  it("a coordinator's own name stays as written ('Zigbee2MQTT Bridge', 'ZHA')", () => {
    expect(render(zigbee("offline", "lt"), "lt").rows[0]!.n).toBe("Zigbee2MQTT Bridge");
    expect(render(zigbee("repair", "lt"), "lt").rows[0]!.n).toBe("ZHA");
  });
});
