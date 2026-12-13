/*
 * WatchFor settings from the dashboard (administrators). Home Assistant can't open an integration's
 * options flow at a given step from a card, so a few settings are changed here through the
 * integration's admin-only `watchfor/settings/*` commands (same rules as Configure, then a reload).
 * Everything else — watches included — stays in Configure: "All settings in Home Assistant".
 */

import { css, html, LitElement, nothing, type TemplateResult } from "lit";
import { languageOf, navigate, toast } from "./ha";
import { strings, type Strings } from "./i18n";
import { icon, ICONS } from "./icons";
import { baseStyles } from "./styles";
import type { HomeAssistant } from "./types";

export type SettingsSection = "menu" | "device_health" | "monitors";

export interface SettingsPayload {
  entry_id: string;
  device_health: {
    integrations: { domain: string; label: string }[];
    devices: string[];
    batteries: string[];
    battery_threshold: number;
    excluded_devices: { id: string; name: string | null }[];
    excluded_entities: string[];
    kept?: { domain: string; name: string }[];
    /** 0.3.2+: "Ignore until…", TVs and speakers, offline after N minutes. */
    snoozed?: { kind: "device" | "battery"; id: string; name: string | null; until: string }[];
    ignore_media?: boolean;
    /** 0.4.5+: offline TVs, speakers and consoles the switch leaves out now, and those counted anyway. */
    not_counted?: { id: string; name: string | null; kind: "tv" | "speaker" | "console" }[];
    counted_media?: { id: string; name: string | null }[];
    unavailable_minutes?: number;
  };
  monitors: { scope: "all" | "tags" | "none"; tags: string[]; show_hosts: boolean };
}

/** The integration's page with this WatchFor entry highlighted (Configure is on that row). */
export function integrationPath(entryId?: string | null): string {
  return `/config/integrations/integration/watchfor${entryId ? `#config_entry=${encodeURIComponent(entryId)}` : ""}`;
}

export type SettingsDraft = NonNullable<WatchforSettings["_draft"]>;

/** A line of "Ignored or not counted" (or "Counted anyway"): why, the button, what it says once done. */
export interface LeftOutRow {
  key: string;
  name: string;
  reason: string;
  action: string;
  changes: Record<string, unknown>;
  done: string;
}

/**
 * Everything device health leaves out, each with its reason: excluded by you, ignored until back online or
 * replaced, and TVs, speakers and consoles the switch doesn't count. As many rows as the chip counts
 * ("Ignored: N" = the first three kinds, "Not counted: N" = the last).
 */
export function leftOutRows(d: SettingsPayload["device_health"], t: Strings, friendly: (entityId: string) => unknown = () => undefined): LeftOutRow[] {
  return [
    ...d.excluded_devices.map((x) => ({ key: `d:${x.id}`, name: x.name ?? x.id, reason: t.excludedByYou, action: t.includeAgain, changes: { include_device: x.id }, done: t.rowIncluded })),
    ...d.excluded_entities.map((x) => ({ key: `e:${x}`, name: String(friendly(x) ?? x), reason: t.excludedByYou, action: t.includeAgain, changes: { include_entity: x }, done: t.rowIncluded })),
    ...(d.snoozed ?? []).map((x) => ({
      key: `s:${x.kind}:${x.id}`,
      name: x.name ?? x.id,
      reason: x.kind === "battery" ? t.untilReplaced : t.untilOnline,
      action: t.includeAgain,
      changes: x.kind === "battery" ? { unsnooze_battery: x.id } : { unsnooze_device: x.id },
      done: t.rowIncluded,
    })),
    ...(d.not_counted ?? []).map((x) => ({ key: `m:${x.id}`, name: x.name ?? x.id, reason: t.mediaNotCounted(x.kind), action: t.countAnyway, changes: { count_media_device: x.id }, done: t.rowCounted })),
  ];
}

/** "Ignored: 1 · Not counted: 1" — only the parts that aren't zero ("" when both are). */
export function leftOutChip(ignored: number, notCounted: number, t: Strings): string {
  return [ignored > 0 ? t.ignoredChip(ignored) : "", notCounted > 0 ? t.notCountedChip(notCounted) : ""].filter(Boolean).join(" · ");
}

/** TVs, speakers and consoles counted although the switch is on ("Don't count it" takes it back). */
export function countedRows(d: SettingsPayload["device_health"], t: Strings): LeftOutRow[] {
  return (d.counted_media ?? []).map((x) => ({ key: `c:${x.id}`, name: x.name ?? x.id, reason: "", action: t.stopCounting, changes: { uncount_media_device: x.id }, done: t.rowUncounted }));
}

/** The dialog's starting values. The TVs-and-speakers box follows the integration (on unless turned off, 0.3.3+); hidden when an older one doesn't send it. */
export function settingsDraft(d: SettingsPayload): SettingsDraft {
  return {
    devices: [...d.device_health.devices],
    batteries: [...d.device_health.batteries],
    threshold: d.device_health.battery_threshold,
    offlineAfter: typeof d.device_health.unavailable_minutes === "number" ? d.device_health.unavailable_minutes : null,
    media: typeof d.device_health.ignore_media === "boolean" ? d.device_health.ignore_media : null,
    scope: d.monitors.scope,
    tags: [...d.monitors.tags],
    hosts: d.monitors.show_hosts,
  };
}

export async function setSettings(
  hass: HomeAssistant,
  entryId: string | null | undefined,
  changes: Record<string, unknown>,
): Promise<{ changed: string[]; undo?: Record<string, unknown> | null; skipped?: string[] }> {
  return hass.callWS<{ changed: string[]; undo?: Record<string, unknown> | null; skipped?: string[] }>({ type: "watchfor/settings/set", ...(entryId ? { entry_id: entryId } : {}), changes });
}

export class WatchforSettings extends LitElement {
  static override properties = {
    _section: { state: true },
    _data: { state: true },
    _draft: { state: true },
    _busy: { state: true },
    _done: { state: true },
    _tag: { state: true },
  };
  declare _section: SettingsSection;
  declare _data: SettingsPayload | null;
  declare _draft: {
    devices: string[];
    batteries: string[];
    threshold: number;
    scope: string;
    tags: string[];
    hosts: boolean;
    offlineAfter: number | null;
    media: boolean | null;
  } | null;
  declare _busy: boolean;
  /** Lines changed right here, with their Undo (null when there is nothing to undo). */
  declare _done: Map<string, Record<string, unknown> | null>;
  declare _tag: string;
  hass: HomeAssistant | undefined;
  private _entryId: string | null = null;

  constructor() {
    super();
    this._section = "menu";
    this._data = null;
    this._draft = null;
    this._busy = false;
    this._done = new Map();
    this._tag = "";
  }

  private get t(): Strings {
    return strings(languageOf(this.hass));
  }

  get isOpen(): boolean {
    return !!this.renderRoot?.querySelector("dialog")?.open;
  }

  /** Opens at a section; without the settings commands it goes to the integration's page instead. */
  async show(hass: HomeAssistant, entryId: string | null | undefined, section: SettingsSection = "menu"): Promise<void> {
    this.hass = hass;
    this._entryId = entryId ?? null;
    this._section = section;
    this._done = new Map();
    this._data = null;
    try {
      const data = await hass.callWS<SettingsPayload>({ type: "watchfor/settings/get", ...(entryId ? { entry_id: entryId } : {}) });
      this._data = data;
      this._entryId = data.entry_id;
      this._reset();
    } catch {
      navigate(integrationPath(entryId));
      return;
    }
    await this.updateComplete;
    const d = this.renderRoot.querySelector("dialog");
    if (d && !d.open) d.showModal();
  }

  close(): void {
    this.renderRoot.querySelector("dialog")?.close();
  }

  private _reset(): void {
    if (this._data) this._draft = settingsDraft(this._data);
  }

  private _all = (): void => {
    this.close();
    navigate(integrationPath(this._entryId));
  };

  private async _save(changes: Record<string, unknown>): Promise<void> {
    if (!this.hass || this._busy) return;
    const t = this.t;
    this._busy = true;
    try {
      const r = await setSettings(this.hass, this._entryId, changes);
      toast(this, r.changed.length ? t.settingsSaved : t.settingsUnchanged);
      this.close();
    } catch (err) {
      toast(this, t.actionFailed(err && typeof err === "object" && "message" in err ? String((err as { message: unknown }).message) : String(err)));
    } finally {
      this._busy = false;
    }
  }

  /** One left-out line: its reason, the way back in, and (once used) an inline Undo. */
  private _row(r: LeftOutRow): TemplateResult {
    const t = this.t;
    const done = this._done.has(r.key);
    const why = done ? r.done : r.reason;
    return html`<div class="ex ${done ? "done" : ""}"><span>${r.name}${why ? html` <span class="until">· ${why}</span>` : nothing}</span>
      ${done
        ? html`<button class="btn text sm" ?disabled=${this._busy} @click=${() => this._undoRow(r.key)}>${t.undo}</button>`
        : html`<button class="btn text sm" ?disabled=${this._busy} @click=${() => this._rowAction(r)}>${r.action}</button>`}
    </div>`;
  }

  private async _rowAction(r: LeftOutRow): Promise<void> {
    if (!this.hass || this._busy) return;
    this._busy = true;
    try {
      const res = await setSettings(this.hass, this._entryId, r.changes);
      this._done = new Map(this._done).set(r.key, res.undo ?? null);
    } catch (err) {
      toast(this, this.t.actionFailed(err && typeof err === "object" && "message" in err ? String((err as { message: unknown }).message) : String(err)));
    } finally {
      this._busy = false;
    }
  }

  private async _undoRow(key: string): Promise<void> {
    const undo = this._done.get(key);
    if (!this.hass || this._busy) return;
    this._busy = true;
    try {
      if (undo) await setSettings(this.hass, this._entryId, undo);
      const next = new Map(this._done);
      next.delete(key);
      this._done = next;
    } catch (err) {
      toast(this, this.t.actionFailed(err && typeof err === "object" && "message" in err ? String((err as { message: unknown }).message) : String(err)));
    } finally {
      this._busy = false;
    }
  }

  private _toggle(list: "devices" | "batteries", domain: string, on: boolean): void {
    if (!this._draft) return;
    const next = this._draft[list].filter((d) => d !== domain);
    if (on) next.push(domain);
    this._draft = { ...this._draft, [list]: next };
  }

  private _quick(kind: "mqtt" | "none" | "all"): void {
    if (!this._draft || !this._data) return;
    const all = this._data.device_health.integrations.map((i) => i.domain);
    const pick = kind === "all" ? all : kind === "mqtt" ? all.filter((d) => d === "mqtt") : [];
    this._draft = { ...this._draft, devices: [...pick], batteries: [...pick] };
  }

  private _deviceHealth(): TemplateResult {
    const t = this.t;
    const d = this._data!.device_health;
    const dr = this._draft!;
    const leftOut = leftOutRows(d, t, (id) => this.hass?.states[id]?.attributes.friendly_name);
    const counted = countedRows(d, t);
    const list = (which: "devices" | "batteries", legend: string) => html`<fieldset>
      <legend>${legend}</legend>
      ${d.integrations.map(
        (i) => html`<label class="check">
          <input type="checkbox" .checked=${dr[which].includes(i.domain)} ?disabled=${which === "batteries" && !dr.devices.includes(i.domain)}
            @change=${(e: Event) => this._toggle(which, i.domain, (e.target as HTMLInputElement).checked)} />
          <span>${i.label}</span>
        </label>`,
      )}
    </fieldset>`;
    return html`<p class="lead">${t.settingsHealthLead}</p>
      <div class="quick" role="group" aria-label=${t.settingsQuick}>
        <span>${t.settingsQuick}${t.colon.trimEnd()}</span>
        <button class="btn outline sm" @click=${() => this._quick("mqtt")}>${t.quickMqtt}</button>
        <button class="btn outline sm" @click=${() => this._quick("none")}>${t.quickNone}</button>
        <button class="btn outline sm" @click=${() => this._quick("all")}>${t.quickAll}</button>
      </div>
      <div class="two">
        ${list("devices", t.settingsOffline)}
        ${list("batteries", t.settingsBatteries)}
      </div>
      <label class="field">
        <span>${t.settingsThreshold}</span>
        <span class="num"><input type="number" min="1" max="99" .value=${String(dr.threshold)}
          @input=${(e: Event) => (this._draft = { ...dr, threshold: Number((e.target as HTMLInputElement).value) })} /> %</span>
      </label>
      ${dr.offlineAfter !== null
        ? html`<label class="field">
            <span>${t.settingsOfflineAfter}</span>
            <select .value=${String(dr.offlineAfter)} @change=${(e: Event) => (this._draft = { ...dr, offlineAfter: Number((e.target as HTMLSelectElement).value) })}>
              ${[...new Set([5, 10, 15, 30, 60, dr.offlineAfter])].sort((a, b) => a - b).map(
                (m) => html`<option value=${String(m)} ?selected=${m === dr.offlineAfter}>${m} min</option>`,
              )}
            </select>
          </label>`
        : nothing}
      ${dr.media !== null
        ? html`<label class="check"><input type="checkbox" .checked=${dr.media}
            @change=${(e: Event) => (this._draft = { ...dr, media: (e.target as HTMLInputElement).checked })} /><span>${t.settingsMedia}</span></label>`
        : nothing}
      ${leftOut.length
        ? html`<fieldset>
            <legend>${t.settingsLeftOut}</legend>
            ${leftOut.map((r) => this._row(r))}
          </fieldset>`
        : nothing}
      ${counted.length
        ? html`<fieldset>
            <legend>${t.countedAnyway}</legend>
            ${counted.map((r) => this._row(r))}
          </fieldset>`
        : nothing}
      ${d.kept?.length
        ? html`<fieldset>
            <legend>${t.settingsKept}</legend>
            ${d.kept.map(
              (x) => html`<div class="ex"><span>${x.name}</span>
                <button class="btn text sm" @click=${() => this._save({ unkeep: x.domain })}>${t.askAgain}</button></div>`,
            )}
          </fieldset>`
        : nothing}
      <div class="actions">
        <button class="btn outline" @click=${this._all}>${t.allSettings}</button>
        <span class="spacer"></span>
        <button class="btn" ?disabled=${this._busy || !(dr.threshold >= 1 && dr.threshold <= 99)}
          @click=${() =>
            this._save({
              device_integrations: dr.devices,
              battery_integrations: dr.batteries.filter((b) => dr.devices.includes(b)),
              battery_threshold: dr.threshold,
              ...(dr.offlineAfter !== null ? { unavailable_minutes: dr.offlineAfter } : {}),
              ...(dr.media !== null ? { ignore_media_devices: dr.media } : {}),
            })}>
          ${this._busy ? t.saving : t.save}
        </button>
      </div>`;
  }

  private _monitors(): TemplateResult {
    const t = this.t;
    const dr = this._draft!;
    const addTag = () => {
      const tag = this._tag.trim().toLowerCase();
      if (tag && !dr.tags.includes(tag)) this._draft = { ...dr, tags: [...dr.tags, tag] };
      this._tag = "";
    };
    return html`<fieldset>
        <legend>${t.settingsShow}</legend>
        ${(["all", "tags", "none"] as const).map(
          (s) => html`<label class="check"><input type="radio" name="scope" .checked=${dr.scope === s}
            @change=${() => (this._draft = { ...dr, scope: s })} /><span>${t.settingsScope[s]}</span></label>`,
        )}
      </fieldset>
      ${dr.scope === "tags"
        ? html`<div class="field">
            <span>${t.settingsTags}</span>
            <div class="chips">
              ${dr.tags.map(
                (tag) => html`<span class="chip tone-neutral">${tag}<button class="x" aria-label=${t.removeTag(tag)}
                  @click=${() => (this._draft = { ...dr, tags: dr.tags.filter((x) => x !== tag) })}>${icon(ICONS.close)}</button></span>`,
              )}
              <input class="tag-in" .value=${this._tag} aria-label=${t.settingsTags} placeholder=${t.addTag}
                @input=${(e: Event) => (this._tag = (e.target as HTMLInputElement).value)}
                @keydown=${(e: KeyboardEvent) => {
                  if (e.key === "Enter") {
                    e.preventDefault();
                    addTag();
                  }
                }} @blur=${addTag} />
            </div>
          </div>`
        : nothing}
      <label class="check"><input type="checkbox" .checked=${dr.hosts} @change=${(e: Event) => (this._draft = { ...dr, hosts: (e.target as HTMLInputElement).checked })} /><span>${t.settingsHosts}</span></label>
      <div class="actions">
        <button class="btn outline" @click=${this._all}>${t.allSettings}</button>
        <span class="spacer"></span>
        <button class="btn" ?disabled=${this._busy} @click=${() => this._save({ monitor_scope: dr.scope, monitor_tags: dr.tags, show_hosts: dr.hosts })}>${this._busy ? t.saving : t.save}</button>
      </div>`;
  }

  private _menu(): TemplateResult {
    const t = this.t;
    const item = (label: string, sub: string, go: () => void) =>
      html`<button class="mi" @click=${go}><span><span class="mt">${label}</span><span class="ms">${sub}</span></span>${icon(ICONS.chevronRight)}</button>`;
    return html`<div class="menu">
      ${item(t.settingsHealthTitle, t.settingsHealthSub, () => (this._section = "device_health"))}
      ${item(t.settingsMonitorsTitle, t.settingsMonitorsSub, () => (this._section = "monitors"))}
      ${item(t.settingsWatchesTitle, t.settingsWatchesSub, this._all)}
      ${item(t.allSettings, t.allSettingsSub, this._all)}
    </div>`;
  }

  protected override render(): TemplateResult {
    const t = this.t;
    const title = this._section === "device_health" ? t.settingsHealthTitle : this._section === "monitors" ? t.settingsMonitorsTitle : t.settingsTitle;
    return html`<dialog aria-labelledby="wf-s-title" @close=${() => (this._section = "menu")}>
      <header>
        ${this._section !== "menu"
          ? html`<button class="icon-btn" aria-label=${t.back} title=${t.back} @click=${() => {
              this._reset();
              this._section = "menu";
            }}>${icon(ICONS.chevronLeft)}</button>`
          : html`<span class="status-icon">${icon(ICONS.settings)}</span>`}
        <h2 id="wf-s-title">${title}</h2>
        <button class="icon-btn" aria-label=${t.close} title=${t.close} @click=${() => this.close()}>${icon(ICONS.close)}</button>
      </header>
      <div class="body" tabindex="0" role="region" aria-labelledby="wf-s-title">
        ${!this._data || !this._draft ? nothing : this._section === "device_health" ? this._deviceHealth() : this._section === "monitors" ? this._monitors() : this._menu()}
      </div>
    </dialog>`;
  }

  static override styles = [
    baseStyles,
    css`
      dialog {
        width: min(600px, calc(100vw - 24px));
        max-height: min(86vh, 860px);
        padding: 0;
        border: 0;
        border-radius: var(--ha-dialog-border-radius, 24px);
        background: var(--ha-dialog-surface-background, var(--card-background-color, #fff));
        color: var(--wf-text);
        box-shadow: 0 24px 64px rgba(0, 0, 0, 0.35);
      }
      dialog[open] {
        display: flex;
        flex-direction: column;
      }
      dialog::backdrop {
        background: rgba(0, 0, 0, 0.45);
      }
      header {
        display: flex;
        align-items: center;
        gap: 10px;
        padding: 16px 12px 8px 20px;
      }
      header h2 {
        flex: 1;
        margin: 0;
        font-size: 20px;
        font-weight: 400;
      }
      .body {
        overflow: auto;
        padding: 4px 24px 20px;
      }
      .body:focus-visible {
        outline: 2px solid var(--wf-primary);
        outline-offset: -2px;
      }
      .lead {
        margin: 0 0 12px;
        color: var(--wf-text2);
        font-size: var(--wf-fs-s);
        line-height: 1.45;
      }
      .quick {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        gap: 6px;
        margin-bottom: 12px;
        font-size: var(--wf-fs-s);
        color: var(--wf-text2);
      }
      .two {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
        gap: 12px;
      }
      fieldset {
        margin: 0 0 12px;
        padding: 8px 12px;
        border: 1px solid var(--wf-divider);
        border-radius: 12px;
        min-width: 0;
      }
      legend {
        padding: 0 4px;
        font-size: var(--wf-fs-s);
        font-weight: var(--wf-fw-medium);
      }
      .check {
        display: flex;
        align-items: center;
        gap: 8px;
        min-height: 32px;
        font-size: var(--wf-fs-s);
        overflow-wrap: anywhere;
      }
      .check input {
        width: 18px;
        height: 18px;
        flex: none;
        accent-color: var(--wf-primary);
      }
      .field {
        display: grid;
        gap: 6px;
        margin: 0 0 12px;
        font-size: var(--wf-fs-s);
      }
      .field select {
        justify-self: start;
        min-width: 120px;
        padding: 6px 8px;
        border: 1px solid var(--wf-divider);
        border-radius: 8px;
        background: var(--card-background-color, transparent);
        color: var(--wf-text);
        font: inherit;
      }
      .ex.done .until {
        color: var(--wf-ok);
      }
      .until {
        color: var(--wf-text2);
      }
      .num input {
        width: 72px;
        padding: 6px 8px;
        border: 1px solid var(--wf-divider);
        border-radius: 8px;
        background: transparent;
        color: var(--wf-text);
        font: inherit;
      }
      .chips {
        display: flex;
        flex-wrap: wrap;
        gap: 6px;
        align-items: center;
      }
      .chip .x {
        display: inline-grid;
        place-items: center;
        width: 18px;
        height: 18px;
        padding: 0;
        border: 0;
        background: none;
        color: inherit;
        cursor: pointer;
      }
      .chip .x .icon {
        width: 12px;
        height: 12px;
      }
      .tag-in {
        flex: 1;
        min-width: 120px;
        padding: 6px 8px;
        border: 1px solid var(--wf-divider);
        border-radius: 8px;
        background: transparent;
        color: var(--wf-text);
        font: inherit;
      }
      .ex {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 8px;
        font-size: var(--wf-fs-s);
      }
      .actions {
        display: flex;
        flex-wrap: wrap;
        gap: 8px;
        margin-top: 16px;
      }
      .spacer {
        flex: 1;
      }
      .menu {
        display: grid;
        gap: 4px;
      }
      .mi {
        display: flex;
        align-items: center;
        gap: 12px;
        width: 100%;
        padding: 12px;
        border: 0;
        border-radius: 12px;
        background: none;
        color: var(--wf-text);
        font: inherit;
        text-align: start;
        cursor: pointer;
      }
      .mi:hover,
      .mi:focus-visible {
        background: color-mix(in srgb, var(--wf-primary) 10%, transparent);
        outline: none;
      }
      .mi > span {
        flex: 1;
        display: grid;
        gap: 2px;
      }
      .mt {
        font-weight: var(--wf-fw-medium);
      }
      .ms {
        font-size: var(--wf-fs-s);
        color: var(--wf-text2);
      }
      @media (max-width: 540px) {
        dialog {
          width: 100vw;
          max-width: 100vw;
          max-height: 92vh;
          margin: auto 0 0;
          border-radius: 20px 20px 0 0;
        }
      }
    `,
  ];
}

/** Finds or makes the settings dialog inside `root` and opens it. */
export function openSettings(root: DocumentFragment | HTMLElement, hass: HomeAssistant, entryId: string | null | undefined, section: SettingsSection = "menu"): void {
  let el = root.querySelector("watchfor-settings") as WatchforSettings | null;
  if (!el) {
    el = document.createElement("watchfor-settings") as WatchforSettings;
    root.appendChild(el);
  }
  void el.show(hass, entryId, section);
}
