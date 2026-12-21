// 0.7.3 (owner on real HA, a big dashboard): a server dialog said "Many charts were read in the last minute. Try again
// in 42 s." after one click. What a person opens now asks with the whole minute's budget (the integration keeps part of
// it from the card's bars); a short wait keeps the loading state, counts down and reads again by itself.
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { askWaiting, fetchHistory, fetchLatest, resetHistoryCache, resetLatestCache, waitOf } from "../src/data";
import { LANGS } from "../src/i18n";
import { serverStrings } from "../src/server-i18n";
import type { HomeAssistant, HistoryPayload } from "../src/types";

type Msg = Record<string, unknown>;
const hassOf = (answer: (msg: Msg) => unknown): { hass: HomeAssistant; sent: Msg[] } => {
  const sent: Msg[] = [];
  const hass = {
    callWS: (msg: Msg) => {
      sent.push(msg);
      return Promise.resolve(answer(msg));
    },
  } as unknown as HomeAssistant;
  return { hass, sent };
};
const limited = (retry = 3): Record<string, unknown> => ({ monitor_id: "m", range: "30d", error: "rate_limited", retry_after: retry });
const payload: HistoryPayload = { monitor_id: "m", range: "30d", points: [{ t: 1, avg_ms: 5 }] } as HistoryPayload;

describe("waitOf", () => {
  it("is the seconds of a short rate_limited, else null", () => {
    expect(waitOf({ error: "rate_limited", retry_after: 42 })).toBe(42);
    expect(waitOf({ error: "rate_limited", retry_after: 0 })).toBe(1);
    expect(waitOf({ error: "rate_limited", retry_after: 600 })).toBe(60);
    expect(waitOf({ error: "rate_limited" })).toBe(60);
    expect(waitOf({ error: "unavailable", retry_after: 5 })).toBeNull();
    expect(waitOf(null)).toBeNull();
    expect(waitOf(payload)).toBeNull();
  });
});

describe("askWaiting: a countdown, then the read by itself", () => {
  beforeEach(() => vi.useFakeTimers({ now: 1_000_000 }));
  afterEach(() => vi.useRealTimers());

  it("waits out retry_after and asks again", async () => {
    const answers: unknown[] = [limited(3), payload];
    const ask = vi.fn(() => Promise.resolve(answers.shift() as HistoryPayload));
    const waits: number[] = [];
    const done = askWaiting(ask, { alive: () => true, onWait: (until) => waits.push(until) });
    await vi.advanceTimersByTimeAsync(0);
    expect(ask).toHaveBeenCalledTimes(1);
    // The countdown's end: 3 s from now.
    expect(waits).toEqual([1_003_000]);
    await vi.advanceTimersByTimeAsync(2_900);
    expect(ask).toHaveBeenCalledTimes(1);
    await vi.advanceTimersByTimeAsync(200);
    expect(ask).toHaveBeenCalledTimes(2);
    expect(await done).toBe(payload);
  });

  it("stops when the dialog is closed (no read after it)", async () => {
    let open = true;
    const ask = vi.fn(() => Promise.resolve(limited(5) as unknown as HistoryPayload));
    const done = askWaiting(ask, { alive: () => open });
    await vi.advanceTimersByTimeAsync(1_000);
    open = false;
    await vi.advanceTimersByTimeAsync(10_000);
    expect(ask).toHaveBeenCalledTimes(1);
    expect((await done)?.error).toBe("rate_limited");
  });

  it("gives up after its tries: the last answer stands (a real error then)", async () => {
    const ask = vi.fn(() => Promise.resolve(limited(1) as unknown as HistoryPayload));
    const done = askWaiting(ask, { alive: () => true, tries: 2 });
    await vi.advanceTimersByTimeAsync(5_000);
    expect(ask).toHaveBeenCalledTimes(3);
    expect((await done)?.error).toBe("rate_limited");
  });

  it("never waits for a real error", async () => {
    const ask = vi.fn(() => Promise.resolve({ monitor_id: "m", error: "unavailable" } as unknown as HistoryPayload));
    const onWait = vi.fn();
    expect((await askWaiting(ask, { alive: () => true, onWait }))?.error).toBe("unavailable");
    expect(onWait).not.toHaveBeenCalled();
  });
});

describe("fetchHistory on demand", () => {
  beforeEach(() => resetHistoryCache());

  it("says it is a person's read, and a short wait comes back as it is", async () => {
    const { hass, sent } = hassOf(() => limited(7));
    const got = await fetchHistory(hass, "m", "e", "30d", Date.now(), { onDemand: true });
    expect(sent[0]).toMatchObject({ type: "watchfor/history", monitor_id: "m", range: "30d", on_demand: true, entry_id: "e" });
    expect(waitOf(got)).toBe(7);
  });

  it("a card's bars never send it, and still get nothing for a wait", async () => {
    const { hass, sent } = hassOf(() => limited(7));
    expect(await fetchHistory(hass, "m", undefined, "24h")).toBeNull();
    expect(sent[0]).not.toHaveProperty("on_demand");
  });

  it("a bar's spent share doesn't hold the dialog back: it asks on its own at once", async () => {
    const answers: unknown[] = [limited(40), payload];
    const { hass, sent } = hassOf(() => answers.shift());
    // The bar is being read when the dialog opens.
    const bar = fetchHistory(hass, "m", undefined, "30d");
    const dialog = fetchHistory(hass, "m", undefined, "30d", Date.now(), { onDemand: true });
    expect(await bar).toBeNull();
    expect(await dialog).toBe(payload);
    expect(sent.map((m) => m.on_demand ?? false)).toEqual([false, true]);
  });

  it("a bar's cached wait doesn't hold the dialog back either", async () => {
    const answers: unknown[] = [limited(40), payload];
    const { hass, sent } = hassOf(() => answers.shift());
    expect(await fetchHistory(hass, "m", undefined, "30d")).toBeNull();
    expect(await fetchHistory(hass, "m", undefined, "30d", Date.now(), { onDemand: true })).toBe(payload);
    expect(sent).toHaveLength(2);
  });
});

describe("fetchLatest", () => {
  beforeEach(() => resetLatestCache());

  it("a short wait comes back as it is and isn't kept", async () => {
    const answers: unknown[] = [{ monitor_id: "m", error: "rate_limited", retry_after: 4 }, { monitor_id: "m", metrics: [] }];
    const { hass, sent } = hassOf(() => answers.shift());
    expect(waitOf(await fetchLatest(hass, "m"))).toBe(4);
    expect((await fetchLatest(hass, "m"))?.metrics).toEqual([]);
    expect(sent).toHaveLength(2);
  });
});

describe("the wait's words", () => {
  it("say why in plain words, never that the person did too much", () => {
    for (const lang of LANGS) {
      const text = serverStrings(lang).rateLimited(42);
      expect(text, lang).toContain("42");
      expect(text, lang).toContain("WatchFor");
    }
    expect(serverStrings("en").rateLimited(42)).toBe("WatchFor is loading a lot at once. The charts follow in 42 s.");
    expect(serverStrings("en").rateLimited(42)).not.toMatch(/Try again|were read/);
  });
});
