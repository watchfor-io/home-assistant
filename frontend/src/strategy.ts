/*
 * Dashboard strategy `custom:watchfor` — "Settings › Dashboards › Add dashboard › WatchFor" builds a full
 * dashboard in one click (layout in dashboard.ts).
 */

import { dashboardStale, generatedLayout } from "./dashboard";
import { dashboardOnScreen } from "./dashboard-note";
import { statusSource } from "./data";
import { ensureHaForm, languageOf } from "./ha";
import { anyDialogOpen } from "./open-dialogs";
import type { HomeAssistant, StatusPayload, StrategyConfig } from "./types";

let toldOpened = false;

/**
 * Once per page: the WatchFor dashboard is on screen, so the note on adding it goes (0.7.3). 0.7.4: and a note that
 * comes later while this page is open goes too (dashboard-note.ts).
 */
function tellOpened(hass: HomeAssistant): void {
  if (toldOpened) return;
  toldOpened = true;
  dashboardOnScreen(hass);
  hass.callWS({ type: "watchfor/dashboard_opened" }).catch(() => undefined);
}

export class WatchforDashboardStrategy extends HTMLElement {
  static registryDependencies = ["entities"] as const;

  /**
   * Asked by Home Assistant on every change (2026.7+; still honoured for custom strategies in 2027.1): a new dashboard
   * only when its layout or language would differ, so a renamed entity no longer closes an open dialog (QA 0.7.1); a
   * new layout waits while a WatchFor dialog is open.
   * Without it Home Assistant falls back to registryDependencies, as before.
   */
  static shouldRegenerate(config: StrategyConfig, oldHass: HomeAssistant, newHass: HomeAssistant): boolean {
    return dashboardStale(config, oldHass, newHass, statusSource(newHass).snapshot.data, anyDialogOpen());
  }

  static async generate(config: StrategyConfig, hass: HomeAssistant) {
    tellOpened(hass);
    let payload = statusSource(hass).snapshot.data;
    if (!payload) {
      try {
        payload = await hass.callWS<StatusPayload>({ type: "watchfor/status" });
      } catch {
        payload = undefined;
      }
    }
    return generatedLayout(config, payload, languageOf(hass));
  }

  static async getConfigElement(): Promise<HTMLElement> {
    await ensureHaForm();
    return document.createElement("watchfor-strategy-editor");
  }

  static getCreateSuggestions() {
    return { title: "WatchFor", icon: "mdi:pulse" };
  }
}
