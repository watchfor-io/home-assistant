/*
 * Settings › Host limits (integration 0.7): when the machine Home Assistant runs on needs attention. Whole
 * percentages, minutes and GB, sent as `host_resources` through the admin-only settings command (the integration
 * stores bytes and seconds, and answers with an Undo like the other settings). Without a source on this install:
 * why, and the one step that gives it one (System Monitor installs psutil).
 */

import { html, nothing, type TemplateResult } from "lit";
import type { HostStrings } from "./host-i18n";

/** `watchfor/settings/get` → `host`. */
export interface HostSettings {
  enabled: boolean;
  available: boolean;
  unavailable?: string | null;
  cpu_pct: number;
  cpu_for_min: number;
  mem_pct: number;
  mem_for_min: number;
  disk_pct: number;
  disk_free_min_gb: number;
  db_max_gb: number | null;
  db_bytes?: number | null;
}

/** What the form edits: the same fields, the database limit as a switch and a size. */
export interface HostDraft {
  enabled: boolean;
  cpu_pct: number;
  cpu_for_min: number;
  mem_pct: number;
  mem_for_min: number;
  disk_pct: number;
  disk_free_min_gb: number;
  db_on: boolean;
  db_max_gb: number;
}

export const SYSTEM_MONITOR_ADD = "/config/integrations/dashboard/add?domain=systemmonitor";

export function hostDraft(h: HostSettings): HostDraft {
  return {
    enabled: h.enabled,
    cpu_pct: h.cpu_pct,
    cpu_for_min: h.cpu_for_min,
    mem_pct: h.mem_pct,
    mem_for_min: h.mem_for_min,
    disk_pct: h.disk_pct,
    disk_free_min_gb: h.disk_free_min_gb,
    db_on: h.db_max_gb !== null,
    // Off: a starting point a little above today's size (at least 2 GB).
    db_max_gb: h.db_max_gb ?? Math.max(2, Math.ceil(((h.db_bytes ?? 0) / 1024 ** 3) * 2)),
  };
}

const RANGES: Record<Exclude<keyof HostDraft, "enabled" | "db_on">, [number, number]> = {
  cpu_pct: [50, 100],
  cpu_for_min: [0, 1440],
  mem_pct: [50, 100],
  mem_for_min: [0, 1440],
  disk_pct: [50, 99],
  disk_free_min_gb: [0, 1000],
  db_max_gb: [1, 1000],
};

/** Every number whole and within what the integration accepts. */
export function hostDraftValid(d: HostDraft): boolean {
  return (Object.keys(RANGES) as (keyof typeof RANGES)[]).every((k) => {
    if (k === "db_max_gb" && !d.db_on) return true;
    const v = d[k];
    const [lo, hi] = RANGES[k];
    return Number.isInteger(v) && v >= lo && v <= hi;
  });
}

export function hostDraftDirty(d: HostDraft, base: HostDraft): boolean {
  return (Object.keys(base) as (keyof HostDraft)[]).some((k) => (k === "db_max_gb" ? d.db_on && d[k] !== base[k] : d[k] !== base[k]));
}

/** The settings command's `host_resources` change. */
export function hostChanges(d: HostDraft): Record<string, unknown> {
  return {
    host_resources: {
      enabled: d.enabled,
      cpu_pct: d.cpu_pct,
      cpu_for_min: d.cpu_for_min,
      mem_pct: d.mem_pct,
      mem_for_min: d.mem_for_min,
      disk_pct: d.disk_pct,
      disk_free_min_gb: d.disk_free_min_gb,
      db_max_gb: d.db_on ? d.db_max_gb : null,
    },
  };
}

interface FormContext {
  hs: HostStrings;
  data: HostSettings;
  draft: HostDraft;
  busy: boolean;
  set(next: HostDraft): void;
  /** Bytes as people read them ("1.2 GB"). */
  gb(bytes: number): string;
  addSystemMonitor(): void;
}

function input(ctx: FormContext, key: keyof typeof RANGES, name: string, unit: string, disabled = false): TemplateResult {
  const [lo, hi] = RANGES[key];
  return html`<span class="num"><input type="number" inputmode="numeric" min=${lo} max=${hi} step="1" .value=${String(ctx.draft[key])}
    ?disabled=${disabled} aria-label=${`${name} (${unit})`}
    @input=${(e: Event) => ctx.set({ ...ctx.draft, [key]: Number((e.target as HTMLInputElement).value) })} /> ${unit}</span>`;
}

function num(ctx: FormContext, key: keyof typeof RANGES, legend: string, label: string, unit: string): TemplateResult {
  return html`<span class="hin"><span class="hw" aria-hidden="true">${label}</span>${input(ctx, key, `${legend}: ${label}`, unit)}</span>`;
}

/** The section's form (the Save row is the dialog's). */
export function renderHostSettings(ctx: FormContext): TemplateResult {
  const { hs, data, draft } = ctx;
  if (!data.available) {
    return html`<p class="lead"><strong>${hs.notAvailable}</strong></p>
      <p class="lead">${hs.notAvailableHow}</p>
      <div class="actions">
        <button class="btn" @click=${ctx.addSystemMonitor}>${hs.addSystemMonitor}</button>
      </div>`;
  }
  return html`<p class="lead">${hs.settingsLead}</p>
    <label class="check"><input type="checkbox" .checked=${draft.enabled}
      @change=${(e: Event) => ctx.set({ ...draft, enabled: (e.target as HTMLInputElement).checked })} /><span>${hs.enabled}</span></label>
    <fieldset class="hrow">
      <legend>${hs.cpu}</legend>
      ${num(ctx, "cpu_pct", hs.cpu, hs.alertAtWord, "%")} ${num(ctx, "cpu_for_min", hs.cpu, hs.forWord, "min")}
    </fieldset>
    <fieldset class="hrow">
      <legend>${hs.memory}</legend>
      ${num(ctx, "mem_pct", hs.memory, hs.alertAtWord, "%")} ${num(ctx, "mem_for_min", hs.memory, hs.forWord, "min")}
    </fieldset>
    <fieldset class="hrow">
      <legend>${hs.disk}</legend>
      ${num(ctx, "disk_pct", hs.disk, hs.alertAtWord, "%")} ${num(ctx, "disk_free_min_gb", hs.disk, hs.orUnderWord, hs.gbFree)}
    </fieldset>
    <fieldset class="hrow">
      <legend>${hs.database}</legend>
      <span class="hin">
        <label class="check"><input type="checkbox" .checked=${draft.db_on}
          @change=${(e: Event) => ctx.set({ ...draft, db_on: (e.target as HTMLInputElement).checked })} /><span>${hs.alertAboveWord}</span></label>
        ${input(ctx, "db_max_gb", `${hs.database}: ${hs.alertAboveWord}`, "GB", !draft.db_on)}
      </span>
      ${typeof data.db_bytes === "number" ? html`<span class="until">${hs.dbNow(ctx.gb(data.db_bytes))}</span>` : nothing}
    </fieldset>`;
}
