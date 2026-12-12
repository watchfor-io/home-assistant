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

  subscribe(l: Listener): () => void {
    this.listeners.add(l);
    return () => this.listeners.delete(l);
  }

  get listenerCount(): number {
    return this.listeners.size;
  }
}

export const viewState = new Store();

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
  pins = [];
  loaded = null;
}
