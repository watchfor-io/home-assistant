/*
 * "Ignore" on a device health line (admins): a tiny menu of plain choices that fit the item, applied at
 * once through the admin-only settings command - no confirmation, because each one can be undone. The
 * line then reads "<name> - not checked any more · Undo" for a few seconds (a "ghost" row, kept even
 * after the item leaves the report) and slides away.
 */

import { css, html, LitElement, nothing, type TemplateResult } from "lit";
import { type GoneStrings, goneStrings } from "./gone-i18n";
import type { DetailItem } from "./groups";
import { toast } from "./ha";
import type { Strings } from "./i18n";
import { icon, ICONS } from "./icons";
import { setSettings } from "./settings";
import { baseStyles } from "./styles";
import { isSystemKind, type SystemStrings, systemStrings } from "./system-i18n";
import type { HomeAssistant } from "./types";

/** Battery thresholds "Alert only below N %" offers. */
export const BATTERY_STEPS = [5, 10, 15, 20, 25, 30] as const;
/** How long the line offers Undo before it slides away. */
export const UNDO_MS = 8000;
const LEAVE_MS = 300;

export interface IgnoreContext {
  admin: boolean;
  /** Only device health has these settings. */
  health: boolean;
  /** The battery threshold now (%). */
  threshold: number;
  /** Watched devices per integration (of the problems). */
  integrations: Record<string, { name: string; devices: number }>;
}

export interface IgnoreChoice {
  id: "media" | "only" | "device" | "snooze" | "integration" | "below" | "replaced" | "battery" | "dont_watch" | "entry_back" | "entry_24h" | "entry_good" | "sensor_back" | "sensor_24h" | "sensor_good" | "errors_calm" | "errors_good" | "addon_running" | "addon_good";
  label: string;
  /** A second line ("applies to all batteries"). */
  sub?: string;
  changes: Record<string, unknown>;
  /** What the line says afterwards, with Undo. */
  done: string;
}

/** The largest standard step below the battery's level, if it is lower than the threshold now. */
export function batteryStep(level: number | null | undefined, threshold: number): number | null {
  if (typeof level !== "number" || !Number.isFinite(level)) return null;
  const below = BATTERY_STEPS.filter((s) => s < level);
  const step = below.length ? below[below.length - 1]! : null;
  return step !== null && step < threshold ? step : null;
}

/**
 * "Stop checking" one line: a battery leaves only its battery entity (the device's offline check
 * stays); an offline device leaves as a device (or as its entity when it has none).
 */
export function stopCheckingChanges(x: Pick<DetailItem, "kind" | "deviceId" | "entityId">): Record<string, unknown> | null {
  if (x.kind === "battery") return x.entityId ? { exclude_entity: x.entityId } : null;
  return x.deviceId ? { exclude_device: x.deviceId } : x.entityId ? { exclude_entity: x.entityId } : null;
}

/** The toast after "Stop checking" one line: a battery says only its battery stopped being checked. */
export function stoppedCheckingText(x: Pick<DetailItem, "kind" | "name">, t: Strings): string {
  return x.kind === "battery" ? t.stoppedCheckingBattery(x.name) : t.stoppedChecking(x.name);
}

/** A failing integration's name as the card shows it: "Hue Bridge · Philips Hue" (its title, then what it is). */
export function entryLabel(x: Pick<DetailItem, "name" | "title">): string {
  const title = (x.title ?? "").trim();
  if (!title || x.name.toLowerCase().includes(title.toLowerCase())) return x.name;
  return `${title} · ${x.name}`;
}

/**
 * A failing integration (0.6.5): ignored until it works again, for 24 hours, or for good. In any watch that lists it
 * (System health or Device health); each is undone from Ignored & paused or the Undo right after.
 */
export function entryChoices(x: DetailItem, g: GoneStrings): IgnoreChoice[] {
  if (!x.entryId) return [];
  const name = entryLabel(x);
  return [
    { id: "entry_back", label: g.ignoreUntilBack, sub: g.ignoreUntilBackSub, changes: { snooze_config_entry: x.entryId }, done: g.ghostUntilBack(name) },
    { id: "entry_24h", label: g.ignoreFor24h, changes: { snooze_config_entry: x.entryId, snooze_hours: 24 }, done: g.ghostFor24h(name) },
    { id: "entry_good", label: g.ignoreForGood, sub: g.ignoreForGoodSub, changes: { exclude_config_entry: x.entryId }, done: g.ghostForGood(name) },
  ];
}

/**
 * A watch that can't check (0.7): its sensors aren't counted while they can't report, until they report again, for
 * 24 hours, or for good (the failing integration's menu, for sensors). Undone from Ignored & paused or the Undo.
 */
export function sensorChoices(x: DetailItem, g: GoneStrings): IgnoreChoice[] {
  const ids = x.sensorIds ?? [];
  if (!ids.length) return [];
  return [
    { id: "sensor_back", label: g.ignoreUntilBack, sub: g.ignoreUntilBackSub, changes: { snooze_sensor: ids }, done: x.ignoredTexts?.back ?? g.ghostUntilBack(x.name) },
    { id: "sensor_24h", label: g.ignoreFor24h, changes: { snooze_sensor: ids, snooze_hours: 24 }, done: x.ignoredTexts?.day ?? g.ghostFor24h(x.name) },
    { id: "sensor_good", label: g.ignoreForGood, sub: g.ignoreForGoodSub, changes: { ignore_sensor: ids }, done: x.ignoredTexts?.good ?? g.ghostForGood(x.name) },
  ];
}

/**
 * System health, 0.7.2: an integration's error spike is ignored until it calms down (released by itself) or for good;
 * a stopped app until it runs again or for good. Undone from Ignored & paused or the Undo.
 */
export function systemChoices(x: DetailItem, g: GoneStrings, s: SystemStrings): IgnoreChoice[] {
  if (!x.key) return [];
  if (x.kind === "error_spike") {
    return [
      { id: "errors_calm", label: s.ignoreUntilCalm, sub: s.ignoreUntilCalmSub, changes: { snooze_error_log: x.key }, done: s.ghostUntilCalm(x.name) },
      { id: "errors_good", label: g.ignoreForGood, sub: g.ignoreForGoodSub, changes: { ignore_error_log: x.key }, done: g.ghostForGood(x.name) },
    ];
  }
  return [
    { id: "addon_running", label: s.ignoreUntilRunning, sub: s.ignoreUntilRunningSub, changes: { snooze_addon: x.key }, done: s.ghostUntilRunning(x.name) },
    { id: "addon_good", label: g.ignoreForGood, sub: g.ignoreForGoodSub, changes: { ignore_addon: x.key }, done: g.ghostForGood(x.name) },
  ];
}

/**
 * A stopped app's own page in Home Assistant (admins). 0.7.3: its slug as the Supervisor has it, a dot too
 * ("e92a3241_paradox_alarm_interface_3.x"), one path segment.
 */
export function appPage(slug: string): string {
  return `/config/app/${encodeURIComponent(slug)}/info`;
}

/** The menu for one line, in the order people want them; empty when there is nothing to offer. */
export function ignoreChoices(x: DetailItem, ctx: IgnoreContext, t: Strings, g?: GoneStrings): IgnoreChoice[] {
  if (x.entryId) return ctx.admin && g ? entryChoices(x, g) : [];
  if (x.sensorIds) return ctx.admin && g ? sensorChoices(x, g) : [];
  // 0.7.2: in System health (any admin; not device health's settings).
  if (isSystemKind(x.kind)) return ctx.admin ? systemChoices(x, g ?? goneStrings(t.lang), systemStrings(t.lang)) : [];
  if (!ctx.admin || !ctx.health || x.members) return [];
  if (x.kind === "battery") {
    if (!x.entityId) return [];
    const out: IgnoreChoice[] = [];
    const step = batteryStep(x.num, x.threshold ?? ctx.threshold);
    if (step !== null) out.push({ id: "below", label: t.ignoreBelow(step), sub: t.ignoreBelowSub, changes: { battery_threshold: step }, done: t.ghostBelow(step) });
    out.push({ id: "replaced", label: t.ignoreUntilReplaced, changes: { snooze_battery: x.entityId }, done: t.ghostUntilReplaced(x.name) });
    out.push({ id: "battery", label: t.ignoreStopBattery, changes: stopCheckingChanges(x)!, done: t.ghostBatteryStopped(x.name) });
    return out;
  }
  if (x.kind !== "offline") return [];
  const out: IgnoreChoice[] = [];
  const stop = stopCheckingChanges(x);
  if (!stop) return [];
  const kind = mediaKind(x.hint);
  if (kind) {
    out.push({ id: "media", label: t.ignoreMedia, changes: { ignore_media_devices: true }, done: t.ghostMedia });
    out.push({ id: "only", label: t.ignoreOnlyThis(kind), changes: stop, done: t.ghostStopped(x.name) });
  } else {
    out.push({ id: "device", label: t.ignoreStopDevice, changes: stop, done: t.ghostStopped(x.name) });
  }
  if (x.deviceId) out.push({ id: "snooze", label: t.ignoreUntilOnline, changes: { snooze_device: x.deviceId }, done: t.ghostUntilOnline(x.name) });
  const integration = x.integration ? ctx.integrations[x.integration] : undefined;
  if (x.integration && integration && integration.devices > 1) {
    out.push({ id: "integration", label: t.ignoreAllOf(integration.name), changes: { exclude_device_integration: x.integration }, done: t.ghostIntegration(integration.name) });
  }
  return out;
}

export function mediaKind(hint: string | null | undefined): "tv" | "speaker" | "console" | null {
  return hint === "tv" || hint === "speaker" || hint === "console" ? hint : null;
}

/** The context for a device health watch's lines. */
export function ignoreContext(w: { id?: unknown; integrations?: IgnoreContext["integrations"] | null; battery_threshold?: number | null }, admin: boolean): IgnoreContext {
  return {
    admin,
    health: w.id === "device_health",
    threshold: typeof w.battery_threshold === "number" ? w.battery_threshold : 20,
    integrations: w.integrations ?? {},
  };
}

/** The line's identity across reloads (a failing integration's entry, its device, its entity, 0.7.2 its Ignore key). */
export function lineKey(x: Pick<DetailItem, "deviceId" | "entityId" | "name" | "entryId" | "key">): string {
  return x.entryId ? `c:${x.entryId}` : x.deviceId ? `d:${x.deviceId}` : x.entityId ? `e:${x.entityId}` : x.key ? `k:${x.key}` : `n:${x.name}`;
}

/* ------------------------------------------------------------------ */
/* Ghost lines: "<name> - not checked any more · Undo", shared by every view. */

export interface Ghost {
  /** The watch item's key (which row it belongs to). */
  watchKey: string;
  line: string;
  entryId: string | null;
  text: string;
  undo: Record<string, unknown> | null;
  leaving: boolean;
  /** Where the line was, so it stays in place after the item leaves the report. */
  index: number;
  /**
   * 0.7.5: the Needs attention row it was ignored on, when the watch has several (one of Device health's checks:
   * "devices_offline", "batteries_low"), so it stays on that row after the line leaves the report.
   */
  group?: string;
}

/** The lines with the ghosts of those that left, each where it was. */
export function withGhosts<T>(rows: T[], ghosts: Ghost[], keyOf: (row: T) => string): (T | Ghost)[] {
  const keys = new Set(rows.map(keyOf));
  const out: (T | Ghost)[] = [...rows];
  for (const g of [...ghosts].filter((x) => !keys.has(x.line)).sort((a, b) => a.index - b.index)) {
    out.splice(Math.min(g.index, out.length), 0, g);
  }
  return out;
}

export function isGhost(x: unknown): x is Ghost {
  return !!x && typeof x === "object" && "watchKey" in x && "line" in x && "leaving" in x;
}

const ghostMap = new Map<string, Ghost>();
const listeners = new Set<() => void>();
const timers = new Map<string, ReturnType<typeof setTimeout>[]>();

function notify(): void {
  for (const fn of listeners) fn();
}

export function onGhosts(fn: () => void): () => void {
  listeners.add(fn);
  return () => listeners.delete(fn);
}

export function ghostsOf(watchKey: string): Ghost[] {
  return [...ghostMap.values()].filter((g) => g.watchKey === watchKey);
}

export function ghostFor(watchKey: string, line: string): Ghost | undefined {
  return ghostMap.get(`${watchKey}|${line}`);
}

function clearTimers(id: string): void {
  for (const h of timers.get(id) ?? []) clearTimeout(h);
  timers.delete(id);
}

export function addGhost(g: Omit<Ghost, "leaving">, ms = UNDO_MS): void {
  const id = `${g.watchKey}|${g.line}`;
  clearTimers(id);
  ghostMap.set(id, { ...g, leaving: false });
  timers.set(id, [
    setTimeout(() => {
      const cur = ghostMap.get(id);
      if (cur) ghostMap.set(id, { ...cur, leaving: true });
      notify();
    }, ms),
    setTimeout(() => dropGhost(g.watchKey, g.line), ms + LEAVE_MS),
  ]);
  notify();
}

export function dropGhost(watchKey: string, line: string): void {
  const id = `${watchKey}|${line}`;
  clearTimers(id);
  if (ghostMap.delete(id)) notify();
}

/** For tests. */
export function resetGhosts(): void {
  for (const id of [...timers.keys()]) clearTimers(id);
  ghostMap.clear();
  notify();
}

/**
 * Fired (bubbling, inside the host's shadow tree) the moment a choice is picked, before Home Assistant answers: a
 * host can show the result at once (the Batteries view) and take it back if `done` says it failed.
 */
export const IGNORE_APPLY_EVENT = "watchfor-ignore-apply";

export interface IgnoreApplyDetail {
  entryId: string | null;
  watchKey: string;
  item: DetailItem;
  choice: IgnoreChoice;
  /** true once applied; false after an error (already said in a toast). */
  done: Promise<boolean>;
}

/** Apply a choice; the line turns into its ghost (with Undo) on success. */
export async function applyIgnore(
  node: HTMLElement,
  hass: HomeAssistant,
  entryId: string | null,
  watchKey: string,
  x: DetailItem,
  choice: IgnoreChoice,
  t: Strings,
  index = 0,
  group = "",
): Promise<boolean> {
  // The line may be gone by the time an error comes back (a host that shows the result at once re-renders it): the
  // error is still said, from where the line was.
  const root = node.getRootNode();
  try {
    const r = await setSettings(hass, entryId, choice.changes);
    addGhost({ watchKey, line: lineKey(x), entryId, text: choice.done, undo: r.undo ?? null, index, ...(group ? { group } : {}) });
    return true;
  } catch (err) {
    toast(node.isConnected ? node : root, t.actionFailed(err && typeof err === "object" && "message" in err ? String((err as { message: unknown }).message) : String(err)));
    return false;
  }
}

export async function undoGhost(node: HTMLElement, hass: HomeAssistant, g: Ghost, t: Strings): Promise<void> {
  dropGhost(g.watchKey, g.line);
  if (!g.undo) return;
  try {
    const r = await setSettings(hass, g.entryId, g.undo);
    // A setting changed since this Ignore: it stays as it is now.
    if (r.skipped?.length) toast(node, t.undoSkipped);
  } catch (err) {
    toast(node, t.actionFailed(err && typeof err === "object" && "message" in err ? String((err as { message: unknown }).message) : String(err)));
  }
}

/** The ghost line's content (the host provides the <li>); 0.7.4: a host can take its Undo (to show it at once). */
export function ghostLine(node: HTMLElement, hass: HomeAssistant | undefined, g: Ghost, t: Strings, undo?: (g: Ghost) => void): TemplateResult {
  return html`${icon(ICONS.ok)}<span class="dn ghost-t" role="status">${g.text}</span>${g.undo && hass
    ? html`<button class="btn text sm undo" @click=${() => (undo ? undo(g) : void undoGhost(node, hass, g, t))}>${t.undo}</button>`
    : html`<span></span>`}`;
}

/* ------------------------------------------------------------------ */

/**
 * The "Ignore" button and its menu (a popover in the top layer, so a scrolling list never clips it).
 * The host shows it on row hover / focus on a desktop; on touch it is always there.
 */
export class WatchforIgnore extends LitElement {
  static override properties = {
    hass: { attribute: false },
    entryId: { attribute: false },
    watchKey: { attribute: false },
    item: { attribute: false },
    index: { attribute: false },
    ctx: { attribute: false },
    t: { attribute: false },
    g: { attribute: false },
    caption: { attribute: false },
    choices: { attribute: false },
    more: { type: Boolean },
    look: { type: String, reflect: true },
    group: { attribute: false },
    links: { attribute: false },
    _busy: { state: true },
    open: { type: Boolean, reflect: true },
  };
  declare hass: HomeAssistant | undefined;
  declare entryId: string | null;
  declare watchKey: string;
  declare item: DetailItem | undefined;
  declare index: number;
  declare ctx: IgnoreContext | undefined;
  declare t: Strings | undefined;
  /** 0.6.5: the words for a failing integration's choices. */
  declare g: GoneStrings | undefined;
  /** 0.7: a line at the top of the menu (and its name): "Ignore this sensor in all watches (2)". */
  declare caption: string;
  /** 0.7.4: the menu's choices, when the host picks them (the Batteries table's ⋯ menu, its Ignore without "Don't watch"). */
  declare choices: IgnoreChoice[] | undefined;
  /** 0.7.4: a "⋯" button (More actions), not "Ignore". */
  declare more: boolean;
  /**
   * 0.7.5, Needs attention: "Ignore ▾" in words at every width, as a text button on its row ("row") or a small
   * outlined one on a device's line ("line"); "" keeps the eye icon with its word from 700 px.
   */
  declare look: "" | "row" | "line";
  /** 0.7.5: the Needs attention row the line is on (see Ghost.group). */
  declare group: string;
  /** 0.7.5: links at the top of a ⋯ menu ("Open in WatchFor" on a phone), before the Ignore choices. */
  declare links: { label: string; href: string }[] | undefined;
  declare _busy: boolean;
  declare open: boolean;

  constructor() {
    super();
    this.entryId = null;
    this.watchKey = "";
    this.caption = "";
    this.index = 0;
    this._busy = false;
    this.open = false;
    this.more = false;
    this.look = "";
    this.group = "";
  }

  private get _choices(): IgnoreChoice[] {
    if (this.choices) return this.choices;
    return this.item && this.ctx && this.t ? ignoreChoices(this.item, this.ctx, this.t, this.g) : [];
  }

  private _menu(): HTMLElement | null {
    return this.renderRoot.querySelector<HTMLElement>(".menu");
  }

  private _toggle = (): void => {
    const menu = this._menu();
    const btn = this.renderRoot.querySelector<HTMLElement>("button.ign");
    if (!menu || !btn) return;
    if (this.open) {
      menu.hidePopover?.();
      return;
    }
    menu.showPopover?.();
    // Under the button, kept inside the window.
    const r = btn.getBoundingClientRect();
    const w = menu.offsetWidth;
    const h = menu.offsetHeight;
    const left = Math.max(8, Math.min(r.right - w, window.innerWidth - w - 8));
    const below = r.bottom + 4 + h <= window.innerHeight - 8;
    menu.style.left = `${left}px`;
    menu.style.top = `${below ? r.bottom + 4 : Math.max(8, r.top - h - 4)}px`;
    menu.querySelector<HTMLElement>("[role=menuitem]")?.focus();
  };

  private _toggled = (e: Event): void => {
    const opened = (e as ToggleEvent).newState === "open";
    this.open = opened;
    if (!opened && this.shadowRoot?.activeElement?.closest?.(".menu")) {
      this.renderRoot.querySelector<HTMLElement>("button.ign")?.focus();
    }
  };

  private _keys = (e: KeyboardEvent): void => {
    if (e.key !== "ArrowDown" && e.key !== "ArrowUp" && e.key !== "Home" && e.key !== "End") return;
    e.preventDefault();
    const items = [...this.renderRoot.querySelectorAll<HTMLElement>(".menu [role=menuitem]")];
    const at = items.indexOf(this.shadowRoot?.activeElement as HTMLElement);
    const next = e.key === "Home" ? 0 : e.key === "End" ? items.length - 1 : (at + (e.key === "ArrowDown" ? 1 : items.length - 1)) % items.length;
    items[next]?.focus();
  };

  private async _choose(c: IgnoreChoice): Promise<void> {
    if (!this.hass || !this.item || !this.t || this._busy) return;
    this._busy = true;
    this._menu()?.hidePopover?.();
    const done = applyIgnore(this, this.hass, this.entryId, this.watchKey, this.item, c, this.t, this.index, this.group);
    this.dispatchEvent(
      new CustomEvent<IgnoreApplyDetail>(IGNORE_APPLY_EVENT, { bubbles: true, detail: { entryId: this.entryId, watchKey: this.watchKey, item: this.item, choice: c, done } }),
    );
    try {
      await done;
    } finally {
      this._busy = false;
    }
  }

  protected override render(): TemplateResult | typeof nothing {
    const t = this.t;
    const choices = this.item ? this._choices : [];
    const links = this.more ? (this.links ?? []) : [];
    if (!t || (!choices.length && !links.length)) return nothing;
    const what = this.more ? t.moreActions : t.ignore;
    const name = this.item?.name ?? "";
    const label = name ? `${what}${t.colon}${name}` : what;
    const face = this.more
      ? icon(ICONS.more)
      : this.look
        ? html`<span class="lbl on">${t.ignore}</span>${icon(ICONS.menuDown, "icon caret")}`
        : html`${icon(ICONS.hide)}<span class="lbl">${t.ignore}</span>`;
    return html`<button class="ign ${this.more ? "more" : ""}" type="button" ?disabled=${this._busy} title=${this.more ? t.moreActions : t.ignoreTitle} aria-label=${label}
        aria-haspopup="menu" aria-expanded=${this.open ? "true" : "false"} @click=${this._toggle}>
        ${face}
      </button>
      <div class="menu" popover="auto" role="menu" aria-label=${this.caption && name ? `${this.caption}${t.colon}${name}` : label} @toggle=${this._toggled} @keydown=${this._keys}>
        ${links.map(
          (l) => html`<a role="menuitem" class="mi link" href=${l.href} target="_blank" rel="noopener noreferrer" @click=${() => this._menu()?.hidePopover?.()}>
            <span class="mt">${icon(ICONS.open, "icon mo")}${l.label}</span>
          </a>`,
        )}
        ${links.length && choices.length ? html`<div class="mcap sep" aria-hidden="true">${name ? `${t.ignore}${t.colon}${name}` : t.ignore}</div>` : nothing}
        ${this.caption ? html`<div class="mcap" aria-hidden="true">${this.caption}</div>` : nothing}
        ${choices.map(
          (c) => html`<button type="button" role="menuitem" class="mi" data-choice=${c.id} @click=${() => void this._choose(c)}>
            <span class="mt">${c.label}</span>${c.sub ? html`<span class="ms">${c.sub}</span>` : nothing}
          </button>`,
        )}
      </div>`;
  }

  static override styles = [
    baseStyles,
    css`
      :host {
        display: inline-flex;
        justify-self: end;
      }
      button.ign {
        position: relative;
        display: inline-flex;
        align-items: center;
        gap: 6px;
        min-height: 32px;
        padding: 0 10px;
        border: 0;
        border-radius: 999px;
        background: none;
        color: var(--wf-text2);
        font: inherit;
        font-size: var(--wf-fs-s);
        cursor: pointer;
      }
      /* A 44 px touch target without a bigger look. */
      button.ign::before {
        content: "";
        position: absolute;
        inset: -6px -2px;
      }
      button.ign:hover,
      :host([open]) button.ign {
        background: color-mix(in srgb, var(--wf-text) 8%, transparent);
        color: var(--wf-text);
      }
      button.ign .icon {
        width: 18px;
        height: 18px;
      }
      /* 0.7.4: the ⋯ button: a round 32 px icon button. */
      button.ign.more {
        justify-content: center;
        width: 32px;
        padding: 0;
      }
      .lbl {
        display: none;
      }
      @media (min-width: 700px) {
        .lbl {
          display: inline;
        }
      }
      /* 0.7.5, Needs attention: "Ignore ▾" in words at every width, in the primary colour. */
      .lbl.on {
        display: inline;
      }
      :host([look="row"]) button.ign,
      :host([look="line"]) button.ign {
        gap: 2px;
        color: color-mix(in srgb, var(--wf-primary) 72%, var(--wf-text));
        font-weight: var(--wf-fw-medium);
      }
      :host([look="row"]) button.ign {
        min-height: 36px;
        padding: 0 8px 0 14px;
        font-size: var(--wf-fs-m);
      }
      /* 32 px (44 with the ::before's reach): a finger's target on a phone's line. */
      :host([look="line"]) button.ign {
        min-height: 32px;
        padding: 0 4px 0 12px;
        box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--wf-primary) 55%, transparent);
      }
      :host([look="row"]) button.ign:hover,
      :host([look="line"]) button.ign:hover,
      :host([look="row"][open]) button.ign,
      :host([look="line"][open]) button.ign {
        background: color-mix(in srgb, var(--wf-primary) 10%, transparent);
        color: color-mix(in srgb, var(--wf-primary) 72%, var(--wf-text));
      }
      button.ign .caret {
        width: 18px;
        height: 18px;
      }
      a.mi {
        text-decoration: none;
        box-sizing: border-box;
      }
      .mi .mo {
        width: 18px;
        height: 18px;
        margin-inline-end: 8px;
        vertical-align: -4px;
        color: color-mix(in srgb, var(--wf-primary) 72%, var(--wf-text));
      }
      .mcap.sep {
        margin-top: 4px;
        padding-top: 8px;
        border-top: 1px solid var(--wf-divider);
      }
      .menu {
        position: fixed;
        inset: auto;
        margin: 0;
        padding: 6px;
        min-width: 220px;
        max-width: min(340px, calc(100vw - 16px));
        border: 1px solid var(--wf-divider);
        border-radius: 12px;
        background: var(--card-background-color, var(--primary-background-color, #fff));
        color: var(--wf-text);
        box-shadow: 0 8px 28px rgb(0 0 0 / 22%);
      }
      .mcap {
        padding: 6px 12px 4px;
        font-size: var(--wf-fs-s);
        color: var(--wf-text2);
      }
      .mi {
        display: flex;
        flex-direction: column;
        align-items: flex-start;
        gap: 2px;
        width: 100%;
        min-height: 44px;
        justify-content: center;
        padding: 8px 12px;
        border: 0;
        border-radius: 8px;
        background: none;
        color: inherit;
        font: inherit;
        text-align: left;
        cursor: pointer;
      }
      .mi:hover,
      .mi:focus-visible {
        background: color-mix(in srgb, var(--wf-text) 7%, transparent);
      }
      .mt {
        font-size: var(--wf-fs-m);
      }
      .ms {
        font-size: var(--wf-fs-s);
        color: var(--wf-text2);
      }
    `,
  ];
}
