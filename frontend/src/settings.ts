/*
 * WatchFor settings from the dashboard (administrators). Home Assistant can't open an integration's
 * options flow at a given step from a card, so a few settings are changed here through the
 * integration's admin-only `watchfor/settings/*` commands (same rules as Configure, then a reload).
 * Everything else stays in Configure: "All settings in Home Assistant".
 *
 * 0.6.5: System health's own section (what it counts, the integrations it leaves out), and the watches: the list,
 * and adding a found sensor or a built-in check in one click (any other rule is still Configure › Add a watch).
 */

import { css, html, LitElement, nothing, type TemplateResult } from "lit";
import { statusSource } from "./data";
import { absoluteTime } from "./format";
import { goneStrings, type GoneStrings } from "./gone-i18n";
import { languageOf, navigate, toast } from "./ha";
import { strings, type Strings } from "./i18n";
import { icon, ICONS } from "./icons";
import { dbText } from "./host";
import { hostStrings } from "./host-i18n";
import { hostChanges, hostDraft, hostDraftDirty, hostDraftValid, renderHostSettings, SYSTEM_MONITOR_ADD, type HostDraft, type HostSettings } from "./host-settings";
import { numberLocale } from "./format";
import { baseStyles } from "./styles";
import type { HomeAssistant } from "./types";
import type { WatchGetResult } from "./watch-edit";
import type { WatchforWatchEditor } from "./watch-editor";
import { editorStrings } from "./watch-editor-i18n";
import { foundText, presetName, suggestionName } from "./watch-names";
import { showDialog } from "./open-dialogs";

export type SettingsSection = "menu" | "device_health" | "monitors" | "system_health" | "watches" | "add_watch" | "host" | "edit_watch";

/** A watch in the dialog's list ("Your watches"): its name, its state in words, and where its settings are. */
export interface WatchRow {
  id: string;
  name: string;
  state: string;
  /**
   * A built-in check with its own section here, a watch of your own its editor ("edit_watch", 0.7.1); else Home
   * Assistant's Configure (null: nothing to change).
   */
  section: SettingsSection | "ha" | null;
  /** QA 0.7: a watch of your own whose sensors are gone: its sensor picker (in its own dialog). */
  pick?: () => void;
}

/** `watchfor/watches/catalog` (0.6.5): what this home can watch in one click. */
export interface WatchCatalog {
  entry_id: string;
  found: { key: string; label: string; found: string; preview: string; count: number }[];
  builtin: { key: string; label: string }[];
  can_write: boolean;
}

/** Where "Edit this watch" goes for a watch (0.6.5): its own section here, Configure for the rest, or nowhere. */
export function watchSettingsSection(id: string, kind?: string | null): WatchRow["section"] {
  if (id === "device_health" || id === "zigbee") return "device_health";
  if (id === "system_health") return "system_health";
  // "Home Assistant online" has nothing to change.
  if (id === "alive") return null;
  // 0.7.1: a watch of your own has its editor right here.
  if (kind === "custom") return "edit_watch";
  // Backups (its age): Configure in Home Assistant (no link opens an options flow).
  return "ha";
}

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
  /** 0.6.5+: System health's own settings and the integrations it leaves out (until: null = for good). */
  system_health?: {
    update_days: number;
    integration_grace_minutes: number;
    ignored: { id: string; name: string; until: string | null }[];
  };
  /** 0.7+: the limits of the machine Home Assistant runs on. */
  host?: HostSettings;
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
  /** The way back when the command doesn't say (e.g. "Ask again" → keep watching). */
  undo?: Record<string, unknown>;
}

/** System health's left-out integrations: for good ("Count it again"), or until back / a time ("Stop ignoring"). */
export function systemRows(d: NonNullable<SettingsPayload["system_health"]>, t: Strings, g: GoneStrings, when: (iso: string) => string): LeftOutRow[] {
  return d.ignored.map((x) =>
    x.until === null
      ? { key: `xi:${x.id}`, name: x.name, reason: t.excludedByYou, action: g.countAgain, changes: { include_config_entry: x.id }, done: t.rowIncluded }
      : {
          key: `xs:${x.id}`,
          name: x.name,
          reason: x.until === "until_loaded" ? g.untilBack : g.untilTime(when(x.until)),
          action: g.stopIgnoring,
          changes: { unsnooze_config_entry: x.id },
          done: t.rowIncluded,
        },
  );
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
    updateDays: d.system_health ? d.system_health.update_days : null,
    media: typeof d.device_health.ignore_media === "boolean" ? d.device_health.ignore_media : null,
    scope: d.monitors.scope,
    tags: [...d.monitors.tags],
    hosts: d.monitors.show_hosts,
    host: d.host ? hostDraft(d.host) : null,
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
    _catalog: { state: true },
    _added: { state: true },
    _stack: { state: true },
    _ask: { state: true },
    _watch: { state: true },
    _watchErr: { state: true },
    _watchTitle: { state: true },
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
    updateDays: number | null;
    host: HostDraft | null;
  } | null;
  declare _busy: boolean;
  /** Lines changed right here, with their Undo (null when there is nothing to undo). */
  declare _done: Map<string, Record<string, unknown> | null>;
  declare _tag: string;
  /** 0.6.5: what can be added in one click (null: not read yet or not available). */
  declare _catalog: WatchCatalog | null;
  /** Added right here ("Water leak added"), by key. */
  declare _added: Set<string>;
  /** 0.6.6: the steps the person came through ("‹" goes back one; closing closes them all). */
  declare _stack: SettingsSection[];
  /** 0.6.6: leaving with unsaved edits waits for Save or Discard ("close" or "back"). */
  declare _ask: "close" | "back" | null;
  /** 0.7.1, the watch editor: the watch as read (null while reading), why it can't be read, its name once saved. */
  declare _watch: WatchGetResult | null;
  declare _watchErr: "not_found" | "failed" | null;
  declare _watchTitle: string | null;
  /** The watch the editor is for. */
  private _watchId: string | null = null;
  /** The dialog this one was opened from (a watch's Details): "‹" on the first step returns to it. */
  private _onBack: (() => void) | null = null;
  hass: HomeAssistant | undefined;
  private _entryId: string | null = null;
  /** The watches of this entry, for "Your watches" (from the card that opened the dialog). */
  private _watches: WatchRow[] = [];
  /** QA 0.7: the watch "Edit this watch" came for: shown highlighted, in view and focused. */
  private _focus: string | null = null;

  constructor() {
    super();
    this._section = "menu";
    this._data = null;
    this._draft = null;
    this._busy = false;
    this._done = new Map();
    this._tag = "";
    this._catalog = null;
    this._added = new Set();
    this._stack = [];
    this._ask = null;
    this._watch = null;
    this._watchErr = null;
    this._watchTitle = null;
  }

  private get g(): GoneStrings {
    return goneStrings(languageOf(this.hass));
  }

  private get t(): Strings {
    return strings(languageOf(this.hass));
  }

  get isOpen(): boolean {
    return !!this.renderRoot?.querySelector("dialog")?.open;
  }

  /** Opens at a section; without the settings commands it goes to the integration's page instead. */
  async show(
    hass: HomeAssistant,
    entryId: string | null | undefined,
    section: SettingsSection = "menu",
    watches: WatchRow[] = [],
    back: (() => void) | null = null,
    focus: string | null = null,
  ): Promise<void> {
    this.hass = hass;
    this._focus = focus;
    this._stack = [];
    this._ask = null;
    this._onBack = back;
    this._entryId = entryId ?? null;
    this._section = section;
    this._done = new Map();
    this._data = null;
    this._watches = watches;
    this._added = new Set();
    this._catalog = null;
    if (section === "edit_watch") {
      // 0.7.1: a watch of your own, from its dialog: only the watch is read (anyone may see it; admins change it).
      this._watchId = focus;
      this._focus = null;
      await this._loadWatch();
      await this.updateComplete;
      const d = this.renderRoot.querySelector("dialog");
      showDialog(d);
      this._focusBody();
      return;
    }
    try {
      const data = await hass.callWS<SettingsPayload>({ type: "watchfor/settings/get", ...(entryId ? { entry_id: entryId } : {}) });
      this._data = data;
      this._entryId = data.entry_id;
      this._reset();
    } catch {
      navigate(integrationPath(entryId));
      return;
    }
    if (section === "watches" || section === "add_watch") void this._loadCatalog();
    await this.updateComplete;
    const d = this.renderRoot.querySelector("dialog");
    showDialog(d);
    const row = focus ? this.renderRoot.querySelector<HTMLElement>(".ex.focused") : null;
    if (row) {
      row.scrollIntoView({ block: "nearest" });
      row.focus({ preventScroll: true });
    }
  }

  private async _loadCatalog(): Promise<void> {
    if (!this.hass || this._catalog) return;
    try {
      this._catalog = await this.hass.callWS<WatchCatalog>({ type: "watchfor/watches/catalog", ...(this._entryId ? { entry_id: this._entryId } : {}) });
    } catch {
      // An older integration: only "Something else" (Configure) is offered.
      this._catalog = { entry_id: this._entryId ?? "", found: [], builtin: [], can_write: true };
    }
  }

  private _go(section: SettingsSection): void {
    this._stack = [...this._stack, this._section];
    this._ask = null;
    this._section = section;
    if (section === "watches" || section === "add_watch") void this._loadCatalog();
  }

  /** 0.7.1: "Change" on a watch of your own in the list: its editor, one step further ("‹" comes back). */
  private _openEditor(id: string): void {
    this._watchId = id;
    this._watch = null;
    this._watchErr = null;
    this._watchTitle = null;
    this._go("edit_watch");
    void this._loadWatch().then(() => this._focusBody());
  }

  private async _loadWatch(): Promise<void> {
    const id = this._watchId;
    if (!this.hass || !id) return;
    this._watch = null;
    this._watchErr = null;
    try {
      const r = await this.hass.callWS<WatchGetResult>({ type: "watchfor/watches/get", ...(this._entryId ? { entry_id: this._entryId } : {}), watch_id: id });
      if (this._watchId !== id) return;
      if (r.entry_id) this._entryId = r.entry_id;
      this._watch = r;
    } catch (err) {
      if (this._watchId !== id) return;
      const code = err && typeof err === "object" && "code" in err ? String((err as { code: unknown }).code) : "";
      this._watchErr = code === "not_found" ? "not_found" : "failed";
    }
  }

  private _editor(): WatchforWatchEditor | null {
    return this.renderRoot?.querySelector("watchfor-watch-editor") as WatchforWatchEditor | null;
  }

  /** A step just shown: the focus goes to its content (a keyboard goes on from there; no field grabs a phone's keyboard). */
  private _focusBody(): void {
    void this.updateComplete.then(() => this.renderRoot.querySelector<HTMLElement>(".body")?.focus());
  }

  /** Saved in the editor: its new name (the title, the list) right away; the card follows with the reload. */
  private _watchSaved = (ev: CustomEvent<{ watch: { id: string; name: string } }>): void => {
    const w = ev.detail.watch;
    this._watchTitle = w.name;
    this._watches = this._watches.map((x) => (x.id === w.id ? { ...x, name: w.name } : x));
    // QA 0.7.1: the tile, Needs attention and the details too, before the integration's reload reports it.
    if (this.hass) statusSource(this.hass).renameWatch(w.id, w.name);
  };

  /** Add a found sensor or turn a built-in check on; the entry reloads and the card follows. */
  private async _add(kind: "suggestion" | "preset", key: string, label: string): Promise<void> {
    if (!this.hass || this._busy) return;
    const g = this.g;
    this._busy = true;
    try {
      await this.hass.callWS({ type: "watchfor/watches/add", ...(this._entryId ? { entry_id: this._entryId } : {}), [kind]: key });
      this._added = new Set(this._added).add(`${kind}:${key}`);
      toast(this, g.added(label));
    } catch (err) {
      const code = err && typeof err === "object" && "code" in err ? String((err as { code: unknown }).code) : "";
      toast(
        this,
        code === "read_only" ? g.readOnly : this.t.actionFailed(err && typeof err === "object" && "message" in err ? String((err as { message: unknown }).message) : String(err)),
      );
    } finally {
      this._busy = false;
    }
  }

  close(): void {
    this.renderRoot.querySelector("dialog")?.close();
  }

  /** What Save sends for the step shown (null: nothing to save there). */
  private _changes(): Record<string, unknown> | null {
    const dr = this._draft;
    const d = this._data;
    if (!dr || !d) return null;
    switch (this._section) {
      case "device_health":
        return {
          device_integrations: dr.devices,
          battery_integrations: dr.batteries.filter((b) => dr.devices.includes(b)),
          battery_threshold: dr.threshold,
          ...(dr.offlineAfter !== null ? { unavailable_minutes: dr.offlineAfter } : {}),
          ...(dr.media !== null ? { ignore_media_devices: dr.media } : {}),
        };
      case "monitors":
        return { monitor_scope: dr.scope, monitor_tags: dr.tags, show_hosts: dr.hosts };
      case "system_health":
        return { update_days: dr.updateDays ?? d.system_health?.update_days ?? 7 };
      case "host":
        return dr.host && hostDraftValid(dr.host) ? hostChanges(dr.host) : null;
      default:
        return null;
    }
  }

  /** Edits on the step shown that aren't saved (0.6.6: leaving asks first). */
  get dirty(): boolean {
    if (this._section === "edit_watch") return !!this._editor()?.dirty;
    const dr = this._draft;
    if (!dr || !this._data) return false;
    const base = settingsDraft(this._data);
    const same = (a: readonly string[], b: readonly string[]) => [...a].sort().join("\n") === [...b].sort().join("\n");
    switch (this._section) {
      case "device_health":
        return !same(dr.devices, base.devices) || !same(dr.batteries, base.batteries) || dr.threshold !== base.threshold || dr.offlineAfter !== base.offlineAfter || dr.media !== base.media;
      case "monitors":
        return dr.scope !== base.scope || !same(dr.tags, base.tags) || dr.hosts !== base.hosts || this._tag.trim() !== "";
      case "system_health":
        return dr.updateDays !== base.updateDays;
      case "host":
        return !!dr.host && !!base.host && hostDraftDirty(dr.host, base.host);
      default:
        return false;
    }
  }

  /**
   * Leave the step shown (0.6.6): "back" one step (or to the dialog this one came from), or "close" the whole
   * dialog. With unsaved edits it asks first, in the dialog: "Unsaved changes · Discard · Save".
   */
  private _leave(kind: "close" | "back"): void {
    if (this.dirty) {
      this._ask = kind;
      void this.updateComplete.then(() => this.renderRoot.querySelector<HTMLElement>(".unsaved .btn:not(.text)")?.focus());
      return;
    }
    this._doLeave(kind);
  }

  private _doLeave(kind: "close" | "back"): void {
    this._ask = null;
    if (kind === "back" && this._stack.length) {
      this._reset();
      const from = this._section === "edit_watch" ? this._watchId : null;
      this._section = this._stack[this._stack.length - 1]!;
      this._stack = this._stack.slice(0, -1);
      // Back from a watch's editor: its row's Change has the focus again.
      if (from) void this.updateComplete.then(() => this.renderRoot.querySelector<HTMLElement>(`button[data-wid="${CSS.escape(from)}"]`)?.focus());
      return;
    }
    const back = kind === "back" ? this._onBack : null;
    this.close();
    back?.();
  }

  /** A click on the backdrop (outside the dialog's box) leaves like Escape. */
  private _backdrop = (ev: MouseEvent): void => {
    const d = ev.currentTarget as HTMLDialogElement;
    if (ev.target !== d) return;
    const r = d.getBoundingClientRect();
    if (ev.clientX < r.left || ev.clientX > r.right || ev.clientY < r.top || ev.clientY > r.bottom) this._leave("close");
  };

  private _escape = (ev: Event): void => {
    ev.preventDefault();
    // The editor's sensor list closes first.
    if (this._section === "edit_watch" && this._editor()?.closeList()) return;
    this._leave("close");
  };

  private _closed = (): void => {
    this._section = "menu";
    this._stack = [];
    this._ask = null;
    this._tag = "";
    this._watch = null;
    this._watchErr = null;
    this._watchTitle = null;
    this._watchId = null;
    this._reset();
  };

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

  /** "Unsaved changes · Save" in the editor: saved, then on the way out; a field that's wrong keeps you here. */
  private async _saveEditor(): Promise<void> {
    const kind = this._ask ?? "close";
    const ed = this._editor();
    this._ask = null;
    if (ed && (await ed.save())) this._doLeave(kind);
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
      this._done = new Map(this._done).set(r.key, res.undo ?? r.undo ?? null);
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
            ${d.kept.map((x) =>
              // 0.6.5: in place with Undo, like the other rows (it used to save and close the dialog).
              this._row({ key: `k:${x.domain}`, name: x.name, reason: "", action: t.askAgain, changes: { unkeep: x.domain }, done: t.rowIncluded, undo: { keep_watching: x.domain } }),
            )}
          </fieldset>`
        : nothing}
      <div class="actions">
        <button class="btn outline" @click=${this._all}>${t.allSettings}</button>
        <span class="spacer"></span>
        <button class="btn" ?disabled=${this._busy || !(dr.threshold >= 1 && dr.threshold <= 99)}
          @click=${() => this._save(this._changes()!)}>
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
        <button class="btn" ?disabled=${this._busy} @click=${() => this._save(this._changes()!)}>${this._busy ? t.saving : t.save}</button>
      </div>`;
  }

  private _body(): TemplateResult {
    switch (this._section) {
      case "device_health":
        return this._deviceHealth();
      case "monitors":
        return this._monitors();
      case "system_health":
        return this._data?.system_health ? this._systemHealth() : this._menu();
      case "watches":
      case "add_watch":
        return this._watchesSection(this._section === "add_watch");
      case "host":
        return this._data?.host ? this._hostSection() : this._menu();
      default:
        return this._menu();
    }
  }

  /** 0.7.1: a watch of your own (read-only with why, for someone who can't change it). */
  private _editWatch(): TemplateResult {
    const es = editorStrings(languageOf(this.hass));
    if (this._watchErr) {
      return html`<p class="lead" role="alert">${this._watchErr === "not_found" ? es.notFound : es.loadFailed}</p>
        ${this.hass?.user?.is_admin ? html`<div class="actions"><button class="btn outline" @click=${this._all}>${this.t.allSettings}</button></div>` : nothing}`;
    }
    if (!this._watch) return html`<p class="lead" aria-busy="true">${es.loading}</p>`;
    return html`<watchfor-watch-editor .hass=${this.hass} .data=${this._watch} .entryId=${this._entryId}
      .onAll=${this.hass?.user?.is_admin ? this._all : null} @watchfor-watch-saved=${this._watchSaved}></watchfor-watch-editor>`;
  }

  /** 0.7: the limits of the machine Home Assistant runs on (or why there is nothing to read here). */
  private _hostSection(): TemplateResult {
    const t = this.t;
    const hs = hostStrings(languageOf(this.hass));
    const data = this._data!.host!;
    const dr = this._draft!;
    const numLoc = numberLocale(this.hass?.locale, languageOf(this.hass));
    const form = renderHostSettings({
      hs,
      data,
      draft: dr.host ?? hostDraft(data),
      busy: this._busy,
      set: (next) => (this._draft = { ...dr, host: next }),
      gb: (bytes) => dbText(bytes, hs, numLoc),
      addSystemMonitor: () => {
        this.close();
        navigate(SYSTEM_MONITOR_ADD);
      },
    });
    if (!data.available) return form;
    const changes = this._changes();
    return html`${form}
      <div class="actions">
        <button class="btn outline" @click=${this._all}>${t.allSettings}</button>
        <span class="spacer"></span>
        <button class="btn" ?disabled=${this._busy || !changes} @click=${() => changes && this._save(changes)}>${this._busy ? t.saving : t.save}</button>
      </div>`;
  }

  /** System health (0.6.5): what it counts, after how many days an update counts, and the integrations left out. */
  private _systemHealth(): TemplateResult {
    const t = this.t;
    const g = this.g;
    const d = this._data!.system_health!;
    const dr = this._draft!;
    const rows = systemRows(d, t, g, (iso) => absoluteTime(iso, this.hass?.locale) ?? iso);
    const days = dr.updateDays ?? d.update_days;
    return html`<p class="lead">${g.systemLead(d.integration_grace_minutes)}</p>
      <label class="field">
        <span>${g.updateDays}</span>
        <span class="num"><input type="number" min="1" max="365" .value=${String(days)}
          @input=${(e: Event) => (this._draft = { ...dr, updateDays: Number((e.target as HTMLInputElement).value) })} /></span>
      </label>
      ${rows.length
        ? html`<fieldset>
            <legend>${g.leftOutIntegrations}</legend>
            ${rows.map((r) => this._row(r))}
          </fieldset>`
        : nothing}
      <div class="actions">
        <button class="btn outline" @click=${this._all}>${t.allSettings}</button>
        <span class="spacer"></span>
        <button class="btn" ?disabled=${this._busy || !(days >= 1 && days <= 365)} @click=${() => this._save(this._changes()!)}>
          ${this._busy ? t.saving : t.save}
        </button>
      </div>`;
  }

  /**
   * The watches (0.6.5): "Your watches" with where each one's settings are, then what can be added in one click —
   * sensors found that nothing watches yet and built-in checks that are off — and "Something else" (Configure).
   * "Add a watch" opens it without the list.
   */
  private _watchesSection(addOnly: boolean): TemplateResult {
    const t = this.t;
    const g = this.g;
    const c = this._catalog;
    // 0.7.1 QA: built-in checks and suggestions named in the user's language (Home Assistant sends its own).
    const lang = languageOf(this.hass);
    const blocked = c && !c.can_write ? g.readOnly : null;
    const addRow = (kind: "suggestion" | "preset", key: string, label: string, sub: string, verb: string) => {
      const done = this._added.has(`${kind}:${key}`);
      return html`<div class="ex add ${done ? "done" : ""}">
        <span><span class="xn">${label}</span>${sub ? html` <span class="until">· ${sub}</span>` : nothing}</span>
        ${done
          ? html`<span class="added" role="status">${icon(ICONS.check)}${g.added(label)}</span>`
          : html`<button class="btn outline sm" ?disabled=${this._busy || !!blocked} aria-label=${`${verb}${t.colon}${label}`}
              @click=${() => void this._add(kind, key, label)}>${verb}</button>`}
      </div>`;
    };
    return html`${!addOnly && this._watches.length
        ? html`<fieldset>
            <legend>${g.yourWatches}</legend>
            ${this._watches.map(
              (w) => html`<div class="ex ${w.id === this._focus ? "focused" : ""} ${w.section === "edit_watch" && w.pick ? "two" : ""}" tabindex=${w.id === this._focus ? "-1" : nothing}>
                <span><span class="xn">${w.name}</span> <span class="until">· ${w.state}</span></span>
                ${w.section === "edit_watch"
                  ? // 0.7.1: a watch of your own: its editor here (and its sensor picker when its sensors are gone).
                    html`<span class="xb">${w.pick
                      ? html`<button class="btn text sm" aria-label=${`${g.chooseSensors}${t.colon}${w.name}`} @click=${() => {
                          this.close();
                          w.pick?.();
                        }}>${g.chooseSensors}</button>`
                      : nothing}<button class="btn text sm" data-wid=${w.id} aria-label=${`${t.change}${t.colon}${w.name}`} @click=${() => this._openEditor(w.id)}>${t.change}</button></span>`
                  : w.section === "ha"
                  ? // A watch of your own: changed here only by its sensors (when they're gone); anything else is
                    // "Something else" below (Home Assistant's Configure), never a second way out per row.
                    w.pick
                    ? html`<button class="btn text sm" aria-label=${`${g.chooseSensors}${t.colon}${w.name}`} @click=${() => {
                        this.close();
                        w.pick?.();
                      }}>${g.chooseSensors}</button>`
                    : nothing
                  : w.section
                    ? html`<button class="btn text sm" aria-label=${`${t.change}${t.colon}${w.name}`} @click=${() => this._go(w.section as SettingsSection)}>${t.change}</button>`
                    : nothing}
              </div>`,
            )}
          </fieldset>`
        : nothing}
      ${blocked ? html`<p class="lead" role="note">${blocked}</p>` : nothing}
      <fieldset>
        <legend>${g.foundInHome}</legend>
        ${!c
          ? html`<div class="ex"><span class="until">…</span></div>`
          : c.found.length
            ? c.found.map((x) =>
                addRow("suggestion", x.key, suggestionName(x.key, lang) ?? x.label, [foundText(x.key, x.count, lang) ?? x.found, x.preview].filter(Boolean).join(" · "), g.addThis),
              )
            : html`<div class="ex"><span class="until">${g.nothingNew}</span></div>`}
      </fieldset>
      ${c?.builtin.length
        ? html`<fieldset>
            <legend>${g.builtInOff}</legend>
            ${c.builtin.map((x) => addRow("preset", x.key, presetName(x.key, lang) ?? x.label, "", g.turnOn))}
          </fieldset>`
        : nothing}
      <div class="ex else">
        <span><span class="xn">${g.somethingElse}</span><span class="until sub">${g.somethingElseSub}</span></span>
        <a class="btn text sm" href=${integrationPath(this._entryId)} @click=${(ev: Event) => {
          ev.preventDefault();
          this._all();
        }}>${t.openInHa}</a>
      </div>`;
  }

  private _menu(): TemplateResult {
    const t = this.t;
    const item = (label: string, sub: string, go: () => void) =>
      html`<button class="mi" @click=${go}><span><span class="mt">${label}</span><span class="ms">${sub}</span></span>${icon(ICONS.chevronRight)}</button>`;
    return html`<div class="menu">
      ${item(t.settingsWatchesTitle, `${this.g.foundInHome} · ${this.g.builtInOff}`, () => this._go("watches"))}
      ${item(t.settingsHealthTitle, t.settingsHealthSub, () => this._go("device_health"))}
      ${this._data?.system_health ? item(this.g.systemTitle, this.g.settingsSystemSub, () => this._go("system_health")) : nothing}
      ${this._data?.host ? item(hostStrings(languageOf(this.hass)).settingsTitle, hostStrings(languageOf(this.hass)).settingsSub, () => this._go("host")) : nothing}
      ${item(t.settingsMonitorsTitle, t.settingsMonitorsSub, () => this._go("monitors"))}
      ${item(t.allSettings, t.allSettingsSub, this._all)}
    </div>`;
  }

  protected override render(): TemplateResult {
    const t = this.t;
    const g = this.g;
    const titles: Record<SettingsSection, string> = {
      menu: t.settingsTitle,
      device_health: t.settingsHealthTitle,
      monitors: t.settingsMonitorsTitle,
      system_health: g.systemTitle,
      watches: g.watchesTitle,
      add_watch: g.addWatchTitle,
      host: hostStrings(languageOf(this.hass)).settingsTitle,
      edit_watch: this._watchTitle ?? this._watch?.watch.name ?? this._watches.find((w) => w.id === this._watchId)?.name ?? editorStrings(languageOf(this.hass)).title,
    };
    const title = titles[this._section];
    // "‹" only when there is somewhere to go back to: a step before this one, or the dialog it came from.
    const canBack = this._stack.length > 0 || !!this._onBack;
    return html`<dialog aria-labelledby="wf-s-title" @close=${this._closed} @cancel=${this._escape} @click=${this._backdrop}>
      <header>
        ${canBack
          ? html`<button class="icon-btn back" aria-label=${t.back} title=${t.back} @click=${() => this._leave("back")}>${icon(ICONS.chevronLeft)}</button>`
          : html`<span class="status-icon">${icon(ICONS.settings)}</span>`}
        <h2 id="wf-s-title">${title}</h2>
        <button class="icon-btn" aria-label=${t.close} title=${t.close} @click=${() => this._leave("close")}>${icon(ICONS.close)}</button>
      </header>
      ${this._ask
        ? html`<div class="unsaved" role="alert">
            <span>${g.unsavedChanges}</span>
            <span class="spacer"></span>
            <button class="btn text sm" @click=${() => {
              const kind = this._ask ?? "close";
              this._reset();
              this._tag = "";
              this._doLeave(kind);
            }}>${g.discard}</button>
            <button class="btn sm" ?disabled=${this._busy} @click=${() => {
              if (this._section === "edit_watch") {
                void this._saveEditor();
                return;
              }
              const c = this._changes();
              if (c) void this._save(c);
            }}>${this._busy ? t.saving : t.save}</button>
          </div>`
        : nothing}
      <div class="body" tabindex="0" role="region" aria-labelledby="wf-s-title">
        ${this._section === "edit_watch" ? this._editWatch() : !this._data || !this._draft ? nothing : this._body()}
      </div>
    </dialog>`;
  }

  static override styles = [
    baseStyles,
    css`
      dialog {
        /* 0.7.4 (owner): as wide as Batteries, so an integration's name and count stay on one line. */
        width: var(--wf-dialog-wide);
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
        /* Half tone, half text: AA contrast (4.5:1) at this small size in light and dark. */
        color: color-mix(in srgb, var(--wf-ok) 55%, var(--wf-text));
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
      /* 0.7: a limit per line ("Alert at 90 % for 15 min"); wraps on a phone. */
      .hrow {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        gap: 6px 16px;
        font-size: var(--wf-fs-s);
      }
      .hin {
        display: inline-flex;
        align-items: center;
        gap: 8px;
      }
      .hin .check {
        min-height: 0;
      }
      .num input:disabled {
        opacity: 0.5;
      }
      /* 0.6.6: leaving with unsaved edits asks here, never silently. */
      .unsaved {
        display: flex;
        align-items: center;
        gap: 8px;
        margin: 0 20px 4px;
        padding: 8px 8px 8px 12px;
        border-radius: 10px;
        background: color-mix(in srgb, var(--wf-warn) 14%, transparent);
        font-size: var(--wf-fs-s);
      }
      .ex {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 8px;
        /* 0.7.4: a line without a button (a watch Home Assistant changes) as tall as one with "Change": even rows. */
        min-height: 32px;
        font-size: var(--wf-fs-s);
      }
      /* 0.6.5: the watches: a name, what it is or why, and one action. */
      .ex.add,
      .ex.else {
        min-height: 40px;
      }
      .ex .xn {
        color: var(--wf-text);
        font-weight: var(--wf-fw-medium);
      }
      /* QA 0.7: the watch "Edit this watch" came for (focused without a mouse ring). */
      .ex.focused {
        margin: 0 -8px;
        padding: 4px 8px;
        border-radius: 10px;
        background: color-mix(in srgb, var(--primary-color, #03a9f4) 12%, transparent);
        outline: none;
      }
      .ex .until.sub {
        display: block;
      }
      /* 0.7.1: a watch of your own's row: Choose sensors (when they're gone) and Change, as a pair (under the name
         when they don't fit beside it). */
      .ex .xb {
        display: inline-flex;
        gap: 4px;
      }
      .ex.two {
        flex-wrap: wrap;
      }
      .ex.two .xb {
        margin-inline-start: auto;
      }
      .ex .added {
        display: inline-flex;
        align-items: center;
        gap: 6px;
        color: var(--wf-ok);
        white-space: nowrap;
      }
      .ex .added .icon {
        width: 16px;
        height: 16px;
      }
      .ex.else {
        margin-top: 12px;
        padding-top: 12px;
        border-top: 1px solid var(--wf-divider);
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
export function openSettings(
  root: DocumentFragment | HTMLElement,
  hass: HomeAssistant,
  entryId: string | null | undefined,
  section: SettingsSection = "menu",
  watches: WatchRow[] = [],
  back: (() => void) | null = null,
  focus: string | null = null,
): void {
  let el = root.querySelector("watchfor-settings") as WatchforSettings | null;
  if (!el) {
    el = document.createElement("watchfor-settings") as WatchforSettings;
    root.appendChild(el);
  }
  void el.show(hass, entryId, section, watches, back, focus);
}
