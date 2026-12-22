/*
 * custom:watchfor-panel-card — the building blocks of the WatchFor dashboard (v2).
 * part: hero (status, search, KPI tiles) · attention · watches · monitors · hosts · certificates.
 * All panels share one websocket subscription, one derived model per data push, and one page-wide
 * search/KPI filter (viewstate.ts), so typing in the hero or clicking a KPI filters every panel below.
 */

import { LitElement, html, nothing, type PropertyValues, type TemplateResult } from "lit";
import { repeat } from "lit/directives/repeat.js";
import { statusSource, type SourceSnapshot } from "./data";
import type { WatchforConfirm } from "./confirm";
import { integrationPath, openSettings, setSettings, watchSettingsSection, type SettingsSection, type WatchforSettings, type WatchRow } from "./settings";
import type { WatchforDetail } from "./detail";
import { absoluteTime, capitalize, checkTime, clockTime, compactDuration, formatPercent, formatUptime, hour12Of, longDate, noteTimeZones, numberLocale, prettyTarget, profileTimes, relativeTime, toMillis } from "./format";
import { expiryMonitor, expiryTone, GROUP_ORDER, isAliveWatch, monitorGroup, rowDevices, sinceLabel, watchIconKey, type DetailItem, type Expiry, type GroupId, type UnreportedExpiry, type WatchDetails } from "./groups";
import { batteryRowWord, rowName } from "./row-words";
import {
  batteryFilters,
  BATTERY_OVERRIDE_MS,
  batteryCounts,
  batteryKey,
  batteryRows,
  batterySearch,
  batteryStatusesAfter,
  batteryStrings,
  batteryStyles,
  filterBatteries,
  liveBatteryOverrides,
  renderBatteryTable,
  withBatteryOverrides,
  type BatteryFilter,
  type BatteryOverride,
  type BatteryRow,
} from "./batteries";
import { groupStatus, healthTileValue, homeAttention, okMark, statusWords, type HomeAttention } from "./status-words";
import { ensureHaForm, fire, hassSignature, languageOf, navigate, safeUrl, toast } from "./ha";
import { strings, type Strings } from "./i18n";
import { GROUP_ICONS, icon, ICONS, logomark, monitorTypeIcon, severityIcon, WATCH_ICONS } from "./icons";
import {
  baseFor,
  certOf,
  computeKpis,
  checkingCount,
  heroDot,
  homeHealth,
  hostCantRead,
  hostCheckOf,
  hasCriticalIncident,
  isCritical,
  isExpiringSoon,
  itemIncidents,
  panelInFilter,
  stillFailing,
  pulseState,
  soonExpiries,
  foldedInto,
  repeatedKeys,
  visibleFor,
  type Base,
  type HomeHealth,
  type IncidentRow,
  type Kpis,
  type PanelId,
  type Visible,
} from "./overview";
import { heroVerdict, verdictText, type HeroUnknown, type HeroVerdict } from "./hero-verdict";
import { hasResponseTime, itemIncident, needsAttention, pendingLabel, RESOURCE_WARN_PCT, SEVERITY_RANK, severityTone, waitingLabel, type Item, type MonitorItem, type WatchItem } from "./model";
import { panelStyles } from "./panel-styles";
import { TidyGrid, tidyGridStyles } from "./tidy-grid";
import { attentionTone, certsTone, haTone, healthTone, hostsTone, incidentsTone, monitorsTone, watchesToLook, type SectionTone } from "./section-tone";
import { blueprintImportPath, importedBlueprint, comingUp, pickTip, recently, tipContext, type ComingRow, type RecentRow, type TipId } from "./extras";
import { highlightRanges, search, withBatteriesView, type Query, type SearchResult } from "./search";
import { baseStyles } from "./styles";
import type { HomeAssistant } from "./types";
import { confirmIn } from "./confirm";
import { hasGoneFacts } from "./gone";
import { goneStrings, groupAdvice } from "./gone-i18n";
import { checkingWord, graceLine, pendingTileNote, startingIncidentLines, startingLine, stillChecking, watchStateWord } from "./pending";
import { zigbeeHeldLine, zigbeeHeldState } from "./zigbee-held";
import { itemPhrase, lowerFirst, phraseOn, watchNames, type ItemPhrase } from "./item-phrase";
import { dotGlue, glueText, NBSP } from "./nbsp";
import { certsHeader } from "./certs-header";
import {
  daysSince,
  deviceLabel,
  SILENCED_SHOWN,
  silencedButton,
  silencedCount,
  silencedGroups,
  silencedReminder,
  silencedSections,
  type SilencedRowView,
} from "./silenced";
import { addGhost, appPage, dropGhost, ghostFor, ghostLine, ghostsOf, ignoreChoices, ignoreContext, isGhost, lineKey, mediaKind, onGhosts, UNDO_MS, withGhosts, type Ghost, type IgnoreApplyDetail, type IgnoreChoice } from "./ignore";
import { entryTarget } from "./entry-row";
import { HOST_ICON, hostMatches, hostNeedsAttention, hostProblemShort, hostStyles, hostViewOf, renderHostAttRow, renderHostTile, type HostView } from "./host";
import { fitPlaceholder, shortPlaceholder } from "./fit-placeholder";
import { withoutRepeatedCertificates } from "./hero-words";
import { helpButton, helpDialog, helpSeen, helpStrings, helpStyles, loadHelpSeen, markHelpSeen } from "./help";
import { incidentWhen } from "./incident-when";
import { homeWatch, homeWatchStrings, renderWaitingRow } from "./home-watch";
import { otherHomesStyles, renderOtherHomes } from "./other-homes";
import { ERRORS_ICON, isSystemKind, systemStrings } from "./system-i18n";
import { CANT_CHECK_ICON, cantCheck, cantCheckItems, cantCheckStyles, cantCompare, cantGhosts, cantIgnoreCaption, cantIgnoreItem, ownGhosts, renderCantCheckRow } from "./cant-check";
import { cantCheckStrings } from "./cant-check-i18n";
import { openHostDialog, type WatchforHostDialog } from "./host-dialog";
import { hostStrings } from "./host-i18n";
import { accessNoteFor, changesWatchfor, homeBlocked, homeRemoved, homesUnavailable, homesUnavailableNew, notWatched, overLimit } from "./access";
import { attentionAttached, attentionCount, attentionDetached, heroAttached, heroCount, heroDetached, loadPins, markResolved, onPins, pinned, resolvedRecently, viewState, type KpiFilter, type ViewState } from "./viewstate";
import { heldWordFor } from "./watch-names";
import { alertingUrl, alertsOffStrings, renderAlertsOffRow, showsAlertsOff } from "./alerts-off";
import { showDialog } from "./open-dialogs";
import {
  type AttentionRow,
  type BadgeTone,
  attentionBadgeTone,
  attentionRows,
  attentionSummary,
  badgeDot,
  countedRows,
  isDigestIncident,
  unackedCritical,
} from "./attention";
import { attentionStrings } from "./attention-i18n";
import { attentionStyles } from "./attention-styles";

/** Home Assistant's "Add integration" with WatchFor picked (0.6.5: the panel's empty state offers it too). */
const ADD_INTEGRATION = "/config/integrations/dashboard/add?domain=watchfor";
/** 0.7: Settings › Repairs (a connection that can't add the home: Reconnect is there). */
const REPAIRS_PATH = "/config/repairs";
/** 0.7.5: a row's lines shown before "Show all N" (one more is shown rather than "Show all 6"). */
const LINES_SHOWN = 5;
/** 0.7: watches over the home's check limit named in the line; the rest behind "+N more" (keyboard too). */
const OVER_LIMIT_NAMES = 3;

/**
 * 0.7: where the "+N more" names go. Above the button by default; below when there's no room above (it would
 * leave the viewport or cover the note's title: at phone width the button sits right under it), and shifted
 * left so it never runs off the right edge. Measured while hidden, so it opens in place (no jump).
 */
export function placeTip(wrap: HTMLElement): void {
  const tip = wrap.querySelector<HTMLElement>(".tip");
  if (!tip) return;
  const title = wrap.closest(".hh-note")?.querySelector<HTMLElement>(".hh-title");
  tip.classList.remove("below");
  tip.style.removeProperty("--tip-shift");
  const display = tip.style.display;
  tip.style.visibility = "hidden";
  tip.style.display = "block";
  const r = tip.getBoundingClientRect();
  const t = title?.getBoundingClientRect();
  const covers = !!t && r.bottom > t.top && r.top < t.bottom && r.right > t.left && r.left < t.right;
  if (r.top < 8 || covers) tip.classList.add("below");
  const placed = tip.getBoundingClientRect();
  const over = placed.right - (document.documentElement.clientWidth - 8);
  if (over > 0) tip.style.setProperty("--tip-shift", `${-Math.min(over, Math.max(placed.left - 8, 0))}px`);
  tip.style.display = display;
  tip.style.visibility = "";
}

export type PanelPart = "hero" | "incidents" | "attention" | "watches" | "silenced" | "monitors" | "hosts" | "certificates" | "row";
export const PANEL_PARTS: PanelPart[] = ["hero", "incidents", "attention", "watches", "monitors", "hosts", "certificates"];
/** Parts the dashboard places by itself (not offered in the card editor). */
const AUTO_PARTS: PanelPart[] = ["silenced"];
type SinglePart = Exclude<PanelPart, "row">;

export interface PanelConfig {
  type: string;
  part?: PanelPart;
  title?: string;
  tags?: string[];
  entry_id?: string;
  /** certificates: rows shown before "All certificates & domains" (0 = all). */
  limit?: number;
  /** hero: show the search box (default true). */
  show_search?: boolean;
  /** certificates: path of the full certificates view, for the "view all" link. */
  view_all_path?: string;
  /** row: panels shown one under the other (0.7.5; side by side on wide screens before). */
  parts?: PanelPart[];
  /** 0.7.5, attention: list the open incidents in it (default true; false: only what needs attention, no incident). */
  show_incidents?: boolean;
}

const TICK_MS = 30_000;
const GROUP_PAGE = 24;
const HOVER_MS = 350;

// The tile preview follows the keyboard only when focus arrived by Tab: a click, a tap or a closing
// dialog also focuses the tile, and a preview left on by those looks stuck.
let lastTabAt = -1e9;
if (typeof window !== "undefined") {
  window.addEventListener("keydown", (e) => {
    if (e.key === "Tab") lastTabAt = performance.now();
  }, true);
}
const focusFromTab = (): boolean => performance.now() - lastTabAt < 600;

/**
 * 0.7.1 (owner: never a mid-label wrap): "2 batteries · see all" breaks between its parts, never inside one
 * ("2 baterijos · rodyti / visas"); a part longer than the line still wraps (never cut).
 */
function wholeParts(text: string): TemplateResult {
  const parts = text.split(" · ");
  return html`${parts.map((p, n) => html`${n ? " " : ""}<span class="part">${p}${n < parts.length - 1 ? `${NBSP}·` : ""}</span>`)}`;
}

/**
 * A KPI tile's line in its parts (" · "): each stays whole on a line when it fits ("Backups ·" then "Device health"),
 * never a ragged "Backups · Device / health" (QA 0.7.1, real HA at 1440 px); a part wider than the tile still wraps
 * inside itself, never cut off. The text reads the same ("Backups · Device health").
 */
function kpiSubParts(sub: string): string | TemplateResult[] {
  const parts = sub.split(" · ");
  if (parts.length < 2) return sub;
  return parts.map((p, n) => html`${n ? " " : nothing}<span class="k-part">${p}${n < parts.length - 1 ? `${NBSP}·` : nothing}</span>`);
}

export class WatchforPanelCard extends LitElement {
  static override properties = {
    _config: { state: true },
    _snap: { state: true },
    _vs: { state: true },
    _now: { state: true },
    _sig: { state: true },
    _open: { state: true },
    _shut: { state: true },
    _groupsOpen: { state: true },
    _hover: { state: true },
    _active: { state: true },
    _focused: { state: true },
    _pins: { state: true },
    _busy: { state: true },
    _tipsClosed: { state: true },
    _z2mClosed: { state: true },
    _silClosed: { state: true },
    _loDone: { state: true },
    _silAll: { state: true },
    _still: { state: true },
    _namesOpen: { state: true },
    _batFilter: { state: true },
    _batQuery: { state: true },
    _batShown: { state: true },
    _helpShown: { state: true },
    _batOver: { state: true },
  };
  declare _config: PanelConfig | undefined;
  declare _snap: SourceSnapshot;
  declare _vs: ViewState;
  declare _now: number;
  declare _sig: string;
  declare _open: ReadonlySet<string>;
  /** Rows the user collapsed (rows start expanded when only one or two need attention). */
  declare _shut: ReadonlySet<string>;
  declare _groupsOpen: ReadonlySet<string>;
  declare _hover: string;
  declare _active: number;
  declare _focused: boolean;
  declare _pins: string[];
  declare _busy: string;
  declare _tipsClosed: TipId[];
  /** The Zigbee2MQTT tip closed on this page (Later / Not now). */
  declare _z2mClosed: boolean;
  /** Reminder signatures closed on this page while the integration saves it. */
  declare _silClosed: string[];
  /** 0.6.5: long-offline integrations just ignored here, with their Undo (shown for a few seconds). */
  declare _loDone: Map<string, { text: string; undo: Record<string, unknown> | null; entryId: string }>;
  /** Ignored & paused groups shown in full (\"Show all N\"). */
  declare _silAll: string[];
  /** The status pulse rests while the page is hidden or the hero is scrolled away. */
  declare _still: boolean;
  /** 0.7: the entry whose "+N more" watches over the limit are shown (a click; hover and focus show them too). */
  declare _namesOpen: string | null;
  declare _batFilter: BatteryFilter;
  declare _batQuery: string;
  declare _batShown: boolean;
  /** 0.7.4: "How WatchFor works" is open (rendered only then). */
  declare _helpShown: boolean;
  /** Batteries just ignored or no longer ignored here, shown so before the next report says it (by batteryKey). */
  declare _batOver: ReadonlyMap<string, BatteryOverride>;

  private _io: IntersectionObserver | undefined;
  private _offscreen = false;
  private _hass: HomeAssistant | undefined;
  private _t: Strings = strings("en");
  private _unsubs: (() => void)[] = [];
  private _wgrid = new TidyGrid();
  private _tick: ReturnType<typeof setInterval> | undefined;
  private _hoverTimer: ReturnType<typeof setTimeout> | undefined;
  private _heroCounted = false;
  /** 0.7.5: counted as a Needs attention block with its incidents (viewstate.ts attentionCount). */
  private _attCounted = false;
  /** The incident a Resolve confirmation is asking about (cancelled if it goes away meanwhile). */
  private _confirming = "";
  /** Each battery click's own number (an error takes back only what that click showed). */
  private _batSeq = 0;
  private _base: Base | null = null;
  private _vis: Visible | null = null;
  private readonly _onVisibility = () => this._syncTicker();
  private readonly _onKey = (e: KeyboardEvent) => this._globalKey(e);

  /**
   * HA disconnects a hidden card unless it asks to stay (as its repairs/updates cards do): ours must
   * keep listening to the filter and the data to show itself again.
   */
  public connectedWhileHidden = true;

  constructor() {
    super();
    this.addEventListener("watchfor-detail-closed", () => this._syncHidden());
    this.addEventListener("watchfor-confirm-closed", () => this._syncHidden());
    this.addEventListener("watchfor-host-closed", () => this._syncHidden());
    this._snap = { status: "loading", receivedAt: 0 };
    this._vs = viewState.state;
    this._now = Date.now();
    this._sig = "";
    this._open = new Set();
    this._shut = new Set();
    this._groupsOpen = new Set();
    this._hover = "";
    this._active = 0;
    this._focused = false;
    this._pins = [];
    this._busy = "";
    this._tipsClosed = [];
    this._z2mClosed = false;
    this._silClosed = [];
    this._loDone = new Map();
    this._silAll = [];
    this._still = false;
    this._namesOpen = null;
    this._batFilter = "all";
    this._batQuery = "";
    this._batShown = false;
    this._helpShown = false;
    this._batOver = new Map();
  }

  static override styles = [baseStyles, panelStyles, tidyGridStyles, hostStyles, cantCheckStyles, otherHomesStyles, batteryStyles, helpStyles, attentionStyles];

  static async getConfigElement(): Promise<HTMLElement> {
    await ensureHaForm();
    return document.createElement("watchfor-panel-card-editor");
  }

  static getStubConfig(): Partial<PanelConfig> {
    return { part: "hero" };
  }

  setConfig(config: PanelConfig): void {
    if (!config || typeof config !== "object") throw new Error("Invalid configuration");
    const part = config.part === "row" || ([...PANEL_PARTS, ...AUTO_PARTS] as string[]).includes(String(config.part)) ? config.part : "hero";
    const parts = (Array.isArray(config.parts) ? config.parts : []).filter((p): p is SinglePart => (PANEL_PARTS as string[]).includes(p));
    this._config = { ...config, part, parts };
    if (this.isConnected) this._countAttention();
  }

  /** 0.7.5: in step with its config (the card editor changes it while the card is on the page). */
  private _countAttention(): void {
    const on = this._attentionWithIncidents;
    if (on && !this._attCounted) {
      this._attCounted = true;
      attentionAttached();
    } else if (!on && this._attCounted) {
      this._attCounted = false;
      attentionDetached();
    }
  }

  getCardSize(): number {
    return this._config?.part === "hero" ? 3 : this._config?.part === "monitors" ? 8 : 4;
  }

  getGridOptions() {
    return { columns: "full" as const, rows: "auto" as const, min_columns: 6 };
  }

  set hass(hass: HomeAssistant | undefined) {
    const first = !this._hass && !!hass;
    this._hass = hass;
    const sig = hassSignature(hass);
    if (sig !== this._sig) {
      this._sig = sig;
      noteTimeZones(hass);
      this._t = strings(languageOf(hass));
    }
    if (first && this.isConnected) this._attach();
  }

  get hass(): HomeAssistant | undefined {
    return this._hass;
  }

  private get _part(): PanelPart {
    return this._config?.part ?? "hero";
  }

  /** 0.6.7: an administrator chose "Administrators only" and this user isn't one (the integration left them out). */
  private _monitorsHidden(b: Base): boolean {
    return b.entries.some((e) => !!e.monitors_hidden);
  }

  /** The page shows the summary tiles (the hero): panel headers then leave the counts to them (0.6.5). */
  private get _tiles(): boolean {
    return this._has("hero") || heroCount() > 0;
  }

  private _has(p: SinglePart): boolean {
    return this._part === p || (this._part === "row" && !!this._config?.parts?.includes(p));
  }

  /* ---------------- lifecycle ---------------- */

  override connectedCallback(): void {
    super.connectedCallback();
    if (this._hass) this._attach();
    document.addEventListener("visibilitychange", this._onVisibility);
    window.addEventListener("watchfor-show-silenced", this._showSilenced);
    if (this._has("hero")) {
      heroAttached();
      this._heroCounted = true;
      window.addEventListener("keydown", this._onKey);
    }
    this._countAttention();
    // Pulses rest while scrolled away: the headline's and the open-incident rows'.
    if ((this._has("hero") || this._has("incidents")) && typeof IntersectionObserver !== "undefined") {
      this._io = new IntersectionObserver((entries) => {
        this._offscreen = !entries.some((e) => e.isIntersecting);
        this._syncTicker();
      });
      this._io.observe(this);
    }
    this._syncTicker();
  }

  override disconnectedCallback(): void {
    super.disconnectedCallback();
    this._wgrid.detach();
    for (const u of this._unsubs) u();
    this._unsubs = [];
    document.removeEventListener("visibilitychange", this._onVisibility);
    window.removeEventListener("watchfor-show-silenced", this._showSilenced);
    window.removeEventListener("keydown", this._onKey);
    if (this._heroCounted) {
      this._heroCounted = false;
      heroDetached();
    }
    if (this._attCounted) {
      this._attCounted = false;
      attentionDetached();
    }
    this._io?.disconnect();
    this._io = undefined;
    if (this._tick !== undefined) clearInterval(this._tick);
    this._tick = undefined;
    if (this._hoverTimer !== undefined) clearTimeout(this._hoverTimer);
  }

  private _attach(): void {
    if (this._unsubs.length || !this._hass) return;
    this._unsubs.push(
      statusSource(this._hass).add((s) => {
        this._snap = s;
      }),
      viewState.subscribe((s) => {
        this._vs = s;
      }),
      // Lines just ignored (with Undo) come and go.
      onGhosts(() => this.requestUpdate()),
    );
    if (this._has("monitors")) {
      this._pins = pinned();
      this._unsubs.push(onPins((p) => (this._pins = p)));
      void loadPins(this._hass);
    }
    // 0.7.4: How it works has its first-visit ring until this person opens it once.
    if (this._has("hero")) void loadHelpSeen(this._hass).then(() => this.requestUpdate());
  }

  private _syncTicker(): void {
    this._still = document.visibilityState === "hidden" || this._offscreen;
    // 0.7: Home health too (a watch that can't check says so once its sensors have been out for a few minutes).
    const needs = this._has("hero") || this._has("attention") || this._has("hosts") || this._has("incidents") || this._has("watches");
    if (needs && this.isConnected && document.visibilityState !== "hidden") {
      if (this._tick === undefined) {
        this._now = Date.now();
        this._tick = setInterval(() => (this._now = Date.now()), TICK_MS);
      }
    } else if (this._tick !== undefined) {
      clearInterval(this._tick);
      this._tick = undefined;
    }
  }

  protected override willUpdate(changed: PropertyValues): void {
    if (changed.has("_vs") && this._hover) {
      if (this._hoverTimer !== undefined) clearTimeout(this._hoverTimer);
      this._hoverTimer = undefined;
      this._hover = "";
    }
    if (changed.has("_snap") || changed.has("_config") || changed.has("_sig") || changed.has("_vs")) {
      const c = this._config;
      this._base = baseFor(this._snap.data, { entryId: c?.entry_id, tags: c?.tags ?? [] }, this._t, this._numLoc, this._lang);
      this._vis = this._base ? visibleFor(this._base, this._vs.query, this._vs.filter) : null;
    }
    // A report that moved on from what a battery row said when clicked replaces what the click showed.
    if (changed.has("_snap") && this._batOver.size) this._batPrune();
  }

  protected override updated(): void {
    // Home health's tiles in balanced rows, "11 batteries · see all" on one line (tidy-grid.ts).
    this._wgrid.attach(this.renderRoot.querySelector<HTMLElement>(".wgrid"));
    // An incident acknowledged from the keyboard: its row keeps the focus when it changes ("✓ Acknowledged").
    if (this._refocus) void this._refocusRow();
    if (this._has("monitors")) this._syncPins();
    this._refreshDetail();
    this.renderRoot.querySelector<WatchforHostDialog>("watchfor-host-dialog")?.refresh(this._hass, this._base?.entries ?? []);
    if (this._confirming && this._base && !this._base.incidents.some((r) => String(r.id) === this._confirming)) {
      this.renderRoot.querySelector<WatchforConfirm>("watchfor-confirm")?.cancel();
    }
    this._syncHidden();
  }

  private _incidentsOf(i: Item): IncidentRow[] {
    return this._base?.incidents.filter((r) => r.source?.key === i.key) ?? [];
  }

  /** An open detail dialog follows new data (an acknowledged or resolved incident, a status change). */
  private _refreshDetail(): void {
    const d = this.renderRoot.querySelector("watchfor-detail") as WatchforDetail | null;
    const key = d?.openKey;
    if (!d || !key || !this._base) return;
    const fresh = this._base.items.find((x) => x.key === key);
    if (fresh) d.refresh(fresh, this._incidentsOf(fresh));
  }

  /**
   * A panel with nothing to show (another tile's filter, no data of its kind) hides itself the way
   * HA's own cards do, so the section collapses instead of leaving a gap. Never while its dialog is open.
   */
  private _syncHidden = (): void => {
    const dialogOpen =
      [...this.renderRoot.querySelectorAll<WatchforDetail>("watchfor-detail")].some((d) => d.isOpen) ||
      [...this.renderRoot.querySelectorAll<WatchforConfirm>("watchfor-confirm")].some((d) => d.isOpen) ||
      [...this.renderRoot.querySelectorAll<WatchforSettings>("watchfor-settings")].some((d) => d.isOpen) ||
      [...this.renderRoot.querySelectorAll<WatchforHostDialog>("watchfor-host-dialog")].some((d) => d.isOpen);
    const empty = !dialogOpen && !this.renderRoot.querySelector(".panel");
    if (empty === this.hasAttribute("hidden")) return;
    this.style.display = empty ? "none" : "";
    this.toggleAttribute("hidden", empty);
    this.dispatchEvent(new CustomEvent("card-visibility-changed", { detail: { value: !empty }, bubbles: true, composed: true }));
  };

  /** Pinned monitors render as the large monitor tile (reused card element, created once per id). */
  private _syncPins(): void {
    const box = this.renderRoot.querySelector<HTMLElement>(".pins");
    if (!box) return;
    const ids = (box.dataset.pins ?? "").split(",").filter(Boolean);
    const have = new Map<string, HTMLElement>();
    for (const el of [...box.children] as HTMLElement[]) have.set(el.dataset.id ?? "", el);
    for (const [id, el] of have) if (!ids.includes(id)) el.remove();
    for (const id of ids) {
      let el = have.get(id) as (HTMLElement & { setConfig(c: unknown): void; hass?: HomeAssistant }) | undefined;
      if (!el) {
        el = document.createElement("watchfor-monitor-card") as HTMLElement & { setConfig(c: unknown): void; hass?: HomeAssistant };
        el.dataset.id = id;
        // 0.6.5: a pin opens the same Details as the monitor's tile (it opened Home Assistant's more-info).
        el.setConfig({ type: "custom:watchfor-monitor-card", monitor_id: id, tap_action: { action: "details" } });
      }
      if (el.hass !== this._hass) el.hass = this._hass;
      box.appendChild(el);
    }
  }

  private get _lang(): string {
    return languageOf(this._hass);
  }
  private get _numLoc(): string | undefined {
    return numberLocale(this._hass?.locale, this._lang);
  }
  private get _h12(): boolean | undefined {
    return hour12Of(this._hass?.locale);
  }

  /* ---------------- actions ---------------- */

  private _detail(i: Item): WatchforDetail | null {
    if (!this._hass) return null;
    this._hoverOut();
    let d = this.renderRoot.querySelector("watchfor-detail") as WatchforDetail | null;
    if (!d) {
      d = document.createElement("watchfor-detail") as WatchforDetail;
      this.renderRoot.appendChild(d);
    }
    // 0.6.5: a home's watch reads its incidents from the home's monitor (kept to its own checks).
    const entry = this._base?.entries.find((e) => e.entry_id === i.entryId);
    d.show(i, this._hass, this._incidentsOf(i), {
      homeMonitorId: entry?.home?.monitor_id ?? null,
      access: entry?.access ?? null,
      // 0.7.1: where a check turned off in WatchFor is turned on again (administrators only).
      alertingUrl: this._alertingUrl(i.entryId),
      watchRows: () => this._watchRows(i.entryId),
    });
    return d;
  }

  /** 0.7: the machine Home Assistant runs on (the Host tile and its Needs attention line). */
  private _host(b: Base): HostView | null {
    return hostViewOf(b.entries, this._hass);
  }

  private _openHost = (): void => {
    const hass = this._hass;
    const b = this._base;
    if (!hass || !b) return;
    this._hoverOut();
    const view = this._host(b);
    const limits = this._admin && view ? () => openSettings(this.renderRoot, hass, view.entryId, "host", [], this._openHost) : null;
    openHostDialog(this.renderRoot, hass, b.entries, limits);
  };

  /** Acknowledge exactly this incident (a monitor can have several open at once, one per rule). */
  private async _ack(ev: Event, id: number | string, entryId: string | null | undefined): Promise<void> {
    ev.stopPropagation();
    if (!this._hass || this._busy) return;
    // From the keyboard (a click with no pointer): its row keeps the focus (the button is busy, then "✓ Acknowledged").
    const keyboard = ev instanceof MouseEvent && ev.detail === 0;
    const key = keyboard ? ((ev.currentTarget as HTMLElement | null)?.closest<HTMLElement>("li.na-row")?.dataset.inc ?? null) : null;
    this._busy = `ack:${id}`;
    try {
      await this._hass.callService("watchfor", "acknowledge_incident", { incident_id: id, ...(entryId ? { config_entry_id: entryId } : {}) });
      toast(this, this._t.ackDone);
    } catch (err) {
      toast(this, this._t.ackFailed(err && typeof err === "object" && "message" in err ? String((err as { message: unknown }).message) : String(err)));
    } finally {
      this._busy = "";
    }
    if (key) {
      this._refocus = { key, until: Date.now() + 15_000 };
      void this._refocusRow();
    }
  }

  /** An incident acknowledged from the keyboard, until its row says so (WatchFor's answer, or the next refresh). */
  private _refocus: { key: string; until: number } | null = null;

  /**
   * Focus back in that incident's row when it was lost (its Acknowledge busy, then "✓ Acknowledged"): its Resolve,
   * which stays through both, else the row. Done once the row says acknowledged, or after 15 s.
   */
  private async _refocusRow(): Promise<void> {
    const want = this._refocus;
    if (!want) return;
    await this.updateComplete;
    const root = this.shadowRoot;
    const row = root?.querySelector<HTMLElement>(`li.na-row[data-inc="${CSS.escape(want.key)}"]`);
    if (!root || !row || Date.now() > want.until) {
      this._refocus = null;
      return;
    }
    if (row.classList.contains("acked")) this._refocus = null;
    if (root.activeElement && root.activeElement !== document.body) return;
    (row.querySelector<HTMLElement>('button[data-act="resolve"]:not([disabled])') ?? row).focus({ preventScroll: true });
  }
  /**
   * Resolve exactly this incident, after a confirmation that says what happens next: WatchFor resets the
   * rule's failure count, so a check that is still failing opens a new incident when the rule fires again.
   */
  private async _resolve(ev: Event, id: number | string, entryId: string | null | undefined, title: string, source: Item | null): Promise<void> {
    ev.stopPropagation();
    if (!this._hass || this._busy) return;
    const t = this._t;
    const failing = source ? stillFailing(source) : null;
    this._confirming = String(id);
    const ok = await confirmIn(this.renderRoot, {
      title: t.resolveTitle,
      body: t.resolveBody(title),
      note: failing === true ? t.resolveStillFailing : failing === null ? t.resolveMaybeFailing : null,
      confirm: t.resolve,
      cancel: t.cancel,
    }).finally(() => (this._confirming = ""));
    if (!ok || !this._hass || this._busy) return;
    this._busy = `res:${id}`;
    try {
      await this._hass.callService("watchfor", "resolve_incident", { incident_id: id, ...(entryId ? { config_entry_id: entryId } : {}) });
      if (source) markResolved(source.key);
      toast(this, t.resolveDone);
    } catch (err) {
      toast(this, t.resolveFailed(err && typeof err === "object" && "message" in err ? String((err as { message: unknown }).message) : String(err)));
    } finally {
      this._busy = "";
    }
  }


  private _toggle(set: "_open" | "_groupsOpen" | "_shut", key: string): void {
    const next = new Set(this[set]);
    if (next.has(key)) next.delete(key);
    else next.add(key);
    this[set] = next;
  }

  private _setFilter(f: KpiFilter): void {
    viewState.set({ filter: this._vs.filter === f ? null : f });
  }

  private _visible(i: Item): boolean {
    return !this._vis?.keys || this._vis.keys.has(i.key);
  }

  /* ---------------- search (hero) ---------------- */

  private _globalKey(e: KeyboardEvent): void {
    const path = e.composedPath();
    const typing = path.some((n) => n instanceof HTMLElement && (n.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(n.tagName)));
    const inCard = path.some((n) => n instanceof HTMLElement && n.tagName === "WATCHFOR-PANEL-CARD");
    const inDialog = path.some((n) => n instanceof HTMLElement && (n.tagName === "WATCHFOR-DETAIL" || n.tagName === "WATCHFOR-CONFIRM" || n.tagName === "DIALOG" || n.tagName === "HA-DIALOG" || n.tagName === "HA-MD-DIALOG"));
    if (e.key === "Escape" && !typing && this._vs.filter && inCard && !inDialog) {
      viewState.set({ filter: null });
      return;
    }
    if (e.key !== "/" || e.ctrlKey || e.metaKey || e.altKey) return;
    if (typing) return;
    const input = this.renderRoot.querySelector("input");
    if (!input) return;
    e.preventDefault();
    input.focus();
  }

  private _results(): SearchResult[] {
    if (!this._base || !this._vis || this._vis.q.empty) return [];
    const found = search(this._base.docs(), this._vis.q, 8);
    return withBatteriesView(found, this._batResult(this._base), this._vis.q, 8);
  }

  /** 0.7.1: "batteries" (or a battery device's name) finds the Batteries view, first. */
  private _batResult(b: Base): SearchResult | null {
    if (!this._batHost) return null;
    const rows = this._batRows(b);
    const s = batteryStrings(this._lang);
    const hit = batterySearch(rows, this._vs.query, s);
    const dh = b.items.find((i) => i.kind === "watches" && i.w.id === "device_health");
    if (!hit || !dh) return null;
    const low = rows.filter((r) => r.status === "low" || r.status === "critical").length;
    const doc = { ...b.docs().find((d) => d.item === dh), key: "batteries", item: dh, name: s.title, batteries: { query: hit.query, count: rows.length, low } };
    return { doc: doc as SearchResult["doc"], score: Number.POSITIVE_INFINITY };
  }

  private _onInput(e: Event): void {
    this._active = 0;
    viewState.set({ query: (e.target as HTMLInputElement).value });
  }

  private _onSearchKey(e: KeyboardEvent): void {
    const results = this._results();
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      if (!results.length) return;
      e.preventDefault();
      const d = e.key === "ArrowDown" ? 1 : -1;
      this._active = (this._active + d + results.length) % results.length;
    } else if (e.key === "Enter") {
      const r = results[this._active] ?? results[0];
      if (!r) return;
      e.preventDefault();
      this._openResult(r, e.ctrlKey || e.metaKey || e.shiftKey);
    } else if (e.key === "Escape") {
      if (this._vs.query) {
        e.preventDefault();
        e.stopPropagation();
        viewState.set({ query: "" });
      } else (e.target as HTMLInputElement).blur();
    }
  }

  private _openResult(r: SearchResult, inWatchfor = false): void {
    const d = r.doc;
    if (d.batteries) {
      this._batOpen(d.batteries.query);
      return;
    }
    if (d.device?.entityId) {
      fire(this, "hass-more-info", { entityId: d.device.entityId });
      return;
    }
    const url = safeUrl(d.item.url);
    if (inWatchfor && url) {
      window.open(url, "_blank", "noopener,noreferrer");
      return;
    }
    void this._detail(d.item);
  }

  /* ---------------- render ---------------- */

  protected override render(): TemplateResult | typeof nothing {
    if (!this._config) return nothing;
    const t = this._t;
    const s = this._snap;
    if (s.status === "not_set_up") {
      return this._has("hero")
        ? html`<div class="panel"><div class="empty tone-neutral"><span class="status-icon">${logomark()}</span><div><div class="et">${t.notSetUpTitle}</div><div class="eb">${t.notSetUpBody}</div>
            ${this._admin
              ? html`<a class="btn sm add-int" href=${ADD_INTEGRATION} @click=${(ev: Event) => this._navigate(ev, ADD_INTEGRATION)}>${icon(ICONS.puzzle)}${t.addIntegration}</a>`
              : nothing}</div></div></div>`
        : html``;
    }
    if (!this._base && s.status === "error") {
      // Only the hero explains it; the other panels stay out of the way.
      return this._has("hero")
        ? html`<div class="panel"><div class="empty tone-error" role="alert"><span class="status-icon">${icon(ICONS.problem)}</span><div><div class="et">${t.loadError}</div><div class="eb">${t.retrying}</div></div></div></div>`
        : html``;
    }
    if (!this._base) {
      return html`<div class="panel"><div class="skeleton" role="status" aria-label=${t.loading}><div class="sk" style="width:40%"></div><div class="sk" style="width:85%"></div></div></div>`;
    }
    if (this._part === "row") {
      const parts = (this._config.parts ?? []) as SinglePart[];
      const rendered = parts.map((p) => this._renderPart(p, this._base!)).filter((x) => x.strings.join("").trim() !== "");
      // 0.7.5 (owner): Needs attention full width, Home health under it (a dashboard made before 0.7.5 had them in one
      // row card, side by side).
      const stack = parts.includes("attention") && parts.includes("watches");
      return html`<div class="row n${rendered.length} ${stack ? "stack" : ""}">${rendered}</div>${this._silDialog(this._base)}${this._batDialog(this._base)}${this._helpDialog(this._base)}`;
    }
    return html`${this._renderPart(this._part, this._base)}${this._silDialog(this._base)}${this._batDialog(this._base)}${this._helpDialog(this._base)}`;
  }

  private _renderPart(p: SinglePart, b: Base): TemplateResult {
    switch (p) {
      case "hero":
        return this._hero(b);
      case "incidents":
        return this._incidents(b);
      case "attention":
        return this._attention(b);
      case "watches":
        return this._watches(b);
      case "monitors":
        return this._monitors(b);
      case "hosts":
        return this._hosts(b);
      case "silenced":
        return this._silenced(b);
      default:
        return this._certificates(b);
    }
  }

  private get _admin(): boolean {
    return !!this._hass?.user?.is_admin;
  }

  private get _entryId(): string | null {
    return this._config?.entry_id ?? this._base?.items[0]?.entryId ?? null;
  }

  /** Admins: change a setting right here (or Home Assistant's page for this entry). */
  private _settings(section: SettingsSection, entryId: string | null = null): void {
    if (!this._hass) return;
    // Home health's settings belong to the entry with the watches (one organization of several: its own).
    const entry = entryId ?? (section === "monitors" || section === "menu" ? this._entryId : this._watchEntryId);
    // The menu leads to the watches too: the list goes along whichever step opens first.
    const watches = section === "monitors" ? [] : this._watchRows(section === "menu" ? this._watchEntryId : entry);
    openSettings(this.renderRoot, this._hass, entry, section, watches);
  }

  /** The entry whose watches this card shows (the card's own, else the first watch's). */
  private get _watchEntryId(): string | null {
    return this._config?.entry_id ?? this._base?.items.find((i) => i.kind === "watches")?.entryId ?? this._entryId;
  }

  /** "Your watches" in the Watches dialog: each with its state in words and where its settings are. */
  private _watchRows(entryId: string | null): WatchRow[] {
    const t = this._t;
    const g = goneStrings(this._lang);
    return (this._base?.items ?? [])
      .filter((i): i is Extract<Item, { kind: "watches" }> => i.kind === "watches" && (!entryId || i.entryId === entryId))
      .map((i) => {
        // QA 0.7.1 (batch 9): a failing watch in its phrase, as the hero says it (a held alarm never "1 device offline").
        const said = i.watchState === "failing" ? phraseOn("attentionRow", this._itemPhrase(i), this._lang) : "";
        return {
          id: String(i.w.id),
          name: i.name,
          state: said || watchStateWord(i.w, i.watchState, t, g, i.severity),
          section: watchSettingsSection(String(i.w.id), i.w.kind),
          // QA 0.7: a watch of your own whose sensors are gone: its picker, without leaving the panel.
          pick: hasGoneFacts(i.w) ? () => void this._detail(i)?.focusPicker() : undefined,
        };
      });
  }

  private _chooseShown(): TemplateResult | typeof nothing {
    return this._admin ? html`<button class="btn text sm choose" @click=${() => this._settings("monitors")}>${this._t.chooseShown}</button>` : nothing;
  }

  private _toIntegration = (ev?: Event): void => {
    ev?.preventDefault();
    navigate(integrationPath(this._entryId));
  };

  private _head(path: string, title: string, extra?: TemplateResult | string | typeof nothing, tone = "neutral", src?: string): TemplateResult {
    return html`<div class="ph tone-${tone}">
      <span class="ph-icon">${icon(path)}</span>
      <h2>${this._config?.title || title}${src ? html`<span class="ph-src">${src}</span>` : nothing}</h2>
      ${extra && extra !== nothing ? html`<span class="ph-x">${extra}</span>` : nothing}
    </div>`;
  }

  private _name(text: string, q: Query | undefined): TemplateResult | string {
    if (!q || !q.words.length) return text;
    const ranges = highlightRanges(text, q);
    if (!ranges.length) return text;
    const out: (TemplateResult | string)[] = [];
    let at = 0;
    for (const [a, b] of ranges) {
      if (a > at) out.push(text.slice(at, a));
      out.push(html`<mark>${text.slice(a, b)}</mark>`);
      at = b;
    }
    if (at < text.length) out.push(text.slice(at));
    return html`${out}`;
  }

  /* ----- hero ----- */

  /** Panel visibility: under a KPI filter only the panels of that domain stay; a search hides panels without results. */
  private _shown(panel: PanelId, results: number): boolean {
    if (!panelInFilter(panel, this._vs.filter)) return false;
    return !(this._vis?.active && results === 0 && panel !== "certificates");
  }

  /**
   * 0.7.5 (owner): "Needs attention" and Needs attention's own badge whenever it counts something; else a calm status
   * ("All good", "Checking after restart", "Degraded" for a certificate soon with no row; hero-verdict.ts). What and
   * where is said in Needs attention, never here.
   */
  private _headline(b: Base, v: HeroVerdict): { text: string; sub: string; badge: { count: number; tone: BadgeTone } | null } {
    // 0.7.5 (owner): anything in Needs attention: "Needs attention" and the block's own badge (its count and colour),
    // nothing else. With nothing there, the calm word as before ("All good", "Checking after restart").
    const m = this._naModel(b, false, this._config?.show_incidents !== false, false);
    if (m.count) return { text: this._t.needsAttention, sub: "", badge: { count: m.count, tone: m.badge } };
    if (v.kind === "good") return { text: b.summary.headline || this._t.noItemsTitle, sub: "", badge: null };
    return { text: verdictText(v, this._lang, (why) => this._unknownWord(b, why)), sub: "", badge: null };
  }

  /** What the hero counts: Needs attention's rows, the incidents on none of them, the warnings with no row. */
  private _verdict(b: Base): HeroVerdict {
    const rows = this._attentionList(b);
    const keys = new Set(rows.map((i) => i.key));
    const health = homeHealth(b.items, { now: this._now, host: hostCheckOf(b.entries) });
    const watch = homeWatch(b.entries).state;
    const starting = b.items.some((i) => i.kind === "watches" && health.pending.includes(i.name) && i.w.pending === "starting");
    return heroVerdict({
      rows: rows.map((i) => ({ severity: i.severity === "problem" ? "problem" : "warning", critical: hasCriticalIncident(b, i) })),
      rowless: b.incidents.filter((r) => !r.source || !keys.has(r.source.key)).map((r) => ({ critical: isCritical(r.severity) })),
      warnings:
        (hostNeedsAttention(this._host(b)) ? 1 : 0) + cantCheckItems(b.items, this._now).length + (hostCantRead(health) ? 1 : 0) + soonExpiries(b).length,
      unknown: watch === "waiting" ? "waiting" : watch !== "watched" ? "not_watched" : checkingCount(health) ? (starting ? "starting" : "checking") : null,
    });
  }

  /**
   * Home health still checking, for its tile without names: "checking after restart", "2 sensors unavailable", else
   * "checking" (which ones: its section).
   */
  private _checkingShort(b: Base, h: ReturnType<typeof homeHealth>): string {
    const pending = b.items.filter((i): i is WatchItem => i.kind === "watches" && h.pending.includes(i.name));
    if (pending.some((i) => i.w.pending === "starting")) return goneStrings(this._lang).checkingSoon;
    const gone = pending.filter((i) => i.w.pending === "sensors_unavailable").length;
    if (gone) return cantCheckStrings(this._lang).unavailableCount(gone);
    // 0.7.3: nothing still being checked, only a settled one (a ZHA not run since the start): its own word ("not
    // running"), never a "checking" that would never end.
    // 0.7.3 review: "not running" before "checked by WatchFor" (a ZHA away is news, a deadline watch never is), and only
    // its first letter lowered: names keep theirs ("checked by WatchFor", never "watchfor").
    const settledOf = pending.length > 0 && !pending.some((i) => stillChecking(i.w)) ? (pending.find((i) => i.w.pending === "zha_not_run") ?? pending[0]) : undefined;
    const settled = settledOf ? goneStrings(this._lang).pendShort[settledOf.w.pending ?? ""] : undefined;
    if (settled) return lowerFirst(settled, this._lang);
    return this._checkingWord(b, h).toLocaleLowerCase(this._lang);
  }

  /** A status not judged yet, in a word: no name, no count. */
  private _unknownWord(b: Base, why: HeroUnknown): string {
    const g = goneStrings(this._lang);
    if (why === "waiting") return homeWatchStrings(this._lang).waitingHead;
    if (why === "not_watched") return g.pendShort.no_home ?? homeWatchStrings(this._lang).noneWhy;
    if (why === "starting") return g.checkingSoon;
    return this._checkingWord(b, homeHealth(b.items, { now: this._now, host: hostCheckOf(b.entries) })) || this._t.pulse.none!;
  }

  /** QA 0.7.1: "Home Assistant host: can't read" · why ("Access refused", "Trying again"). */
  private _hostCant(b: Base): { text: string; sub: string } {
    const hs = hostStrings(this._lang);
    const why = this._host(b)?.host.unavailable === "permission" ? hs.whyPermission : hs.whyError;
    return { text: `${hs.title}${this._t.colon}${hs.cantRead.toLocaleLowerCase(this._lang)}`, sub: capitalize(why) };
  }

  /** What needs attention, in the hero's order (QA 3): the hero names it, the Home health tile reads it. */
  private _attentionList(b: Base): Item[] {
    return withoutRepeatedCertificates(
      b.items.filter((i) => i.severity === "problem" || i.severity === "warning"),
      (i) => certOf(b, i),
    ).sort((a, c) => this._attOrder(b, a, c));
  }

  /**
   * 0.7.1 (owner): what the hero names under Home health: its watches that need attention (in the hero's order) and
   * the host over a limit (counted by WatchFor or local only). The Home health tile and its section read this.
   */
  private _homeAttention(b: Base): HomeAttention & { items: WatchItem[]; host: HostView | null } {
    const view = this._host(b);
    const host = hostNeedsAttention(view) ? view : null;
    return { ...homeAttention(this._attentionList(b), !!host), host };
  }

  /** Home health's tone, the tile's and its section's: a local host over a limit is amber too (the hero names it). */
  private _healthTone(b: Base, h: HomeHealth): SectionTone {
    const notSent = overLimit(b.entries).reduce((n, o) => n + o.names.length, 0);
    const localHost = hostNeedsAttention(this._host(b)) && h.host !== "problem" ? 1 : 0;
    return healthTone(h, { notSent, look: watchesToLook(b.items) + localHost });
  }

  /**
   * A line's first letter in capitals, unless the line starts with a name as its user wrote it ("eBike charger: checking
   * after restart", "kitchen leak: …"; 0.7.1 review).
   */
  private _lineStart(text: string, b: Base): string {
    return b.items.some((i) => i.name && text.startsWith(i.name)) ? text : capitalize(text);
  }

  /**
   * QA batch 10: what Home health is still checking, in a word: "Not checked" when all of it waits on a Zigbee bridge
   * away past its grace, else "Checking" (the host's first reading too).
   */
  private _checkingWord(b: Base, h: ReturnType<typeof homeHealth>): string {
    const ws = b.items.filter((x): x is WatchItem => x.kind === "watches" && h.checking.includes(x.name)).map((x) => x.w);
    return checkingWord(ws, this._t, goneStrings(this._lang), h.host === "checking");
  }

  /** 0.7.1 QA: the grace line of the one watch Home health is checking, if it is in its grace. */
  private _graceOf(b: Base, h: ReturnType<typeof homeHealth>): string | null {
    const i = b.items.find((x): x is WatchItem => x.kind === "watches" && h.checking.includes(x.name));
    return i ? graceLine(i.w, this._lang, this._now) : null;
  }

  /**
   * One order for the hero and Needs attention (QA 3): a Safety watch first, then by severity, then the longest
   * out (the oldest "since"); the name only to break a tie, never alphabetical on its own.
   */
  private _attOrder(b: Base, a: Item, c: Item): number {
    const safety = (i: Item) => (i.kind === "watches" && i.w.safety ? 0 : 1);
    return safety(a) - safety(c) || SEVERITY_RANK[a.severity] - SEVERITY_RANK[c.severity] || this._ageOf(b, a) - this._ageOf(b, c) || a.name.localeCompare(c.name);
  }

  /** Since when it needs attention (ms; Infinity when not known): its problems' oldest, else its incident's start. */
  private _ageOf(b: Base, i: Item): number {
    const started = toMillis(itemIncident(i)?.started_at ?? null);
    const d = i.kind === "watches" ? b.details.get(i.key) : null;
    const oldest = d?.items.reduce<number | null>((m, x) => (x.sinceMs !== null && (m === null || x.sinceMs < m) ? x.sinceMs : m), null) ?? null;
    return oldest ?? started ?? Number.POSITIVE_INFINITY;
  }

  /** The item's phrase, long and short (item-phrase.ts). */
  private _itemPhrase(i: Item): ItemPhrase {
    return itemPhrase(i, {
      t: this._t,
      lang: this._lang,
      now: this._now,
      numLoc: this._numLoc,
      details: this._base?.details,
      time: (v) => clockTime(v, this._hass?.locale, this._now),
      heldWord: heldWordFor(this._hass, this._lang),
      locale: this._hass?.locale,
    });
  }

  /** The animated status dot (WatchFor's sonar): one element, two pseudo-element rings, CSS only. */
  private _pulse(state: string, ping: boolean, small = false, said?: string): TemplateResult {
    const label = said ?? this._t.pulse[state] ?? state;
    return html`<span class="pulse s-${state} ${ping ? "ping" : "beat"} ${small ? "sm" : ""} ${this._still ? "still" : ""}" role="img" aria-label=${label}></span>`;
  }

  private _hero(b: Base): TemplateResult {
    const t = this._t;
    const k = computeKpis(b);
    const verdict = this._verdict(b);
    const head = this._headline(b, verdict);
    const available = this._snap.status !== "error" && !this._snap.data?.entries?.some((e) => e.available === false);
    // QA 0.7.1: still checking (a fresh install, the start's hold): the signal Home health and Needs attention read too.
    const health = homeHealth(b.items, { now: this._now, host: hostCheckOf(b.entries) });
    const checking = checkingCount(health);
    const hostCant = hostCantRead(health);
    // The dot and the words never disagree: amber names why (0.7.1: also what is coming up).
    const dot = heroDot(b, {
      available,
      host: hostNeedsAttention(this._host(b)),
      cant: cantCheckItems(b.items, this._now),
      watched: homeWatch(b.entries).state === "watched",
      pending: checking,
      hostCant,
    });
    // 0.7.3: "Degraded" (a check that can't run, a certificate soon) is amber, never a grey or green dot.
    const p0 = verdict.kind === "degraded" && available && (dot.state === "ok" || dot.state === "none") ? { state: "warning" as const, ping: false } : dot;
    // 0.7.5 (owner): with a count, the dot is its colour: red, amber, or calm blue once every row is acknowledged.
    const p = available && head.badge ? badgeDot(head.badge.tone, p0) : p0;
    // Its grey dot says "Checking" then, never "No data"; the host that can't read: "Can't read".
    const grey = available && p.state === "none";
    const said = grey && checking ? this._checkingWord(b, health) || t.pulse.none : grey && hostCant ? hostStrings(this._lang).cantRead : t.pulse[p.state];
    const tone = p.state === "problem" ? "error" : p.state === "warning" ? "warning" : p.state === "ok" ? "success" : p.state === "acked" ? "work" : "neutral";
    const updated = relativeTime(b.updatedAt, this._now, t);
    const showSearch = this._config?.show_search !== false;
    const results = this._focused ? this._results() : [];
    const vis = this._vis;
    const f = this._vs.filter;
    return html`<div class="panel hero">
      <div class="hero-top">
        <div class="headline-block tone-${tone}">
          ${this._pulse(p.state, p.ping, false, said)}
          <div class="hl">
            <div class="headline" role="status" aria-live="polite"><span class="visually-hidden">${said}: </span>${head.text}${head.badge
              ? html` <span class="count tone-${head.badge.tone}">${head.badge.count}</span>`
              : nothing}</div>
            ${head.sub ? html`<div class="subline">${head.sub}</div>` : nothing}
            <div class="meta" title=${absoluteTime(b.updatedAt, this._hass?.locale) ?? ""}>${[b.orgName, updated ? t.updated(updated) : null].filter(Boolean).join(" · ")}</div>
          </div>
        </div>
        <div class="hero-tools ${showSearch ? "" : "no-search"}">
          ${showSearch ? this._search(results) : nothing}
          ${helpButton(helpStrings(this._lang), !helpSeen(), this._helpOpen)}
        </div>
        ${this._admin
          ? html`<button class="icon-btn gear" aria-label=${t.settingsOpen} title=${t.settingsOpen} @click=${() => this._settings("menu")}>${icon(ICONS.settings)}</button>`
          : nothing}
      </div>
      ${((tiles) => html`<div class="kpis n${tiles.length}" role="group" aria-label=${t.overview}>${tiles}</div>`)(this._kpiTiles(k, f, b))}
      ${this._monitorsHidden(b) ? html`<div class="hidden-note" role="note">${icon(ICONS.hide)}<span>${goneStrings(this._lang).monitorsAdminsOnly}</span></div>` : nothing}
      ${renderOtherHomes(b.entries, this._lang, t.openWatchfor)}
      ${f || (vis?.q && !vis.q.empty)
        ? html`<div class="active-filter" role="status">
            ${f ? html`<span class="chip tone-neutral">${t.filterLabel[f]}</span>` : nothing}
            <span class="mc">${this._filterCount(b)}</span>
            <button class="btn outline sm" @click=${() => viewState.set({ query: "", filter: null })}>${icon(ICONS.close)}${t.clearFilter}</button>
          </div>`
        : nothing}
    </div>`;
  }

  /** The line next to the active filter: what the tile shows ("37 monitors · all up"), or the search result count. */
  /** The open incidents a search keeps (by their item, or by title when they have none here). */
  private _incidentRows(b: Base): IncidentRow[] {
    const vis = this._vis;
    if (!vis || vis.q.empty) return b.incidents;
    const words = vis.q.words.join(" ");
    return b.incidents.filter((r) => (r.source ? !!vis.keys?.has(r.source.key) : r.title.toLowerCase().includes(words)));
  }

  private _filterCount(b: Base): string {
    const t = this._t;
    const f = this._vs.filter;
    const vis = this._vis;
    const shown = (i: Item) => !vis?.keys || vis.keys.has(i.key);
    const searching = !!vis && !vis.q.empty;
    if (f === "expiring") {
      const list = this._certList(b, b.expiries);
      return t.domCerts(list.filter((e) => e.kind === "certificate").length, list.filter((e) => e.kind === "domain").length, list.filter((e) => isExpiringSoon(e.days)).length);
    }
    if (f === "incidents") {
      const rows = this._incidentRows(b);
      return rows.length ? t.domIncidents(rows.length, rows.filter((r) => r.acknowledged).length) : t.noResults;
    }
    const list = b.items.filter(shown);
    if (!list.length) return searching ? t.noResultsFor(this._vs.query) : t.noResults;
    if (f === "monitors") {
      const ms = list.filter((i) => i.kind === "monitors");
      const c = (s: string) => ms.filter((m) => m.severity === s).length;
      // 0.7.1: a certificate monitor folded into its site counts once, as the tile and Needs attention say.
      const folded = repeatedKeys(b);
      const warn = ms.filter((m) => m.severity === "warning" && !folded.has(m.key)).length;
      return t.domMonitors(ms.length, c("problem"), warn, c("ok") + c("neutral"), c("paused"));
    }
    if (f === "hosts") {
      const hs = list.filter((i) => i.kind === "hosts");
      return t.domHosts(hs.length, hs.filter((h) => h.status === "down").length);
    }
    if (f === "health") return t.domWatches(list.length, list.filter((i) => i.kind === "watches" && i.watchState === "failing").length);
    if (f === "ha") return t.domHa;
    return t.resultsN(list.length);
  }

  private _search(results: SearchResult[]): TemplateResult {
    const t = this._t;
    const open = this._focused && results.length > 0;
    const active = Math.min(this._active, Math.max(0, results.length - 1));
    return html`<div class="search ${this._focused ? "focused" : ""}">
      ${icon(ICONS.search, "icon s-icon")}
      <input
        type="search"
        role="combobox"
        aria-label=${t.searchLabel}
        aria-expanded=${open ? "true" : "false"}
        aria-controls="wf-results"
        aria-autocomplete="list"
        aria-activedescendant=${open ? `wf-r-${active}` : ""}
        ${fitPlaceholder(this._base && this._monitorsHidden(this._base) ? goneStrings(this._lang).searchHomeOnly : t.searchPlaceholder, shortPlaceholder(this._lang))}
        .value=${this._vs.query}
        @input=${this._onInput}
        @keydown=${this._onSearchKey}
        @focus=${() => (this._focused = true)}
        @blur=${() => setTimeout(() => (this._focused = false), 150)}
        autocomplete="off"
        spellcheck="false"
      />
      <kbd aria-hidden="true">/</kbd>
      ${open
        ? html`<ul id="wf-results" role="listbox" aria-label=${t.searchLabel}>
            ${results.map((r, idx) => {
              const d = r.doc;
              const it = d.item;
              const tone = d.batteries ? (d.batteries.low ? "warning" : "neutral") : severityTone(d.device ? "problem" : it.severity);
              const kind = d.batteries ? t.homeHealth : d.device ? t.device : it.kind === "monitors" ? String(it.m.type ?? "").toUpperCase() : it.kind === "hosts" ? t.kpiServers : t.homeHealth;
              const path = d.batteries ? ICONS.battery : d.device ? ICONS.devices : it.kind === "monitors" ? monitorTypeIcon(it.m.type) : it.kind === "hosts" ? ICONS.server : WATCH_ICONS[watchIconKey(it.w)];
              const extra = d.batteries
                ? batteryStrings(this._lang).summary(d.batteries.count, d.batteries.low)
                : d.device
                  ? `${it.name}${d.device.sinceMs ? ` · ${sinceLabel(d.device.sinceMs, this._now, t, this._lang, this._h12)}` : ""}`
                  : this._statusWord(it);
              return html`<li id="wf-r-${idx}" role="option" aria-selected=${idx === active ? "true" : "false"} class="tone-${tone} ${idx === active ? "act" : ""}"
                @mousedown=${(e: Event) => e.preventDefault()} @click=${() => this._openResult(r)} @mousemove=${() => (this._active = idx)}>
                <span class="r-icon">${icon(path)}</span>
                <span class="r-main"><span class="r-name">${this._name(d.name, this._vis?.q)}</span><span class="r-sub">${extra}</span></span>
                <span class="r-kind">${kind}</span>
              </li>`;
            })}
          </ul>`
        : nothing}
      ${this._focused && !this._vs.query ? html`<div class="hint" aria-hidden="true">${t.searchHint}</div>` : nothing}
    </div>`;
  }

  private _kpiTiles(k: Kpis, f: KpiFilter | null, b: Base): TemplateResult[] {
    const t = this._t;
    // 0.7.1: a good tile is green with a check mark and a plain word; a bad one names the problem; no data says so.
    const tiles: { id: KpiFilter; tone: string; path: string; title: string; value: string; sub: string; live?: TemplateResult; good?: boolean }[] = [];
    const sw = statusWords(this._lang);
    const alive = k.ha.item && k.ha.item.kind === "watches" ? k.ha.item.w : null;
    const ping = relativeTime(alive?.last_ping_at ?? null, this._now, t);
    const waiting = homeWatch(b.entries).state === "waiting";
    if (waiting) {
      // 0.7 QA: nothing checks it from outside while the home waits for a slot (never "Online · checked from outside").
      tiles.push({ id: "ha", tone: haTone(k.ha.state, true), path: ICONS.ha, title: t.kpiHa, value: goneStrings(this._lang).pendShort.no_home ?? "", sub: homeWatchStrings(this._lang).waitingTile });
    } else tiles.push({
      id: "ha",
      tone: haTone(k.ha.state),
      path: ICONS.ha,
      title: t.kpiHa,
      value:
        k.ha.state === "ok"
          ? t.kpiHaOk
          : k.ha.state === "failing"
            ? t.kpiHaDown
            : k.ha.state === "unknown" && alive
              ? watchStateWord(alive, "unknown", t, goneStrings(this._lang))
              : t.kpiHaNone,
      good: k.ha.state === "ok" && !notWatched(alive),
      // The source is worth saying ("checked from outside"); "Online" already says it is fine (no green dot).
      // 0.7: without a home nothing checks it from outside: the value says so, no line under it.
      // Removed in WatchFor: why, next to "Not watched from outside".
      sub: notWatched(alive) ? (homeRemoved(b.entries) ? t.kpiHaRemoved : "") : ping ? t.kpiHaPing(ping) : t.kpiHaSub,
    });
    if (k.health.total) {
      const h = k.health;
      // QA: watches over the home's check limit aren't sent to WatchFor: never a quiet green tile.
      const notSent = overLimit(b.entries).reduce((n, o) => n + o.names.length, 0);
      // 0.7.1 (owner): one source of truth with the hero. What it names under Home health (its watches that need
      // attention, the host over a limit, counted by WatchFor or local only) is the tile's word: "1 problem" (red),
      // "2 need attention" (amber), never "All OK" beside a headline about the disk.
      const seen = this._homeAttention(b);
      // 0.7.3 review: counted as the hero counts it: a watch OK again with its critical incident still open is a
      // problem here too ("1 problem", never "1 needs attention" under a hero that says "1 problem"), its sub says why.
      const incOnly = seen.items.filter((i) => i.severity !== "problem" && hasCriticalIncident(b, i));
      const att = incOnly.length ? { ...seen, critical: seen.critical + incOnly.length } : seen;
      const incOpen = incOnly.map((i) => itemIncidents(b, i)).filter((x): x is NonNullable<typeof x> => !!x);
      const lead = att.items[0] ?? null;
      const healthTn = incOpen.some((x) => !x.acked) ? "error" : this._healthTone(b, h);
      // Every watch OK, nothing else to say: "All OK" (8 watches), green with its check mark.
      const allOk = !att.count && h.ok === h.total && !h.cantCheck.length && !notSent && healthTn === "success";
      const healthValue = healthTileValue(h, att, allOk, t, statusWords(this._lang), cantCheckStrings(this._lang).state);
      // The count is the value's ("5 of 8 OK"), else said under it ("8 watches").
      const counted = healthValue === t.kpiHealthOk(h.ok, h.total);
      tiles.push({
        id: "health",
        tone: healthTn,
        good: allOk,
        path: lead ? WATCH_ICONS[watchIconKey(lead.w)] : att.host ? HOST_ICON : h.cantCheck.length ? CANT_CHECK_ICON : WATCH_ICONS.generic,
        title: t.kpiHealth,
        value: healthValue,
        // 0.7.3 (owner, variant A1): counts only ("8 watches"); what and where is in Needs attention.
        sub: [
          counted ? null : incOnly.length ? t.kpiHealthOk(h.ok, h.total) : t.watchesN(h.total),
          incOpen.length ? t.incidentsOpen(incOpen.reduce((n, x) => n + x.count, 0), incOpen.reduce((n, x) => n + x.ackedCount, 0)) : null,
          // Beside "1 problem", the rest that need a look, counted ("1 needs attention"): the badge's number, in words.
          att.critical && att.count > att.critical ? t.needAttention(att.count - att.critical) : null,
          h.cantCheck.length ? cantCheckStrings(this._lang).count(h.cantCheck.length) : null,
          // 0.7.3: what it is still checking, in a word ("checking after restart"); which ones in its section.
          !att.count && h.ok + h.failing + h.cantCheck.length < h.total ? this._checkingShort(b, h) : null,
          notSent ? homeWatchStrings(this._lang).notSent(notSent) : null,
        ]
          .filter(Boolean)
          .join(" · "),
      });
    }
    if (k.monitors.total) {
      const m = k.monitors;
      // 0.7.1: the value names the worst ("1 down", "2 need attention"); all fine is "All up" with its check mark;
      // nothing up yet says why (paused, waiting). The line under it counts the rest ("36 up · 1 paused").
      const allUp = !m.down && !m.warn && m.up > 0;
      tiles.push({
        id: "monitors",
        tone: monitorsTone(m),
        good: allUp,
        path: ICONS.pulse,
        title: t.kpiMonitors,
        value: m.down
          ? t.kpiDown(m.down)
          : m.warn
            ? t.needAttention(m.warn)
            : allUp
              ? sw.allUp
              : m.paused && !m.pending.length
                ? t.paused(m.paused)
                : sw.noReport,
        sub: [
          m.up && (m.down || m.warn || allUp) ? t.kpiUp(m.up) : null,
          m.down && m.warn ? t.needAttention(m.warn) : null,
          m.paused && (m.up || m.down || m.warn || m.pending.length) ? t.paused(m.paused) : null,
          m.pending.length ? pendingLabel(t, m.pending) : null,
        ]
          .filter(Boolean)
          .join(" · "),
      });
    }
    if (k.hosts.total) {
      tiles.push({
        id: "hosts",
        tone: hostsTone(k.hosts),
        path: ICONS.server,
        title: t.kpiServers,
        // 0.7.1: "1 offline" or "1 needs attention" (over a limit) names it; all fine is "All online" with its check
        // mark; none reported yet says so (never "0 online").
        good: !k.hosts.offline && !k.hosts.warn && k.hosts.online === k.hosts.total,
        value: k.hosts.offline
          ? `${k.hosts.offline} ${t.hostStatus.down!.toLowerCase()}`
          : k.hosts.warn
            ? t.needAttention(k.hosts.warn)
            : !k.hosts.online
              ? sw.noReport
              : k.hosts.online === k.hosts.total
                ? sw.allOnline
                : t.kpiOnline(k.hosts.online),
        sub: [
          k.hosts.online === k.hosts.total && !k.hosts.warn ? sw.servers(k.hosts.total) : k.hosts.online && (k.hosts.offline || k.hosts.warn) ? t.kpiOnline(k.hosts.online) : null,
          k.hosts.offline && k.hosts.warn ? t.needAttention(k.hosts.warn) : null,
        ]
          .filter(Boolean)
          .join(" · "),
      });
    }
    // 0.7.5: digest-level incidents (low batteries) aren't counted: Needs attention lists them as problems.
    const alerting = b.incidents.filter((r) => !isDigestIncident(r));
    const open = b.incidents.length ? alerting.length : k.incidents.open;
    const acked = b.incidents.length ? alerting.filter((r) => r.acknowledged).length : k.incidents.acked;
    // 0.6.7: "Administrators only" hides the organization's incidents from this user: no "None" that isn't true.
    if (!this._monitorsHidden(b)) tiles.push({
      id: "incidents",
      // Not acknowledged → red (amber when only warnings); only acknowledged ones → blue.
      tone: incidentsTone(alerting, { open, acked }),
      path: ICONS.incident,
      title: t.kpiIncidents,
      // 0.7.1: "1 open" (never a bare "1"); "None" green with its check mark.
      value: open ? sw.open(open) : t.kpiNone,
      good: !open,
      // "None" says it all (no "All clear" under it).
      // 0.7.3 (variant A1): a count, never its name ("1 not acknowledged", "all acknowledged").
      sub: open ? t.kpiIncidentsMany(open, acked) : "",
    });
    if (k.expiring) {
      tiles.push({
        id: "expiring",
        tone: expiryTone(k.expiring.days),
        path: k.expiring.kind === "domain" ? ICONS.domain : ICONS.cert,
        title: t.kpiExpiring,
        value: k.expiring.days <= 0 ? t.expiredAgo(-k.expiring.days) : t.daysLeft(k.expiring.days),
        // 0.7.3 (variant A1): the days only; which one is in its list.
        sub: "",
      });
    }
    const out: TemplateResult[] = tiles.map(
      (x) => html`<button class="kpi tone-${x.tone} ${f === x.id ? "on" : ""}" aria-pressed=${f === x.id ? "true" : "false"} @click=${() => this._setFilter(x.id)}>
        <span class="k-top"><span class="k-icon">${icon(x.path)}</span><span class="k-title">${x.title}</span>${x.live ?? nothing}</span>
        <span class="k-value">${x.tone === "success" ? okMark() : nothing}${x.value}</span>
        ${x.sub ? html`<span class="k-sub" title=${x.sub}>${kpiSubParts(x.sub)}</span>` : html`<span class="k-sub" aria-hidden="true"></span>`}
      </button>`,
    );
    // 0.7: the Host tile after Home Assistant and Home health (it opens its dialog; it is no filter).
    const host = this._host(b);
    if (host) out.splice(tiles.filter((x) => x.id === "ha" || x.id === "health").length, 0, renderHostTile(host, hostStrings(this._lang), this._numLoc, this._lang, this._openHost));
    return out;
  }

  /**
   * Why Home health isn't all OK, in plain words (0.6.5): "System health: checking after restart, from 19:42",
   * "waiting for a sensor: Smoke alarm", "1 waiting for first check (Backups)". Never a bare count.
   */
  private _healthWhy(b: Base, h: ReturnType<typeof homeHealth>): string {
    const t = this._t;
    const g = goneStrings(this._lang);
    const starting: string[] = [];
    const firstCheck: string[] = [];
    // 0.6.7: each reason as the watches themselves say it ("sensor unavailable: Freezer, Water leak"), never
    // "waiting for first check" for a watch whose sensors are unavailable (seen on a real home).
    const other = new Map<string, string[]>();
    for (const i of b.items) {
      if (i.kind !== "watches" || !h.pending.includes(i.name)) continue;
      const note = pendingTileNote(i.w, i.name, g, this._hass?.locale, this._now, this._lang);
      const code = i.w.pending ?? "";
      if (note) starting.push(note);
      else if (!code || code === "first_check" || !g.pendShort[code]) firstCheck.push(i.name);
      else other.set(code, [...(other.get(code) ?? []), i.name]);
    }
    const lower = (s: string) => `${s.charAt(0).toLocaleLowerCase(this._lang)}${s.slice(1)}`;
    return [
      ...starting,
      // QA: "3 sensors unavailable" (never "sensor unavailable: 3"); two or fewer are named.
      ...[...other].map(([code, names]) =>
        names.length > 2 && code === "sensors_unavailable"
          ? cantCheckStrings(this._lang).unavailableCount(names.length)
          : `${lower(g.pendShort[code]!)}: ${names.length <= 2 ? names.join(", ") : names.length}`,
      ),
      firstCheck.length ? pendingLabel(t, firstCheck) : null,
      h.waiting.length ? waitingLabel(this._lang, h.waiting) : null,
      // 0.7.1: no reading yet is no error ("No report yet"); only one that failed "can't read".
      h.host === "unknown"
        ? `${hostStrings(this._lang).tile}: ${(this._host(b)?.host.unavailable ? hostStrings(this._lang).cantRead : statusWords(this._lang).noReport).toLocaleLowerCase(this._lang)}`
        : null,
      // QA 0.7.1: before its first reading: "checking", never "can't read".
      h.host === "checking" ? `${hostStrings(this._lang).tile}: ${(t.watchState.unknown ?? "").toLocaleLowerCase(this._lang)}` : null,
    ]
      .filter(Boolean)
      .join(" · ");
  }

  private _statusWord(i: Item): string {
    const t = this._t;
    if (i.kind === "watches") {
      // QA 0.7.1 (batch 9): a failing watch in its phrase, as the hero says it.
      const said = i.watchState === "failing" ? phraseOn("attentionRow", this._itemPhrase(i), this._lang) : "";
      return said || watchStateWord(i.w, i.watchState, t, goneStrings(this._lang), i.severity);
    }
    if (i.kind === "hosts") return t.hostStatus[i.status] ?? i.status;
    return t.status[i.status] ?? i.status;
  }

  /* ----- needs attention (0.7.5: one block, its open incidents in it; attention.ts) ----- */

  /** "Device health" / "Website" — what an incident is about, in the dashboard's own names. */
  private _incidentSourceName(r: IncidentRow): string {
    return r.source?.name ?? (r.home !== undefined ? (r.rule ?? r.title) : (r.monitorName ?? r.title));
  }

  /** "Monitors › Website" / "WatchFor › Payments API": where an incident on none of the dashboard's items comes from. */
  private _incidentSource(r: IncidentRow): string {
    const t = this._t;
    const s = r.source;
    // 0.7: on the home's own monitor: "Home · Water leak" (the home, then the watch or the check).
    if (r.home !== undefined) return `${r.home || t.homeHealth} · ${this._incidentSourceName(r)}`;
    if (!s) return t.incidentFrom("WatchFor", r.monitorName ?? r.title);
    if (s.kind === "hosts") return t.incidentFrom(t.kpiServers, s.name);
    return t.incidentFrom(t.kpiMonitors, s.name);
  }

  /**
   * An incident in the card's words: 0.7.2, the reason's "(since 22:16)" in the user's time format (display only, never
   * sent anywhere); 0.7.3, a home check the card knows by key leads with what happened (WatchFor's title is the link's
   * tooltip).
   */
  private _incidentWords(row: IncidentRow, b: Base): IncidentRow {
    const reason = profileTimes(row.reason, this._hass?.locale, [row.wfTitle ?? "", ...this._names(b)], row.startedAt);
    const names = row.source?.kind === "watches" ? watchNames(row.source.w) : [];
    return { ...row, reason, title: row.lead === "reason" && reason ? glueText(reason, names) : row.title };
  }

  /** This card shows the Needs attention block with its incidents (a card set to Open incidents then steps aside). */
  private get _attentionWithIncidents(): boolean {
    return this._has("attention") && this._config?.show_incidents !== false;
  }

  /**
   * 0.7.5: a card set to Open incidents (a dashboard made before 0.7.5, or chosen in the card editor) shows the block
   * with only its incidents, and nothing while a Needs attention block on the page lists them.
   */
  private _incidents(b: Base): TemplateResult {
    if (this._attentionWithIncidents || attentionCount() > 0) return html``;
    return this._attention(b, true);
  }

  private _attention(b: Base, incidentsOnly = false): TemplateResult {
    const t = this._t;
    const f = this._vs.filter;
    if (!panelInFilter(incidentsOnly ? "incidents" : "attention", f)) return html``;
    const showInc = incidentsOnly || this._config?.show_incidents !== false;
    // Under the Open incidents tile: the incidents only (a block that hides them steps aside).
    const onlyInc = incidentsOnly || f === "incidents";
    if (onlyInc && !showInc) return html``;
    const searching = !!this._vis && !this._vis.q.empty;
    const m = this._naModel(b, onlyInc, showInc, true);
    const { cant, rows, counted, waiting, count, tone, badge } = m;
    const hv = this._host(b);
    const hostRow = m.host && hv ? renderHostAttRow(hv, hostStrings(this._lang), this._numLoc, this._lang, t.details, this._openHost) : null;
    const cantOpen = cant.length <= 3 ? !this._shut.has("cant") : this._open.has("cant");
    const ghosts = onlyInc ? [] : cantGhosts(b.items);
    const g = goneStrings(this._lang);
    const cantRow =
      cant.length || ghosts.length
        ? renderCantCheckRow({
            list: cant,
            cs: cantCheckStrings(this._lang),
            chooseLabel: g.chooseSensors,
            details: t.details,
            admin: this._admin,
            open: cantOpen,
            toggle: () => this._toggle(cant.length <= 3 ? "_shut" : "_open", "cant"),
            time: (ms) => clockTime(ms, this._hass?.locale, this._now),
            choose: (i) => void this._detail(i)?.focusPicker(),
            show: (i) => void this._detail(i),
            name: (text) => this._name(text, this._vis?.q),
            ignore: (i, n) => this._cantIgnore(i, n),
            ghosts,
            ghost: (x) => ghostLine(this, this._hass, x, t),
          })
        : null;
    // One order everywhere: a Safety watch that can't check before the warnings (0.7.2 QA final: every one is amber).
    const cantFirst = cant.some((i) => i.w.safety);
    const slotRow = onlyInc ? nothing : renderWaitingRow(homeWatch(b.entries), homeWatchStrings(this._lang));
    const extra = count - counted.length;
    const any = rows.length > 0 || !!hostRow || !!cantRow || slotRow !== nothing;
    // Under a tile filter or a search the block shows only what matched — or steps aside (Open incidents' own tile:
    // "No open incidents").
    if (!any && (f || this._vis?.active) && f !== "incidents") return html``;
    if (!any && incidentsOnly && !f && !searching) return html``;
    const health = homeHealth(b.items, { now: this._now, host: hostCheckOf(b.entries) });
    const summary = attentionSummary(rows, extra, this._lang);
    const admin = this._admin;
    // 0.7: a limited connection (only this home, or read-only) can't acknowledge or resolve: said once, here.
    const limited = admin ? rows.map((r) => (r.incident && !r.digest ? accessNoteFor(b.entries, r.incident.entryId, g) : null)).find((x) => !!x) : null;
    // Digest-level incidents (low batteries by default) are among the problems.
    const problems = rows.filter((r) => !r.incident || r.digest);
    const firstOf = new Set<string>();
    const row = (r: AttentionRow) => {
      // The watch's notes (gone sensors, alerts off) once, under its first row.
      const first = !!r.item && !firstOf.has(r.item.key);
      if (r.item) firstOf.add(r.item.key);
      return this._naRow(r, b, first);
    };
    const title = incidentsOnly ? t.incidentsTitle : t.needsAttention;
    const empty = onlyInc
      ? html`<div class="empty small tone-success na-clear"><span class="status-icon">${icon(ICONS.ok)}</span><div class="et">${searching ? t.noResults : t.noIncidentsTitle}</div></div>`
      : checkingCount(health)
        ? ((why: string) => {
            // 0.7.2 review (round 4): a grace names its own "Checking" ("Checking Zigbee2MQTT Bridge — offline,
            // waiting 11 min"): said once, as the hero says it, never "Checking" over "Checking …".
            const grace = this._graceOf(b, health);
            const once = !!grace && why.toLocaleLowerCase(this._lang) === grace.toLocaleLowerCase(this._lang);
            return html`<div class="empty small tone-neutral att-checking"><span class="status-icon">${icon(ICONS.pending)}</span><div>${once
              ? html`<div class="et">${this._lineStart(why, b)}</div>`
              : html`<div class="et">${this._checkingWord(b, health)}</div><div class="eb">${this._lineStart(why, b)}</div>`}</div></div>
              ${this._extras(b)}`;
          })(this._healthWhy(b, health))
        : hostCantRead(health)
          ? ((c) => html`<div class="empty small tone-neutral att-cant"><span class="status-icon">${icon(CANT_CHECK_ICON)}</span><div><div class="et">${c.text}</div><div class="eb">${c.sub}</div></div></div>
              ${this._extras(b)}`)(this._hostCant(b))
          : // 0.7.5 (owner): one small calm line.
            html`<div class="empty small tone-success na-clear"><span class="status-icon">${icon(ICONS.ok)}</span><div class="et">${t.allClearTitle}</div></div>
              ${this._extras(b)}`;
    return html`<section class="panel att-panel na-panel" aria-labelledby="wf-att">
      <div class="ph na-ph tone-${tone}">
        <span class="ph-icon">${icon(incidentsOnly ? ICONS.incident : ICONS.warning)}</span>
        <h2 id="wf-att">${this._config?.title || title}</h2>
        ${count ? html`<span class="count tone-${badge}">${count}</span>` : nothing}
        ${summary ? html`<span class="ph-x"><span class="ph-meta na-sum">${summary}</span></span>` : nothing}
      </div>
      ${limited ? this._accessNote(limited) : nothing}
      ${any
        ? // Keyed: a row's elements go with it when the order changes (an incident acknowledged moves after the others;
          // the focus and an open menu stay on that incident's, never another's).
          html`<ul class="na">${repeat(
            rows.filter((r) => r.incident && !r.digest),
            (r) => r.key,
            row,
          )}${slotRow}${repeat(
            problems.filter((r) => r.critical),
            (r) => r.key,
            row,
          )}${cantFirst ? cantRow : nothing}${hostRow ?? nothing}${repeat(
            problems.filter((r) => !r.critical),
            (r) => r.key,
            row,
          )}${cantFirst ? nothing : (cantRow ?? nothing)}</ul>`
        : empty}
      ${onlyInc ? nothing : this._longOffline(b)}
      ${onlyInc ? nothing : this._silencedReminder(b)}
      ${onlyInc ? nothing : this._z2mTip(b)}
    </section>`;
  }

  /**
   * Needs attention's rows and other lines, its badge's count and colour. `scoped`: under the tile filter and the
   * search, as the block shows them; else all of them, as the hero counts them ("Needs attention 3", the same badge).
   */
  private _naModel(b: Base, onlyInc: boolean, showInc: boolean, scoped: boolean) {
    const f = scoped ? this._vs.filter : null;
    const visible = (i: Item) => !scoped || this._visible(i);
    let incs = showInc ? this._incidentRows(b).map((r) => this._incidentWords(r, b)) : [];
    // Under another tile (Home health, Monitors, Servers): only the incidents on what it shows.
    if (f && f !== "incidents") incs = incs.filter((r) => !!r.source && visible(r.source));
    const repeated = repeatedKeys(b);
    // A watch that can't check is on the can't-check line, unless its incident is a row (then that row is it).
    const incOn = new Set(incs.flatMap((r) => (r.source ? [r.source.key] : [])));
    const cant = onlyInc ? [] : cantCheckItems(b.items, this._now).filter((i) => visible(i) && !incOn.has(i.key));
    const all = attentionRows({
      details: b.details,
      incidents: incs,
      // QA: one certificate, one row: a certificate monitor whose certificate the site's row already names folds into
      // it (as the hero says it). It stays in Monitors (Certificates) with its dialog and its link to WatchFor.
      items: onlyInc ? [] : b.items.filter((i) => visible(i) && !(i.kind === "watches" && cantCheck(i.w, this._now)) && !repeated.has(i.key)),
      problems: !onlyInc,
      ghosts: ownGhosts,
      phrase: (i) => this._itemPhrase(i),
      order: (x, y) => this._attOrder(b, x, y),
      sourceOf: (r) => this._incidentSource(r),
      t: this._t,
      lang: this._lang,
    });
    const rows = scoped ? this._searchRows(all) : all;
    // 0.7: a crossed host limit (not under a tile filter; under a search when it matches).
    const hv = this._host(b);
    const host = !onlyInc && hostNeedsAttention(hv) && !f && (!scoped || hostMatches(hv, this._vis?.active ? this._vis.q.words : [], hostStrings(this._lang)));
    const waiting = !onlyInc && homeWatch(b.entries).state === "waiting" ? 1 : 0;
    // QA: the badge counts what the hero and Home health count: each thing (every watch that can't check), not lines.
    const counted = countedRows(rows);
    // 0.7.1: the header and its badge in one colour: red for anything critical, amber for warnings (an acknowledged
    // incident too), green when all is clear; only watches that can't check: as their line.
    // QA 0.7.1: while Home health is still checking (a fresh install, the start's hold), as the hero: grey, "Checking"
    // with what Home health waits for, never a green "All clear".
    const health = homeHealth(b.items, { now: this._now, host: hostCheckOf(b.entries) });
    const tone = attentionTone({
      problems: counted.filter(unackedCritical).length,
      warnings: counted.filter((r) => !r.critical).length + (host ? 1 : 0) + waiting,
      cant,
      checking: onlyInc ? 0 : checkingCount(health),
      hostCant: !onlyInc && hostCantRead(health),
    });
    // 0.7.5 (owner): the count's own colour (the hero's count and dot too): calm blue once every row is acknowledged.
    const badge = attentionBadgeTone(counted, (host ? 1 : 0) + cant.length + waiting, tone);
    return { cant, rows, counted, host, waiting, count: counted.length + (host ? 1 : 0) + cant.length + waiting, tone, badge };
  }

  /**
   * Under a search, Device health's rows that match: its name or the row's words, else one of its lines ("porch" keeps
   * "23 devices offline" with the Porch light, never "2 batteries critical" beside it).
   */
  private _searchRows(rows: AttentionRow[]): AttentionRow[] {
    const words = this._vis?.active ? this._vis.q.words : [];
    if (!words.length) return rows;
    const hits = (text: string) => words.every((w) => text.toLowerCase().includes(w));
    return rows.filter(
      (r) => !r.check || !r.all.length || hits(r.item?.name ?? "") || hits(`${r.title.thing} ${r.title.status} ${r.source}`) || r.all.some((x) => hits(x.name)),
    );
  }

  /** A can't-check watch's Ignore (its sensors), for administrators. */
  private _cantIgnore(i: WatchItem, n: number, look: "" | "row" = ""): TemplateResult | typeof nothing {
    if (!this._admin) return nothing;
    const cs = cantCheckStrings(this._lang);
    const ctx = { admin: this._admin, health: false, threshold: 20, integrations: {} };
    return html`<watchfor-ignore class="wide" look=${look} .hass=${this._hass} .entryId=${i.entryId} .watchKey=${i.key} .item=${cantIgnoreItem(i, cs)} .index=${n} .ctx=${ctx} .t=${this._t} .g=${goneStrings(this._lang)} .caption=${cantIgnoreCaption(i, cs)}></watchfor-ignore>`;
  }

  /** The row's icon: the device's or battery's when it is one, else its watch's, monitor's or server's. */
  private _naIcon(r: AttentionRow): string {
    const i = r.item;
    if (r.single) return r.single.icon ?? (r.single.kind === "battery" ? ICONS.battery : ICONS.devices);
    if (r.check) return r.check === "devices_offline" ? ICONS.devices : ICONS.battery;
    if (!i) return r.incident?.home !== undefined ? ICONS.home : ICONS.incident;
    if (i.kind === "watches") return cantCheck(i.w, this._now) ? CANT_CHECK_ICON : WATCH_ICONS[watchIconKey(i.w)];
    if (i.kind === "hosts") return ICONS.server;
    return monitorTypeIcon(i.m.type);
  }

  /**
   * 0.7.5 (owner, final mockup): one row. Line 1 names the thing and what is wrong; line 2 its pill (an incident
   * filled, a problem outlined), where it comes from and since when. Its buttons at the right (under it on a phone):
   * Acknowledge, Resolve, Ignore (one device), Open in WatchFor, ›.
   */
  private _naRow(r: AttentionRow, b: Base, first: boolean): TemplateResult {
    const t = this._t;
    const i = r.item;
    // A digest-level incident's row is a problem's (no Acknowledge or Resolve); its incident gives the link and time.
    const inc = r.digest ? null : r.incident;
    const digest = r.digest ? r.incident : null;
    const admin = this._admin;
    const writes = !!inc && admin && changesWatchfor(b.entries, inc.entryId);
    const label = `${r.title.thing}${r.title.status ? `${r.title.sep}${r.title.status}` : ""}`;
    const tone = r.healed ? "success" : r.critical ? "error" : "warning";
    // Since when: an incident's "open for 8 h 32 min" (when it opened on hover); a problem's own words.
    let since: string | null = null;
    let sinceAt: number | null = null;
    if (inc?.startedAt) {
      since = incidentWhen(inc.startedAt, null, this._now, this._lang, true).text;
      sinceAt = toMillis(inc.startedAt);
    } else if (!r.healed) {
      const battery = r.check === "batteries_low" || r.check === "batteries_critical";
      sinceAt = r.sinceMs ?? (i ? this._problemSince(i) : null) ?? toMillis(digest?.startedAt ?? null);
      if (sinceAt !== null) {
        const dur = compactDuration(sinceAt, this._now, t.durUnits);
        const as = attentionStrings(this._lang);
        // "offline for 3 h", "low for 2 d" (since WatchFor's digest incident opened), else "since 14:02".
        since = dur && r.check === "devices_offline" ? as.offlineFor(dur) : dur && battery ? as.lowFor(dur, r.check === "batteries_critical") : sinceLabel(sinceAt, this._now, t, this._lang, this._h12);
      }
    }
    // 0.7.1 QA batch 9: its watch held after a restart: the incident keeps its own text, the hold is a grey line.
    const held = inc && i?.kind === "watches" ? startingIncidentLines(i.w, inc.reason, goneStrings(this._lang), this._lang, this._hass?.locale, this._now) : null;
    // 0.7.2: a Zigbee coordinator away holds its verdicts: a muted line under it.
    const zheld = i?.kind === "watches" && first ? zigbeeHeldLine(i.w, this._lang) : null;
    const sev = inc ? (isCritical(inc.severity) ? t.severityCritical : inc.severity === "info" ? t.severityInfo : t.severityWarning) : r.critical ? t.severityCritical : t.severityWarning;
    const pill = r.healed ? null : inc ? `${t.incident} · ${sev}` : sev;
    const pillTone = inc ? (isCritical(inc.severity) ? "error" : "warning") : r.critical ? "error" : "warning";
    // A watch's problem with no incident: its home's page in WatchFor.
    const url = safeUrl(r.incident?.url ?? i?.url ?? (i?.kind === "watches" ? (b.entries.find((e) => e.entry_id === i.entryId)?.home?.url ?? null) : null));
    const wfTip = inc?.wfTitle && inc.wfTitle !== label ? `${t.openInWatchfor}${t.colon}${inc.wfTitle}` : t.openInWatchfor;
    const ctx = i?.kind === "watches" ? ignoreContext(i.w, admin) : null;
    const d = i?.kind === "watches" ? (b.details.get(i.key) ?? null) : null;
    const index = r.single && d ? Math.max(0, d.items.indexOf(r.single)) : 0;
    const cantWatch = !!inc && i?.kind === "watches" && cantCheck(i.w, this._now) ? i : null;
    // Its one device's (or a can't-check watch's sensors') Ignore, on the row.
    const rowIgnore = r.single && ctx
      ? html`<watchfor-ignore class="wide" look="row" .hass=${this._hass} .entryId=${i!.entryId} .watchKey=${i!.key} .item=${r.single} .index=${index} .group=${r.group} .ctx=${ctx} .t=${t}></watchfor-ignore>`
      : cantWatch
        ? this._cantIgnore(cantWatch, 0, "row")
        : nothing;
    const open = i ? () => void this._detail(i) : null;
    // A phone: Acknowledge · Resolve · ⋯ (Ignore and Open in WatchFor in it); a row with no incident: ⋯ only for its
    // one device's Ignore.
    const phoneMenu =
      (inc && url) || (r.single && ctx)
        ? html`<watchfor-ignore class="narrow" more .hass=${this._hass} .entryId=${i?.entryId ?? ""} .watchKey=${i?.key ?? ""} .item=${r.single && ctx ? r.single : undefined}
            .index=${index} .group=${r.group} .ctx=${ctx ?? undefined} .t=${t} .links=${inc && url ? [{ label: t.openInWatchfor, href: url }] : []}></watchfor-ignore>`
        : nothing;
    // What a phone keeps of them (no ›, no Open in WatchFor beside ⋯): nothing left, no empty line.
    const phoneActs = (!!inc && (writes || inc.acknowledged)) || phoneMenu !== nothing;
    const text = html`<span class="status-icon">${icon(this._naIcon(r))}</span>
      <span class="na-text">
        <span class="na-title"><span class="na-thing">${this._name(r.title.thing, this._vis?.q)}</span>${r.title.status
          ? html`${r.title.sep}<span class="na-status ${r.title.ok ? "ok" : r.title.muted ? "pend" : ""}">${r.title.status}</span>`
          : nothing}</span>
        <span class="na-ctx">${pill ? html`<span class="pill tone-${pillTone} ${inc && !inc.acknowledged ? "fill" : ""}">${pill}</span>` : nothing}<span class="na-src">${r.source}${since
          ? html`${r.source ? " · " : ""}<span class="since" title=${sinceAt !== null ? (absoluteTime(sinceAt, this._hass?.locale) ?? "") : ""}>${since}</span>`
          : nothing}</span></span>
        ${held ? html`<span class="na-held">${held.hold}</span>` : nothing}
        ${zheld ? html`<span class="na-held">${zheld}</span>` : nothing}
      </span>`;
    return html`<li class="na-row tone-${tone} ${inc ? (inc.acknowledged ? "inc acked" : "inc") : "prob"} ${r.healed ? "healed" : ""}" data-row=${r.key} data-inc=${inc?.key ?? nothing} tabindex="-1">
      <div class="na-main">
        ${open
          ? html`<button class="na-hit" @click=${open} aria-haspopup="dialog" aria-label=${`${label}${pill ? ` · ${pill}` : ""}${r.source ? ` · ${r.source}` : ""}${since ? ` · ${since}` : ""}`}>${text}</button>`
          : html`<div class="na-hit">${text}</div>`}
        <div class="na-acts ${phoneActs ? "" : "no-narrow"}">
          ${inc && inc.acknowledged
            ? html`<span class="btn outline done" role="status">${icon(ICONS.check)}${t.acknowledged}</span>`
            : writes
              ? html`<button class="btn" title=${t.ackHint} ?disabled=${!!this._busy} @click=${(e: Event) => this._ack(e, inc!.id, inc!.entryId)} aria-label=${`${t.acknowledge}: ${label}`}>${this._busy === `ack:${inc!.id}` ? t.acknowledging : t.acknowledge}</button>`
              : nothing}
          ${writes
            ? html`<button class="btn text" data-act="resolve" title=${t.resolveHint} ?disabled=${!!this._busy} @click=${(e: Event) => this._resolve(e, inc!.id, inc!.entryId, label, inc!.source)} aria-label=${`${t.resolve}: ${label}`}>${this._busy === `res:${inc!.id}` ? t.resolving : t.resolve}</button>`
            : nothing}
          ${rowIgnore}
          ${url ? html`<a class="btn outline wide go-wf" href=${url} target="_blank" rel="noopener noreferrer" title=${wfTip} aria-label=${`${t.openInWatchfor}: ${label}`}>${icon(ICONS.open)}${t.openInWatchfor}</a>` : nothing}
          ${phoneMenu}
          ${open ? html`<button class="icon-btn wide na-more" @click=${open} title=${t.details} aria-label=${`${t.details}: ${label}`}>${icon(ICONS.chevronRight)}</button>` : nothing}
        </div>
      </div>
      ${i && first ? this._foldedLine(i) : nothing}
      ${i?.kind === "watches" && first && showsAlertsOff(i) ? renderAlertsOffRow(this._alertingUrl(i.entryId), alertsOffStrings(this._lang)) : nothing}
      ${i && this._stillReported(i, !!inc) ? this._resolvedNote() : nothing}
      ${this._naLines(r, d)}
      ${i?.kind === "watches" && first && hasGoneFacts(i.w) ? html`<div class="dev-gone"><watchfor-gone compact .hass=${this._hass} .entryId=${i.entryId} .watch=${i.w}></watchfor-gone></div>` : nothing}
    </li>`;
  }

  /** A problem with no incident: since when, when known (a monitor's or a server's last change). */
  private _problemSince(i: Item): number | null {
    if (i.kind === "hosts") return i.status === "down" ? toMillis(i.h.last_seen_at ?? null) : null;
    return null;
  }

  /**
   * 0.7.5: a row's lines under it (more than one device; a failing integration, a group or an app with buttons of its
   * own), each with Ignore (administrators, Device health), and the lines just ignored (with Undo). Five shown, then
   * "Show all N".
   */
  private _naLines(r: AttentionRow, d: WatchDetails | null): TemplateResult | typeof nothing {
    const i = r.item;
    if (!i || i.kind !== "watches") return nothing;
    const t = this._t;
    const all = this._devices(r.single && ghostFor(i.key, lineKey(r.single)) ? [r.single] : r.lines);
    if (!all.length && !r.ghosts.length) return nothing;
    const key = `lines:${r.key}`;
    const full = this._open.has(key);
    const items = full || all.length <= LINES_SHOWN + 1 ? all : all.slice(0, LINES_SHOWN);
    const ctx = ignoreContext(i.w, this._admin);
    const index = (x: DetailItem) => Math.max(0, d?.items.indexOf(x) ?? 0);
    const ghostRow = (g: Ghost) => html`<li class="ghost ${g.leaving ? "leaving" : ""}">${ghostLine(this, this._hass, g, t)}</li>`;
    const ignore = (x: DetailItem) =>
      html`<watchfor-ignore look="line" .hass=${this._hass} .entryId=${i.entryId} .watchKey=${i.key} .item=${x} .index=${index(x)} .group=${r.group} .ctx=${ctx} .t=${t}></watchfor-ignore>`;
    return html`<ul class="dev-list na-lines">${withGhosts(items, r.ghosts, lineKey).map((x) => {
      if (isGhost(x)) return ghostRow(x);
      const g = ghostFor(i.key, lineKey(x));
      if (g) return ghostRow(g);
      if (x.members) {
        // 0.7.4: Matter devices offline together say where to look, under the group's name (open or shut).
        const advice = groupAdvice(x, goneStrings(this._lang));
        return html`<li class="grp"><details>
          <summary>${icon(ICONS.devices)}<span class="dn">${x.name}</span><span class="ds">${t.groupOffline(rowDevices(x))}${x.sinceMs ? ` · ${sinceLabel(x.sinceMs, this._now, t, this._lang, this._h12)}` : ""}</span>${icon(ICONS.chevronDown, "icon chev")}${advice ? html`<span class="gnote">${advice}</span>` : nothing}</summary>
          <ul>${x.members.map((m) => html`<li>${m.entityId
            ? html`<button class="link" @click=${() => fire(this, "hass-more-info", { entityId: m.entityId })}>${m.name}</button>`
            : html`<span class="dn">${m.name}</span>`}</li>`)}</ul>
        </details></li>`;
      }
      // 0.6.5: a failing integration: what fails in plain words, Open device, Ignore.
      if (x.entryId) {
        return html`<li class="ent"><watchfor-entry-row .hass=${this._hass} .entryId=${i.entryId} .watchKey=${i.key} .item=${x} .index=${index(x)}
          .ctx=${ctx ?? undefined} .t=${t} .g=${goneStrings(this._lang)} .now=${this._now} .lang=${this._lang} .h12=${this._h12}></watchfor-entry-row></li>`;
      }
      // 0.7.2: an error spike or a stopped app: what and what to do under its name, Open app (admins), Ignore.
      if (x.state && isSystemKind(x.kind)) {
        const app = this._admin && x.kind === "addon_stopped" && x.key ? appPage(x.key) : null;
        const openApp = systemStrings(this._lang).openApp;
        return html`<li class="said">
          ${icon(x.icon ?? ICONS.warning)}
          <span class="dn">${this._name(x.name, this._vis?.q)}<span class="dsub">${[x.state, x.note].filter(Boolean).join(" · ")}</span></span>
          ${app
            ? html`<a class="icon-btn" href=${app} title=${openApp} aria-label=${`${openApp}: ${x.name}`}
                @click=${(ev: Event) => {
                  ev.preventDefault();
                  navigate(app);
                }}>${icon(ICONS.puzzle)}</a>`
            : html`<span></span>`}
          ${ignore(x)}
        </li>`;
      }
      const kind = mediaKind(x.hint);
      const when = sinceLabel(x.sinceMs, this._now, t, this._lang, this._h12);
      // QA 0.7.1 (rc): Backups' row under its watch's name in the card's language; a binary low battery says "Low".
      const name = rowName(x, i.w, this._lang);
      const low = batteryRowWord(x, this._lang);
      return html`<li class="na-line">
        ${icon(x.icon ?? (x.kind === "battery" ? ICONS.battery : ICONS.devices))}
        ${x.entityId
          ? html`<button class="link dn" @click=${() => fire(this, "hass-more-info", { entityId: x.entityId })}>${this._name(name, this._vis?.q)}</button>`
          : html`<span class="dn">${this._name(name, this._vis?.q)}</span>`}
        <span class="ds" title=${(kind || low) && when ? when : ""}>${glueText(x.value, [name]) ?? low ?? (kind ? t.probablyOff(kind) : when) ?? ""}</span>
        ${ignore(x)}
      </li>`;
    })}${all.length > items.length || (full && all.length > LINES_SHOWN + 1)
      ? html`<li class="more-note"><button class="btn text sm" aria-expanded=${full ? "true" : "false"} @click=${() => this._toggle("_open", key)}>${full ? t.showLess : t.showAll(all.length)}</button></li>`
      : nothing}${d?.partial && (r.check === null || r.check === "devices_offline") ? html`<li class="more-note">${t.moreItems(d.total - d.items.length)}</li>` : nothing}</ul>`;
  }

  /* ----- Ignored & paused (0.5.0): nothing silenced gets forgotten ----- */

  private _silenced(b: Base): TemplateResult {
    const groups = silencedGroups(b.entries);
    if (!groups.length) return html``;
    const g = goneStrings(this._lang);
    const total = groups.reduce((n, x) => n + x.rows.length, 0);
    const titles: Record<string, string> = { muted: g.groupMuted, muted_for: cantCheckStrings(this._lang).groupMutedFor, ignored: g.groupIgnored, waiting: g.groupWaiting };
    return html`<section class="panel sil-panel" id="wf-silenced" aria-labelledby="wf-sil">
      <div class="ph tone-neutral">
        <span class="ph-icon" title=${g.silencedTip}>${icon(ICONS.hide)}</span>
        <h2 id="wf-sil">${g.silencedTitle}</h2>
        <span class="ph-meta">${total}</span>
      </div>
      ${groups.map(({ group, rows }) => {
        const all = this._silAll.includes(group);
        const shown = all ? rows : rows.slice(0, SILENCED_SHOWN);
        return html`<div class="sil-group">
          <h3 class="xh">${titles[group] ?? group}</h3>
          <ul class="sil-list">${shown.map((r) => this._silRow(r, b))}</ul>
          ${rows.length > SILENCED_SHOWN
            ? html`<button class="btn text sm" @click=${() => (this._silAll = all ? this._silAll.filter((x) => x !== group) : [...this._silAll, group])}>${all ? g.showLess : g.showAllN(rows.length)}</button>`
            : nothing}
        </div>`;
      })}
    </section>`;
  }

  private _silRow(r: SilencedRowView, b: Base): TemplateResult {
    const g = goneStrings(this._lang);
    const t = this._t;
    const ago = relativeTime(r.since ?? null, this._now, t);
    const path =
      r.kind === "battery"
        ? ICONS.battery
        : r.kind === "watch"
          ? ICONS.pending
          : r.kind === "integration" || r.kind === "addon"
            ? ICONS.puzzle
            : r.kind === "sensor"
              ? CANT_CHECK_ICON
              : r.kind === "errors"
                ? ERRORS_ICON
                : ICONS.devices;
    let side = ago ? g.since(ago) : "";
    // 0.6.5: an integration muted until it works again, or until a time.
    if ((r.kind === "integration" || r.kind === "sensor" || r.kind === "errors" || r.kind === "addon") && r.until) {
      // 0.7: a sensor muted until it reports again ("until_online"), like an integration until it loads; 0.7.2: an
      // error log until it calms down, an app until it runs again.
      const sys = systemStrings(this._lang);
      const until =
        r.until === "until_loaded" || r.until === "until_online"
          ? g.untilBack
          : r.until === "until_calm"
            ? sys.untilCalm
            : r.until === "until_running"
              ? sys.untilRunning
              : g.untilTime(absoluteTime(r.until, this._hass?.locale) ?? r.until);
      side = [until, side].filter(Boolean).join(" · ");
    }
    if (r.kind === "media") side = [g.notCountedMedia, side].filter(Boolean).join(" · ");
    if (r.by) side = [side, g.by(r.by)].filter(Boolean).join(" · ");
    const button = silencedButton(r.action);
    const label = button ? { chooseSensors: g.chooseSensors, countAgain: g.countAgain, stopIgnoring: g.stopIgnoring }[button] : undefined;
    const name = deviceLabel(r.name, g.unnamedDevice);
    const busy = this._busy === `sil:${r.key}`;
    return html`<li class="sil-row ${r.stale ? "stale" : ""}">
      <span class="xi tone-${r.stale ? "warning" : "neutral"}">${icon(path)}</span>
      <span class="sil-text">
        <span class="sil-name" title=${name.title ?? nothing}>${name.label}</span>
        <span class="sil-side" title=${absoluteTime(r.since ?? null, this._hass?.locale) ?? ""}>${side}</span>
        ${r.still_offline ? html`<span class="sil-stale">${g.stillOffline(daysSince(r.offline_since, this._now))}</span>` : nothing}
      </span>
      ${this._admin && label
        ? html`<button class="btn outline sm" ?disabled=${!!this._busy} @click=${() => this._silAct(r, b)}>${busy ? "…" : label}</button>`
        : nothing}
    </li>`;
  }

  private async _silAct(r: SilencedRowView, b: Base): Promise<void> {
    const g = goneStrings(this._lang);
    if (r.action === "pick") {
      const item = b.items.find((i) => i.kind === "watches" && i.entryId === r.entryId && i.w.id === r.watch);
      this._silClose();
      // 0.6.5: straight to the sensor picker; a watch this card doesn't show: Configure in Home Assistant.
      if (item) {
        const d = this._detail(item);
        void d?.focusPicker();
      } else navigate(integrationPath(r.entryId));
      return;
    }
    if (!this._hass) return;
    this._busy = `sil:${r.key}`;
    try {
      await setSettings(this._hass, r.entryId, { [r.action]: r.id });
      toast(this, g.saved);
    } catch (err) {
      toast(this, `${g.failed}: ${(err as { message?: string })?.message ?? ""}`.trim());
    } finally {
      this._busy = "";
    }
  }

  /**
   * 0.6.5: an integration whose device has been out of reach for long (no run seen for a week). Never an alert and
   * never silently gone: one calm line, "Still offline after 12 days: remove it or fix it?", Open device, Ignore.
   */
  private _longOffline(b: Base): TemplateResult | typeof nothing {
    const rows = b.entries.flatMap((e) => (e.long_offline ?? []).filter((x) => !!x?.entry_id).map((x) => ({ ...x, wfEntry: e.entry_id })));
    if (!rows.length && !this._loDone.size) return nothing;
    const g = goneStrings(this._lang);
    const t = this._t;
    const done = [...this._loDone.entries()];
    return html`${rows
      .filter((x) => !this._loDone.has(x.entry_id))
      .map((x) => {
        const target = this._admin ? entryTarget({ entryId: x.entry_id, integration: x.domain, deviceIds: x.device_ids ?? [] }) : null;
        const open = target ? (target.device ? g.openDevice : g.openIntegration) : null;
        return html`<div class="xtip lo" role="note">
          <span class="xi tone-neutral">${icon(ICONS.puzzle)}</span>
          <span class="xt"><span class="xh">${x.name}</span><span class="xtt">${typeof x.days === "number" && x.days > 0 ? g.stillOffline(x.days) : g.offlineLongNoDays}</span></span>
          <span class="xa">
            ${target && open
              ? html`<a class="btn outline sm" href=${target.path} aria-label=${`${open}${t.colon}${x.name}`} @click=${(ev: Event) => {
                  ev.preventDefault();
                  navigate(target.path);
                }}>${open}</a>`
              : nothing}
            ${this._admin
              ? html`<button class="btn text sm" ?disabled=${!!this._busy} aria-label=${`${g.ignoreForGoodBtn}${t.colon}${x.name}`}
                  @click=${() => void this._loIgnore(x.wfEntry, x.entry_id, x.name)}>${g.ignoreForGoodBtn}</button>`
              : nothing}
          </span>
        </div>`;
      })}${done.map(
      ([id, d]) => html`<div class="xtip lo done" role="status">
        <span class="xi tone-success">${icon(ICONS.ok)}</span>
        <span class="xt"><span class="xtt">${d.text}</span></span>
        <span class="xa">${d.undo ? html`<button class="btn text sm" @click=${() => void this._loUndo(id)}>${t.undo}</button>` : nothing}</span>
      </div>`,
    )}`;
  }

  private async _loIgnore(wfEntry: string, entryId: string, name: string): Promise<void> {
    if (!this._hass || this._busy) return;
    this._busy = `lo:${entryId}`;
    try {
      const r = await setSettings(this._hass, wfEntry, { exclude_config_entry: entryId });
      this._loDone = new Map(this._loDone).set(entryId, { text: goneStrings(this._lang).ghostForGood(name), undo: r.undo ?? null, entryId: wfEntry });
      setTimeout(() => {
        const next = new Map(this._loDone);
        next.delete(entryId);
        this._loDone = next;
      }, UNDO_MS);
    } catch (err) {
      toast(this, this._t.actionFailed(err && typeof err === "object" && "message" in err ? String((err as { message: unknown }).message) : String(err)));
    } finally {
      this._busy = "";
    }
  }

  private async _loUndo(entryId: string): Promise<void> {
    const d = this._loDone.get(entryId);
    const next = new Map(this._loDone);
    next.delete(entryId);
    this._loDone = next;
    if (!this._hass || !d?.undo) return;
    try {
      await setSettings(this._hass, d.entryId, d.undo);
    } catch (err) {
      toast(this, this._t.actionFailed(err && typeof err === "object" && "message" in err ? String((err as { message: unknown }).message) : String(err)));
    }
  }

  private _silencedReminder(b: Base): TemplateResult | typeof nothing {
    const rem = silencedReminder(b.entries, this._silClosed);
    if (!rem) return nothing;
    const g = goneStrings(this._lang);
    return html`<div class="xtip sil-rem" role="note">
      <span class="xi tone-neutral">${icon(ICONS.hide)}</span>
      <span class="xt"><span class="xtt">${g.reminder(rem.count)}</span></span>
      <span class="xa">
        <button class="btn outline sm" aria-haspopup="dialog" @click=${() => window.dispatchEvent(new CustomEvent("watchfor-show-silenced", { cancelable: true }))}>${g.review}</button>
        ${this._admin
          ? html`<button class="icon-btn" title=${g.reminderDismiss} aria-label=${g.reminderDismiss} @click=${() => this._silDismiss(rem.entryId, rem.signature)}>${icon(ICONS.close)}</button>`
          : nothing}
      </span>
    </div>`;
  }

  private async _silDismiss(entryId: string, signature: string): Promise<void> {
    this._silClosed = [...this._silClosed, signature];
    try {
      await this._hass?.callWS({ type: "watchfor/silenced/dismiss", entry_id: entryId, signature });
    } catch {
      // Closed for this page view only.
    }
  }

  private _showSilenced = (ev: Event): void => {
    if (ev.defaultPrevented) return;
    if (this._silHost) {
      // 0.6.4: the Review dialog (one card opens it).
      ev.preventDefault();
      this._silOpen();
      return;
    }
    if (this._part !== "silenced") return;
    const el = this.renderRoot.querySelector("#wf-silenced") as HTMLElement | null;
    el?.scrollIntoView({ behavior: "smooth", block: "start" });
  };

  /* ----- Zigbee2MQTT Availability (0.5.0): a calm tip, for administrators ----- */

  private _z2mTip(b: Base): TemplateResult | typeof nothing {
    if (!this._admin) return nothing;
    const entry = b.entries.find((e) => e.z2m_availability && !e.z2m_availability.dismissed && e.z2m_availability.state !== "on");
    const z = entry?.z2m_availability;
    if (!entry || !z || this._z2mClosed) return nothing;
    const g = goneStrings(this._lang);
    const url = safeUrl(z.url ?? null);
    const busy = this._busy.startsWith("z2m");
    const restart = z.state === "restart";
    return html`<div class="xtip z2m" role="note">
      <span class="xi tone-work">${icon(WATCH_ICONS.zigbee)}</span>
      <span class="xt"><span class="xh">${restart ? g.z2mRestartTitle : g.z2mTitle}</span><span class="xtt">${restart ? g.z2mRestartBody : g.z2mBody(z.sensors ?? 1)}</span></span>
      <span class="xa">
        ${restart
          ? html`<button class="btn outline sm" ?disabled=${busy} @click=${() => this._z2m(entry.entry_id, "restart")}>${g.z2mRestartNow}</button>
              <button class="btn text sm" ?disabled=${busy} @click=${() => (this._z2mClosed = true)}>${g.z2mLater}</button>`
          : html`<button class="btn outline sm" ?disabled=${busy} @click=${() => this._z2m(entry.entry_id, "enable", z.hours ?? 25)}>${g.z2mTurnOn}</button>
              ${url ? html`<a class="btn text sm" href=${url} target="_blank" rel="noopener noreferrer">${g.z2mInZ2m}</a>` : nothing}
              <button class="btn text sm" ?disabled=${busy} @click=${() => this._z2m(entry.entry_id, "dismiss")}>${g.z2mNotNow}</button>`}
      </span>
    </div>`;
  }

  private async _z2m(entryId: string, action: "enable" | "restart" | "dismiss", hours = 25): Promise<void> {
    const g = goneStrings(this._lang);
    if (action === "enable") {
      const ok = await confirmIn(this.renderRoot, {
        title: g.z2mConfirmTitle,
        body: g.z2mConfirmBody(hours),
        confirm: g.z2mTurnOn,
        cancel: this._t.cancel,
      });
      if (!ok) return;
    }
    if (action === "dismiss") this._z2mClosed = true;
    this._busy = `z2m:${action}`;
    try {
      const res = await this._hass?.callWS<{ restart_required?: boolean }>({ type: "watchfor/z2m/availability", action, entry_id: entryId });
      if (action === "enable") toast(this, res?.restart_required ? g.z2mTurnedOn : g.saved);
      if (action === "restart") toast(this, g.z2mRestarting);
    } catch (err) {
      toast(this, g.z2mFailed((err as { message?: string })?.message ?? "?"));
    } finally {
      this._busy = "";
    }
  }

  /* ----- all clear: coming up, recently, one tip ----- */

  private _extras(b: Base): TemplateResult | typeof nothing {
    const t = this._t;
    const coming = comingUp(b.expiries, b.entries, this._now);
    const recent = recently(b.entries, b.items, this._now);
    const tip = this._tipShown(b);
    if (!coming.length && !recent.length && !tip) return nothing;
    return html`<div class="xtra">
      ${coming.length
        ? html`<div class="xsec"><h3 class="xh">${t.comingUp}</h3><ul class="xlist">${coming.map((r) => this._comingRow(r, b))}</ul></div>`
        : nothing}
      ${recent.length
        ? html`<div class="xsec"><h3 class="xh">${t.recently}</h3><ul class="xlist">${recent.map((r) => this._recentRow(r, b))}</ul></div>`
        : nothing}
      ${tip ? this._tip(tip, b) : nothing}
    </div>`;
  }

  /** A row that opens the item's detail when Home Assistant shows it, else the page in WatchFor. */
  private _xrow(path: string, tone: string, text: string, side: string, open: (() => void) | null, url: string | null, title = ""): TemplateResult {
    const body = html`<span class="xi tone-${tone}">${icon(path)}</span><span class="xt">${text}</span><span class="xs" title=${title}>${side}</span>`;
    if (open) return html`<li><button class="xrow" @click=${open}>${body}</button></li>`;
    const href = safeUrl(url);
    return href
      ? html`<li><a class="xrow" href=${href} target="_blank" rel="noopener noreferrer">${body}${icon(ICONS.open, "icon xo")}</a></li>`
      : html`<li><span class="xrow">${body}</span></li>`;
  }

  private _monitorItem(b: Base, id: string | null): Item | null {
    return id ? (b.items.find((i) => i.kind === "monitors" && i.id === id) ?? null) : null;
  }

  private _comingRow(r: ComingRow, b: Base): TemplateResult {
    const t = this._t;
    const item = this._monitorItem(b, r.monitorId);
    const open = item ? () => this._detail(item) : null;
    if (r.kind === "maintenance") {
      return this._xrow(ICONS.maintenance, "neutral", `${t.maintenance} · ${r.name}`, relativeTime(r.at, this._now, t) ?? "", open, r.url, absoluteTime(r.at, this._hass?.locale) ?? "");
    }
    const days = r.days ?? 0;
    const label = r.kind === "domain" ? t.domain : t.certificate;
    return this._xrow(r.kind === "domain" ? ICONS.domain : ICONS.cert, expiryTone(days), `${label} · ${r.name}`, days <= 0 ? t.expiredAgo(-days) : t.daysLeft(days), open, r.url, absoluteTime(r.at, this._hass?.locale) ?? "");
  }

  private _recentRow(r: RecentRow, b: Base): TemplateResult {
    const t = this._t;
    const ago = relativeTime(r.at, this._now, t) ?? "";
    const when = absoluteTime(r.at, this._hass?.locale) ?? "";
    if (r.kind === "backup") {
      const item = b.items.find((i) => i.key === r.itemKey) ?? null;
      return this._xrow(ICONS.backup, "success", t.recentBackup, t.lastBackup(ago), item ? () => this._detail(item) : null, null, when);
    }
    const item = this._monitorItem(b, r.monitorId);
    // The home's own monitor (a Home health check's incident): "had a problem", not "was down".
    const ours = !!r.monitorId && b.entries.some((e) => e.entry_id === r.entryId && e.home?.monitor_id === r.monitorId);
    const lasted = r.lastedMs !== null ? compactDuration(this._now - r.lastedMs, this._now, t.durUnits) : null;
    const text = lasted ? (ours ? t.recentProblem(r.name, lasted) : t.recentDown(r.name, lasted)) : t.recentResolved(r.name);
    return this._xrow(ICONS.ok, "success", text, t.resolvedAgo(ago), item ? () => this._detail(item) : null, r.url, when);
  }

  /** 0.7.2 review (round 2): every name on the dashboard an incident's reason may hold ("Timer 07:00"), kept as written. */
  private _names(b: Base): string[] {
    return b.items.flatMap((i) => (i.kind === "watches" ? watchNames(i.w) : [i.name]));
  }

  /** The one tip (admins), unless closed just now on this device while the integration saves it. */
  private _tipShown(b: Base): TipId | null {
    const ctx = tipContext(this._hass, b.entries, b.items);
    ctx.dismissed = [...ctx.dismissed, ...this._tipsClosed];
    return pickTip(ctx);
  }

  private _tip(tip: TipId, b: Base): TemplateResult {
    const t = this._t;
    const text = { flash_lights: t.tipFlash, announce: t.tipAnnounce, battery_watch: t.tipBattery }[tip];
    const path = { flash_lights: ICONS.light, announce: ICONS.speaker, battery_watch: ICONS.battery }[tip];
    const hasHealth = b.items.some((i) => i.kind === "watches" && i.w.id === "device_health");
    const action =
      tip === "battery_watch"
        ? html`<button class="btn outline sm" @click=${() => (hasHealth ? this._settings("device_health") : this._toIntegration())}>${icon(ICONS.battery)}${t.tipBatteryAction}</button>`
        : html`<button class="btn outline sm" @click=${() => void this._blueprintTip(tip === "announce" ? "announce_incidents" : "flash_lights")}>${icon(ICONS.automation)}${t.automate}</button>`;
    return html`<div class="xtip" role="note">
      <span class="xi tone-work">${icon(path)}</span>
      <span class="xt"><span class="xh">${t.tryThis}</span><span class="xtt">${text}</span></span>
      <span class="xa">${action}<button class="icon-btn" title=${t.tipDismiss} aria-label=${t.tipDismiss} @click=${() => this._dismissTip(tip, b)}>${icon(ICONS.close)}</button></span>
    </div>`;
  }

  /**
   * "Automate…" on a tip (0.6.5): a new automation from our blueprint when it is imported already, else Home
   * Assistant's import page for it (importing it twice was a dead end).
   */
  private async _blueprintTip(file: "flash_lights" | "announce_incidents"): Promise<void> {
    let path: string | null = null;
    try {
      path = importedBlueprint(await this._hass?.callWS({ type: "blueprint/list", domain: "automation" }), file);
    } catch {
      path = null;
    }
    if (path) fire(this, "hass-automation-editor", { data: { use_blueprint: { path, input: {} } } });
    else navigate(blueprintImportPath(file));
  }

  private async _dismissTip(tip: TipId, b: Base): Promise<void> {
    // Gone at once here; the integration keeps it closed on every device.
    this._tipsClosed = [...this._tipsClosed, tip];
    const entryId = b.entries.length === 1 ? b.entries[0]!.entry_id : this._entryId;
    try {
      await this._hass?.callWS({ type: "watchfor/tips/dismiss", tip, ...(entryId ? { entry_id: entryId } : {}) });
    } catch {
      // An older integration: closed for this page view only.
    }
  }

  /**
   * 0.7.1: the certificate monitor folded into this row ("Its certificate monitor: shop.maplestreet.studio certificate
   * — 9 days left"): counted once, never out of reach (its name opens its own dialog, Open in WatchFor there).
   */
  private _foldedLine(i: Item): TemplateResult | typeof nothing {
    const b = this._base;
    const folded = b ? foldedInto(b, i) : [];
    if (!folded.length) return nothing;
    const t = this._t;
    const g = goneStrings(this._lang);
    return html`<div class="att-fold">${folded.map(
      (x) => html`<span class="fold-k">${g.foldedCert}</span>
        <button class="linkish" @click=${() => this._detail(x)} aria-label=${`${t.details}: ${x.name}`}>${x.name}</button>
        ${x.kind === "monitors" && typeof x.m.ssl_days_left === "number" ? html`<span class="fold-d">— ${t.sslDays(x.m.ssl_days_left)}</span>` : nothing}`,
    )}</div>`;
  }

  /** While searching, a device list shows just the matching devices (if any match). */
  private _devices<T extends { name: string }>(items: T[]): T[] {
    const words = this._vis?.q.words ?? [];
    if (!words.length) return items;
    const hit = items.filter((x) => words.every((w) => x.name.toLowerCase().includes(w)));
    return hit.length ? hit : items;
  }

  /* ----- home health ----- */

  private _watches(b: Base): TemplateResult {
    const t = this._t;
    const watches = b.items
      .filter((i): i is Extract<Item, { kind: "watches" }> => i.kind === "watches" && this._visible(i))
      .sort((a, c) => {
        return this._wRank(a) - this._wRank(c) || (this._wRank(a) === 0.5 ? cantCompare(a, c) : a.name.localeCompare(c.name));
      });
    // 0.7: counted as Home health counts (the host when it is one of the home's checks); watches that can't check
    // come after the failing ones and say so.
    const health = homeHealth(b.items, { now: this._now, host: hostCheckOf(b.entries) });
    if (!health.total || !this._shown("watches", watches.length)) return html``;
    const only = this._vs.filter === "ha";
    const hv = this._host(b);
    const hs = hostStrings(this._lang);
    const hostTile =
      health.host && hv && !only && (!this._vs.filter || this._vs.filter === "health") && hostMatches(hv, this._vis?.active ? this._vis.q.words : [], hs)
        ? html`<li><button class="wtile tone-${health.host === "problem" ? "warning" : health.host === "ok" ? "success" : "neutral"} host-wtile" aria-haspopup="dialog" @click=${this._openHost}>
            <span class="status-icon">${icon(HOST_ICON)}</span>
            <span class="wt"><span class="wn">${this._name(hs.title, this._vis?.q)}</span><span class="ws ${health.host === "unknown" || health.host === "checking" ? "pend" : ""}">${health.host === "ok" ? okMark() : nothing}${health.host === "problem" ? hostProblemShort(hv, hs, this._numLoc, this._lang) : health.host === "ok" ? (t.watchState.ok ?? "OK") : health.host === "checking" ? t.watchState.unknown : hv?.host.unavailable ? hs.cantRead : statusWords(this._lang).noReport}</span></span>
          </button></li>`
        : null;
    const hostRank = health.host === "problem" ? 0 : health.host === "ok" ? 2 : 3;
    return html`<section class="panel">
      ${this._head(
        ICONS.home,
        only ? t.kpiHa : t.homeHealth,
        html`<span class="ph-meta">${only || this._tiles ? "" : healthTileValue(health, { critical: 0, count: 0 }, false, t, statusWords(this._lang), cantCheckStrings(this._lang).state)}</span>`,
        // 0.7.1: the worst of its tiles, as the Home health tile above says it (only Home Assistant's: as its tile).
        only
          ? haTone(computeKpis(b).ha.state, homeWatch(b.entries).state === "waiting")
          : this._healthTone(b, health),
        t.fromHa,
      )}
      ${this._admin && !only ? this._abandoned(b) : nothing}
      ${only ? nothing : this._homeNotes(b)}
      ${watches.length || hostTile
        ? html`<ul class="wgrid ${only ? "one" : ""}">${watches.map((i, n) => {
            const inc = itemIncidents(b, i);
            const cannot = cantCheck(i.w, this._now);
            // 0.7.2 QA: OK on what it checks, some of it held by a Zigbee coordinator away: neutral, never green.
            const partly = i.watchState === "ok" && zigbeeHeldState(i.w, this._lang) !== null;
            // 0.7.2 QA final: a watch that can't check is amber on every tile (WatchFor opens its "sensors gone" incident
            // at once, whatever the watch's own severity), never grey until that incident shows.
            const tone = i.watchState === "failing" ? (i.severity === "problem" ? "error" : "warning") : inc || cannot ? "warning" : i.watchState === "ok" && !partly ? "success" : "neutral";
            // The host's tile among them, by its rank (a problem first).
            const before = hostTile && this._wRank(i) > hostRank && (n === 0 || this._wRank(watches[n - 1]!) <= hostRank) ? hostTile : nothing;
            const d = b.details.get(i.key);
            // QA 0.7.1 (batch 9): its phrase, as the hero and its Needs attention row say it (item-phrase.ts): "23 devices
            // offline · 3 low batteries", "Hall door Contact: open"; held (safety): "Wet when last seen · offline since
            // 07:07", never "1 offline" (a detected leak must not read like an offline sensor). It wraps, never cut off.
            const said = this._itemPhrase(i);
            const spoken = phraseOn("watchTile", said, this._lang);
            let state = i.watchState === "failing" && spoken ? spoken : watchStateWord(i.w, i.watchState, t, goneStrings(this._lang), i.watchState === "failing" ? i.severity : undefined);
            // 0.6.5: held after a start: "Checks again at 19:42" (never a bare "Unknown"); 0.7.1, with a count:
            // "Checking after restart · 9 of 12 devices back" (it ends as soon as all are back).
            if (i.watchState === "unknown" && i.w.pending === "starting") {
              state = capitalize(startingLine(i.w, goneStrings(this._lang), this._lang, this._hass?.locale, this._now));
            }
            // 0.7.1 QA: bad, not alerting yet (a grace): grey, "Checking Zigbee2MQTT Bridge — offline, waiting 2 min".
            if (said.kind === "grace") state = spoken;
            // Judged on the rest; some of what it names is gone from Home Assistant (0.4.3+; 0.5.0 says "1 sensor gone").
            const gone = i.w.missing?.length ?? 0;
            if (gone && !d?.items.some((x) => x.missing)) {
              state = `${state} · ${i.w.sensors_gone !== undefined ? goneStrings(this._lang).sensorsGone(gone) : t.notInHaCount(gone)}`;
            }
            // 0.5.0: waiting for a sensor: say that instead.
            if (i.w.waiting) state = goneStrings(this._lang).stateWaiting;
            // 0.7.1 QA: OK again, its incident still open (amber): "OK again — closing the incident" (the coordinator
            // and Home Assistant online: "Back online — …").
            if (said.kind === "closing") state = spoken;
            // 0.7: its sensors have been unavailable for a while: it can't check (never "OK"), "since 23:56" kept together.
            if (said.kind === "cant") state = spoken;
            if (isAliveWatch(i.w) && !notWatched(i.w)) {
              const ping = relativeTime(i.w.last_ping_at ?? null, this._now, t);
              state = [state, ping ? t.lastPing(ping) : null, only && i.w.alert_after_s ? t.alertsAfter(Math.round(i.w.alert_after_s / 60)) : null].filter(Boolean).join(" · ");
            }
            // 0.7.1: WatchFor won't alert on it (its checks turned off there): said under its problem, its colour kept.
            const off = showsAlertsOff(i) ? alertsOffStrings(this._lang).note : null;
            // 0.7.1: Device health's tile opens every battery too ("42 batteries · see all"): its own button, under it.
            const batteries = i.w.id === "device_health" && Array.isArray(i.w.batteries) ? i.w.batteries.length : 0;
            return html`${before}<li class=${batteries ? "wcell has-link" : ""}><button class="wtile tone-${tone}" data-watch=${i.w.id} @click=${() => this._detail(i)}>
              <span class="status-icon">${icon(WATCH_ICONS[watchIconKey(i.w)])}</span>
              <span class="wt"><span class="wn">${this._name(i.name, this._vis?.q)}</span><span class="ws ${i.watchState === "unknown" || cannot || partly ? "pend" : ""}" title=${off ? `${state} · ${off}` : state}>${tone === "success" ? okMark() : nothing}${dotGlue(state)}${off ? html`<span class="woff">${NBSP}· ${off}</span>` : nothing}</span></span>
            </button>${batteries
              ? html`<button class="wlink tone-${tone}" data-batteries @click=${() => this._batOpen()}>${wholeParts(batteryStrings(this._lang).seeAll(batteries))}</button>`
              : nothing}</li>`;
          })}${hostTile && !watches.some((i) => this._wRank(i) > hostRank) ? hostTile : nothing}</ul>`
        : nothing}
      ${only ? nothing : this._admin ? this._healthFoot(b) : this._silFoot(b)}
    </section>`;
  }

  /**
   * 0.7, one mode: what the home doesn't send, said honestly in Home health. Watches beyond the home's check limit
   * (never dropped silently: which ones and how to fix it), and an organization without WatchFor Homes yet.
   */
  private _homeNotes(b: Base): TemplateResult | typeof nothing {
    const g = goneStrings(this._lang);
    const t = this._t;
    const over = overLimit(b.entries);
    const unavailable = homesUnavailable(b.entries);
    const blocked = homeBlocked(b.entries);
    const removed = homeRemoved(b.entries);
    if (!over.length && !unavailable && !blocked && !removed) return nothing;
    return html`${unavailable
      ? html`<div class="hh-note tone-neutral homes-off" role="note">${icon(ICONS.cloudOff)}<span class="hh-text"><span class="hh-title">${homesUnavailableNew(b.entries) ? g.homesUnavailableNew : g.homesUnavailable}</span></span></div>`
      : nothing}${blocked
      ? html`<div class="hh-note tone-neutral home-blocked" role="note">
          ${icon(ICONS.lock)}
          <span class="hh-text"><span class="hh-title">${g.homeBlocked}</span></span>
          ${this._admin ? html`<a class="btn text sm" href=${REPAIRS_PATH} @click=${(ev: Event) => this._navigate(ev, REPAIRS_PATH)}>${g.openRepairs}</a>` : nothing}
        </div>`
      : nothing}${removed
      ? html`<div class="hh-note tone-neutral home-removed" role="note">
          ${icon(ICONS.cloudOff)}
          <span class="hh-text"><span class="hh-title">${g.homeRemoved}</span></span>
          ${this._admin ? html`<a class="btn text sm" href=${REPAIRS_PATH} @click=${(ev: Event) => this._navigate(ev, REPAIRS_PATH)}>${g.openRepairs}</a>` : nothing}
        </div>`
      : nothing}${over.map((o) => {
      const shown = o.names.slice(0, OVER_LIMIT_NAMES);
      const hidden = o.names.slice(OVER_LIMIT_NAMES);
      const tipId = `ol-tip-${o.entryId}`;
      return html`<div class="hh-note tone-warning over-limit" role="note">
        ${icon(ICONS.warning)}
        <span class="hh-text">
          <span class="hh-title">${g.overLimit(o.names.length, o.limit)}</span>
          <span class="hh-sub">${shown.join(", ")}${hidden.length
            ? html` <span class="more-wrap" @mouseenter=${(ev: Event) => placeTip(ev.currentTarget as HTMLElement)}
                  ><button type="button" class="more-names" aria-describedby=${tipId} aria-label=${`${t.andMore(hidden.length)}: ${hidden.join(", ")}`}
                    aria-expanded=${this._namesOpen === o.entryId ? "true" : "false"}
                    @focus=${(ev: Event) => placeTip((ev.currentTarget as HTMLElement).parentElement!)}
                    @click=${(ev: Event) => {
                      placeTip((ev.currentTarget as HTMLElement).parentElement!);
                      this._namesOpen = this._namesOpen === o.entryId ? null : o.entryId;
                    }}
                    @keydown=${(ev: KeyboardEvent) => {
                      if (ev.key === "Escape") this._namesOpen = null;
                    }}
                    @blur=${() => (this._namesOpen = null)}>${t.andMore(hidden.length)}</button
                  ><span class="tip" role="tooltip" id=${tipId}>${hidden.join(", ")}</span></span
                >`
            : nothing} · ${g.overLimitFix}</span>
        </span>
        ${this._admin
          ? html`<button class="btn text sm" aria-haspopup="dialog" @click=${() => this._settings("watches", o.entryId)}>${t.editWatches}</button>`
          : nothing}
      </div>`;
    })}`;
  }

  /** 0.7: why acknowledge, resolve and the like are missing here (a limited connection), once. */
  private _accessNote(text: string): TemplateResult {
    return html`<div class="hidden-note access-note" role="note">${icon(ICONS.lock)}<span>${text}</span></div>`;
  }

  /** A watch's place in Home health: failing, can't check (0.7), Home Assistant online, OK, not judged. */
  private _wRank(i: Extract<Item, { kind: "watches" }>): number {
    return i.watchState === "failing" ? 0 : cantCheck(i.w, this._now) ? 0.5 : watchIconKey(i.w) === "ha" ? 1 : i.watchState === "unknown" ? 3 : 2;
  }

  /** "Looks like you stopped using ZHA": stop watching it, open it, or keep watching (admins). */
  private _abandoned(b: Base): TemplateResult | typeof nothing {
    const t = this._t;
    const dh = b.items.find((i): i is Extract<Item, { kind: "watches" }> => i.kind === "watches" && i.w.id === "device_health");
    const list = dh?.w.abandoned ?? [];
    if (!list.length) return nothing;
    const entryId = dh?.entryId;
    const answer = async (changes: Record<string, unknown>, done: string) => {
      if (!this._hass || this._busy) return;
      this._busy = "abandon";
      try {
        await setSettings(this._hass, entryId, changes);
        toast(this, done);
      } catch (err) {
        toast(this, t.actionFailed(err && typeof err === "object" && "message" in err ? String((err as { message: unknown }).message) : String(err)));
      } finally {
        this._busy = "";
      }
    };
    return html`${list.map((a) => {
      const since = sinceLabel(toMillis(a.since ?? null), this._now, t, this._lang, this._h12) ?? "";
      const path = `/config/integrations/integration/${encodeURIComponent(a.domain)}`;
      return html`<div class="suggest" role="note">
        <span class="status-icon">${icon(ICONS.devices)}</span>
        <div class="sg-text">
          <div class="sg-title">${t.abandonedTitle(a.name, a.count, since)}</div>
          <div class="sg-help">${t.abandonedHelp}</div>
          <div class="sg-actions">
            <button class="btn sm" ?disabled=${!!this._busy} @click=${async () => {
              const ok = await confirmIn(this.renderRoot, { title: t.stopWatchingTitle(a.name), body: t.stopWatchingBody, confirm: t.stopWatchingOk, cancel: t.cancel });
              if (ok) await answer({ stop_watching: a.domain }, t.stoppedWatching(a.name));
            }}>${t.stopWatching(a.name)}</button>
            <a class="btn outline sm" href=${path} @click=${(ev: Event) => {
              ev.preventDefault();
              navigate(path);
            }}>${icon(ICONS.open)}${t.openIntegration(a.name)}</a>
            <button class="btn text sm" ?disabled=${!!this._busy} @click=${() => answer({ keep_watching: a.domain }, t.keptWatching)}>${t.keepWatching}</button>
          </div>
        </div>
      </div>`;
    })}`;
  }

  /** "Watching 5 of 7 integrations · Change", "Add a watch", "Edit watches" (admins). */
  private _healthFoot(b: Base): TemplateResult {
    const t = this._t;
    const dh = b.items.find((i): i is Extract<Item, { kind: "watches" }> => i.kind === "watches" && i.w.id === "device_health");
    const s = dh?.w.scope;
    // Scope on the left, the two links together on the right; when they don't fit on one line the links move
    // below as a pair (never one of them alone).
    return html`<div class="pfoot">
      ${s ? html`<span class="pf-left"><span class="pf-scope">${goneStrings(this._lang).deviceHealthWatches(s.watched, s.integrations)}</span>
        <button class="btn text sm" aria-haspopup="dialog" @click=${() => this._settings("device_health", dh?.entryId ?? null)}>${t.change}</button></span>` : nothing}
      ${this._silLine(b)}
      <span class="pf-links">
        <button class="btn text sm" aria-haspopup="dialog" @click=${() => this._settings("add_watch", dh?.entryId ?? null)}>${icon(ICONS.add)}${t.addWatch}</button>
        <button class="btn text sm" aria-haspopup="dialog" @click=${() => this._settings("watches", dh?.entryId ?? null)}>${t.editWatches}</button>
      </span>
    </div>`;
  }

  /* ----- 0.6.4: Ignored & paused in Home health's footer, reviewed in a dialog ----- */

  /** "7 ignored or paused · Review" (hidden at 0). Everyone sees it; the actions inside are for admins. */
  private _silLine(b: Base): TemplateResult | typeof nothing {
    const n = silencedCount(b.entries);
    if (!n) return nothing;
    const g = goneStrings(this._lang);
    return html`<span class="pf-sil">
      <span class="pf-sil-n">${icon(ICONS.hide)}<span>${g.ignoredOrPaused(n)}</span></span>
      <button class="btn text sm" aria-haspopup="dialog" @click=${() => this._silOpen()}>${g.review}</button>
    </span>`;
  }

  /** The footer of someone who isn't an admin: only the line (nothing at 0). */
  private _silFoot(b: Base): TemplateResult | typeof nothing {
    const line = this._silLine(b);
    return line === nothing ? nothing : html`<div class="pfoot">${line}</div>`;
  }

  /* ----- 0.7.1: Batteries (every battery device, local) ----- */

  /** A card with Home health (its tile's link) or the hero (search) holds the Batteries view. */
  private get _batHost(): boolean {
    return this._has("watches") || this._has("hero");
  }

  /** Every battery as the report says, then as shown (what Ignore / Stop ignoring just changed, at once). */
  private _batReported(b: Base): BatteryRow[] {
    return batteryRows(b.entries, (entryId, id) => `${entryId}:w:${id}`);
  }

  private _batRows(b: Base): BatteryRow[] {
    return withBatteryOverrides(this._batReported(b), this._batOver, Date.now());
  }

  private _batPrune(): void {
    if (!this._base || !this._batOver.size) return;
    const live = liveBatteryOverrides(this._batReported(this._base), this._batOver, Date.now());
    if (live.size !== this._batOver.size) this._batOver = live;
  }

  /**
   * Show a battery settings change at once (the row's state and the filter counts), before Home Assistant's next
   * report; an error puts the rows back (the error is said where it came from).
   */
  private _batApply(entryId: string, changes: Record<string, unknown>, done: Promise<boolean>): void {
    const b = this._base;
    if (!b) return;
    const reported = this._batReported(b);
    const dh = b.entries.find((e) => e.entry_id === entryId)?.watches?.find((w) => w.id === "device_health");
    // 0.7.4: from the rows as shown (an Undo before Home Assistant's report: the row the click before showed).
    const shown = withBatteryOverrides(reported, this._batOver, Date.now());
    const next = batteryStatusesAfter(shown, entryId, changes, typeof dh?.battery_threshold === "number" ? dh.battery_threshold : 20);
    if (!next.size) return;
    const id = ++this._batSeq;
    const was = new Map(reported.map((r) => [batteryKey(r), r.status]));
    const over = new Map(this._batOver);
    for (const [k, status] of next) {
      // Back to what the report says: nothing to hold.
      if (status === was.get(k)) over.delete(k);
      else over.set(k, { status, from: was.get(k) ?? "", at: Date.now(), id, pending: true });
    }
    this._batOver = over;
    this._batRefocus(changes);
    void done.then((ok) => {
      const cur = new Map(this._batOver);
      for (const [k, o] of cur) {
        if (o.id !== id) continue;
        // Applied: shown until the report says it (or for a while); failed: as it was.
        if (ok) cur.set(k, { ...o, pending: false, at: Date.now() });
        else cur.delete(k);
      }
      this._batOver = cur;
      if (!ok) return;
      setTimeout(() => this._batPrune(), BATTERY_OVERRIDE_MS + 100);
      this._batHoldGhosts(id);
    });
  }

  /** The Undo line of an Ignore stays while its row waits for the report to say it (it never leaves first). */
  private _batHoldGhosts(id: number): void {
    const keep = (): void => {
      const keys = new Set([...this._batOver].filter(([, o]) => o.id === id).map(([k]) => k));
      if (!keys.size || !this._base) return;
      for (const r of this._batReported(this._base)) {
        if (!keys.has(batteryKey(r))) continue;
        const g = ghostFor(r.watchKey, lineKey({ deviceId: r.device_id ?? null, entityId: r.entity_id, name: r.name, entryId: null }));
        if (g && !g.leaving) addGhost(g);
      }
      setTimeout(keep, UNDO_MS - 1000);
    };
    setTimeout(keep, UNDO_MS - 1000);
  }

  /** The row's button changes under the pointer or the keyboard (Ignore ↔ Stop ignoring): focus stays on the row. */
  private _batRefocus(changes: Record<string, unknown>): void {
    const entity = [changes.snooze_battery, changes.unsnooze_battery, changes.exclude_entity, changes.include_entity].find((x): x is string => typeof x === "string");
    if (!entity) return;
    void this.updateComplete.then(() => {
      const dlg = this.renderRoot.querySelector<HTMLDialogElement>("dialog.bat-dlg");
      if (!dlg?.open || (this.renderRoot as ShadowRoot).activeElement) return;
      const row = [...dlg.querySelectorAll<HTMLElement>(".brow")].find((x) => x.dataset.entity === entity);
      const ign = row?.querySelector("watchfor-ignore")?.shadowRoot?.querySelector<HTMLElement>("button.ign");
      (row?.querySelector<HTMLElement>(".b-act button") ?? ign ?? row?.querySelector<HTMLElement>("button.b-name"))?.focus();
    });
  }

  /** 0.7.4: Undo in the Batteries view shows the row as it was at once, as the change itself did (and its error). */
  private _batUndo = (g: Ghost): void => {
    const hass = this._hass;
    dropGhost(g.watchKey, g.line);
    if (!hass || !g.undo || !g.entryId) return;
    const t = this._t;
    const done = setSettings(hass, g.entryId, g.undo).then(
      (r) => {
        if (r.skipped?.length) toast(this, t.undoSkipped);
        return true;
      },
      (err: unknown) => {
        toast(this, t.actionFailed(err && typeof err === "object" && "message" in err ? String((err as { message: unknown }).message) : String(err)));
        return false;
      },
    );
    this._batApply(g.entryId, g.undo, done);
  };

  private _batIgnoreApply = (e: Event): void => {
    const d = (e as CustomEvent<IgnoreApplyDetail>).detail;
    if (d?.entryId) this._batApply(d.entryId, d.choice.changes, d.done);
  };

  private _batOpen(query = "", filter: BatteryFilter = "all"): void {
    this._batQuery = query;
    this._batFilter = filter;
    // Rendered only while open (60 rows in every card that could open it would be wasted).
    this._batShown = true;
    void this.updateComplete.then(() => {
      const d = this.renderRoot.querySelector<HTMLDialogElement>("dialog.bat-dlg");
      showDialog(d);
    });
  }

  private _batClose = (): void => {
    this.renderRoot.querySelector<HTMLDialogElement>("dialog.bat-dlg")?.close();
  };

  private _batBackdrop = (ev: MouseEvent): void => {
    if (ev.target === ev.currentTarget) this._batClose();
  };

  /**
   * A battery's device page in Home Assistant (Back returns here), for an administrator (QA: Home Assistant sends
   * anyone else from /config back to the Overview); its entity's dialog otherwise, or when it has no device.
   */
  private _batGo(r: BatteryRow): void {
    this._batClose();
    if (this._admin && r.device_id) navigate(`/config/devices/device/${encodeURIComponent(r.device_id)}`);
    else fire(this, "hass-more-info", { entityId: r.entity_id });
  }

  /**
   * Ignore (a low or critical battery) or Stop ignoring (ignored until replaced), and 0.7.4 (owner, B) a ⋯ menu on every
   * watched row: "Don't watch this battery" (an OK one too), its way back "Watch again" under Ignored. Admins only.
   */
  private _batAction(r: BatteryRow, n: number, b: Base): TemplateResult | typeof nothing {
    if (!this._admin) return nothing;
    const t = this._t;
    const g = goneStrings(this._lang);
    const s = batteryStrings(this._lang);
    const pending = !!this._batOver.get(batteryKey(r))?.pending;
    if (r.status === "not_checked") {
      // Only one you left out here comes back from here (an integration not ticked comes back from Device health).
      if (!this._batExcluded(r, b)) return nothing;
      // In the column of word buttons (Ignore, Stop ignoring): the ⋯ column beside it stays empty.
      return html`<span class="b-acts"><button class="btn text sm" ?disabled=${!!this._busy || pending} @click=${() => void this._batWatchAgain(r)}
        aria-label=${`${s.watchAgain}${t.colon}${r.name}`}>${s.watchAgain}</button><span class="b-more-gap" aria-hidden="true"></span></span>`;
    }
    const dh = b.items.find((i): i is WatchItem => i.kind === "watches" && i.key === r.watchKey);
    const threshold = typeof dh?.w.battery_threshold === "number" ? dh.w.battery_threshold : 20;
    const item: DetailItem = {
      kind: "battery",
      name: r.name,
      sinceMs: null,
      value: typeof r.level === "number" ? `${r.level}%` : null,
      entityId: r.entity_id,
      deviceId: r.device_id ?? null,
      num: typeof r.level === "number" ? r.level : null,
      threshold,
    };
    const ctx = { admin: true, health: true, threshold, integrations: {} };
    const dontWatch: IgnoreChoice = { id: "dont_watch", label: t.ignoreStopBattery, sub: s.dontWatchSub, changes: { exclude_entity: r.entity_id }, done: t.ghostBatteryStopped(r.name) };
    const more = html`<watchfor-ignore more .hass=${this._hass} .entryId=${r.entryId} .watchKey=${r.watchKey} .item=${item} .index=${n} .t=${t} .choices=${[dontWatch]}></watchfor-ignore>`;
    if (r.status === "snoozed") {
      // Disabled while its Ignore is still on its way (the row already shows it).
      return html`<span class="b-acts"><button class="btn text sm" ?disabled=${!!this._busy || pending} @click=${() => void this._batUnsnooze(r)}
        aria-label=${`${s.stopIgnoring}${t.colon}${r.name}`}>${s.stopIgnoring}</button>${more}</span>`;
    }
    if (r.status !== "low" && r.status !== "critical") return html`<span class="b-acts">${more}</span>`;
    // Ignore keeps "below N %" and "until replaced"; "Don't watch" is the ⋯ beside it (never twice in one row).
    const ignore = ignoreChoices(item, ctx, t, g).filter((c) => c.id !== "battery");
    return html`<span class="b-acts"><watchfor-ignore .hass=${this._hass} .entryId=${r.entryId} .watchKey=${r.watchKey} .item=${item} .index=${n} .t=${t} .g=${g}
      .choices=${ignore}></watchfor-ignore>${more}</span>`;
  }

  /** Left out by you (its battery entity, "Don't watch this battery"): the report's Ignored list says so, or the click just did. */
  private _batExcluded(r: BatteryRow, b: Base): boolean {
    if (this._batOver.get(batteryKey(r))?.status === "not_checked") return true;
    const entry = b.entries.find((e) => e.entry_id === r.entryId);
    return !!entry?.silenced?.rows?.some((x) => x.action === "include_entity" && x.id === r.entity_id);
  }

  /** "Watch again": the battery back in device health (what "Count it again" in Ignored & paused does). */
  private async _batWatchAgain(r: BatteryRow): Promise<void> {
    if (!this._hass) return;
    const g = goneStrings(this._lang);
    this._busy = `bat:${r.entity_id}`;
    const changes = { include_entity: r.entity_id };
    const done = setSettings(this._hass, r.entryId, changes).then(
      () => {
        toast(this, g.saved);
        return true;
      },
      (err: unknown) => {
        toast(this, `${g.failed}: ${(err as { message?: string })?.message ?? ""}`.trim());
        return false;
      },
    );
    this._batApply(r.entryId, changes, done);
    try {
      await done;
    } finally {
      this._busy = "";
    }
  }

  private async _batUnsnooze(r: BatteryRow): Promise<void> {
    if (!this._hass) return;
    const g = goneStrings(this._lang);
    this._busy = `bat:${r.entity_id}`;
    const changes = { unsnooze_battery: r.entity_id };
    const done = setSettings(this._hass, r.entryId, changes).then(
      () => {
        toast(this, g.saved);
        return true;
      },
      (err: unknown) => {
        toast(this, `${g.failed}: ${(err as { message?: string })?.message ?? ""}`.trim());
        return false;
      },
    );
    // Low or Critical again at once (and the counts); back to "Ignored until replaced" if it fails.
    this._batApply(r.entryId, changes, done);
    try {
      await done;
    } finally {
      this._busy = "";
    }
  }

  /**
   * Every battery device, lowest first: name and area, level with a bar, when it last changed (the user's time
   * format), its state; a filter, a search box, Ignore / Stop ignoring. Esc, the focus trap and focus return come
   * from the native dialog, as for Review.
   */
  private _batDialog(b: Base): TemplateResult | typeof nothing {
    if (!this._batHost || !this._batShown) return nothing;
    const all = this._batRows(b);
    if (!all.length) return nothing;
    const s = batteryStrings(this._lang);
    const t = this._t;
    const counts = batteryCounts(all);
    const rows = filterBatteries(all, this._batFilter, this._batQuery, s);
    // "14:12", "Dec 11, 14:12": the panel's own wording without "since" (0.7.2: another day is its date).
    const when = { ...t, sinceToday: (x: string) => x, sinceDate: (d: string) => d } as Strings;
    const keys = new Set(all.map((r) => r.watchKey));
    const lines = new Set(all.map((r) => lineKey({ deviceId: r.device_id ?? null, entityId: r.entity_id, name: r.name, entryId: null })));
    const ghosts = [...keys].flatMap((k) => ghostsOf(k)).filter((x) => lines.has(x.line));
    return html`<dialog class="sil-dlg bat-dlg" aria-labelledby="wf-bat-dlg" @click=${this._batBackdrop} @close=${() => (this._batShown = false)}
      @watchfor-ignore-apply=${this._batIgnoreApply}>
      <div class="sd">
        <div class="sd-head">
          <span class="ph-icon" aria-hidden="true">${icon(ICONS.battery)}</span>
          <h2 id="wf-bat-dlg">${s.title}</h2>
          <span class="ph-meta">${all.length}</span>
          <button class="icon-btn sd-close" title=${t.close} aria-label=${t.close} @click=${this._batClose}>${icon(ICONS.close)}</button>
        </div>
        <div class="bat-controls">
          <div class="bat-filter" role="group" aria-label=${s.filterLabel}>
            ${batteryFilters(counts, this._batFilter).map(
              // 0.7.1 (owner: words, never a bare 0): a filter with nothing in it shows no count.
              (f) => html`<button aria-pressed=${this._batFilter === f ? "true" : "false"} @click=${() => (this._batFilter = f)}>${s.filter[f]}${counts[f] ? html` <span class="n">${counts[f]}</span>` : nothing}</button>`,
            )}
          </div>
          <input class="bat-search" type="search" aria-label=${s.searchPlaceholder} placeholder=${s.searchPlaceholder} .value=${this._batQuery}
            @input=${(e: Event) => (this._batQuery = (e.target as HTMLInputElement).value)} autocomplete="off" spellcheck="false" />
        </div>
        <div class="sd-body bat-body">
          ${renderBatteryTable({
            rows,
            s,
            numLocale: this._numLoc,
            changed: (iso) => sinceLabel(toMillis(iso ?? null), this._now, when, this._lang, this._h12),
            open: (r) => this._batGo(r),
            action: (r, n) => this._batAction(r, n, b),
            actions: this._admin,
          })}
          ${ghosts.length ? html`<ul class="bat-ghosts">${ghosts.map((x) => html`<li class="ghost ${x.leaving ? "leaving" : ""}">${ghostLine(this, this._hass, x, t, this._batUndo)}</li>`)}</ul>` : nothing}
        </div>
      </div>
    </dialog>`;
  }

  /* ----- 0.7.4: How it works ----- */

  private _helpOpen = (): void => {
    this._helpShown = true;
    void markHelpSeen(this._hass);
    void this.updateComplete.then(() => showDialog(this.renderRoot.querySelector<HTMLDialogElement>("dialog.help-dlg")));
  };

  private _helpClose = (): void => {
    this.renderRoot.querySelector<HTMLDialogElement>("dialog.help-dlg")?.close();
  };

  /** "How WatchFor works": opened from the hero's button only (never by itself). */
  private _helpDialog(b: Base): TemplateResult | typeof nothing {
    if (!this._helpShown || !this._has("hero")) return nothing;
    const url = b.entries.map((e) => safeUrl(e.home?.url)).find((x): x is string => !!x) ?? null;
    return helpDialog({
      h: helpStrings(this._lang),
      t: this._t,
      silencedTitle: goneStrings(this._lang).silencedTitle,
      watchforUrl: url,
      editWatches: this._admin
        ? () => {
            this._helpClose();
            this._settings("watches");
          }
        : null,
      close: this._helpClose,
      onClose: () => (this._helpShown = false),
    });
  }

  /** A card that shows Home health or Needs attention holds the Review dialog. */
  private get _silHost(): boolean {
    return this._has("watches") || this._has("attention");
  }

  private _silOpen(): void {
    void this.updateComplete.then(() => {
      const d = this.renderRoot.querySelector<HTMLDialogElement>("dialog.sil-dlg");
      showDialog(d);
    });
  }

  private _silClose = (): void => {
    this.renderRoot.querySelector<HTMLDialogElement>("dialog.sil-dlg")?.close();
  };

  private _silBackdrop = (ev: MouseEvent): void => {
    if (ev.target === ev.currentTarget) this._silClose();
  };

  /**
   * Review: waiting for a sensor, paused, ignored for good, muted until back online. The same rows and
   * actions as the 0.5.0 card; Esc, the focus trap and focus return come from the native dialog.
   */
  private _silDialog(b: Base): TemplateResult | typeof nothing {
    if (!this._silHost) return nothing;
    const g = goneStrings(this._lang);
    const t = this._t;
    const sections = silencedSections(b.entries);
    const total = sections.reduce((n, x) => n + x.rows.length, 0);
    const titles: Record<string, string> = { muted: g.groupMuted, muted_for: cantCheckStrings(this._lang).groupMutedFor, ignored: g.groupIgnored, waiting: g.groupWaiting };
    return html`<dialog class="sil-dlg" aria-labelledby="wf-sil-dlg" @click=${this._silBackdrop}>
      <div class="sd">
        <div class="sd-head">
          <span class="ph-icon" title=${g.silencedTip}>${icon(ICONS.hide)}</span>
          <h2 id="wf-sil-dlg">${g.silencedTitle}</h2>
          ${total ? html`<span class="ph-meta">${total}</span>` : nothing}
          <button class="icon-btn sd-close" title=${t.close} aria-label=${t.close} @click=${this._silClose}>${icon(ICONS.close)}</button>
        </div>
        <div class="sd-body">
          ${sections.length
            ? sections.map(
                ({ group, rows }) => html`<div class="sil-group" data-group=${group}>
                  <h3 class="xh">${titles[group] ?? group}</h3>
                  <ul class="sil-list">${rows.map((r) => this._silRow(r, b))}</ul>
                </div>`,
              )
            : html`<div class="empty small tone-success"><span class="status-icon">${icon(ICONS.ok)}</span><div><div class="et">${t.allClearTitle}</div></div></div>`}
        </div>
      </div>
    </dialog>`;
  }

  /* ----- monitors ----- */

  private _monitors(b: Base): TemplateResult {
    const t = this._t;
    const monitors = b.items.filter((i): i is MonitorItem => i.kind === "monitors");
    const visible = monitors.filter((i) => this._visible(i));
    const groups = new Map<GroupId, MonitorItem[]>();
    for (const m of visible) {
      const g = monitorGroup(m.m.type);
      let list = groups.get(g);
      if (!list) groups.set(g, (list = []));
      list.push(m);
    }
    const pins = this._pins.filter((id) => monitors.some((m) => m.id === id && this._visible(m)));
    if (!monitors.length && !this._vs.filter) return html``;
    if (!this._shown("monitors", visible.length)) return html``;
    const c = (s: string) => visible.filter((m) => m.severity === s).length;
    // 0.6.5: the counts are the Monitors tile's; the header repeats them only on a card without tiles.
    const meta = this._vis?.q && !this._vis.q.empty ? t.resultsN(visible.length) : this._tiles ? "" : t.domMonitors(visible.length, c("problem"), c("warning"), c("ok") + c("neutral"), c("paused"));
    return html`<section class="panel">
      ${this._head(ICONS.pulse, t.kpiMonitors, html`<span class="ph-meta">${meta}</span>${this._chooseShown()}`, monitorsTone(computeKpis(b).monitors), t.fromWatchfor)}
      ${pins.length
        ? html`<div class="pins" role="group" aria-label=${t.pinned} data-pins=${pins.join(",")} @watchfor-monitor-details=${(e: CustomEvent<{ monitorId: string }>) => {
            const m = monitors.find((x) => x.id === e.detail.monitorId);
            if (m) this._detail(m);
          }}></div>`
        : nothing}
      ${visible.length
        ? GROUP_ORDER.filter((g) => groups.has(g)).map((g) => this._group(g, groups.get(g)!))
        : html`<div class="empty small"><div class="eb">${this._vis?.active ? t.noResults : t.noItemsBody}</div></div>`}
    </section>`;
  }

  private _group(g: GroupId, list: MonitorItem[]): TemplateResult {
    const t = this._t;
    list.sort((a, c) => SEVERITY_RANK[a.severity] - SEVERITY_RANK[c.severity] || a.name.localeCompare(c.name, undefined, { numeric: true }));
    const issues = list.filter((m) => needsAttention(m)).length;
    const open = this._groupsOpen.has(g) || this._vis?.active;
    const shown = open ? list : list.slice(0, Math.max(GROUP_PAGE, issues));
    // 0.7.1: at a glance (status-words.ts).
    const { tone: gTone, text: gText } = groupStatus(list, t, this._lang);
    return html`<div class="group">
      <h3 class="gh">${icon(GROUP_ICONS[g])}<span>${t.group[g]}</span><span class="gc">${list.length}</span>
        <span class="gs tone-${gTone}">${gTone === "success" ? okMark() : nothing}${gText}</span></h3>
      <ul class="mgrid">${shown.map((m) => this._tile(m))}</ul>
      ${list.length > shown.length || (this._groupsOpen.has(g) && list.length > GROUP_PAGE)
        ? html`<button class="btn outline sm more" @click=${() => this._toggle("_groupsOpen", g)}>${this._groupsOpen.has(g) ? t.showLess : t.showAll(list.length)}</button>`
        : nothing}
    </div>`;
  }

  private _tile(i: MonitorItem): TemplateResult {
    const t = this._t;
    const m = i.m;
    const tone = severityTone(i.severity);
    const att = needsAttention(i);
    let meta = "";
    if (i.status === "down" || i.status === "degraded") {
      const inc = itemIncident(i);
      meta = [t.status[i.status], inc?.started_at ? compactDuration(inc.started_at, this._now, t.durUnits) : null].filter(Boolean).join(" · ");
    } else if (i.status === "paused" || m.maintenance) meta = m.maintenance ? t.maintenance : t.status.paused!;
    else if (i.status === "pending" || i.status === "unknown") meta = t.status[i.status] ?? "";
    else
      meta = [hasResponseTime(m) ? checkTime(m, this._t, this._numLoc) : null, formatUptime(m.uptime_pct_30d, this._numLoc, this._lang)]
        .filter(Boolean)
        .join(" · ");
    const badges: TemplateResult[] = [];
    // Certificate / domain monitors: the days left *are* the headline number.
    const certDays = monitorGroup(m.type) === "certs" ? (typeof m.ssl_days_left === "number" ? m.ssl_days_left : typeof m.domain_days_left === "number" ? m.domain_days_left : null) : null;
    if (certDays !== null && (i.status === "up" || i.status === "degraded")) {
      meta = certDays <= 0 ? t.expiredAgo(-certDays) : t.daysLeft(certDays);
      if (isExpiringSoon(certDays)) badges.push(html`<span class="badge tone-${expiryTone(certDays)}">${t.daysShort(certDays)}</span>`);
    } else if (certDays === null && expiryMonitor(m.type) && (i.status === "up" || i.status === "degraded")) {
      // QA batch 8: a certificate or domain monitor with no expiry yet says so (never "0 ms · 100%").
      meta = statusWords(this._lang).noReport;
    } else if (typeof m.ssl_days_left === "number" && isExpiringSoon(m.ssl_days_left))
      badges.push(html`<span class="badge tone-${expiryTone(m.ssl_days_left)}" title=${t.certificate}>SSL ${t.daysShort(m.ssl_days_left)}</span>`);
    if (certDays === null && typeof m.domain_days_left === "number" && isExpiringSoon(m.domain_days_left))
      badges.push(html`<span class="badge tone-${expiryTone(m.domain_days_left)}" title=${t.domain}>${t.domain} ${t.daysShort(m.domain_days_left)}</span>`);
    const inc = this._base ? itemIncidents(this._base, i) : null;
    if (inc)
      badges.push(
        html`<span class="badge tone-${inc.acked ? "work" : "error"}" title=${`${t.incidentOpen} · ${inc.acked ? t.incidentAcked : t.incidentNotAcked}${inc.title ? ` — ${inc.title}` : ""}`}>${icon(ICONS.incident)}<span class="visually-hidden">${t.incidentOpen}, ${inc.acked ? t.incidentAcked : t.incidentNotAcked}</span></span>`,
      );
    const hovered = this._hover === i.key;
    return html`<li class="go-wrap">
      <button class="mtile tone-${tone} ${att ? "att" : ""}" title=${i.name} @click=${() => this._detail(i)}
        @pointerenter=${(e: PointerEvent) => e.pointerType !== "touch" && this._hoverIn(i)} @pointerleave=${this._hoverOut}
        @focus=${() => focusFromTab() && this._hoverIn(i)} @blur=${this._hoverOut}>
        <span class="dot" aria-hidden="true"></span>
        <span class="mt-main">
          <span class="mt-name">${this._name(i.name, this._vis?.q)}<span class="visually-hidden">, ${t.status[i.status] ?? i.status}</span></span>
          <span class="mt-meta">${meta}</span>
        </span>
        <span class="mt-side">${badges}${icon(monitorTypeIcon(m.type), "icon ti")}</span>
        ${hovered && hasResponseTime(m) && i.status !== "paused"
          ? html`<watchfor-spark class="mt-spark" fluid .hass=${this._hass} .monitorId=${i.id} .entryId=${i.entryId} .width=${160} .height=${22} .label=${t.responseTime}></watchfor-spark>`
          : nothing}
      </button>
      ${this._goLink(i)}
    </li>`;
  }

  /** Resolved from here, but the monitor still reports the problem (and nothing is open in WatchFor). */
  private _stillReported(i: Item, hasIncident: boolean): boolean {
    if (hasIncident || i.kind !== "monitors" || !resolvedRecently(i.key, this._now)) return false;
    return i.status === "down" || i.status === "degraded";
  }

  /** The note: resolved here, the monitor still reports the problem (WatchFor opens a new incident if it continues). */
  /** 0.7.1: the home's Alerting page in WatchFor, for administrators only (null for anyone else). */
  private _alertingUrl(entryId: string): string | null {
    return this._hass?.user?.is_admin ? alertingUrl(this._base?.entries, entryId) : null;
  }

  private _resolvedNote(): TemplateResult {
    return html`<div class="still" role="note">${icon(ICONS.incident)}<span>${this._t.resolvedStill}</span></div>`;
  }

  /** "Open in WatchFor" next to a tile or row: shown on hover or keyboard focus (touch: in the details). */
  private _goLink(i: Item): TemplateResult | typeof nothing {
    const url = safeUrl(i.url);
    if (!url) return nothing;
    const t = this._t;
    return html`<a class="go icon-btn" href=${url} target="_blank" rel="noopener noreferrer" title=${t.openInWatchfor}
      aria-label=${t.openNamedInWatchfor(i.name)}>${icon(ICONS.open)}</a>`;
  }

  private _hoverIn(i: Item): void {
    if (this._hover === i.key) return;
    if (this._hoverTimer !== undefined) clearTimeout(this._hoverTimer);
    this._hoverTimer = setTimeout(() => {
      this._hoverTimer = undefined;
      this._hover = i.key;
    }, HOVER_MS);
  }

  /** The sparkline is a hover preview only: it goes on pointer-leave, blur, a filter change and when a dialog opens. */
  private _hoverOut = (): void => {
    if (this._hoverTimer !== undefined) clearTimeout(this._hoverTimer);
    this._hoverTimer = undefined;
    if (this._hover) this._hover = "";
  };

  /* ----- servers ----- */

  private _hosts(b: Base): TemplateResult {
    const t = this._t;
    const hosts = b.items.filter((i): i is Extract<Item, { kind: "hosts" }> => i.kind === "hosts");
    if (!hosts.length) return html``;
    const visible = hosts.filter((i) => this._visible(i)).sort((a, c) => SEVERITY_RANK[a.severity] - SEVERITY_RANK[c.severity] || a.name.localeCompare(c.name));
    if (!this._shown("hosts", visible.length)) return html``;
    // 0.7.1 QA: each bar is as wide as its label needs at its widest ("Datenträger 100 %", laid unseen under the
    // label), the same in every row: a fixed 64 px let German's "Datenträger 33 %" stick out of the row.
    const most = formatPercent(100, this._numLoc, this._lang);
    const widest = (k: string) => html`<span class="hb-g" aria-hidden="true">${k} <b>${most}</b></span>`;
    return html`<section class="panel">
      ${this._head(ICONS.server, t.kpiServers, html`<span class="ph-meta">${this._tiles ? "" : t.domHosts(visible.length, visible.filter((h) => h.status === "down").length)}</span>${this._chooseShown()}`, hostsTone(computeKpis(b).hosts), t.fromWatchfor)}
      ${visible.length
        ? html`<ul class="hlist">${visible.map((i) => {
            const seen = relativeTime(i.h.last_seen_at, this._now, t);
            // 0.7.1 (owner: columns straight): CPU, RAM and Disk keep their places in every row (a missing reading
            // leaves its place empty); a server with no readings at all shows none.
            const bars = (
              [
                ["cpu", t.cpu, i.h.cpu_pct],
                ["ram", t.ram, i.h.mem_pct],
                ["disk", t.disk, i.h.disk_pct],
              ] as const
            ).map(([key, k, v]) => ({ key, k, v: typeof v === "number" ? Math.min(100, Math.max(0, v)) : null }));
            return html`<li class="go-row"><button class="hrow tone-${severityTone(i.severity)}" @click=${() => this._detail(i)}>
              <span class="status-icon">${icon(i.severity === "ok" ? ICONS.server : severityIcon(i.severity, i.status))}</span>
              <span class="h-text"><span class="h-name">${this._name(i.name, this._vis?.q)}</span>
                <span class="h-sub">${i.severity === "ok" ? okMark() : nothing}${t.hostStatus[i.status] ?? i.status}${seen ? ` · ${t.lastSeen(seen)}` : ""}</span></span>
              ${bars.some((x) => x.v !== null)
                ? html`<span class="h-bars">${bars.map(({ key, k, v }) =>
                    // QA batch 8: as wide as its word and "100 %" need (German "Datenträger"), the same in every row.
                    v === null
                      ? html`<span class="hb none" data-k=${key} aria-hidden="true">${widest(k)}</span>`
                      : html`<span class="hb ${v >= 95 ? "err" : v >= RESOURCE_WARN_PCT ? "warn" : ""}" data-k=${key}>${widest(k)}<span class="hb-l">${k} <b>${formatPercent(v, this._numLoc, this._lang)}</b></span><span class="hb-t"><span style="width:${v}%"></span></span></span>`,
                  )}</span>`
                : nothing}
            </button>${this._goLink(i)}</li>`;
          })}</ul>`
        : nothing}
    </section>`;
  }

  /* ----- certificates & domains ----- */

  /** True on the full "Certificates & domains" view (no hero there, so no filter applies). */
  private get _certsFull(): boolean {
    return this._part === "certificates" && !this._config?.view_all_path;
  }

  /** Every known certificate and domain, soonest first; a search narrows it (the full view ignores the page filter). */
  private _certList<T extends Pick<Expiry, "monitorId" | "name" | "target">>(b: Base, list: readonly T[]): readonly T[] {
    const q = this._vis?.q;
    if (this._certsFull || !q || q.empty) return list;
    const keys = this._vis?.keys;
    const words = q.words;
    return list.filter((e) => {
      const item = e.monitorId ? b.items.find((i) => i.kind === "monitors" && i.id === e.monitorId) : undefined;
      if (item && keys?.has(item.key)) return true;
      const text = `${e.name} ${e.target ?? ""}`.toLowerCase();
      return words.length > 0 && words.every((w) => text.includes(w));
    });
  }

  private _certificates(b: Base): TemplateResult {
    const t = this._t;
    if (!this._certsFull && !panelInFilter("certificates", this._vs.filter)) return html``;
    const all = this._certList(b, b.expiries);
    // QA batch 8: a certificate or domain monitor with no expiry yet is listed ("No report yet"), after the dated ones
    // (the "expiring soon" filter shows only those).
    const waiting = this._vs.filter === "expiring" ? [] : this._certList(b, b.unreported);
    const searching = !this._certsFull && !!this._vis && !this._vis.q.empty;
    if (searching && !all.length && !waiting.length) return html``;
    const limit = this._vs.filter === "expiring" || this._certsFull ? 0 : (this._config?.limit ?? 0);
    const list = limit > 0 ? all.slice(0, limit) : all;
    const waitList = limit > 0 ? waiting.slice(0, Math.max(0, limit - list.length)) : waiting;
    const total = all.length + waiting.length;
    const path = this._config?.view_all_path;
    const add = safeUrl(b.orgUrl ? `${b.orgUrl}/monitors?create=ssl` : null);
    const sw = statusWords(this._lang);
    // QA batch 10: a certificate or domain monitor that is down leads ("1 down"), never under a check mark; one with
    // no expiry yet is said in grey ("no report yet: 1").
    const isDown = (id: string | null) => this._monitorDown(b, id);
    const head = certsHeader(all, waiting, isDown, b.expiryPending, t, sw, this._lang);
    const headTone = certsHeader(b.expiries, b.unreported, isDown, 0, t, sw, this._lang).down ? "error" : certsTone(b.expiries);
    return html`<section class="panel">
      ${this._head(ICONS.cert, t.certsTitle, nothing, headTone, t.fromWatchfor)}
      ${total
        ? html`<div class="c-summary tone-${head.tone}">${head.ok ? okMark() : nothing}${head.text}</div>
            <div class="ctable" role="table" aria-label=${t.certsTitle}>
              <div class="c-head" role="row">
                <span role="columnheader">${t.colName}</span><span role="columnheader">${t.colKind}</span>
                <span role="columnheader">${t.colExpiresOn}</span><span role="columnheader" class="num">${t.colDaysLeft}</span>
                <span role="columnheader" class="c-go"><span class="visually-hidden">${t.openInWatchfor}</span></span>
              </div>
              ${list.map((e) => this._certRow(e, b))}${waitList.map((e) => this._certRow(e, b))}
            </div>`
        : b.expiryPending
          ? html`<div class="empty small" role="status"><span class="status-icon">${icon(ICONS.cert)}</span><div>
              <div class="et">${t.readingExpiriesTitle}</div><div class="eb">${t.readingExpiriesBody(b.expiryPending)}</div>
            </div></div>`
          : html`<div class="empty small"><span class="status-icon">${icon(ICONS.cert)}</span><div>
            <div class="et">${t.noExpiriesTitle}</div><div class="eb">${t.noExpiriesBody}</div>
            ${add ? html`<a class="btn outline sm add" href=${add} target="_blank" rel="noopener noreferrer">${icon(ICONS.open)}${t.addMonitor}</a>` : nothing}
          </div></div>`}
      ${limit > 0 && total > limit && path
        ? html`<a class="btn outline sm more" href=${viewHref(path)} @click=${(ev: Event) => this._navigate(ev, viewHref(path))}>${t.viewAll} (${total})</a>`
        : nothing}
    </section>`;
  }

  /** A monitor of this dashboard that is down (a certificate or domain monitor's own status). */
  private _monitorDown(b: Base, id: string | null): boolean {
    if (!id) return false;
    const item = b.items.find((i) => i.kind === "monitors" && i.id === id);
    return item?.kind === "monitors" && item.status === "down";
  }

  private _certRow(e: Expiry | UnreportedExpiry, b: Base): TemplateResult {
    const t = this._t;
    // QA batch 8: no expiry yet says so in grey words (never "0 days" or an empty row); QA batch 10: unless the monitor
    // is down, which its row says in red (the header counts it "1 down").
    const dated = "days" in e ? e : null;
    const downNoData = !dated && this._monitorDown(b, e.monitorId);
    const tone = dated ? expiryTone(dated.days) : downNoData ? "error" : "neutral";
    const item = b.items.find((i) => i.kind === "monitors" && i.id === e.monitorId);
    // HTTP monitors report only the days left; the date is then derived (and marked so).
    const estimated = !!dated && !dated.expiresAt;
    const day = !dated ? null : dated.expiresAt ? dated.expiresAt.slice(0, 10) : new Date(Date.now() + dated.days * 86_400_000).toISOString().slice(0, 10);
    const date = day ? `${estimated ? "≈ " : ""}${longDate(day, this._lang)}` : "";
    const kind = e.kind === "domain" ? t.domain : t.certificate;
    const days = !dated ? (downNoData ? (t.status.down ?? statusWords(this._lang).noReport) : statusWords(this._lang).noReport) : dated.days <= 0 ? t.expiredAgo(-dated.days) : t.daysLeft(dated.days);
    // The row opens the detail dialog (the name is its keyboard target); the trailing icon opens
    // the monitor in WatchFor directly, in a new tab.
    const open = item ? () => this._detail(item) : null;
    const url = safeUrl(e.url ?? item?.url ?? null);
    const name = this._name(e.name, this._vis?.q);
    return html`<div class="crow ${open ? "clickable" : ""}" role="row" @click=${open ?? nothing}>
      <span role="cell" class="c-n"><span class="c-icon tone-${tone}">${icon(e.kind === "domain" ? ICONS.domain : ICONS.cert)}</span>
        <span class="c-text">${open
          ? html`<button class="c-name c-open" @click=${(ev: Event) => {
              ev.stopPropagation();
              open();
            }}>${name}</button>`
          : html`<span class="c-name">${name}</span>`}${prettyTarget(e.target) ? html`<span class="c-sub">${prettyTarget(e.target)}</span>` : nothing}<span class="c-mob" aria-hidden="true">${date ? `${kind} · ${date}` : kind}</span></span></span>
      <span role="cell" class="c-kind">${kind}</span>
      <span role="cell" class="c-date" title=${estimated ? t.dateEstimated : nothing}>${date}</span>
      <span role="cell" class="num"><span class="badge tone-${tone}">${days}</span></span>
      <span role="cell" class="c-go">${url
        ? html`<a class="icon-btn" href=${url} target="_blank" rel="noopener noreferrer" title=${t.openInWatchfor}
            aria-label=${t.openNamedInWatchfor(e.name)} @click=${(ev: Event) => ev.stopPropagation()}>${icon(ICONS.open)}</a>`
        : nothing}</span>
    </div>`;
  }

  private _navigate(ev: Event, path: string): void {
    ev.preventDefault();
    window.history.pushState({ from: window.location.pathname }, "", path);
    fire(window, "location-changed", { replace: false });
  }
}

/** "certificates" → the sibling view of the current dashboard ("/dashboard-watchfor/certificates"). */
function viewHref(path: string): string {
  if (path.startsWith("/")) return path;
  return window.location.pathname.replace(/\/[^/]*$/, `/${path}`);
}
