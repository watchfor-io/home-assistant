/* <watchfor-detail>: the detail dialog (native <dialog>, so focus trap, Esc and focus return come from the browser). */

import { LitElement, css, html, nothing, type TemplateResult } from "lit";
import { hasGoneFacts } from "./gone";
import { goneStrings, groupAdvice } from "./gone-i18n";
import { pendingSentence, watchStateWord } from "./pending";
import { alarmOffline, cantCheck, heldLine } from "./cant-check";
import { watchNames } from "./item-phrase";
import { glueText } from "./nbsp";
import { homeIncidentLead } from "./incident-lead";
import { cantCheckStrings } from "./cant-check-i18n";
import { downsample, historyDays, historySeries, sparkline, uptimeBar } from "./charts";
import { askWaiting, fetchHistory, fetchLatest, historySupported, type LatestPayload } from "./data";
import { formatMetric } from "./metrics";
import { absoluteTime, clockTime, compactDuration, formatPercent, formatResponseTime, formatUptime, hour12Of, numberLocale, prettyTarget, profileTimes, relativeTime, shortDate } from "./format";
import { coordinatorAdvice, detailSummary, expiryMonitor, expiryTone, quietItems, rowDevices, sinceLabel, watchDetails, watchIconKey, withSeverity, type DetailItem } from "./groups";
import { languageOf, moreInfo, navigate, openUrl, safeUrl, toast } from "./ha";
import { strings, type Strings } from "./i18n";
import { icon, ICONS, monitorTypeIcon, severityIcon, WATCH_ICONS } from "./icons";
import { automateOptions, automateTarget, automationDraft, navigatePath, openAutomationEditor, type AutomateTarget } from "./automate";
import { confirmIn, type WatchforConfirm } from "./confirm";
import { missedDeadline, missedLine } from "./deadline";
import { incidentWhen } from "./incident-when";
import { appPage, ghostFor, ghostLine, ghostsOf, ignoreContext, isGhost, lineKey, mediaKind, onGhosts, withGhosts, type Ghost } from "./ignore";
import { integrationPath, openSettings, setSettings, leftOutChip, watchSettingsSection, type WatchRow } from "./settings";
import { hasResponseTime, isCritical, isRunTime, itemIncident, severityTone, type Item } from "./model";
import { stillFailing, type IncidentRow } from "./overview";
import { baseStyles } from "./styles";
import { batteryRowWord, rowCodeWords, rowName } from "./row-words";
import { TidyRow, tidyRowStyles } from "./tidy-row";
import { isSystemKind, systemStrings } from "./system-i18n";
import type { HistoryPayload, HomeAssistant, WfAccess, WfWatch } from "./types";
import { accessNote, accessOf } from "./access";
import { editorStrings } from "./watch-editor-i18n";
import { markResolved, pinned, togglePin } from "./viewstate";
import { heldWordFor } from "./watch-names";
import { zigbeeHeldLine, zigbeeHeldState } from "./zigbee-held";
import { alertsOffStrings, renderAlertsOffNote, showsAlertsOff } from "./alerts-off";
import { okMark, statusWords } from "./status-words";
import { showDialog } from "./open-dialogs";

/** 0.7.2 QA final: a watch OK on the rest with some of it held by a Zigbee coordinator away ("Not checked: 6 of 7"). */
function partlyHeld(i: Item, lang: string): boolean {
  return i.kind === "watches" && i.watchState === "ok" && zigbeeHeldState(i.w, lang) !== null;
}

/** `watchfor/watch/incidents` (0.6.6): a home watch's own incidents of the last 30 days, newest first. */
export interface WatchIncidents {
  watch: string;
  supported: boolean;
  total: number;
  all_url?: string | null;
  error?: string | null;
  /** 0.7.3: with error "rate_limited", seconds until it may ask again (asked again by itself). */
  retry_after?: number | null;
  incidents: {
    id: number | string;
    title?: string | null;
    rule_name?: string | null;
    /** 0.7.3: the check it is about (one of the watch's check_keys); null from an older integration or WatchFor. */
    check_key?: string | null;
    /** 0.7.3 review: `reason` is the home's own words (see WfIncident). */
    home_words?: boolean | null;
    /** 0.7.3 QA: see WfIncident. */
    lang?: string | null;
    missed_time?: string | null;
    reason?: string | null;
    severity?: string | null;
    status?: string | null;
    started_at?: string | null;
    resolved_at?: string | null;
    url?: string | null;
  }[];
}

/** The item's home monitor (a home's watch lists its incidents) and what its connection may change (0.7). */
export interface DetailOpts {
  homeMonitorId?: string | null;
  access?: WfAccess | null;
  /** QA 0.7: the "Your watches" rows (for a watch of your own's "Edit this watch"). */
  watchRows?: () => WatchRow[];
  /** 0.7.1: the home's Alerting page in WatchFor (administrators only), for a check turned off there. */
  alertingUrl?: string | null;
}

export class WatchforDetail extends LitElement {
  static override properties = {
    _item: { state: true },
    _h24: { state: true },
    _h30: { state: true },
    _scoped: { state: true },
    _wInc: { state: true },
    _busy: { state: true },
    _pins: { state: true },
    _openIncidents: { state: true },
    _autoOpen: { state: true },
    _latest: { state: true },
  };
  /** undefined while loading; null when there's nothing to show (older integration, error). */
  declare _latest: LatestPayload | null | undefined;
  declare _autoOpen: boolean;
  declare _openIncidents: IncidentRow[];
  declare _item: Item | null;
  declare _h24: HistoryPayload | null;
  declare _h30: HistoryPayload | null;
  /**
   * 0.6.5, a watch of a home: the rule names of its checks. Its incidents are the home monitor's with those names,
   * and the home's uptime isn't this watch's (not shown). Null otherwise.
   */
  declare _scoped: string[] | null;
  /** 0.6.6, a home's watch: its incidents (undefined while reading, null when they can't be read). */
  declare _wInc: WatchIncidents | null | undefined;
  /** What the dialog last showed (Settings' "‹" opens it again). */
  private _last: { item: Item; incidents: IncidentRow[]; opts: DetailOpts } | null = null;
  /** 0.7: what the item's connection may change in WatchFor. */
  private _access: WfAccess = "write";
  private _alertingUrl: string | null = null;
  declare _busy: string;
  declare _pins: string[];
  hass: HomeAssistant | undefined;
  private _confirming = "";
  /** 0.7.1: a new number each time it opens (a server's charts are read again then, never in the poll). */
  private _opened = 0;

  constructor() {
    super();
    this._item = null;
    this._h24 = null;
    this._h30 = null;
    this._scoped = null;
    this._busy = "";
    this._pins = [];
    this._openIncidents = [];
    this._autoOpen = false;
    this._latest = null;
  }

  private _unGhosts: (() => void) | null = null;

  override connectedCallback(): void {
    super.connectedCallback();
    // Lines just ignored (with Undo) come and go.
    this._unGhosts = onGhosts(() => this.requestUpdate());
  }

  override disconnectedCallback(): void {
    super.disconnectedCallback();
    this._unGhosts?.();
    this._unGhosts = null;
    this._footer.detach();
  }

  /** 0.7.1: the footer's buttons on one line, or in whole rows (never one alone). */
  private _footer = new TidyRow();

  protected override updated(): void {
    this._footer.attach(this.renderRoot.querySelector<HTMLElement>("footer"));
  }

  private get t(): Strings {
    return strings(languageOf(this.hass));
  }

  /** "Choose sensors" (0.6.5): once open, go straight to the watch's sensor picker. */
  async focusPicker(): Promise<boolean> {
    await this.updateComplete;
    const gone = this.renderRoot.querySelector("watchfor-gone") as (HTMLElement & { pickFirst?: () => Promise<boolean> }) | null;
    return gone?.pickFirst ? gone.pickFirst() : false;
  }

  /** Open for an item; a monitor's history (24 h + 30 d) is fetched now, only for this monitor. */
  show(item: Item, hass: HomeAssistant, incidents: IncidentRow[] = [], opts: DetailOpts = {}): void {
    this.hass = hass;
    this._access = accessOf({ access: opts.access ?? null });
    this._alertingUrl = opts.alertingUrl ?? null;
    this._autoOpen = false;
    this._opened++;
    this._item = item;
    this._openIncidents = incidents;
    this._h24 = null;
    this._h30 = null;
    this._pins = pinned();
    this._latest = null;
    // 0.7.3: what this dialog reads is a person's click: a short wait keeps its loading state and asks again by
    // itself while the same item is open (data.ts, askWaiting), never "Couldn't load" or nothing after one click.
    const opened = this._opened;
    const alive = (): boolean => this._opened === opened && this._item?.key === item.key;
    if (item.kind === "monitors") {
      this._latest = undefined;
      void askWaiting(() => fetchLatest(hass, item.id, item.entryId), { alive }).then((p) => {
        if (alive()) this._latest = p && !p.error ? p : null;
      });
    }
    this._last = { item, incidents, opts };
    // A home's watch: its own incidents (warnings too) from the home monitor's list (0.6.6).
    const names = item.kind === "watches" ? (item.w.check_names ?? []).filter((n) => typeof n === "string" && n) : [];
    const home = item.kind === "watches" && names.length > 0 && !!opts.homeMonitorId;
    this._scoped = home ? names : null;
    this._wInc = undefined;
    if (home && item.kind === "watches") {
      const watch = String(item.w.id);
      const ask = (): Promise<WatchIncidents | null> =>
        hass.callWS<WatchIncidents>({ type: "watchfor/watch/incidents", watch, ...(item.entryId ? { entry_id: item.entryId } : {}) }).catch(() => null);
      void askWaiting(ask, { alive }).then((r) => {
        if (alive()) this._wInc = r;
      });
    }
    const monitorId = item.kind === "monitors" ? item.id : null;
    if (monitorId && historySupported()) {
      if (item.kind === "monitors" && hasResponseTime(item.m)) {
        void askWaiting(() => fetchHistory(hass, monitorId, item.entryId, "24h", Date.now(), { onDemand: true }), { alive }).then((p) => {
          if (alive()) this._h24 = p && !p.error ? p : { monitor_id: monitorId };
        });
      }
      void askWaiting(() => fetchHistory(hass, monitorId, item.entryId, "30d", Date.now(), { onDemand: true }), { alive }).then((p) => {
        if (alive()) this._h30 = p && !p.error ? p : { monitor_id: monitorId };
      });
    }
    void this.updateComplete.then(() => {
      const d = this.renderRoot.querySelector("dialog");
      showDialog(d);
    });
  }

  /** Settings' "‹" (0.6.6): back to this dialog, as it was. */
  private _reopen = (): void => {
    const last = this._last;
    if (last && this.hass) this.show(last.item, this.hass, last.incidents, last.opts);
  };

  /** Fresh data for the item that is open (same key): status and incidents update, history stays. */
  refresh(item: Item, incidents: IncidentRow[]): void {
    if (!this._item || this._item.key !== item.key) return;
    this._item = item;
    this._openIncidents = incidents;
    // The incident a Resolve confirmation asks about is gone (resolved elsewhere): stop asking.
    const still = incidents.some((r) => String(r.id) === this._confirming) || String(itemIncident(item)?.id ?? "") === this._confirming;
    if (this._confirming && !still) this.renderRoot.querySelector<WatchforConfirm>("watchfor-confirm")?.cancel();
  }

  get openKey(): string | null {
    return this.isOpen && this._item ? this._item.key : null;
  }

  close(): void {
    this.renderRoot.querySelector("dialog")?.close();
  }

  private _closed = (): void => {
    this._item = null;
    this.dispatchEvent(new CustomEvent("watchfor-detail-closed", { bubbles: true, composed: true }));
  };

  get isOpen(): boolean {
    return !!this.renderRoot?.querySelector("dialog")?.open;
  }

  private _backdrop = (ev: MouseEvent): void => {
    if (ev.target === ev.currentTarget) this.close();
  };

  /** The type's headline numbers from the latest check (WatchFor's monitor page, first cards). */
  private _latestSection(now: number, lang: string, numLoc: string | undefined): TemplateResult | typeof nothing {
    const t = this.t;
    const p = this._latest;
    if (p === null) return nothing;
    if (p === undefined) {
      return html`<div class="latest" aria-busy="true"><h3>${t.latestCheck}</h3><div class="mgrid">${[0, 1, 2, 3].map(() => html`<div class="mcell sk"></div>`)}</div></div>`;
    }
    const cells = (p.metrics ?? []).map((m) => formatMetric(m, t, now, lang, numLoc));
    if (!cells.length) return nothing;
    const ago = relativeTime(p.checked_at ?? null, now, t);
    return html`<div class="latest">
      <h3>${t.latestCheck}${ago ? html` <span class="note">· ${ago}</span>` : nothing}</h3>
      <dl class="mgrid">
        ${cells.map((c) => html`<div class="mcell tone-${c.tone}"><dt>${c.title ? html`<abbr title=${c.title}>${c.label}</abbr>` : c.label}</dt><dd>${c.value}</dd></div>`)}
      </dl>
    </div>`;
  }

  /** Esc closes the Automate menu first, then the dialog. */
  private _cancel = (ev: Event): void => {
    if (!this._autoOpen) return;
    ev.preventDefault();
    this._toggleAutomate(false);
  };

  private _toggleAutomate(open = !this._autoOpen): void {
    this._autoOpen = open;
    void this.updateComplete.then(() => {
      if (open) this.renderRoot.querySelector<HTMLButtonElement>(".auto-menu [role=menuitem]")?.focus();
      else this.renderRoot.querySelector<HTMLButtonElement>("button.automate")?.focus();
    });
  }

  private _automateMenu(i: Item, target: AutomateTarget): TemplateResult {
    const t = this.t;
    const go = (draft: Record<string, unknown> | null) => {
      this.close();
      if (draft) openAutomationEditor(this, draft, target.deviceId);
      else navigatePath(`/config/devices/device/${encodeURIComponent(target.deviceId)}`);
    };
    const move = (ev: KeyboardEvent) => {
      if (ev.key !== "ArrowDown" && ev.key !== "ArrowUp") return;
      ev.preventDefault();
      const items = [...this.renderRoot.querySelectorAll<HTMLButtonElement>(".auto-menu [role=menuitem]")];
      const at = items.indexOf((this.shadowRoot?.activeElement ?? null) as HTMLButtonElement);
      items[(at + (ev.key === "ArrowDown" ? 1 : items.length - 1)) % items.length]?.focus();
    };
    return html`<div class="auto-menu" @keydown=${move}>
      <div class="auto-head" id="wf-auto-head">${t.automateHeading(i.name)}</div>
      <div role="menu" aria-labelledby="wf-auto-head">
        ${automateOptions(i, t).map(
          (o) => html`<button role="menuitem" class="auto-item" @click=${() => go(automationDraft(i, target, o, t))}>${icon(ICONS.automation)}<span>${o.label}</span></button>`,
        )}
        <button role="menuitem" class="auto-item more" @click=${() => go(null)}>${icon(ICONS.open)}<span>${t.autoDevicePage}</span></button>
      </div>
    </div>`;
  }

  private async _resolve(id: number | string, title: string, item: Item): Promise<void> {
    const t = this.t;
    if (!this.hass || this._busy) return;
    this._confirming = String(id);
    const ok = await confirmIn(this.renderRoot, {
      title: t.resolveTitle,
      body: t.resolveBody(title),
      note: stillFailing(item) ? t.resolveStillFailing : null,
      confirm: t.resolve,
      cancel: t.cancel,
    }).finally(() => (this._confirming = ""));
    if (ok && (await this._call("resolve_incident", { incident_id: id, config_entry_id: item.entryId }, t.resolveDone, `res:${id}`))) markResolved(item.key);
  }

  private async _call(service: string, data: Record<string, unknown>, done?: string, busyKey?: string): Promise<boolean> {
    if (!this.hass || this._busy) return false;
    this._busy = busyKey ?? service;
    try {
      await this.hass.callService("watchfor", service, data);
      if (done) toast(this, done);
      return true;
    } catch (err) {
      const msg = err && typeof err === "object" && "message" in err ? String((err as { message: unknown }).message) : String(err);
      toast(this, this.t.actionFailed(msg));
      return false;
    } finally {
      this._busy = "";
    }
  }

  static override styles = [
    baseStyles,
    tidyRowStyles,
    css`
      dialog {
        width: min(640px, calc(100vw - 24px));
        max-height: min(86vh, 900px);
        padding: 0;
        border: 0;
        border-radius: var(--ha-dialog-border-radius, 24px);
        background: var(--ha-dialog-surface-background, var(--card-background-color, #fff));
        color: var(--wf-text);
        box-shadow: 0 24px 64px rgba(0, 0, 0, 0.35);
        overflow: hidden;
      }
      dialog::backdrop {
        background: rgba(0, 0, 0, 0.45);
      }
      .wrap {
        display: flex;
        flex-direction: column;
        max-height: inherit;
      }
      header {
        display: flex;
        align-items: center;
        gap: 14px;
        padding: 20px 16px 12px 24px;
      }
      header .status-icon {
        width: 44px;
        height: 44px;
      }
      header .status-icon .icon {
        width: 26px;
        height: 26px;
      }
      h2 {
        margin: 0;
        font-size: 20px;
        font-weight: 500;
        line-height: 1.25;
        overflow-wrap: anywhere;
      }
      .sub {
        margin-top: 2px;
        font-size: var(--wf-fs-s);
        color: var(--wf-text2);
        overflow-wrap: anywhere;
      }
      .grow {
        flex: 1;
        min-width: 0;
      }
      .body {
        overflow: auto;
        padding: 4px 24px 8px;
        display: grid;
        gap: 18px;
      }
      .stats {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(106px, 1fr));
        gap: 8px;
      }
      .stat {
        border-radius: var(--wf-radius-sm);
        background: color-mix(in srgb, var(--wf-text) 5%, transparent);
        padding: 10px 12px;
        min-width: 0;
      }
      .stat .k {
        font-size: var(--wf-fs-xs);
        color: var(--wf-text2);
      }
      .stat .v {
        margin-top: 2px;
        font-size: var(--wf-fs-l);
        font-weight: 500;
        font-variant-numeric: tabular-nums;
        overflow-wrap: anywhere;
      }
      .stat.tone-error .v,
      .stat.tone-warning .v {
        color: color-mix(in srgb, var(--tone) 55%, var(--wf-text));
      }
      h3 {
        margin: 0 0 6px;
        font-size: var(--wf-fs-s);
        font-weight: 500;
        color: var(--wf-text2);
      }
      .chart {
        --spark-color: var(--wf-primary);
      }
      .chart svg.spark {
        width: 100%;
        height: 64px;
      }
      .axis {
        display: flex;
        justify-content: space-between;
        font-size: var(--wf-fs-xs);
        color: var(--wf-text2);
        margin-top: 4px;
      }
      .ph {
        height: 64px;
        border-radius: 8px;
        background: color-mix(in srgb, var(--wf-text) 6%, transparent);
      }
      ul {
        list-style: none;
        margin: 0;
        padding: 0;
      }
      .items li {
        display: flex;
        align-items: center;
        gap: 10px;
        padding: 7px 0;
        border-bottom: 1px solid var(--wf-divider);
        font-size: var(--wf-fs-m);
      }
      .items li:last-child {
        border-bottom: 0;
      }
      /* "Ignore": on a desktop on row hover or keyboard focus; on touch always. */
      @media (hover: hover) {
        .items li.line watchfor-ignore {
          opacity: 0;
          transition: opacity 0.12s;
        }
        .items li.line:hover watchfor-ignore,
        .items li.line:focus-within watchfor-ignore,
        .items li.line watchfor-ignore[open] {
          opacity: 1;
        }
      }
      .items li.quiet {
        color: var(--wf-text2);
      }
      /* 0.7: a System health row of its own: name and state, what to do under them. */
      .items li.said {
        flex-wrap: wrap;
        row-gap: 2px;
      }
      .items li.said .s {
        white-space: normal;
        text-align: end;
      }
      .items li.said .d {
        flex-basis: 100%;
        padding-inline-start: 28px;
        font-size: var(--wf-fs-s);
        color: var(--wf-text2);
      }
      .items li.quiet .s {
        white-space: normal;
        text-align: end;
      }
      .items li.ghost {
        max-height: 80px;
        overflow: hidden;
        animation: wf-ghost-in 0.18s ease-out;
        transition:
          max-height 0.3s ease,
          opacity 0.3s ease,
          padding 0.3s ease;
      }
      .items li.ghost .icon {
        color: var(--wf-ok);
      }
      .items li.ghost .ghost-t {
        flex: 1;
      }
      .items li.ghost.leaving {
        max-height: 0;
        opacity: 0;
        padding-block: 0;
      }
      @keyframes wf-ghost-in {
        from {
          opacity: 0.4;
          transform: translateX(-4px);
        }
      }
      @media (prefers-reduced-motion: reduce) {
        .items li.ghost {
          animation: none;
          transition: none;
        }
      }
      .scope .ignored {
        margin-left: 8px;
        text-decoration: none;
        vertical-align: middle;
      }
      .scope .ignored .icon {
        width: 14px;
        height: 14px;
      }
      .items .icon {
        width: 18px;
        height: 18px;
        color: var(--wf-text2);
      }
      .items .n {
        flex: 1;
        min-width: 0;
        overflow-wrap: anywhere;
      }
      .items .s {
        color: var(--wf-text2);
        font-size: var(--wf-fs-s);
        white-space: nowrap;
      }
      /* 0.7.1: an incident's title wraps at words, never letter by letter ("S y s t e m" at 390 px): it keeps about
         10em beside its times, else the times move to a line of their own (on a phone: under the title). */
      .items li.inc {
        align-items: baseline;
        flex-wrap: wrap;
        row-gap: 2px;
      }
      /* 0.7.1 (owner: one baseline): the title and its times on one baseline; the icons from the top. */
      .items li.inc > .sev,
      .items li.inc > .icon-btn {
        align-self: flex-start;
      }
      .items li.inc .n {
        flex: 1 1 10em;
        overflow-wrap: break-word;
      }
      .items li.inc > * {
        margin-top: 2px;
      }
      .items li.inc .icon-btn {
        margin-top: -6px;
      }
      .items .sev.tone-error .icon,
      .items .sev.tone-warning .icon {
        color: var(--tone);
      }
      .items .why {
        display: block;
        color: var(--wf-text2);
        font-size: var(--wf-fs-s);
      }
      .items button.n {
        background: none;
        border: 0;
        padding: 0;
        font: inherit;
        color: color-mix(in srgb, var(--wf-primary) 72%, var(--wf-text));
        text-align: start;
        cursor: pointer;
      }
      .note {
        font-size: var(--wf-fs-s);
        color: var(--wf-text2);
      }
      /* The integration's advice (or a watch's reason) under "What's wrong": on the heading's line and the rows',
         wrapping as text does. */
      .note.advice,
      .note.reason {
        margin: 0 0 6px;
        overflow-wrap: anywhere;
      }
      .note.blip {
        display: flex;
        align-items: center;
        gap: 6px;
      }
      .note.blip .icon {
        width: 16px;
        height: 16px;
      }
      /* 0.7.1: "Alerts off in WatchFor · Turn on in WatchFor": the link as the dialog's other links. */
      .alerts-off {
        flex-wrap: wrap;
      }
      .alerts-off .turn-on {
        color: color-mix(in srgb, var(--wf-primary) 72%, var(--wf-text));
        text-decoration: none;
      }
      .alerts-off .turn-on:hover {
        text-decoration: underline;
      }
      /* 0.7: a limited connection says why acknowledge, resolve, check now and pause are missing. */
      footer .access-note {
        display: inline-flex;
        align-items: center;
        gap: 6px;
        align-self: center;
      }
      footer .access-note .icon {
        width: 16px;
        height: 16px;
        flex: none;
      }
      /* 0.6.5: why a watch has no verdict yet (one sentence, readable size). */
      .winc .all-inc {
        display: inline-flex;
        align-items: center;
        gap: 4px;
        margin-top: 8px;
        font-size: var(--wf-fs-s);
        color: color-mix(in srgb, var(--wf-primary) 72%, var(--wf-text));
        text-decoration: none;
      }
      .winc .all-inc:hover {
        text-decoration: underline;
      }
      .winc .all-inc .icon {
        width: 14px;
        height: 14px;
      }
      .open-now {
        color: color-mix(in srgb, var(--wf-warn) 55%, var(--wf-text));
        font-weight: var(--wf-fw-medium);
      }
      .note.pend {
        display: flex;
        align-items: flex-start;
        gap: 8px;
        font-size: var(--wf-fs-m);
        color: var(--wf-text);
      }
      .note.pend .icon {
        flex: none;
        width: 18px;
        height: 18px;
        margin-top: 1px;
        color: var(--wf-text2);
      }
      .scope {
        margin-top: 8px;
      }
      /* 0.7.2: a Zigbee coordinator away holds its verdicts: muted, said once under what it holds. */
      .note.zigbee-held {
        display: flex;
        align-items: flex-start;
        gap: 6px;
        margin-top: 8px;
        color: var(--wf-text2);
        overflow-wrap: anywhere;
      }
      .note.zigbee-held .icon {
        flex: none;
        width: 16px;
        height: 16px;
        margin-top: 1px;
      }
      .items > li.grp {
        display: block;
      }
      .items .grp summary {
        display: flex;
        align-items: center;
        gap: 8px;
        cursor: pointer;
      }
      .items .grp summary .n {
        flex: 1;
        min-width: 0;
      }
      .items .grp .items {
        margin: 6px 0 0 20px;
      }
      /* 0.7.4: where to look, a line of its own under a group of Matter devices offline together (in line with its
         name: the 16 px icon and the 8 px gap). */
      .items .grp summary {
        flex-wrap: wrap;
        row-gap: 2px;
      }
      .items .grp summary > .gnote {
        order: 1;
        flex-basis: 100%;
        padding-inline-start: 24px;
        font-size: var(--wf-fs-s);
        color: var(--wf-text2);
        overflow-wrap: anywhere;
      }
      .grp summary {
        list-style: none;
      }
      .grp summary::-webkit-details-marker {
        display: none;
      }
      .grp details[open] .chev {
        transform: rotate(180deg);
      }
      .scope a {
        color: color-mix(in srgb, var(--wf-primary) 75%, var(--wf-text));
      }
      .incident {
        display: flex;
        align-items: center;
        flex-wrap: wrap;
        gap: 8px;
        padding: 10px 12px;
        border-radius: var(--wf-radius-sm);
        background: color-mix(in srgb, var(--tone) 12%, transparent);
        font-size: var(--wf-fs-m);
      }
      .incident .grow {
        flex-grow: 999;
        min-width: 160px;
      }
      /* 0.7.1 (owner: never a ragged wrap): its state and buttons are one group at the right; on a narrow dialog the
         group wraps whole, as a row of its own (never "Resolve" alone under the title). */
      .incident .inc-acts {
        flex: 1 1 auto;
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        justify-content: flex-end;
        gap: 8px;
      }
      footer {
        display: flex;
        flex-wrap: wrap;
        gap: 8px;
        justify-content: flex-end;
        padding: 12px 24px 20px;
        border-top: 1px solid var(--wf-divider);
      }
      footer .spacer {
        flex: 1;
      }
      .latest h3 {
        margin: 0 0 8px;
      }
      .mgrid {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(130px, 1fr));
        gap: 8px;
        margin: 0;
      }
      .mcell {
        min-height: 56px;
        padding: 8px 12px;
        border-radius: var(--wf-radius-sm);
        background: color-mix(in srgb, var(--wf-text) 4%, transparent);
      }
      .mcell dt {
        font-size: var(--wf-fs-xs, 11px);
        color: var(--wf-text2);
        margin: 0 0 2px;
      }
      .mcell dd {
        margin: 0;
        font-size: var(--wf-fs-m, 14px);
        font-weight: var(--wf-fw-medium, 500);
        color: var(--wf-text);
        overflow-wrap: anywhere;
      }
      .mcell.tone-success dd,
      .mcell.tone-warning dd,
      .mcell.tone-error dd {
        /* Half tone, half text: AA contrast (4.5:1) on the light cell in every theme. */
        color: color-mix(in srgb, var(--tone) 50%, var(--wf-text));
      }
      .body:focus-visible {
        outline: 2px solid var(--wf-primary);
        outline-offset: -2px;
      }
      .mcell.sk {
        background: color-mix(in srgb, var(--wf-text) 7%, transparent);
        animation: wf-sk 1.2s ease-in-out infinite alternate;
      }
      @keyframes wf-sk {
        to {
          opacity: 0.5;
        }
      }
      @media (prefers-reduced-motion: reduce) {
        .mcell.sk {
          animation: none;
        }
      }
      .auto-menu {
        margin: 0 24px 8px;
        padding: 8px;
        border-radius: var(--wf-radius-sm);
        background: var(--wf-surface2, color-mix(in srgb, var(--wf-text) 5%, transparent));
      }
      .auto-head {
        padding: 4px 8px 6px;
        font-size: var(--wf-fs-s);
        color: var(--wf-text2);
      }
      .auto-item {
        display: flex;
        align-items: center;
        gap: 10px;
        width: 100%;
        min-height: 40px;
        padding: 0 8px;
        border: 0;
        border-radius: 8px;
        background: none;
        color: var(--wf-text);
        font: inherit;
        font-size: var(--wf-fs-m, 14px);
        text-align: start;
        cursor: pointer;
      }
      .auto-item:hover,
      .auto-item:focus-visible {
        background: color-mix(in srgb, var(--wf-primary) 12%, transparent);
        outline: none;
      }
      .auto-item .icon {
        width: 18px;
        height: 18px;
        color: var(--wf-text2);
      }
      .auto-item.more {
        color: var(--wf-text2);
      }
      .bars {
        display: grid;
        gap: 10px;
      }
      .bar-row {
        display: grid;
        grid-template-columns: 52px 1fr 48px;
        align-items: center;
        gap: 10px;
        font-size: var(--wf-fs-s);
      }
      .track {
        height: 8px;
        border-radius: 4px;
        background: color-mix(in srgb, var(--wf-text) 10%, transparent);
        overflow: hidden;
      }
      .fill {
        height: 100%;
        border-radius: 4px;
        background: var(--tone, var(--wf-ok));
      }
      @media (max-width: 480px) {
        dialog {
          width: 100vw;
          max-width: 100vw;
          max-height: 92vh;
          margin: auto 0 0;
          border-radius: 20px 20px 0 0;
        }
        header {
          padding: 16px 8px 8px 16px;
        }
        .body {
          padding: 4px 16px 8px;
        }
        footer {
          padding: 12px 16px 16px;
        }
        /* 0.7.4: a group's count goes under its name (it squeezed the name), then where to look. */
        .items .grp summary > .s {
          order: 1;
          flex-basis: 100%;
          padding-inline-start: 24px;
          white-space: normal;
        }
        .items .grp summary > .gnote {
          order: 2;
        }
        /* A long hint ("TV — probably switched off") goes under the name. */
        .items li.line {
          flex-wrap: wrap;
        }
        .items li.line .n {
          flex-basis: calc(100% - 140px);
        }
        .items li.line .s {
          order: 5;
          flex-basis: 100%;
          padding-left: 28px;
          white-space: normal;
        }
        /* The title beside its icon and its WatchFor link; when and how long under it. */
        .items li.inc .n {
          flex-basis: calc(100% - 80px);
        }
        .items li.inc .s {
          order: 5;
          flex-basis: 100%;
          margin-top: 0;
          padding-left: 28px;
          white-space: normal;
        /* A System health row of its own: its state first, then what to do. */
        .items li.said .s {
          text-align: start;
        }
        .items li.said .d {
          order: 6;
        }
      }
    `,
  ];

  protected override render(): TemplateResult {
    return html`<dialog @close=${this._closed} @cancel=${this._cancel} @click=${this._backdrop} @watchfor-leave=${() => this.close()} aria-labelledby="wf-d-title">
      ${this._item ? this._content(this._item) : nothing}
    </dialog>`;
  }

  private _content(i: Item): TemplateResult {
    const t = this.t;
    const hass = this.hass;
    const lang = languageOf(hass);
    const numLoc = numberLocale(hass?.locale, lang);
    const now = Date.now();
    // 0.7.2 QA final: as its tile: a watch that can't check amber (any watch), one OK on the rest with some of it held
    // by a Zigbee coordinator away neutral (never green, no tick); `sevTone` keeps its incidents' colour.
    const sevTone = severityTone(i.severity);
    const calmWatch = i.kind === "watches" && i.watchState !== "failing" && i.severity !== "warning" && i.severity !== "problem";
    const tone = calmWatch && cantCheck(i.w, now) ? "warning" : calmWatch && partlyHeld(i, lang) ? "neutral" : sevTone;
    const admin = !!hass?.user?.is_admin;
    const url = safeUrl(i.url);
    const inc = itemIncident(i);
    const autoTarget = automateTarget(i);
    // Every open incident of this item (a monitor can have several, one per alert rule).
    // 0.7.3: a home check the card knows by key, in the card's words as everywhere (incident-lead.ts): its label, or what
    // happened in the profile's time format.
    // 0.7.3 review: a time from another day dated as on the Open incidents row (its start passed).
    const said = (title: string, lead: string | null | undefined, wfTitle: string | null | undefined, startedAt: string | number | null | undefined): string =>
      lead === "reason" ? glueText(profileTimes(title, hass?.locale, this._keep({ title: wfTitle }), startedAt ?? undefined) ?? title) : title;
    const open: { id: number | string; title: string; acknowledged: boolean; startedAt: string | number | null }[] = this._openIncidents.length
      ? this._openIncidents.map((r) => ({ id: r.id, title: said(r.title, r.lead, r.wfTitle, r.startedAt), acknowledged: r.acknowledged, startedAt: r.startedAt }))
      : inc
        ? [{ id: inc.id, title: inc.title ? said(inc.title, inc.lead, inc.wf_title, inc.started_at) : t.incident, acknowledged: !!inc.acknowledged, startedAt: inc.started_at ?? null }]
        : [];
    let iconPath: string;
    let subtitle = "";
    if (i.kind === "monitors") {
      iconPath = i.severity === "ok" ? monitorTypeIcon(i.m.type) : severityIcon(i.severity, i.status);
      subtitle = [String(i.m.type ?? "").toUpperCase(), prettyTarget(i.m.target, i.m.type)].filter(Boolean).join(" · ");
    } else if (i.kind === "hosts") {
      iconPath = i.severity === "ok" ? ICONS.server : severityIcon(i.severity, i.status);
      subtitle = t.kpiServers;
    } else {
      iconPath = WATCH_ICONS[watchIconKey(i.w)];
      subtitle = i.w.kind === "custom" ? t.watchCustom : t.watchPreset;
    }
    // QA 3: a watch whose sensors can't report says so (as its tile does), never "Failing".
    const cs = cantCheckStrings(lang);
    // 0.7: an alarm that stands while its sensor can't report: "Failing · sensor offline". 0.7.1 QA: one online
    // without a number ("nan"): "Failing · no reading", never "offline".
    const held = i.kind === "watches" && i.watchState === "failing" ? alarmOffline(i.w) : null;
    const statusText =
      i.kind === "watches"
        ? cantCheck(i.w, Date.now())
          ? `${cs.state} · ${cs.offline(i.w.cant_check?.length ?? 1)}`
          : [
              watchStateWord(i.w, i.watchState, t, goneStrings(lang), i.severity),
              held?.offline ? cs.offline(held.offline.count) : null,
              held?.noReading ? cs.heldNoReading(held.noReading.count) : null,
            ]
              .filter(Boolean)
              .join(" · ")
        : i.kind === "hosts"
          ? (t.hostStatus[i.status] ?? i.status)
          : (t.status[i.status] ?? i.status);
    const monitorId = i.kind === "monitors" ? i.id : null;
    const isPinned = !!monitorId && this._pins.includes(monitorId);
    // 0.7: acknowledge, resolve, check now and pause only with a connection that may change WatchFor; else why, once.
    const writes = admin && this._access === "write";
    const limited = admin && !writes && (open.length > 0 || !!monitorId) ? accessNote(this._access, goneStrings(lang)) : null;
    return html`<div class="wrap tone-${tone}">
      <header>
        <span class="status-icon">${icon(iconPath)}</span>
        <div class="grow">
          <h2 id="wf-d-title">${i.name}</h2>
          <div class="sub">${subtitle}</div>
        </div>
        <button class="icon-btn" @click=${() => this.close()} aria-label=${t.close} title=${t.close}>${icon(ICONS.close)}</button>
      </header>
      <div class="body" tabindex="0" role="region" aria-labelledby="wf-d-title">
        ${this._stats(i, statusText, tone, numLoc, lang, now)}
        ${i.kind === "monitors" && i.m.last_check_failed && !open.length
          ? html`<div class="note blip">${icon(ICONS.unknown, "icon sm")}<span>${t.lastCheckFailed}</span></div>`
          : nothing}
        ${i.kind === "monitors" ? this._latestSection(now, lang, numLoc) : nothing}
        ${open.map(
          (x) => html`<div class="incident tone-${x.acknowledged ? "work" : sevTone === "success" ? "warning" : sevTone}">
            ${icon(ICONS.incident)}
            <span class="grow">${x.title || t.incident}${x.startedAt ? html` · <span class="note">${compactDuration(x.startedAt, now, t.durUnits)}</span>` : nothing}</span>
            <span class="inc-acts">${x.acknowledged
              ? html`<span class="chip tone-work">${icon(ICONS.check)}${t.acknowledged}</span>`
              : writes
                ? html`<button class="btn" title=${t.ackHint} ?disabled=${!!this._busy} aria-label=${`${t.acknowledge}: ${x.title}`}
                    @click=${() => this._call("acknowledge_incident", { incident_id: x.id, config_entry_id: i.entryId }, t.ackDone, `ack:${x.id}`)}>${this._busy === `ack:${x.id}` ? t.acknowledging : t.acknowledge}</button>`
                : nothing}
            ${writes
              ? html`<button class="btn text" title=${t.resolveHint} ?disabled=${!!this._busy} aria-label=${`${t.resolve}: ${x.title}`}
                  @click=${() => this._resolve(x.id, x.title, i)}>${this._busy === `res:${x.id}` ? t.resolving : t.resolve}</button>`
              : nothing}</span>
          </div>`,
        )}
        ${i.kind === "watches" ? this._watchItems(i.w, now, lang) : nothing}
        ${i.kind === "watches" && !partlyHeld(i, lang) ? this._zigbeeHeld(i.w, lang) : nothing}
        ${i.kind === "watches" && showsAlertsOff(i) ? renderAlertsOffNote(this.hass?.user?.is_admin ? this._alertingUrl : null, alertsOffStrings(lang)) : nothing}
        ${i.kind === "hosts"
          ? html`<watchfor-server-charts .hass=${hass} .item=${i} .session=${this._opened}>${this._hostBars(i, numLoc, lang)}</watchfor-server-charts>`
          : nothing}
        ${i.kind === "monitors" && hasResponseTime(i.m) ? this._spark() : nothing}
        ${i.kind === "monitors" ? this._uptime(numLoc, lang) : nothing}
        ${i.kind !== "hosts" ? this._incidents(lang) : nothing}
      </div>
      ${this._autoOpen && autoTarget ? this._automateMenu(i, autoTarget) : nothing}
      <footer>
        ${admin && autoTarget
          ? html`<button class="btn outline automate" aria-haspopup="menu" aria-expanded=${this._autoOpen ? "true" : "false"}
              @click=${() => this._toggleAutomate()}>${icon(ICONS.automation)}${t.automate}</button>`
          : nothing}
        ${monitorId
          ? html`<button class="btn outline" @click=${async () => {
              if (hass) await togglePin(hass, monitorId);
              this._pins = pinned();
            }}>${icon(isPinned ? ICONS.unpin : ICONS.pin)}${isPinned ? t.unpin : t.pin}</button>`
          : nothing}
        ${i.kind === "watches" ? this._editWatch(i, admin) : nothing}
        <span class="spacer"></span>
        ${limited ? html`<span class="note access-note" role="note">${icon(ICONS.lock, "icon sm")}${limited}</span>` : nothing}
        ${monitorId && writes
          ? html`<button class="btn outline" ?disabled=${!!this._busy}
                @click=${() => this._call("check_now", { monitor_id: monitorId, config_entry_id: i.entryId }, t.checkRequested)}>${icon(ICONS.refresh)}${t.checkNow}</button>
              ${i.status === "paused"
                ? html`<button class="btn outline" ?disabled=${!!this._busy} @click=${() => this._call("resume_monitor", { monitor_id: monitorId, config_entry_id: i.entryId })}>${icon(ICONS.play)}${t.resume}</button>`
                : html`<button class="btn outline" ?disabled=${!!this._busy} @click=${() => this._call("pause_monitor", { monitor_id: monitorId, config_entry_id: i.entryId })}>${icon(ICONS.pause)}${t.pause}</button>`}`
          : nothing}
        ${i.entityId
          ? html`<button class="btn outline" @click=${() => {
              const id = i.entityId!;
              this.close();
              moreInfo(this, id);
            }}>${icon(ICONS.ha)}${t.openInHa}</button>`
          : nothing}
        ${url ? html`<a class="btn" href=${url} target="_blank" rel="noopener noreferrer">${icon(ICONS.open)}${t.openInWatchfor}</a>` : nothing}
      </footer>
    </div>`;
  }

  /**
   * "Edit this watch" (0.6.5): a built-in check opens its own settings right here (System health, Device health);
   * "Home Assistant online" has nothing to change. QA 0.7: a watch of your own stays in the panel too: its sensor
   * picker when its sensors are gone, else the Watches list with this watch highlighted (only "Something else"
   * there goes to Home Assistant's Configure). 0.7.1: a watch of your own opens its editor (its sensor picker stays
   * in this dialog); someone who isn't an administrator sees its settings there, read-only.
   */
  private _editWatch(i: Extract<Item, { kind: "watches" }>, admin: boolean): TemplateResult | typeof nothing {
    const t = this.t;
    const section = watchSettingsSection(String(i.w.id), i.w.kind);
    if (!section) return nothing;
    if (section === "edit_watch") {
      return html`<button class="btn outline" aria-haspopup="dialog" @click=${() => {
        const rows = this._last?.opts.watchRows?.() ?? [];
        this.close();
        if (this.hass) openSettings(this.renderRoot, this.hass, i.entryId, "edit_watch", rows, this._reopen, String(i.w.id));
      }}>${icon(ICONS.settings)}${admin ? t.editThisWatch : editorStrings(languageOf(this.hass)).seeSettings}</button>`;
    }
    if (!admin) return nothing;
    if (section === "ha") {
      return html`<button class="btn outline" aria-haspopup="dialog" @click=${() => {
        if (hasGoneFacts(i.w)) {
          void this.focusPicker();
          return;
        }
        const rows = this._last?.opts.watchRows?.() ?? [];
        this.close();
        if (this.hass) openSettings(this.renderRoot, this.hass, i.entryId, "watches", rows, this._reopen, String(i.w.id));
      }}>${icon(ICONS.settings)}${t.editThisWatch}</button>`;
    }
    return html`<button class="btn outline" aria-haspopup="dialog" @click=${() => {
      this.close();
      if (this.hass) openSettings(this.renderRoot, this.hass, i.entryId, section, [], this._reopen);
    }}>${icon(ICONS.settings)}${t.editThisWatch}</button>`;
  }

  private _stats(i: Item, statusText: string, statusTone: string, numLoc: string | undefined, lang: string, now: number): TemplateResult {
    const t = this.t;
    const stats: [string, string, string][] = [[statusTone, t.statusTitle, statusText]];
    if (i.kind === "monitors") {
      const m = i.m;
      const rt = hasResponseTime(m) ? formatResponseTime(m.response_time_ms, numLoc) : null;
      if (rt) stats.push(["neutral", isRunTime(m) ? t.metric.run_time! : t.responseTime, rt]);
      const up = formatUptime(m.uptime_pct_30d, numLoc, lang);
      if (up) stats.push([typeof m.uptime_pct_30d === "number" && m.uptime_pct_30d < 99.9 ? "warning" : "neutral", t.uptime30d, up]);
      if (typeof m.ssl_days_left === "number") stats.push([expiryTone(m.ssl_days_left), t.certificate, m.ssl_days_left <= 0 ? t.expiredAgo(-m.ssl_days_left) : t.daysLeft(m.ssl_days_left)]);
      if (typeof m.domain_days_left === "number") stats.push([expiryTone(m.domain_days_left), t.domain, m.domain_days_left <= 0 ? t.expiredAgo(-m.domain_days_left) : t.daysLeft(m.domain_days_left)]);
      // QA batch 8: a certificate or domain monitor with no expiry yet says so.
      if (expiryMonitor(m.type) && typeof m.ssl_days_left !== "number" && typeof m.domain_days_left !== "number") {
        stats.push(["neutral", /^(rdap|domain)$/i.test(String(m.type)) ? t.domain : t.certificate, statusWords(lang).noReport]);
      }
      const last = relativeTime(m.last_check_at, now, t);
      if (last) stats.push(["neutral", hasResponseTime(m) ? t.lastCheck : t.lastPingTitle, last]);
    } else if (i.kind === "hosts") {
      const seen = relativeTime(i.h.last_seen_at, now, t);
      if (seen) stats.push(["neutral", t.lastSeenTitle, seen]);
    }
    // A watch's "What's wrong · 1 integration failing" heads its list below (0.6.5: not also a stat here).
    // QA batch 8: a good status carries its check mark, as its row does ("✓ Online").
    return html`<div class="stats">${stats.map(
      ([tone, k, v], n) =>
        html`<div class="stat tone-${tone}" title=${v}><div class="k">${k}</div><div class="v">${n === 0 && tone === "success" ? okMark() : nothing}${v}</div></div>`,
    )}</div>`;
  }

  /** "Watching 3 of 7 integrations … · Change": what device health covers, and where to change it. */
  private _watchScope(w: WfWatch): TemplateResult | typeof nothing {
    const s = w.scope && typeof w.scope.integrations === "number" ? w.scope : null;
    const t = this.t;
    const admin = !!this.hass?.user?.is_admin;
    const ignored = typeof w.ignored === "number" ? w.ignored : 0;
    const notCounted = typeof w.not_counted === "number" ? w.not_counted : 0;
    if (!s && !(admin && ignored + notCounted > 0)) return nothing;
    const settings = (ev: Event) => {
      ev.preventDefault();
      this.close();
      if (this.hass) openSettings(this.renderRoot, this.hass, this._item?.entryId, "device_health", [], this._reopen);
    };
    // "Ignored: 1 · Not counted: 1": left out by hand, and TVs the switch doesn't count (the list says which).
    const chip = leftOutChip(ignored, notCounted, t);
    return html`<div class="scope note">
      ${s ? t.watchScope(s.watched, s.integrations, s.batteries) : nothing}${s && admin
        ? html` · <a href=${integrationPath(this._item?.entryId)} @click=${settings}>${t.change}</a>`
        : nothing}
      ${admin && chip
        ? html`<a class="chip tone-neutral ignored" href=${integrationPath(this._item?.entryId)} @click=${settings}>${icon(ICONS.hide)}${chip}</a>`
        : nothing}
    </div>`;
  }

  private _watchItems(w: WfWatch, now: number, lang: string): TemplateResult | typeof nothing {
    const t = this.t;
    const item = this._item;
    // QA 0.7.1: its counts in WatchFor's severity, as its row and tile ("1 problem" only when critical).
    const d = item?.kind === "watches" ? withSeverity(watchDetails(w, now), item.severity === "problem") : watchDetails(w, now);
    const scope = this._watchScope(w);
    const ghosts = item ? ghostsOf(item.key) : [];
    const ghostRow = (g: Ghost) => html`<li class="ghost ${g.leaving ? "leaving" : ""}">${ghostLine(this, this.hass, g, t)}</li>`;
    // Offline TVs, speakers and consoles left out by the switch: listed quietly, not counted.
    const quiet = quietItems(w);
    const quietRows = quiet.map((x) => {
      // 0.7: an info line (Supervisor: "Reboot required to apply settings"): said, never counted.
      if (x.kind === "repair") {
        return html`<li class="line quiet">${icon(x.icon ?? ICONS.ha)}<span class="n">${x.name}</span><span class="s">${[glueText(x.state, [x.name]), t.notCounted].filter(Boolean).join(" · ")}</span></li>`;
      }
      const kind = mediaKind(x.hint) ?? "tv";
      return html`<li class="line quiet" title=${sinceLabel(x.sinceMs, now, t, lang) ?? ""}>${icon(ICONS.devices)}<span class="n">${x.name}</span><span class="s">${t.probablyOff(kind)} · ${t.notCounted}</span></li>`;
    });
    // 0.5.0+: gone, waiting, paused, turned off, can't report — with the fixes.
    const facts = hasGoneFacts(w)
      ? html`<watchfor-gone .hass=${this.hass} .entryId=${item?.entryId ?? null} .watch=${w}></watchfor-gone>`
      : nothing;
    // Picked in the watch, gone from Home Assistant (0.4.3 integrations): listed with a note.
    const gone = w.sensors_gone === undefined && w.missing?.length ? w.missing : [];
    const goneBlock = (listed: boolean) =>
      gone.length
        ? html`<div class="missing">${listed
            ? nothing
            : html`<ul class="items">${gone.map((id) => html`<li class="line">${icon(ICONS.warning)}<span class="n">${id}</span><span class="s">${t.notInHa}</span></li>`)}</ul>`}<div class="note">${t.missingNote}</div></div>`
        : nothing;
    if (!d) {
      if (ghosts.length || quiet.length) return html`<div><ul class="items">${ghosts.map(ghostRow)}${quietRows}</ul>${goneBlock(false)}${facts}${scope}</div>`;
      if (gone.length || facts !== nothing) return html`<div>${goneBlock(false)}${facts}${scope}</div>`;
      // 0.6.5: no verdict yet: why, and until when (never a bare "Unknown").
      if (item?.kind === "watches" && item.watchState === "unknown") {
        // 0.7.2 QA: all of it held by a Zigbee coordinator away: the held line below says so, once, in the card's
        // language (never the integration's same sentence above it as well).
        if ((w.pending === "zigbee_away" || w.pending === "zigbee_waiting") && zigbeeHeldLine(w, lang)) return scope;
        const why = glueText(pendingSentence(w, item.name, goneStrings(lang), this.hass?.locale, now, lang), watchNames(w));
        // 0.7: not watched from outside (no home) is no "pending": a cloud, not a clock.
        const whyIcon = w.pending === "no_home" ? ICONS.cloudOff : ICONS.pending;
        return why ? html`<div><div class="note pend" role="note">${icon(whyIcon, "icon sm")}<span>${why}</span></div>${scope}</div>` : scope;
      }
      // 0.6.6: "What's wrong" only when something is; an OK watch says what it checks.
      const heading = item?.kind === "watches" && item.watchState === "failing" ? t.whatsWrong : goneStrings(lang).whatsChecked;
      // QA batch 10: a reading in the integration's words keeps its unit ("-5 °C"), display only.
      // 0.7.2 QA: its "(since 01:18)" in the profile's time format, as an incident's (display only).
      // 0.7.2 QA final: OK on the rest, some of it held: its status says what isn't checked ("Not checked: 6 of 7 (…)"),
      // so here only what it checked ("1 device online, no low batteries"), and no held line below.
      // 0.7.3: a deadline missed, in the user's words and time format (never the integration's sentence).
      const missed = item?.kind === "watches" && item.watchState === "failing" ? missedDeadline(w) : null;
      const missedAt = missed !== null ? clockTime(missed, this.hass?.locale, now) : null;
      const reason = missedAt ? missedLine(lang, missedAt) : item && partlyHeld(item, lang) && typeof w.reason_checked === "string" ? w.reason_checked : w.reason;
      return reason ? html`<div><h3>${heading}</h3><div class="note reason">${glueText(profileTimes(reason, this.hass?.locale, watchNames(w)), watchNames(w))}</div>${scope}</div>` : scope;
    }
    const h12 = hour12Of(this.hass?.locale);
    const kindIcon = (k: DetailItem["kind"]) => (k === "battery" ? ICONS.battery : k === "offline" ? ICONS.devices : ICONS.warning);
    const admin = !!this.hass?.user?.is_admin;
    // Only device health can leave a device out (the exclusions are its settings).
    const ctx = ignoreContext(w, admin);
    // QA (safety): a held alarm says what the sensor last read, never just "1 offline".
    const held = glueText(heldLine(w, cantCheckStrings(lang), (iso) => clockTime(iso, this.hass?.locale), heldWordFor(this.hass, lang)), watchNames(w));
    const heldWords = held ? held.charAt(0).toLowerCase() + held.slice(1) : null;
    // The integration's advice for a Zigbee coordinator ("is the Zigbee radio plugged in?", "Settings › Repairs"): its
    // reason, one muted line, only when it says more than the words above. 0.7.2 QA: its "(since 01:18)" in the
    // profile's time format, as beside it ("since 1:18 AM").
    const advice = coordinatorAdvice(w);
    return html`<div>
      <h3>${t.whatsWrong} · ${heldWords ?? detailSummary(d, t, { now, lang, time: (ms) => clockTime(ms, this.hass?.locale, now) })}</h3>
      ${advice ? html`<div class="note advice">${glueText(profileTimes(advice, this.hass?.locale, watchNames(w)), watchNames(w))}</div>` : nothing}
      <ul class="items">
        ${withGhosts(d.items, ghosts, lineKey).map((x, index) => {
          if (isGhost(x)) return ghostRow(x);
          const g = item ? ghostFor(item.key, lineKey(x)) : undefined;
          if (g) return ghostRow(g);
          if (x.members) {
            // 0.7.4: Matter devices offline together say where to look, under the group's name.
            const advice = groupAdvice(x, goneStrings(lang));
            return html`<li class="grp"><details>
                <summary>${icon(ICONS.devices)}<span class="n">${x.name}</span><span class="s">${t.groupOffline(rowDevices(x))}</span>${icon(ICONS.chevronDown, "icon chev")}${advice ? html`<span class="gnote">${advice}</span>` : nothing}</summary>
                <ul class="items">${x.members.map((m) => html`<li>${icon(ICONS.devices)}<span class="n">${m.name}</span>
                  <span class="s">${sinceLabel(m.sinceMs, now, t, lang, h12) ?? ""}</span></li>`)}</ul>
              </details></li>`;
          }
          // 0.6.5: a failing integration: what fails in plain words, Open device, Ignore.
          if (x.entryId) {
            return html`<li class="ent"><watchfor-entry-row .hass=${this.hass} .entryId=${item?.entryId ?? null} .watchKey=${item?.key ?? ""} .item=${x}
              .index=${index} .ctx=${ctx} .t=${t} .g=${goneStrings(lang)} .now=${now} .lang=${lang} .h12=${h12} .whole=${true} .leave=${() => this.close()}></watchfor-entry-row></li>`;
          }
          const kind = mediaKind(x.hint);
          const when = sinceLabel(x.sinceMs, now, t, lang, h12);
          // QA 0.7.1 (rc): Backups' row under its watch's name in the card's language ("Atsarginės kopijos").
          const name = rowName(x, w, lang);
          // QA 0.7.1 (rc): a Backups or Zigbee coordinator row says its code in words ("Last backup 6 d ago",
          // "Offline since 22:29"), as the heading; it printed the code ("too_old", "no_entity").
          const coded = rowCodeWords(x, t, { now, lang, time: (ms) => clockTime(ms, this.hass?.locale, now) });
          if (coded) {
            return html`<li class="line said" title=${when ?? ""}>
              ${icon(x.icon ?? kindIcon(x.kind))}
              <span class="n">${name}</span>
              <span class="s">${glueText(coded, [name])}</span>
            </li>`;
          }
          // 0.7: a System health row of its own (no config entry): its state, since when, and what to do.
          if (x.state) {
            // 0.7.2: a stopped app opens its own page (admins); an error spike or a stopped app can be ignored.
            const app = admin && x.kind === "addon_stopped" && x.key ? appPage(x.key) : null;
            const sys = systemStrings(lang);
            return html`<li class="line said" title=${when ?? ""}>
              ${icon(x.icon ?? kindIcon(x.kind))}
              <span class="n">${name}</span>
              <span class="s">${glueText(x.state, [name])}</span>
              ${app
                ? html`<a class="icon-btn" href=${app} title=${sys.openApp} aria-label=${`${sys.openApp}: ${name}`}
                    @click=${(ev: Event) => {
                      ev.preventDefault();
                      this.close();
                      navigate(app);
                    }}>${icon(ICONS.puzzle)}</a>`
                : nothing}
              ${item && isSystemKind(x.kind)
                ? html`<watchfor-ignore .hass=${this.hass} .entryId=${item.entryId} .watchKey=${item.key} .item=${x} .index=${index} .ctx=${ctx} .t=${t}></watchfor-ignore>`
                : nothing}
              ${x.note ? html`<span class="d">${x.note}</span>` : nothing}
            </li>`;
          }
          // QA 0.7.1 (rc): a binary low battery says "Low", as a numeric one its level; when, on hover.
          const low = batteryRowWord(x, lang);
          return html`<li class="line">
            ${icon(kindIcon(x.kind))}
            ${x.entityId
              ? html`<button class="n" @click=${() => {
                  this.close();
                  moreInfo(this, x.entityId!);
                }}>${name}</button>`
              : html`<span class="n">${name}</span>`}
            <span class="s" title=${(kind || low) && when ? when : ""}>${x.missing ? t.notInHa : (glueText(x.value, [name]) ?? low ?? (kind ? t.probablyOff(kind) : when) ?? "")}</span>
            ${admin && x.deviceId
              ? html`<a class="icon-btn" href=${`/config/devices/device/${encodeURIComponent(x.deviceId)}`} title=${t.openDevice} aria-label=${`${t.openDevice}: ${x.name}`}
                  @click=${(ev: Event) => {
                    ev.preventDefault();
                    this.close();
                    navigate(`/config/devices/device/${encodeURIComponent(x.deviceId!)}`);
                  }}>${icon(ICONS.ha)}</a>`
              : nothing}
            ${item ? html`<watchfor-ignore .hass=${this.hass} .entryId=${item.entryId} .watchKey=${item.key} .item=${x} .index=${index} .ctx=${ctx} .t=${t}></watchfor-ignore>` : nothing}
          </li>`;
        })}
        ${quietRows}
      </ul>
      ${d.partial ? html`<div class="note">${t.moreItems(d.total - d.items.length)}</div>` : nothing}
      ${goneBlock(d.items.some((x) => x.missing))}
      ${facts}
      ${scope}
    </div>`;
  }

  /** 0.7.2: a Zigbee coordinator away holds its verdicts: one muted line ("…: 5 devices not checked"). */
  private _zigbeeHeld(w: WfWatch, lang: string): TemplateResult | typeof nothing {
    const line = zigbeeHeldLine(w, lang);
    return line ? html`<div class="note zigbee-held" role="note">${icon(ICONS.pending, "icon sm")}<span>${line}</span></div>` : nothing;
  }

  private _hostBars(i: Extract<Item, { kind: "hosts" }>, numLoc: string | undefined, lang: string): TemplateResult {
    const t = this.t;
    const rows: [string, number | null | undefined][] = [
      [t.cpu, i.h.cpu_pct],
      [t.ram, i.h.mem_pct],
      [t.disk, i.h.disk_pct],
    ];
    return html`<div class="bars">
      ${rows
        .filter(([, v]) => typeof v === "number")
        .map(([k, v]) => {
          const pct = Math.min(100, Math.max(0, v as number));
          const tone = pct >= 95 ? "error" : pct >= 90 ? "warning" : "success";
          return html`<div class="bar-row tone-${tone}" role="meter" aria-label=${k} aria-valuenow=${Math.round(pct)} aria-valuemin="0" aria-valuemax="100">
            <span>${k}</span><span class="track"><span class="fill" style="display:block;width:${pct}%"></span></span><span class="num">${formatPercent(pct, numLoc, lang)}</span>
          </div>`;
        })}
    </div>`;
  }

  private _spark(): TemplateResult {
    const t = this.t;
    const pts = historySeries(this._h24);
    const chart = pts ? sparkline(downsample(pts, 120), 600, 64, `${t.responseTime} (24 h)`) : null;
    if (!chart && this._h24) return html``;
    return html`<div class="chart">
      <h3>${t.responseTime} · ${t.ago24h}</h3>
      ${chart ?? html`<div class="ph"></div>`}
    </div>`;
  }

  private _uptime(numLoc: string | undefined, lang: string): TemplateResult | typeof nothing {
    const t = this.t;
    const days = historyDays(this._h30, Date.now());
    if (!days) return this._h30 || !historySupported() ? nothing : html`<div class="ph" style="height:24px"></div>`;
    const value = formatUptime(this._h30?.uptime_pct ?? null, numLoc, lang);
    return html`<div>
      <h3>${t.uptime30d}${value ? ` · ${value}` : ""}</h3>
      ${uptimeBar(days, t, numLoc, lang, `${t.uptime30d}: ${value ?? t.noData}`)}
      <div class="axis"><span>${t.daysAgoShort(days.length)}</span><span>${t.today}</span></div>
    </div>`;
  }

  /** One incident: how bad, what happened, when it started, how long (or open now), and its page in WatchFor. */
  private _incRow(
    x: { severity?: string | null; started_at?: string | null; resolved_at?: string | null; url?: string | null },
    title: string,
    why: string | null,
    open = false,
    wfTitle?: string | null,
  ): TemplateResult {
    const t = this.t;
    // As everywhere (and the history bars above): missing or "critical" is red; "warning", "info" (a low battery): amber.
    // QA batch 8: an "info" one is called Info (never "Warning"), in the same amber.
    const critical = isCritical(x.severity);
    const sev = critical ? "error" : "warning";
    const sevText = critical ? t.severityCritical : String(x.severity ?? "").toLowerCase() === "info" ? t.severityInfo : t.severityWarning;
    const url = safeUrl(x.url ?? null);
    // QA 3, 0.7.3 (owner, B1): "opened 1 h ago · lasted 59 min"; an open one "open for 25 min", its start on hover.
    const w = incidentWhen(x.started_at, x.resolved_at, Date.now(), languageOf(this.hass), open);
    return html`<li class="inc">
      <span class="sev tone-${sev}" title=${sevText}>${icon(ICONS.incident)}<span class="visually-hidden">${sevText}${t.colon}</span></span>
      <span class="n">${title}${why && why !== title ? html`<span class="why">${why}</span>` : nothing}</span>
      <span class="s" title=${absoluteTime(x.started_at ?? null, this.hass?.locale) ?? ""}>${w.open ? html`<span class="open-now">${w.text}</span>` : w.text}</span>
      ${url ? html`<a class="icon-btn" href=${url} target="_blank" rel="noopener noreferrer" title=${wfTitle && wfTitle !== title ? `${t.openInWatchfor}${t.colon}${wfTitle}` : t.openInWatchfor} aria-label=${`${t.openInWatchfor}${t.colon}${title}`}>${icon(ICONS.open)}</a>` : nothing}
    </li>`;
  }

  /**
   * A home's watch (0.6.6): its own incidents of the last 30 days, warnings too, newest first (at most 5), each
   * with how bad, what happened, when, how long and its WatchFor page; "All incidents" opens the home's list.
   */
  private _watchIncidents(lang: string): TemplateResult | typeof nothing {
    const t = this.t;
    const g = goneStrings(lang);
    const r = this._wInc;
    if (r === undefined) return html`<div aria-busy="true"><h3>${t.recentIncidents}</h3><div class="ph" style="height:24px"></div></div>`;
    if (r === null || !r.supported) return nothing;
    const all = safeUrl(r.all_url ?? null);
    const name = this._item?.name ?? "";
    const watch = this._item?.kind === "watches" ? this._item.w : null;
    const rows = r.incidents.slice(0, 5);
    return html`<div class="winc">
      <h3>${t.recentIncidents}</h3>
      ${rows.length
        ? html`<ul class="items">${rows.map((x) => {
            // Its own check's incident carries the watch's name: what happened leads. 0.7.2: its "(since 22:16)" in the
            // user's time format (display only). 0.7.3: by its check's key too, as everywhere (incident-lead.ts): a rule's
            // name is in the language of the day it was made (a Lithuanian card showed "Door or window left open"); one of
            // Device health's checks leads with its label, what happened under it.
            // 0.7.3 review: the open incident of a deadline missed says what its tile says, in the user's words and time
            // format (deadline.ts), never the integration's sentence in Home Assistant's language and 24 hours.
            const missed = watch && !x.resolved_at && (!x.check_key || (watch.check_keys ?? []).includes(x.check_key)) ? missedDeadline(watch) : null;
            const missedAt = missed !== null ? clockTime(missed, this.hass?.locale, Date.now()) : null;
            const lead = watch ? homeIncidentLead(watch, x.check_key, x.reason, lang, x.home_words, x) : null;
            // 0.7.3 QA: a deadline's incident in the card's words (incident-lead.ts), open or closed.
            const said = x.missed_time && lead?.from === "reason" ? lead.text : x.reason;
            const reason = missedAt && !x.missed_time ? missedLine(lang, missedAt) : profileTimes(said, this.hass?.locale, this._keep(x), x.started_at);
            const title =
              lead?.from === "label"
                ? lead.text
                : glueText(reason && (lead || !x.title || x.title === name || x.rule_name === name) ? reason : x.title || reason || t.incident);
            return this._incRow(x, title, lead?.from === "label" ? glueText(reason) : null, !x.resolved_at, x.title);
          })}</ul>`
        : html`<div class="note">${r.error ? t.loadError : g.noIncidents30d}</div>`}
      ${all ? html`<a class="all-inc" href=${all} target="_blank" rel="noopener noreferrer">${g.allIncidents}${r.total > rows.length ? ` (${r.total})` : ""}${icon(ICONS.open)}</a>` : nothing}
    </div>`;
  }

  /** 0.7.2 review (round 2): names an incident's reason may hold ("Timer 07:00"), kept as written. */
  private _keep(x: { title?: string | null; rule_name?: string | null }): string[] {
    const item = this._item;
    return [x.title ?? "", x.rule_name ?? "", item?.name ?? "", ...(item?.kind === "watches" ? watchNames(item.w) : [])];
  }

  private _incidents(lang: string): TemplateResult | typeof nothing {
    if (this._scoped) return this._watchIncidents(lang);
    const t = this.t;
    const h = this._h30;
    if (!h) return nothing;
    const list = (h.recent_incidents ?? []).slice(0, 5);
    if (list.length) {
      return html`<div><h3>${t.recentIncidents}</h3><ul class="items">${list.map((x) => this._incRow(x, x.title || t.incident, glueText(profileTimes(x.reason, this.hass?.locale, this._keep(x), x.started_at))))}</ul></div>`;
    }
    const days = (historyDays(h, Date.now()) ?? []).filter((d) => (d.downtime_ms ?? 0) > 0).slice(-5).reverse();
    return html`<div><h3>${t.recentIncidents}</h3>${days.length
      ? html`<ul class="items">${days.map((d) => html`<li>${icon(ICONS.incident)}<span class="n">${t.downtimeOn(shortDate(d.date, lang), compactDuration(0, d.downtime_ms ?? 0, t.durUnits) ?? "")}</span></li>`)}</ul>`
      : html`<div class="note">${t.noRecentIncidents}</div>`}</div>`;
  }
}
