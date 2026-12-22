/*
 * 0.7.4: the note on adding the WatchFor dashboard goes wherever the card runs once a WatchFor dashboard is there.
 * 0.7.3 known: a tab that opened the dashboard before the note came never hid it, and the note came after setup with
 * a WatchFor dashboard already there. The answers below are Home Assistant's own shapes (persistent_notification/
 * subscribe: {type, notifications}; lovelace/dashboards/list: the dashboards' configs; lovelace/config: a dashboard's).
 */
import { afterEach, describe, expect, it, vi } from "vitest";
import type { HomeAssistant } from "../src/types";

afterEach(() => {
  vi.unstubAllGlobals();
  vi.resetModules();
  vi.useRealTimers();
});

type Update = { type: string; notifications: Record<string, unknown> };

const NOTE = {
  watchfor_add_dashboard: {
    notification_id: "watchfor_add_dashboard",
    title: "Add your WatchFor dashboard",
    message: "Open [Settings › Dashboards](/config/lovelace/dashboards), press **Add dashboard**, pick **WatchFor** and press **Create**.",
    created_at: "2026-12-21T10:00:00+00:00",
  },
};

/** A page's Home Assistant: its dashboards (url_path → config; null is the Overview), what it was asked. */
function page(dashboards: Record<string, unknown>, opts: { subscribe?: "fails" } = {}) {
  const asked: { type: string; url_path?: unknown }[] = [];
  let push: ((u: Update) => void) | undefined;
  const hass = {
    language: "en",
    locale: { language: "en" },
    states: {},
    entities: {},
    connection: {
      subscribeMessage: (cb: (u: Update) => void, msg: { type: string }) => {
        asked.push({ type: msg.type });
        if (opts.subscribe === "fails" || msg.type !== "persistent_notification/subscribe") return Promise.reject(new Error("unknown command"));
        push = cb;
        return Promise.resolve(() => undefined);
      },
    },
    callWS: (msg: { type: string; url_path?: string | null }) => {
      asked.push(msg);
      if (msg.type === "watchfor/dashboard_opened") return Promise.resolve({ dismissed: "add_dashboard" });
      if (msg.type === "lovelace/dashboards/list")
        return Promise.resolve(
          Object.keys(dashboards)
            .filter((k) => k !== "")
            .map((url_path, n) => ({ id: `d${n}`, url_path, title: url_path, mode: "storage", require_admin: false, show_in_sidebar: true })),
        );
      if (msg.type === "lovelace/config") {
        const key = msg.url_path ?? "";
        return key in dashboards ? Promise.resolve(dashboards[key]) : Promise.reject({ code: "config_not_found", message: "No config found." });
      }
      return Promise.resolve(undefined);
    },
  } as unknown as HomeAssistant;
  const send = async (u: Update) => {
    push?.(u);
    await new Promise((r) => setTimeout(r, 0));
  };
  const dismissed = () => asked.filter((m) => m.type === "watchfor/dashboard_opened").length;
  return { hass, asked, send, dismissed };
}

const WATCHFOR = { strategy: { type: "custom:watchfor" } };
const OTHER = { views: [{ title: "Home", cards: [] }] };

describe("0.7.4: the add-dashboard note", () => {
  it("a tab that opened the WatchFor dashboard before the note: the note goes when it comes", async () => {
    vi.stubGlobal("HTMLElement", class {});
    const { WatchforDashboardStrategy } = await import("../src/strategy");
    const p = page({ energy: OTHER });
    await WatchforDashboardStrategy.generate({ type: "custom:watchfor" }, p.hass);
    // 0.7.3: told once, before the note existed.
    expect(p.dismissed()).toBe(1);
    await p.send({ type: "current", notifications: {} });
    expect(p.dismissed()).toBe(1);
    // The note comes later (another organization set up): this tab hides it.
    await p.send({ type: "added", notifications: NOTE });
    expect(p.dismissed()).toBe(2);
    // Gone: nothing more to do.
    await p.send({ type: "removed", notifications: NOTE });
    expect(p.dismissed()).toBe(2);
    // Never a look through the dashboards: this page has one on screen.
    expect(p.asked.some((m) => m.type === "lovelace/dashboards/list")).toBe(false);
  });

  it("any page, a WatchFor dashboard in Settings › Dashboards: the note goes", async () => {
    const { watchDashboardNote } = await import("../src/dashboard-note");
    const p = page({ energy: OTHER, "dashboard-watchfor": WATCHFOR });
    watchDashboardNote(p.hass);
    await p.send({ type: "current", notifications: NOTE });
    expect(p.dismissed()).toBe(1);
    // Read only: the list, then each dashboard's config (the Overview first).
    expect(p.asked.map((m) => (m.type === "lovelace/config" ? `config:${m.url_path}` : m.type))).toEqual([
      "persistent_notification/subscribe",
      "lovelace/dashboards/list",
      "config:null",
      "config:energy",
      "config:dashboard-watchfor",
      "watchfor/dashboard_opened",
    ]);
  });

  it("the Overview taken over by the WatchFor strategy counts", async () => {
    const { watchDashboardNote } = await import("../src/dashboard-note");
    const p = page({ "": WATCHFOR });
    watchDashboardNote(p.hass);
    await p.send({ type: "current", notifications: NOTE });
    expect(p.dismissed()).toBe(1);
  });

  it("no WatchFor dashboard yet: the note stays (it says how to add one)", async () => {
    const { watchDashboardNote } = await import("../src/dashboard-note");
    const p = page({ energy: OTHER, map: { strategy: { type: "map" } } });
    watchDashboardNote(p.hass);
    await p.send({ type: "current", notifications: NOTE });
    expect(p.dismissed()).toBe(0);
    // Other notes never start a look.
    const looks = p.asked.filter((m) => m.type === "lovelace/dashboards/list").length;
    await p.send({ type: "added", notifications: { other: {} } });
    expect(p.asked.filter((m) => m.type === "lovelace/dashboards/list").length).toBe(looks);
  });

  it("subscribes once per page; a refused subscription or list changes nothing", async () => {
    const { watchDashboardNote, findWatchforDashboard } = await import("../src/dashboard-note");
    const p = page({}, { subscribe: "fails" });
    watchDashboardNote(p.hass);
    await new Promise((r) => setTimeout(r, 0));
    // Refused: the next caller (the strategy) may try again.
    watchDashboardNote(p.hass);
    await new Promise((r) => setTimeout(r, 0));
    expect(p.asked.filter((m) => m.type === "persistent_notification/subscribe")).toHaveLength(2);
    const broken = { callWS: () => Promise.reject(new Error("unauthorized")) } as unknown as HomeAssistant;
    expect(await findWatchforDashboard(broken)).toBe(false);
    const odd = { callWS: () => Promise.resolve({ not: "a list" }) } as unknown as HomeAssistant;
    expect(await findWatchforDashboard(odd)).toBe(false);
  });

  it("an older integration (no such command): the note stays, no error", async () => {
    const { watchDashboardNote } = await import("../src/dashboard-note");
    const p = page({ "dashboard-watchfor": WATCHFOR });
    const callWS = p.hass.callWS.bind(p.hass);
    (p.hass as { callWS: unknown }).callWS = (msg: { type: string }) =>
      msg.type === "watchfor/dashboard_opened" ? Promise.reject(new Error("unknown command")) : callWS(msg);
    watchDashboardNote(p.hass);
    await p.send({ type: "current", notifications: NOTE });
    // Asked again when the note is shown again.
    await p.send({ type: "updated", notifications: NOTE });
    expect(p.asked.filter((m) => m.type === "lovelace/dashboards/list")).toHaveLength(2);
  });

  it("starts on any page once Home Assistant's page has its connection (bounded)", async () => {
    vi.useFakeTimers();
    const { watchFromPage } = await import("../src/dashboard-note");
    const p = page({});
    let root: { hass?: HomeAssistant } | null = null;
    vi.stubGlobal("document", { querySelector: () => root });
    watchFromPage(3);
    expect(p.asked).toHaveLength(0);
    root = { hass: p.hass };
    vi.advanceTimersByTime(2000);
    expect(p.asked.map((m) => m.type)).toEqual(["persistent_notification/subscribe"]);
    // Never there: it stops trying.
    vi.resetModules();
    const again = await import("../src/dashboard-note");
    const looked: number[] = [];
    vi.stubGlobal("document", { querySelector: () => (looked.push(1), null) });
    again.watchFromPage(3);
    vi.advanceTimersByTime(10_000);
    expect(looked).toHaveLength(3);
  });

  it("knows a WatchFor dashboard's config, and nothing else", async () => {
    const { isWatchforDashboard } = await import("../src/dashboard-note");
    expect(isWatchforDashboard(WATCHFOR)).toBe(true);
    expect(isWatchforDashboard({ strategy: { type: "custom:watchfor", sections: ["home"] } })).toBe(true);
    for (const other of [null, "x", OTHER, { strategy: "custom:watchfor" }, { strategy: { type: "map" } }]) expect(isWatchforDashboard(other)).toBe(false);
  });
});
