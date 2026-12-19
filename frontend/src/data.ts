/*
 * Shared data sources. One websocket subscription per HA connection, however many cards are on screen.
 * - Subscription first (`watchfor/subscribe_status`), no polling while it works.
 * - Fallback: `watchfor/status` every 30 s, only while at least one card is attached and the page is visible.
 * - Last card detached → unsubscribe after a short grace period (HA re-attaches cards on view changes).
 */

import type { HassConnection, HistoryPayload, HistoryRange, HomeAssistant, StatusPayload } from "./types";

export type SourceStatus = "loading" | "ready" | "not_set_up" | "error";

export interface SourceSnapshot {
  status: SourceStatus;
  data?: StatusPayload | undefined;
  error?: string | undefined;
  mode?: "subscribe" | "poll" | undefined;
  receivedAt: number;
}

export type SnapshotListener = (s: SourceSnapshot) => void;

export const POLL_INTERVAL_MS = 30_000;
export const RELEASE_GRACE_MS = 10_000;
/** A watch renamed in the panel keeps its new name this long at most while the integration reloads (QA 0.7.1). */
export const RENAME_HOLD_MS = 30_000;

interface WsError {
  code?: string | number;
  message?: string;
}

function errorCode(err: unknown): string {
  if (err && typeof err === "object" && "code" in err) return String((err as WsError).code);
  return "";
}
export function errorMessage(err: unknown): string {
  if (err && typeof err === "object" && "message" in err && (err as WsError).message) return String((err as WsError).message);
  if (err instanceof Error) return err.message;
  return typeof err === "string" ? err : "unknown error";
}
function isUnknownCommand(err: unknown): boolean {
  const c = errorCode(err);
  return c === "unknown_command" || c === "not_found" || c === "not_loaded";
}

function hasEntries(p: StatusPayload | undefined): boolean {
  return !!p && Array.isArray(p.entries) && p.entries.length > 0;
}

export class StatusSource {
  snapshot: SourceSnapshot = { status: "loading", receivedAt: 0 };
  private listeners = new Set<SnapshotListener>();
  private unsub: (() => unknown) | undefined;
  private pollTimer: ReturnType<typeof setTimeout> | undefined;
  private releaseTimer: ReturnType<typeof setTimeout> | undefined;
  private running = false;
  private generation = 0;
  private hass: HomeAssistant;
  private readonly onVisibility = () => this.visibilityChanged();
  private readonly onReady = () => this.reconnected();
  private polls = 0;
  /** Watches renamed in the panel: their new name until the integration's own report says it. */
  private renamed = new Map<string, { name: string; until: number }>();

  constructor(hass: HomeAssistant) {
    this.hass = hass;
  }

  setHass(hass: HomeAssistant): void {
    this.hass = hass;
  }

  get listenerCount(): number {
    return this.listeners.size;
  }

  get isRunning(): boolean {
    return this.running;
  }

  add(listener: SnapshotListener): () => void {
    this.listeners.add(listener);
    if (this.releaseTimer !== undefined) {
      clearTimeout(this.releaseTimer);
      this.releaseTimer = undefined;
    }
    if (!this.running) this.start();
    listener(this.snapshot);
    return () => this.remove(listener);
  }

  private remove(listener: SnapshotListener): void {
    this.listeners.delete(listener);
    if (this.listeners.size === 0 && this.releaseTimer === undefined) {
      this.releaseTimer = setTimeout(() => {
        this.releaseTimer = undefined;
        if (this.listeners.size === 0) this.stop();
      }, RELEASE_GRACE_MS);
    }
  }

  /**
   * QA 0.7.1: a watch renamed in the editor shows its new name everywhere at once. The integration reloads to apply
   * it and reports the new name a moment later; until then (at most RENAME_HOLD_MS) its older reports keep the new one.
   */
  renameWatch(watchId: string, name: string): void {
    this.renamed.set(watchId, { name, until: Date.now() + RENAME_HOLD_MS });
    if (this.snapshot.data) this.set({ data: this.withRenames(this.snapshot.data) });
  }

  private withRenames(payload: StatusPayload): StatusPayload {
    const now = Date.now();
    for (const [id, r] of this.renamed) if (r.until < now) this.renamed.delete(id);
    if (!this.renamed.size) return payload;
    const entries = payload.entries.map((e) => {
      if (!e.watches?.some((w) => this.renamed.has(String(w.id)))) return e;
      const watches = e.watches.map((w) => {
        const r = this.renamed.get(String(w.id));
        if (!r) return w;
        // The integration says it now: nothing more to hold.
        if (w.name === r.name) this.renamed.delete(String(w.id));
        return w.name === r.name ? w : { ...w, name: r.name };
      });
      return { ...e, watches };
    });
    return { ...payload, entries };
  }

  /** Force a fresh one-shot read (used by the error state "retry"). */
  refresh(): void {
    if (this.snapshot.mode === "poll" || this.snapshot.status === "error") void this.pollOnce();
  }

  private set(next: Partial<SourceSnapshot>): void {
    this.snapshot = { ...this.snapshot, ...next };
    for (const l of [...this.listeners]) {
      try {
        l(this.snapshot);
      } catch (err) {
        // A broken card must not stop updates for the others.
        console.error("[watchfor-card] listener failed", err);
      }
    }
  }

  private accept(payload: StatusPayload | undefined, mode: "subscribe" | "poll"): void {
    this.set({
      status: hasEntries(payload) ? "ready" : "not_set_up",
      data: payload && Array.isArray(payload.entries) ? this.withRenames(payload) : { entries: [] },
      error: undefined,
      mode,
      receivedAt: Date.now(),
    });
  }

  private start(): void {
    if (!this.running) this.hass.connection.addEventListener?.("ready", this.onReady);
    this.running = true;
    const gen = ++this.generation;
    let subscribe: Promise<() => unknown>;
    try {
      subscribe = this.hass.connection.subscribeMessage<StatusPayload>(
        (msg) => {
          if (gen === this.generation) this.accept(msg, "subscribe");
        },
        { type: "watchfor/subscribe_status" },
      );
    } catch (err) {
      subscribe = Promise.reject(err);
    }
    subscribe.then(
      (unsub) => {
        if (gen !== this.generation || !this.running) {
          void Promise.resolve(unsub()).catch(() => undefined);
          return;
        }
        this.unsub = unsub;
        if (this.snapshot.mode !== "subscribe") this.snapshot = { ...this.snapshot, mode: "subscribe" };
      },
      (err: unknown) => {
        if (gen !== this.generation || !this.running) return;
        // Older/newer integration without the subscription: fall back to polling.
        this.snapshot = { ...this.snapshot, mode: "poll" };
        if (!isUnknownCommand(err)) console.warn("[watchfor-card] subscribe failed, polling instead:", errorMessage(err));
        document.addEventListener("visibilitychange", this.onVisibility);
        void this.pollOnce();
      },
    );
  }

  /**
   * After a reconnect (e.g. Home Assistant restarted) the library re-sends our subscription, but if the integration
   * was still loading that resubscribe fails silently. Start over: new subscription, or polling until it loads.
   */
  private reconnected(): void {
    if (!this.running) return;
    this.teardown();
    this.start();
  }

  private teardown(): void {
    this.generation++;
    if (this.unsub) {
      const u = this.unsub;
      this.unsub = undefined;
      void Promise.resolve()
        .then(() => u())
        .catch(() => undefined);
    }
    if (this.pollTimer !== undefined) clearTimeout(this.pollTimer);
    this.pollTimer = undefined;
    document.removeEventListener("visibilitychange", this.onVisibility);
  }

  private stop(): void {
    this.hass.connection.removeEventListener?.("ready", this.onReady);
    this.running = false;
    this.generation++;
    if (this.unsub) {
      const u = this.unsub;
      this.unsub = undefined;
      void Promise.resolve()
        .then(() => u())
        .catch(() => undefined);
    }
    if (this.pollTimer !== undefined) clearTimeout(this.pollTimer);
    this.pollTimer = undefined;
    document.removeEventListener("visibilitychange", this.onVisibility);
    // Keep the last data so a re-attached card renders instantly; mark the mode as unknown.
    this.snapshot = { ...this.snapshot, mode: undefined };
  }

  private visibilityChanged(): void {
    if (!this.running || this.snapshot.mode !== "poll") return;
    if (document.visibilityState === "hidden") {
      if (this.pollTimer !== undefined) clearTimeout(this.pollTimer);
      this.pollTimer = undefined;
    } else if (this.pollTimer === undefined) {
      void this.pollOnce();
    }
  }

  private schedulePoll(): void {
    if (this.pollTimer !== undefined) clearTimeout(this.pollTimer);
    this.pollTimer = undefined;
    if (!this.running || this.snapshot.mode !== "poll") return;
    if (typeof document !== "undefined" && document.visibilityState === "hidden") return;
    this.pollTimer = setTimeout(() => {
      this.pollTimer = undefined;
      void this.pollOnce();
    }, POLL_INTERVAL_MS);
  }

  private async pollOnce(): Promise<void> {
    const gen = this.generation;
    try {
      const payload = await this.hass.callWS<StatusPayload>({ type: "watchfor/status" });
      if (gen !== this.generation) return;
      this.accept(payload, "poll");
      // Polling is a fallback: every few rounds try to get the push subscription back (integration finished loading).
      if (++this.polls % 4 === 0) {
        this.teardown();
        this.start();
        return;
      }
    } catch (err) {
      if (gen !== this.generation) return;
      if (isUnknownCommand(err)) this.set({ status: "not_set_up", data: { entries: [] }, mode: "poll", error: undefined });
      else this.set({ status: this.snapshot.data ? this.snapshot.status : "error", error: errorMessage(err), mode: "poll" });
    } finally {
      if (gen === this.generation) this.schedulePoll();
    }
  }
}

const sources = new WeakMap<HassConnection, StatusSource>();

export function statusSource(hass: HomeAssistant): StatusSource {
  let src = sources.get(hass.connection);
  if (!src) {
    src = new StatusSource(hass);
    sources.set(hass.connection, src);
  } else {
    src.setHass(hass);
  }
  return src;
}

/* ------------------------------------------------------------------ */
/* History (sparklines / uptime bars): on demand, cached, de-duplicated, bounded, rate-limit aware. */

export const HISTORY_TTL_MS = 5 * 60_000;
const HISTORY_MAX_ENTRIES = 160;

interface HistoryCacheEntry {
  /** When this entry stops being fresh (ms epoch). */
  until: number;
  value?: HistoryPayload | null;
  pending?: Promise<HistoryPayload | null>;
}

const historyCache = new Map<string, HistoryCacheEntry>();
let historyUnsupported = false;

export function historySupported(): boolean {
  return !historyUnsupported;
}

/** For tests. */
export function resetHistoryCache(): void {
  historyCache.clear();
  historyUnsupported = false;
}

function historyKey(monitorId: string, range: HistoryRange): string {
  return `${monitorId}|${range}`;
}

export function cachedHistory(monitorId: string, range: HistoryRange = "24h"): HistoryPayload | null | undefined {
  return historyCache.get(historyKey(monitorId, range))?.value;
}

/** Milliseconds until a cached answer should be refreshed (0 = now). */
export function historyRefreshIn(monitorId: string, range: HistoryRange = "24h", now = Date.now()): number {
  const hit = historyCache.get(historyKey(monitorId, range));
  return hit ? Math.max(0, hit.until - now) : 0;
}

export function fetchHistory(
  hass: HomeAssistant,
  monitorId: string,
  entryId?: string,
  range: HistoryRange = "24h",
  now = Date.now(),
): Promise<HistoryPayload | null> {
  if (historyUnsupported) return Promise.resolve(null);
  const key = historyKey(monitorId, range);
  const hit = historyCache.get(key);
  if (hit?.pending) return hit.pending;
  if (hit && hit.value !== undefined && now < hit.until) return Promise.resolve(hit.value);
  const msg: Record<string, unknown> = { type: "watchfor/history", monitor_id: monitorId, range };
  if (entryId) msg.entry_id = entryId;
  const keep = hit?.value;
  const pending = hass.callWS<HistoryPayload>(msg).then(
    (value) => {
      if (value && value.error) {
        // Rate limited (or the API failed): keep what we had, try again later.
        const retry = value.error === "rate_limited" && typeof value.retry_after === "number" ? value.retry_after * 1000 : 60_000;
        historyCache.set(key, { until: Date.now() + Math.max(5_000, retry), value: keep ?? null });
        return keep ?? null;
      }
      historyCache.set(key, { until: Date.now() + HISTORY_TTL_MS, value: value ?? null });
      return value ?? null;
    },
    (err: unknown) => {
      if (errorCode(err) === "unknown_command") historyUnsupported = true;
      historyCache.set(key, { until: Date.now() + HISTORY_TTL_MS, value: keep ?? null });
      return keep ?? null;
    },
  );
  // Keep the cache bounded: re-insert as newest, drop the oldest (Map keeps insertion order).
  historyCache.delete(key);
  historyCache.set(key, { until: hit?.until ?? 0, value: keep, pending });
  while (historyCache.size > HISTORY_MAX_ENTRIES) {
    const oldest = historyCache.keys().next().value;
    if (oldest === undefined) break;
    historyCache.delete(oldest);
  }
  return pending;
}

/* ------------------------------------------------------------------ */
/* Latest-check headline numbers (detail dialog): on demand, one per monitor at a time, 60 s fresh. */

export interface LatestMetric {
  key: string;
  value: number | string | boolean | string[];
  unit: string;
  of?: number;
}

export interface LatestPayload {
  monitor_id: string;
  type?: string;
  checked_at?: string | null;
  metrics?: LatestMetric[];
  error?: string;
  /** With error "rate_limited": seconds until it may ask again. */
  retry_after?: number | null;
}

const LATEST_TTL_MS = 60_000;
const latestCache = new Map<string, { until: number; value: LatestPayload | null; pending?: Promise<LatestPayload | null> }>();
let latestUnsupported = false;

/** For tests. */
export function resetLatestCache(): void {
  latestCache.clear();
  latestUnsupported = false;
}

export function fetchLatest(hass: HomeAssistant, monitorId: string, entryId?: string, now = Date.now()): Promise<LatestPayload | null> {
  if (latestUnsupported) return Promise.resolve(null);
  const hit = latestCache.get(monitorId);
  if (hit?.pending) return hit.pending;
  if (hit && now < hit.until) return Promise.resolve(hit.value);
  const msg: Record<string, unknown> = { type: "watchfor/latest", monitor_id: monitorId };
  if (entryId) msg.entry_id = entryId;
  const pending = hass.callWS<LatestPayload>(msg).then(
    (value) => {
      const ok = value && !value.error ? value : null;
      latestCache.set(monitorId, { until: Date.now() + (ok ? LATEST_TTL_MS : 15_000), value: ok });
      return ok;
    },
    (err: unknown) => {
      // An integration older than 0.3.0 doesn't know the command: no section, no retries.
      if (errorCode(err) === "unknown_command") latestUnsupported = true;
      latestCache.set(monitorId, { until: Date.now() + LATEST_TTL_MS, value: null });
      return null;
    },
  );
  latestCache.set(monitorId, { until: 0, value: null, pending });
  while (latestCache.size > 64) {
    const oldest = latestCache.keys().next().value;
    if (oldest === undefined) break;
    latestCache.delete(oldest);
  }
  return pending;
}
