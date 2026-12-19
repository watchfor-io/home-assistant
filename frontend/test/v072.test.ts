import { describe, expect, it } from "vitest";
import { goneStrings } from "../src/gone-i18n";
import { detailSummary, detailSummaryShort, watchDetails } from "../src/groups";
import { LANGS, strings } from "../src/i18n";
import { ignoreChoices, ignoreContext, lineKey } from "../src/ignore";
import { silencedButton } from "../src/silenced";
import { ERRORS_ICON, isSystemKind, SYSTEM_LANGS, systemStrings } from "../src/system-i18n";
import type { WfWatch, WfWatchItem } from "../src/types";

const now = Date.parse("2026-12-19T10:30:00Z");
const spike: WfWatchItem = {
  kind: "error_spike",
  name: "Tuya",
  state: "312 errors in the last hour",
  value: 312,
  detail: "Usually about 4 — check its logs, or choose Ignore if this is its new normal",
  icon: ERRORS_ICON,
  integration: "tuya",
  key: "tuya",
  since: "2026-12-19T08:00:00Z",
};
const app: WfWatchItem = {
  kind: "addon_stopped",
  name: "Grandma's location tracker",
  state: "Stopped with an error",
  detail: "It should start at boot — start it in Settings › Apps",
  icon: "mdi:puzzle-remove-outline",
  key: "local_grandma_tracker",
};
const system = (items: WfWatchItem[]): WfWatch => ({ id: "system_health", name: "System health", state: "failing", problems: items.length, items });

describe("0.7.2: System health's error spikes and stopped apps", () => {
  it("are rows of their own: state, what to do, the Ignore key", () => {
    const d = watchDetails(system([spike, { ...spike, name: "Integration setup", key: "setup", integration: null }, app]), now)!;
    expect(d.counts).toEqual({ error_spike: 2, addon_stopped: 1 });
    const [first, , third] = d.items;
    expect(first).toMatchObject({ kind: "error_spike", name: "Tuya", state: "312 errors in the last hour", note: "Usually about 4 — check its logs, or choose Ignore if this is its new normal", key: "tuya", num: 312, icon: ERRORS_ICON });
    expect(third).toMatchObject({ kind: "addon_stopped", state: "Stopped with an error", key: "local_grandma_tracker" });
    // Their own words, never "3 problems".
    expect(detailSummary(d, strings("en"))).toBe("2 error spikes · 1 app stopped");
    expect(detailSummaryShort(d, strings("en"), (n) => `${n} offline`)).toBe("2 error spikes · 1 app stopped");
    expect(detailSummary(d, strings("lt"))).toBe("2 klaidų šuoliai · 1 programėlė sustabdyta");
    expect(detailSummary(d, strings("de"))).toBe("2 Fehlerspitzen · 1 App gestoppt");
  });

  it("a key only on these rows; the line keeps its identity by it", () => {
    const d = watchDetails(system([{ ...spike, kind: "restarts", key: "x" }]), now)!;
    expect(d.items[0]!.key).toBeUndefined();
    expect(lineKey({ name: "Tuya", deviceId: null, entityId: null, entryId: null, key: "tuya" })).toBe("k:tuya");
    expect(lineKey({ name: "Tuya", deviceId: null, entityId: null, entryId: null })).toBe("n:Tuya");
  });

  it("Ignore: until it calms down or for good; an app until it runs again or for good (admins)", () => {
    const t = strings("en");
    const g = goneStrings("en");
    const d = watchDetails(system([spike, app]), now)!;
    const ctx = ignoreContext({ id: "system_health" }, true);
    const errors = ignoreChoices(d.items[0]!, ctx, t);
    expect(errors.map((c) => [c.id, c.label, c.changes])).toEqual([
      ["errors_calm", "Until it calms down", { snooze_error_log: "tuya" }],
      ["errors_good", g.ignoreForGood, { ignore_error_log: "tuya" }],
    ]);
    expect(errors[0]!.done).toBe("Tuya — ignored until it calms down");
    expect(errors[1]!.done).toBe("Tuya — not counted any more");
    const apps = ignoreChoices(d.items[1]!, ctx, t, g);
    expect(apps.map((c) => [c.id, c.label, c.sub, c.changes])).toEqual([
      ["addon_running", "Until it runs again", "Counts again once it's running", { snooze_addon: "local_grandma_tracker" }],
      ["addon_good", "For good", "Count it again from Ignored & paused", { ignore_addon: "local_grandma_tracker" }],
    ]);
    expect(apps[0]!.done).toBe("Grandma's location tracker — ignored until it runs again");
    // Not an admin, or no key (an older integration): no menu.
    expect(ignoreChoices(d.items[0]!, ignoreContext({ id: "system_health" }, false), t)).toEqual([]);
    expect(ignoreChoices({ ...d.items[0]!, key: null }, ctx, t)).toEqual([]);
    // In Lithuanian.
    expect(ignoreChoices(d.items[0]!, ctx, strings("lt"))[0]!.label).toBe("Kol nurims");
  });

  it("Ignored & paused: count again / stop ignoring", () => {
    expect(silencedButton("unignore_error_log")).toBe("countAgain");
    expect(silencedButton("unignore_addon")).toBe("countAgain");
    expect(silencedButton("unsnooze_error_log")).toBe("stopIgnoring");
    expect(silencedButton("unsnooze_addon")).toBe("stopIgnoring");
  });

  it("texts in every language, plural forms by the language's rules", () => {
    expect(Object.keys(SYSTEM_LANGS).sort()).toEqual([...LANGS].sort());
    for (const s of Object.values(SYSTEM_LANGS)) {
      for (const key of ["ignoreUntilCalm", "ignoreUntilCalmSub", "ignoreUntilRunning", "ignoreUntilRunningSub", "untilCalm", "untilRunning", "openApp"] as const) {
        expect(s[key].trim()).not.toBe("");
      }
      expect(s.ghostUntilCalm("X")).toContain("X");
      expect(s.ghostUntilRunning("X")).toContain("X");
      for (const n of [1, 2, 5, 22]) {
        expect(s.count("error_spike", n)).toContain(String(n));
        expect(s.count("addon_stopped", n)).toContain(String(n));
      }
    }
    const pl = systemStrings("pl");
    expect([1, 3, 5].map((n) => pl.count("addon_stopped", n))).toEqual(["1 aplikacja zatrzymana", "3 aplikacje zatrzymane", "5 aplikacji zatrzymanych"]);
    const lt = systemStrings("lt");
    expect([1, 3, 10, 21].map((n) => lt.count("error_spike", n))).toEqual(["1 klaidų šuolis", "3 klaidų šuoliai", "10 klaidų šuolių", "21 klaidų šuolis"]);
    expect(systemStrings("pt-BR").untilRunning).toBe("até voltar a funcionar");
    expect(systemStrings("pt-br").untilCalm).toBe("até acalmar");
    expect(systemStrings("de-CH").openApp).toBe("App öffnen");
    expect(systemStrings("xx").openApp).toBe("Open app");
    expect(systemStrings(undefined).openApp).toBe("Open app");
    expect(isSystemKind("error_spike")).toBe(true);
    expect(isSystemKind("restarts")).toBe(false);
    expect(isSystemKind(null)).toBe(false);
  });
});
