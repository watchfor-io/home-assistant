/*
 * Dashboard strategy `custom:watchfor` — "Settings › Dashboards › Add dashboard › WatchFor" builds a full
 * dashboard in one click (layout in dashboard.ts).
 */

import { buildDashboard } from "./dashboard";
import { statusSource } from "./data";
import { ensureHaForm, languageOf } from "./ha";
import type { HomeAssistant, StatusPayload, StrategyConfig } from "./types";

export class WatchforDashboardStrategy extends HTMLElement {
  static registryDependencies = ["entities"] as const;

  static async generate(config: StrategyConfig, hass: HomeAssistant) {
    let payload = statusSource(hass).snapshot.data;
    if (!payload) {
      try {
        payload = await hass.callWS<StatusPayload>({ type: "watchfor/status" });
      } catch {
        payload = undefined;
      }
    }
    return buildDashboard(config, payload, languageOf(hass));
  }

  static async getConfigElement(): Promise<HTMLElement> {
    await ensureHaForm();
    return document.createElement("watchfor-strategy-editor");
  }

  static getCreateSuggestions() {
    return { title: "WatchFor", icon: "mdi:pulse" };
  }
}
