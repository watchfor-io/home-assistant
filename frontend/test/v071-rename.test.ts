// QA 0.7.1 (real HA): renaming a watch in the editor closed the editor a second after Save (Home Assistant regenerated
// the strategy dashboard on the entity registry change) and the tile kept the old name. The dashboard is regenerated
// only when its layout or language would change; a renamed watch shows its new name at once.
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { dashboardStale, generatedLayout } from "../src/dashboard";
import { RENAME_HOLD_MS, StatusSource } from "../src/data";
import type { HomeAssistant, StatusPayload } from "../src/types";

(globalThis as unknown as { document: unknown }).document ??= {
  visibilityState: "visible",
  addEventListener: () => undefined,
  removeEventListener: () => undefined,
};

type Entry = StatusPayload["entries"][number];
const entry = (extra: Partial<Entry> = {}): Entry => ({
  entry_id: "e",
  monitors: [{ id: "m", name: "Website", status: "up", type: "http" }],
  watches: [{ id: "watch_water", name: "Water leak", state: "ok" }],
  ...extra,
});
const payload = (...entries: Entry[]): StatusPayload => ({ entries });
const hass = (language = "en", entities: Record<string, unknown> = {}) => ({ language, locale: { language }, entities, states: {} }) as unknown as HomeAssistant;
const CFG = { type: "custom:watchfor" };

describe("dashboard regeneration (shouldRegenerate)", () => {
  // Each case starts from a dashboard generated with one watch and no servers.
  let reg: Record<string, unknown>;
  let first: StatusPayload;
  beforeEach(() => {
    reg = {};
    first = payload(entry());
    generatedLayout(CFG, first, "en");
  });
  const after = (p: StatusPayload | undefined, language = "en") => dashboardStale(CFG, hass("en", reg), hass(language, { ...reg }), p);
  /** A state change: the registry and the language as they were. */
  const stateChange = (p: StatusPayload | undefined, dialogOpen = false) => dashboardStale(CFG, hass("en", reg), hass("en", reg), p, dialogOpen);

  it("a state change, the status it was generated with: never", () => {
    expect(stateChange(first)).toBe(false);
  });
  it("a state change after a report that changes nothing in the layout: no", () => {
    expect(stateChange(payload(entry({ watches: [{ id: "watch_water", name: "Water leak", state: "failing" }] })))).toBe(false);
  });
  it("an entity renamed (the registry changed, the layout didn't): no, an open dialog stays", () => {
    expect(after(payload(entry({ watches: [{ id: "watch_water", name: "Water leak downstairs", state: "ok" }] })))).toBe(false);
    // Another integration's entity added or renamed in another tab: the same.
    expect(after(payload(entry()))).toBe(false);
  });
  it("the language changed: yes (the views' titles are in it), even without a registry change", () => {
    expect(dashboardStale(CFG, hass("en", reg), hass("lt", reg), payload(entry()))).toBe(true);
    expect(after(payload(entry()), "de")).toBe(true);
  });
  it("a section appears: the first server", () => {
    expect(after(payload(entry({ hosts: [{ id: "h", name: "NAS", status: "up" }] })))).toBe(true);
  });
  it("a section appears: certificates (and their view)", () => {
    expect(after(payload(entry({ monitors: [{ id: "c", name: "Cert", status: "up", type: "ssl", ssl_days_left: 9 }] })))).toBe(true);
  });
  it("a section goes: the last watch", () => {
    expect(after(payload(entry({ watches: [] })))).toBe(true);
  });
  it("a section goes: the last server", () => {
    generatedLayout(CFG, payload(entry({ hosts: [{ id: "h", name: "NAS", status: "up" }] })), "en");
    expect(after(payload(entry({ hosts: [] })))).toBe(true);
    expect(after(payload(entry({ hosts: [{ id: "h", name: "NAS renamed", status: "down" }] })))).toBe(false);
  });
  it("WatchFor removed (no entries left): yes", () => {
    expect(after(payload())).toBe(true);
  });
  it("no status yet (no card has read it): yes, as before", () => {
    expect(after(undefined)).toBe(true);
  });
  it("before WatchFor is set up: on every registry change", () => {
    generatedLayout(CFG, undefined, "en");
    expect(after(undefined)).toBe(true);
    expect(after(payload(entry()))).toBe(true);
    generatedLayout(CFG, payload(), "en");
    expect(after(payload())).toBe(true);
    expect(after(payload(entry()))).toBe(true);
  });
  it("once regenerated with the new layout, the next registry change with it is quiet again", () => {
    const withHost = payload(entry({ hosts: [{ id: "h", name: "NAS", status: "up" }] }));
    expect(after(withHost)).toBe(true);
    generatedLayout(CFG, withHost, "en");
    expect(after(withHost)).toBe(false);
  });
  it("review: the registry change first (nothing new yet), the report with the first server after: the next change rebuilds", () => {
    // The registry changed with the old report: the layout is the same.
    expect(after(first)).toBe(false);
    const withHost = payload(entry({ hosts: [{ id: "h", name: "NAS", status: "up" }] }));
    // The report lands; Home Assistant asks again at its next change (any state): a new layout.
    expect(stateChange(withHost)).toBe(true);
    generatedLayout(CFG, withHost, "en");
    expect(stateChange(withHost)).toBe(false);
  });
  it("review: the same with a WatchFor dialog open: it waits, asked again at each change, rebuilt once it is closed", () => {
    const withHost = payload(entry({ hosts: [{ id: "h", name: "NAS", status: "up" }] }));
    expect(stateChange(withHost, true)).toBe(false);
    expect(stateChange(withHost, true)).toBe(false);
    expect(stateChange(withHost, false)).toBe(true);
  });
  it("review: a registry change that changes the layout waits for an open dialog too (the first server added)", () => {
    const withHost = payload(entry({ hosts: [{ id: "h", name: "NAS", status: "up" }] }));
    expect(dashboardStale(CFG, hass("en", reg), hass("en", { ...reg }), withHost, true)).toBe(false);
    expect(stateChange(withHost, false)).toBe(true);
  });
  it("review: a report that removes a section, a dialog open: waits; closed: rebuilt", () => {
    const noWatches = payload(entry({ watches: [] }));
    expect(stateChange(noWatches, true)).toBe(false);
    expect(stateChange(noWatches)).toBe(true);
  });
  it("review: a new language never waits (the dialog's words would be in the old one)", () => {
    expect(dashboardStale(CFG, hass("en", reg), hass("lt", reg), first, true)).toBe(true);
  });
  it("review: before WatchFor is set up, a registry change never waits; a report with its first entries rebuilds", () => {
    generatedLayout(CFG, undefined, "en");
    expect(dashboardStale(CFG, hass("en", reg), hass("en", { ...reg }), undefined, true)).toBe(true);
    // No status yet, a state change: nothing to tell.
    expect(stateChange(undefined)).toBe(false);
    // Its status with no entries yet: the same layout (how to set it up).
    expect(stateChange(payload())).toBe(false);
    // Set up: the report with its entries.
    expect(stateChange(payload(entry()))).toBe(true);
  });
  it("each dashboard by its own options; a legacy { type, options } config reads as Home Assistant hands it to generate()", () => {
    const tagged = { type: "custom:watchfor", tags: ["a"] };
    generatedLayout(tagged, payload(entry()), "en");
    const legacy = { type: "custom:watchfor", options: { tags: ["a"] } };
    expect(dashboardStale(legacy, hass("en", reg), hass("en", { ...reg }), payload(entry()))).toBe(false);
    // A dashboard never generated here: as Home Assistant without the hook (regenerate).
    expect(dashboardStale({ type: "custom:watchfor", entry_id: "other" }, hass("en", reg), hass("en", { ...reg }), payload(entry()))).toBe(true);
  });
});

describe("a watch renamed in the panel (StatusSource.renameWatch)", () => {
  beforeEach(() => vi.useFakeTimers());
  afterEach(() => vi.useRealTimers());

  function source() {
    let push: ((p: StatusPayload) => void) | undefined;
    const h = {
      connection: {
        subscribeMessage: (cb: (p: StatusPayload) => void) => {
          push = cb;
          return Promise.resolve(() => undefined);
        },
      },
      callWS: () => Promise.resolve(payload(entry())),
      states: {},
    } as unknown as HomeAssistant;
    const src = new StatusSource(h);
    const names: string[] = [];
    src.add((s) => {
      const w = s.data?.entries[0]?.watches?.[0];
      if (w) names.push(w.name);
    });
    return { src, names, push: (p: StatusPayload) => push?.(p) };
  }
  const named = (name: string) => payload(entry({ watches: [{ id: "watch_water", name, state: "ok" }] }));
  const flush = async () => {
    for (let i = 0; i < 5; i++) await Promise.resolve();
  };

  it("shows the new name at once, keeps it over a report from before the reload, lets go once the report says it", async () => {
    const { src, names, push } = source();
    await flush();
    push(named("Water leak"));
    src.renameWatch("watch_water", "Water leak downstairs");
    expect(names.at(-1)).toBe("Water leak downstairs");
    push(named("Water leak"));
    expect(names.at(-1)).toBe("Water leak downstairs");
    push(named("Water leak downstairs"));
    expect(names.at(-1)).toBe("Water leak downstairs");
    // Renamed again in WatchFor or Home Assistant later: that name wins (nothing held any more).
    push(named("Leak"));
    expect(names.at(-1)).toBe("Leak");
  });
  it("Undo before the reload: the latest name is held, not the one in between", async () => {
    const { src, names, push } = source();
    await flush();
    push(named("Water leak"));
    src.renameWatch("watch_water", "Water leak downstairs");
    src.renameWatch("watch_water", "Water leak");
    expect(names.at(-1)).toBe("Water leak");
    push(named("Water leak downstairs"));
    expect(names.at(-1)).toBe("Water leak");
  });
  it("held at most RENAME_HOLD_MS (an integration that never reports it doesn't keep a name forever)", async () => {
    const { src, names, push } = source();
    await flush();
    push(named("Water leak"));
    src.renameWatch("watch_water", "Water leak downstairs");
    vi.advanceTimersByTime(RENAME_HOLD_MS + 1);
    push(named("Water leak"));
    expect(names.at(-1)).toBe("Water leak");
  });
  it("other watches and entries untouched", async () => {
    const { src, push } = source();
    await flush();
    const two = payload(entry({ watches: [{ id: "watch_water", name: "Water leak", state: "ok" }, { id: "watch_door", name: "Door", state: "ok" }] }), entry({ entry_id: "f", watches: [] }));
    push(two);
    const before = src.snapshot.data!;
    src.renameWatch("watch_water", "Leak");
    const after = src.snapshot.data!;
    expect(after.entries[0]!.watches!.map((w) => w.name)).toEqual(["Leak", "Door"]);
    expect(after.entries[1]).toBe(before.entries[1]);
    expect(after.entries[0]!.watches![1]).toBe(before.entries[0]!.watches![1]);
  });
});
