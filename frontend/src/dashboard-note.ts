/*
 * 0.7.4: the note on adding the WatchFor dashboard ("Add your WatchFor dashboard", shown by the integration after
 * setup) goes wherever the card's code runs, as soon as a WatchFor dashboard is there:
 *  - on a page that opened one before the note came (a tab left open: 0.7.3 told only once, before it existed);
 *  - when one is found in Settings › Dashboards (made before the integration remembered it, or kept while WatchFor
 *    was removed and added again).
 * Home Assistant's own commands, as the signed-in person: persistent_notification/subscribe,
 * lovelace/dashboards/list and lovelace/config (read only). The integration remembers it (watchfor/dashboard_opened),
 * so a later setup shows no note at all.
 */

import type { HomeAssistant } from "./types";

export const DASHBOARD_NOTE = "watchfor_add_dashboard";
const STRATEGY = "custom:watchfor";
/** The page's Home Assistant is looked for this often, this many times (it comes after the card's code). */
const PAGE_RETRY_MS = 2000;
const PAGE_TRIES = 30;

interface NoteUpdate {
  type?: string;
  notifications?: Record<string, unknown>;
}

interface DashboardInfo {
  url_path?: string | null;
}

let opened = false;
let watching = false;
let checking = false;

/** A dashboard config built by the WatchFor strategy. */
export function isWatchforDashboard(config: unknown): boolean {
  if (!config || typeof config !== "object") return false;
  const strategy = (config as { strategy?: unknown }).strategy;
  return !!strategy && typeof strategy === "object" && (strategy as { type?: unknown }).type === STRATEGY;
}

/** Whether any dashboard (the Overview too) is a WatchFor dashboard; one that can't be read is none. */
export async function findWatchforDashboard(hass: HomeAssistant): Promise<boolean> {
  let list: DashboardInfo[] = [];
  try {
    const answer = await hass.callWS<DashboardInfo[]>({ type: "lovelace/dashboards/list" });
    if (Array.isArray(answer)) list = answer;
  } catch {
    list = [];
  }
  const paths: (string | null)[] = [null];
  for (const d of list) if (typeof d?.url_path === "string" && d.url_path) paths.push(d.url_path);
  for (const urlPath of paths) {
    try {
      if (isWatchforDashboard(await hass.callWS({ type: "lovelace/config", url_path: urlPath }))) return true;
    } catch {
      // Never saved (built by Home Assistant), or not readable by this person.
    }
  }
  return false;
}

async function noteCame(hass: HomeAssistant): Promise<void> {
  if (checking) return;
  checking = true;
  try {
    if (opened || (await findWatchforDashboard(hass))) await hass.callWS({ type: "watchfor/dashboard_opened" });
  } catch {
    // An older integration, or the connection gone: the note stays, as before.
  } finally {
    checking = false;
  }
}

/** Watches this page's notifications (once per page): the note goes when a WatchFor dashboard is there. */
export function watchDashboardNote(hass: HomeAssistant): void {
  if (watching) return;
  watching = true;
  hass.connection
    .subscribeMessage<NoteUpdate>(
      (msg) => {
        if (msg?.type !== "removed" && msg?.notifications && DASHBOARD_NOTE in msg.notifications) void noteCame(hass);
      },
      { type: "persistent_notification/subscribe" },
    )
    .catch(() => {
      watching = false;
    });
}

/** A WatchFor dashboard is on screen (the strategy): a note that comes later on this page goes too. */
export function dashboardOnScreen(hass: HomeAssistant): void {
  opened = true;
  watchDashboardNote(hass);
}

/** On any page the card's code is loaded on, once the page's Home Assistant is there. */
export function watchFromPage(tries = PAGE_TRIES): void {
  if (typeof document === "undefined") return;
  const root = document.querySelector("home-assistant") as (Element & { hass?: HomeAssistant }) | null;
  const hass = root?.hass;
  if (hass?.connection) {
    watchDashboardNote(hass);
    return;
  }
  if (tries > 1) setTimeout(() => watchFromPage(tries - 1), PAGE_RETRY_MS);
}
