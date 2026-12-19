/*
 * "Automate…" in the detail dialog: start a new Home Assistant automation with this monitor's, server's
 * or watch's WatchFor device trigger already filled in. Uses the `hass-automation-editor` event that
 * Home Assistant's frontend listens for (a semi-private hook, not a documented card API); if the editor
 * doesn't open, it falls back to the device page, whose Automations card lists the same triggers.
 */

import { fire, navigate } from "./ha";
import type { Strings } from "./i18n";
import type { Item } from "./model";
import { plain } from "./nbsp";

export interface AutomateOption {
  type: string;
  label: string;
  extra?: Record<string, unknown>;
}

export interface AutomateTarget {
  deviceId: string;
  entityId: string | null;
}

export const DEFAULT_CERT_DAYS = 14;
export const DEFAULT_DOMAIN_DAYS = 30;
export const DEFAULT_DISK_PERCENT = 90;

/** The device (and, for watches, the entity) the triggers belong to; null when the integration didn't send it. */
export function automateTarget(i: Item): AutomateTarget | null {
  if (i.kind === "monitors") return i.m.device_id ? { deviceId: i.m.device_id, entityId: null } : null;
  if (i.kind === "hosts") return i.h.device_id ? { deviceId: i.h.device_id, entityId: null } : null;
  return i.w.device_id && i.w.entity_id ? { deviceId: i.w.device_id, entityId: i.w.entity_id } : null;
}

/** What can start an automation for this item, in the order people usually want them. */
export function automateOptions(i: Item, t: Strings): AutomateOption[] {
  // The integration says which triggers Home Assistant offers (a disabled entity has none);
  // older versions don't, and then the card guesses from the data.
  const offered = i.kind === "monitors" ? i.m.triggers : i.kind === "hosts" ? i.h.triggers : i.w.triggers;
  const all = candidates(i, t);
  return Array.isArray(offered) ? all.filter((o) => offered.includes(o.type)) : all;
}

function candidates(i: Item, t: Strings): AutomateOption[] {
  if (i.kind === "monitors") {
    const out: AutomateOption[] = [
      { type: "went_down", label: t.autoWentDown },
      { type: "recovered", label: t.autoRecovered },
    ];
    if (typeof i.m.ssl_days_left === "number") out.push({ type: "certificate_expires", label: t.autoCertDays(DEFAULT_CERT_DAYS), extra: { days: DEFAULT_CERT_DAYS } });
    if (typeof i.m.domain_days_left === "number") out.push({ type: "domain_expires", label: t.autoDomainDays(DEFAULT_DOMAIN_DAYS), extra: { days: DEFAULT_DOMAIN_DAYS } });
    out.push({ type: "incident_opened", label: t.autoIncidentOpened });
    return out;
  }
  if (i.kind === "hosts") {
    return [
      { type: "went_offline", label: t.autoOffline },
      { type: "came_online", label: t.autoOnline },
      { type: "disk_above", label: t.autoDisk(DEFAULT_DISK_PERCENT), extra: { percent: DEFAULT_DISK_PERCENT } },
    ];
  }
  return [
    { type: "watch_problem", label: t.autoWatchProblem },
    { type: "watch_ok", label: t.autoWatchOk },
  ];
}

/** The new automation as Home Assistant's editor expects it. */
export function automationDraft(i: Item, target: AutomateTarget, o: AutomateOption, t: Strings): Record<string, unknown> {
  return {
    // Stored by Home Assistant as typed text: plain spaces (the card's words join a number to its unit for display).
    alias: plain(t.automationName(i.name, o.label)),
    description: plain(t.autoDescription),
    triggers: [
      {
        trigger: "device",
        domain: "watchfor",
        device_id: target.deviceId,
        type: o.type,
        ...(target.entityId ? { entity_id: target.entityId } : {}),
        ...(o.extra ?? {}),
      },
    ],
    conditions: [],
    actions: [],
  };
}

export function navigatePath(path: string): void {
  navigate(path);
}

/** Opens the automation editor pre-filled; falls back to the device page if nothing happened. */
export function openAutomationEditor(node: EventTarget, draft: Record<string, unknown>, deviceId: string, waitMs = 600): void {
  const before = window.location.pathname;
  fire(node, "hass-automation-editor", { data: draft });
  window.setTimeout(() => {
    if (window.location.pathname === before && !window.location.pathname.startsWith("/config/automation/edit")) {
      navigatePath(`/config/devices/device/${encodeURIComponent(deviceId)}`);
    }
  }, waitMs);
}
