/*
 * Shared, page-wide UI state for the dashboard panels: the search query and the KPI filter.
 * The hero panel writes it; every panel on the page reads it, so typing or clicking a KPI filters everything below.
 * Pins live in Home Assistant's per-user frontend storage (synced across the user's devices).
 */

import type { HomeAssistant } from "./types";

export type KpiFilter = "ha" | "health" | "monitors" | "hosts" | "incidents" | "expiring";

export interface ViewState {
  query: string;
  filter: KpiFilter | null;
}

type Listener = (s: ViewState) => void;

class Store {
  state: ViewState = { query: "", filter: null };
  private listeners = new Set<Listener>();

  set(patch: Partial<ViewState>): void {
    const next = { ...this.state, ...patch };
    if (next.query === this.state.query && next.filter === this.state.filter) return;
    this.state = next;
    for (const l of [...this.listeners]) l(this.state);
  }

  /** Tell every panel to look again (the headline arrived or left: panel headers then show or drop counts). */
  touch(): void {
    this.state = { ...this.state };
    for (const l of [...this.listeners]) l(this.state);
  }

  subscribe(l: Listener): () => void {
    this.listeners.add(l);
    return () => this.listeners.delete(l);
  }

  get listenerCount(): number {
    return this.listeners.size;
  }
}

export const viewState = new Store();

/*
 * Tile filters and search belong to the page with the headline (hero) that sets them. When the last
 * hero leaves (another view, another dashboard), they are cleared, so panels placed on the person's own
 * dashboards never stay filtered by a tile clicked elsewhere.
 */
let heroes = 0;

export function heroAttached(): void {
  heroes++;
  if (heroes === 1) viewState.touch();
}

export function heroDetached(): void {
  heroes = Math.max(0, heroes - 1);
  if (!heroes) {
    viewState.set({ query: "", filter: null });
    viewState.touch();
  }
}

export function heroCount(): number {
  return heroes;
}

/*
 * 0.7.5: Needs attention lists the open incidents. A card set to Open incidents (a dashboard made before 0.7.5) shows
 * them only while no Needs attention block on the page does: the cards on the page count themselves here.
 */
let attentions = 0;

export function attentionAttached(): void {
  attentions++;
  if (attentions === 1) viewState.touch();
}

export function attentionDetached(): void {
  attentions = Math.max(0, attentions - 1);
  if (!attentions) viewState.touch();
}

export function attentionCount(): number {
  return attentions;
}

/* ------------------------------------------------------------------ */
/* Pinned monitors (large tiles) — HA frontend user data, key `watchfor_pinned`. */

const PIN_KEY = "watchfor_pinned";
let pins: string[] = [];
let loaded: Promise<void> | null = null;
const pinListeners = new Set<(p: string[]) => void>();

export function pinned(): string[] {
  return pins;
}

export function loadPins(hass: HomeAssistant): Promise<void> {
  if (!loaded) {
    loaded = hass
      .callWS<{ value: unknown }>({ type: "frontend/get_user_data", key: PIN_KEY })
      .then((r) => {
        pins = Array.isArray(r?.value) ? r.value.filter((x): x is string => typeof x === "string").slice(0, 24) : [];
        for (const l of [...pinListeners]) l(pins);
      })
      .catch(() => undefined);
  }
  return loaded;
}

export function onPins(l: (p: string[]) => void): () => void {
  pinListeners.add(l);
  return () => pinListeners.delete(l);
}

export async function togglePin(hass: HomeAssistant, monitorId: string): Promise<void> {
  pins = pins.includes(monitorId) ? pins.filter((x) => x !== monitorId) : [...pins, monitorId].slice(-24);
  for (const l of [...pinListeners]) l(pins);
  try {
    await hass.callWS({ type: "frontend/set_user_data", key: PIN_KEY, value: pins });
  } catch {
    /* kept for this session */
  }
}

/** For tests. */
export function resetViewState(): void {
  viewState.state = { query: "", filter: null };
  heroes = 0;
  attentions = 0;
  pins = [];
  loaded = null;
}

/* ------------------------------------------------------------------ */
/*
 * Incidents resolved from this browser, by item: while Home Assistant still reports the problem the
 * card says why nothing is open and what to change. A per-viewer convenience (localStorage, may be
 * unavailable), kept for 12 hours.
 */
const RESOLVED_KEY = "watchfor_resolved";
const RESOLVED_FOR_MS = 12 * 3600_000;

function readResolved(): Record<string, number> {
  try {
    const raw = JSON.parse(localStorage.getItem(RESOLVED_KEY) ?? "{}") as unknown;
    return raw && typeof raw === "object" ? (raw as Record<string, number>) : {};
  } catch {
    return {};
  }
}

let resolvedMem: Record<string, number> | null = null;

export function markResolved(itemKey: string, now = Date.now()): void {
  const all = { ...(resolvedMem ?? readResolved()), [itemKey]: now };
  for (const [k, at] of Object.entries(all)) if (now - at > RESOLVED_FOR_MS) delete all[k];
  resolvedMem = all;
  try {
    localStorage.setItem(RESOLVED_KEY, JSON.stringify(all));
  } catch {
    /* kept for this session */
  }
}

export function resolvedRecently(itemKey: string, now = Date.now()): boolean {
  const at = (resolvedMem ??= readResolved())[itemKey];
  return typeof at === "number" && now - at <= RESOLVED_FOR_MS;
}

/** For tests. */
export function resetResolved(): void {
  resolvedMem = {};
  try {
    localStorage.removeItem(RESOLVED_KEY);
  } catch {
    /* none */
  }
}

