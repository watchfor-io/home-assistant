import { css } from "lit";

/* Dashboard v2 panels. HA's card language (surface, border, radius, type scale) with denser, calmer layouts. */
export const panelStyles = css`
  :host {
    height: 100%;
    container: wf-card / inline-size;
  }
  .row {
    display: grid;
    gap: 16px;
    align-items: start;
  }
  .row > .panel {
    height: auto;
  }
  @container (min-width: 900px) {
    .row.n2 {
      grid-template-columns: minmax(0, 3fr) minmax(0, 2fr);
    }
    /* Needs attention and Home health side by side: one height; the extra room goes below the
       lists (the tip and the footer sit at the bottom). Stacked, each keeps its own height. */
    .row.n2.eq {
      align-items: stretch;
    }
    .row.n2.eq > .panel {
      display: flex;
      flex-direction: column;
    }
    .row.n2.eq > .panel > .wgrid {
      flex: 1 0 auto;
      align-content: start;
    }
  }
  /* 0.7.1, wide screens: Home health gets the larger share. QA (P3-7): from a 1340 px card (1440 px with Home
     Assistant's sidebar hidden), not 1560, so its tiles have room for 4 columns there (8 tiles 4 + 4, "11 batteries ·
     see all" on one line) while Needs attention keeps over 540 px (its times beside its words). The card's own width:
     each panel is a container too. */
  @container wf-card (min-width: 1340px) {
    .row.n2.eq {
      grid-template-columns: minmax(0, 5fr) minmax(0, 7fr);
    }
  }
  /* From about 1600 px (1560, so a 1920 px screen gets it with or without a scrollbar) its tiles are each wide enough
     for a watch's name on one line (156 px would give 7 narrow columns at 2560 px, names in 3 lines). */
  @container wf-card (min-width: 1560px) {
    .row.n2.eq .wgrid:not(.one) {
      --wmin: 200px;
    }
    /* A tip's buttons sit right after its words, not at the far edge; a tip hugs what it says. QA batch 10 (owner:
       straight columns): a row's time ("since 10:12", "resolved 3 d ago") no longer follows its words: the times
       are one right-aligned column inside the 900 px cap (see "needs attention"). */
    .att-panel .xtip .xt {
      flex: 0 1 auto;
    }
    .att-panel .xtip:not(.z2m) {
      width: fit-content;
    }
  }
  /* 0.7.1: Needs attention keeps a readable line (about 900 px) however wide its panel is, so a row's time and buttons
     stay next to its words; the rest of the panel stays empty. Its list bleeds 8 px on each side, as before. */
  .att-panel > .att {
    max-width: calc(900px + 16px);
  }
  .att-panel .xsec,
  .att-panel .xtip {
    max-width: 900px;
  }

  /* all clear: coming up, recently, one tip */
  .xtra {
    flex: 1 0 auto;
    display: flex;
    flex-direction: column;
    gap: 14px;
    margin-top: 12px;
  }
  .xsec {
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    gap: 2px;
  }
  .xh {
    margin: 0 0 2px;
    font-size: var(--wf-fs-xs);
    font-weight: var(--wf-fw-medium);
    color: var(--wf-text2);
    letter-spacing: 0.02em;
  }
  .xlist {
    margin: 0 -8px;
  }
  .xrow {
    display: flex;
    align-items: center;
    gap: 10px;
    width: 100%;
    box-sizing: border-box;
    min-height: 36px;
    padding: 4px 8px;
    border: 0;
    border-radius: 8px;
    background: none;
    color: inherit;
    text-align: start;
    text-decoration: none;
    font-size: var(--wf-fs-m);
  }
  button.xrow,
  a.xrow {
    cursor: pointer;
  }
  button.xrow:hover,
  a.xrow:hover {
    background: var(--wf-hover);
  }
  .xrow:focus-visible {
    outline: 2px solid var(--primary-color, #03a9f4);
    outline-offset: -2px;
  }
  .xi {
    width: 28px;
    height: 28px;
    border-radius: 50%;
    display: grid;
    place-items: center;
    flex: none;
    color: var(--tone);
    background: color-mix(in srgb, var(--tone) 14%, transparent);
  }
  .xi .icon {
    width: 16px;
    height: 16px;
  }
  .xt {
    flex: 1;
    min-width: 0;
    overflow-wrap: anywhere;
  }
  .xs {
    font-size: var(--wf-fs-s);
    color: var(--wf-text2);
    white-space: nowrap;
  }
  .xrow .xo {
    width: 14px;
    height: 14px;
    color: var(--wf-text2);
  }
  /* QA batch 10 (owner: straight columns): the times in one column: a row without the link's arrow keeps its place. */
  .xlist:has(.xo) .xrow:not(:has(.xo))::after {
    content: "";
    width: 14px;
    flex: none;
  }
  .xtip {
    margin-top: auto;
    display: flex;
    align-items: center;
    gap: 10px;
    padding: 10px 8px 10px 10px;
    border-radius: 10px;
    background: color-mix(in srgb, var(--wf-work) 7%, transparent);
    border: 1px solid color-mix(in srgb, var(--wf-work) 20%, transparent);
  }
  .xtip .xt {
    display: grid;
    gap: 1px;
    white-space: normal;
  }
  .xtip .xh {
    margin: 0;
  }
  .xtt {
    font-size: var(--wf-fs-m);
  }
  .xa {
    display: flex;
    align-items: center;
    gap: 2px;
    flex: none;
  }
  @container (max-width: 460px) {
    .xtip {
      flex-wrap: wrap;
    }
    .xtip .xt {
      flex-basis: calc(100% - 48px);
    }
    .xtip .xa {
      margin-inline-start: 38px;
    }
  }
  .panel {
    height: 100%;
    box-sizing: border-box;
    padding: 16px;
    background: var(--ha-card-background, var(--card-background-color, #fff));
    border: var(--ha-card-border-width, 1px) solid var(--ha-card-border-color, var(--divider-color, #e0e0e0));
    border-radius: var(--ha-card-border-radius, 12px);
    box-shadow: var(--ha-card-box-shadow, none);
    color: var(--wf-text);
    container-type: inline-size;
  }
  ul {
    list-style: none;
    margin: 0;
    padding: 0;
  }
  button {
    font: inherit;
    color: inherit;
  }
  mark {
    background: color-mix(in srgb, var(--warning-color, #ffa600) 38%, transparent);
    color: inherit;
    border-radius: 3px;
    padding: 0 1px;
  }
  .btn.sm {
    min-height: 28px;
    padding: 0 12px;
  }
  /* 0.6.7: monitors and incidents for administrators only: one plain line where the tiles would be. */
  .hidden-note {
    display: flex;
    align-items: center;
    gap: 8px;
    margin-top: 10px;
    font-size: var(--wf-fs-s);
    color: var(--wf-text2);
  }
  .hidden-note .icon {
    width: 16px;
    height: 16px;
    flex: none;
  }
  /* 0.7: a limited connection's reason, under a panel's header (where acknowledge and resolve would be). */
  .ph + .access-note {
    margin: -2px 0 10px;
  }
  /* 0.7, one mode: what the home doesn't send (watches over the check limit, Homes not available yet). */
  .hh-note {
    display: flex;
    align-items: flex-start;
    gap: 10px;
    margin: 0 0 12px;
    padding: 10px 12px;
    border-radius: 12px;
    font-size: var(--wf-fs-s);
    color: var(--wf-text);
    background: color-mix(in srgb, var(--tone, var(--wf-text)) 10%, transparent);
  }
  .hh-note.tone-neutral {
    --tone: var(--wf-text);
    background: color-mix(in srgb, var(--wf-text) 6%, transparent);
  }
  .hh-note > .icon {
    flex: none;
    width: 18px;
    height: 18px;
    margin-top: 1px;
    color: color-mix(in srgb, var(--tone, var(--wf-text2)) 80%, var(--wf-text));
  }
  .hh-note.tone-neutral > .icon {
    color: var(--wf-text2);
  }
  .hh-text {
    display: grid;
    gap: 2px;
    flex: 1;
    min-width: 0;
  }
  .hh-title {
    font-weight: var(--wf-fw-medium);
    overflow-wrap: anywhere;
  }
  .hh-note.tone-neutral .hh-title {
    font-weight: normal;
  }
  .hh-sub {
    color: var(--wf-text2);
    overflow-wrap: anywhere;
  }
  .hh-note > .btn {
    flex: none;
    align-self: center;
  }
  /* 0.7.1: "Alerts off in WatchFor" under a Needs attention row: lined up with the row's words, as its other notes. */
  .att-row > .hh-note {
    margin: 0 8px 8px 56px;
  }
  /* 0.7: "+2 more" over the limit: a real button (Tab, Enter), its names in a tooltip on hover, focus or click. */
  .more-wrap {
    position: relative;
    display: inline-block;
  }
  .more-names {
    font: inherit;
    color: color-mix(in srgb, var(--wf-primary) 72%, var(--wf-text));
    background: none;
    border: 0;
    padding: 0;
    cursor: pointer;
    text-decoration: underline dotted;
    text-underline-offset: 2px;
    border-radius: 4px;
  }
  .more-names:focus-visible {
    outline: 2px solid var(--wf-primary);
    outline-offset: 2px;
  }
  .more-wrap .tip {
    display: none;
    position: absolute;
    z-index: 3;
    inset-inline-start: 0;
    bottom: calc(100% + 6px);
    width: max-content;
    max-width: min(260px, 70vw);
    padding: 6px 10px;
    border-radius: 8px;
    font-size: var(--wf-fs-s);
    line-height: 1.35;
    /* Inverted, so it stands out on the card in light and dark alike. */
    color: var(--card-background-color, #fff);
    background: var(--wf-text);
    box-shadow: 0 4px 14px rgb(0 0 0 / 28%);
    overflow-wrap: anywhere;
    transform: translateX(var(--tip-shift, 0px));
  }
  /* No room above (phone width: the note's title is right there): below the button. */
  .more-wrap .tip.below {
    bottom: auto;
    top: calc(100% + 6px);
  }
  .more-wrap:hover .tip,
  .more-names:focus-visible + .tip,
  .more-names[aria-expanded="true"] + .tip {
    display: block;
  }
  .empty .add-int {
    margin-top: 10px;
  }
  /* 0.6.5: the long-offline nudge: the name first, the question under it (calm, never an alert). */
  .xtip.lo .xh {
    font-size: var(--wf-fs-m);
    color: var(--wf-text);
  }
  .xtip.lo .xtt {
    font-size: var(--wf-fs-s);
    color: var(--wf-text2);
  }
  .more {
    margin-top: 12px;
  }

  /* panel header */
  /* One line when it fits; on a narrow panel (phone, or a long translation) the count and the button wrap below. */
  /* 0.7.1 (owner: one baseline): the title, its line and count on the title's baseline; the icon level with the
     title's first line. */
  .ph {
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    gap: 4px 10px;
    margin: 0 0 12px;
    --tone: var(--wf-text2);
  }
  .ph.tone-error {
    --tone: var(--wf-error);
  }
  /* 0.7.1: a section's header icon says its state, in the hero tiles' colours (amber was grey here before). */
  .ph.tone-warning {
    --tone: var(--wf-warn);
  }
  .ph.tone-success {
    --tone: var(--wf-ok);
  }
  .ph.tone-work {
    --tone: var(--wf-work);
  }
  .ph.tone-neutral {
    --tone: var(--wf-neutral);
  }
  .ph-src {
    margin-left: 8px;
    font-size: var(--wf-fs-xs);
    font-weight: 400;
    color: var(--wf-text2);
    white-space: nowrap;
  }
  .ph-icon {
    width: 28px;
    height: 28px;
    border-radius: 8px;
    display: grid;
    place-items: center;
    color: var(--tone);
    /* As a hero tile's icon (.k-icon). */
    background: color-mix(in srgb, var(--tone) 16%, transparent);
    flex: none;
    align-self: flex-start;
  }
  .ph-icon .icon {
    width: 18px;
    height: 18px;
  }
  .ph h2 {
    flex: 1 1 auto;
    min-width: 0;
    margin: 0;
    padding-block: max(0px, calc((28px - 1.3em) / 2));
    font-size: var(--wf-fs-l);
    font-weight: var(--wf-fw-medium);
    line-height: 1.3;
  }
  .ph-meta {
    min-width: 0;
    font-size: var(--wf-fs-s);
    color: var(--wf-text2);
  }
  /* 0.7.1 (owner: never a ragged wrap): the count, the line and the button are one group at the header's right; on a
     narrow panel the group wraps whole, as a row of its own (never one label alone under the title). */
  .ph-x {
    flex: 1 1 auto;
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    justify-content: flex-end;
    gap: 4px 10px;
    min-width: 0;
  }
  .count {
    min-width: 22px;
    height: 22px;
    padding: 0 7px;
    box-sizing: border-box;
    border-radius: 11px;
    display: inline-grid;
    place-items: center;
    font-size: var(--wf-fs-s);
    font-weight: 600;
    color: #fff;
    background: color-mix(in srgb, var(--tone) 85%, #000);
  }
  /* 0.7.5: the blue a little deeper, as the filled buttons, for its white figure (WCAG AA). */
  .count.tone-acked {
    background: color-mix(in srgb, var(--tone) 80%, #000);
  }

  /* empty + loading */
  .empty {
    display: flex;
    align-items: center;
    gap: 12px;
    padding: 6px 2px;
  }
  .empty.small .status-icon {
    width: 36px;
    height: 36px;
  }
  .et {
    font-size: var(--wf-fs-m);
    font-weight: var(--wf-fw-medium);
  }
  .eb {
    font-size: var(--wf-fs-s);
    color: var(--wf-text2);
    line-height: 1.4;
  }
  .skeleton {
    display: grid;
    gap: 12px;
  }
  .sk {
    height: 14px;
    border-radius: 7px;
    background: color-mix(in srgb, var(--wf-text) 9%, transparent);
  }

  /* ---------------- hero ---------------- */
  .hero {
    display: grid;
    gap: 16px;
    padding: 20px;
  }
  /* 0.7.4 (owner): the search, How it works and the gear (admins) in one row on one centre line, each 40 px high (the
     gear sat higher than the search before: it was pinned to the corner). A phone: the gear on the headline's row,
     the search and How it works under it, on a line of their own. */
  .hero-top {
    display: grid;
    grid-template-columns: minmax(0, 1fr) auto auto;
    grid-template-areas: "head tools gear";
    gap: 16px 12px;
    align-items: center;
  }
  .hero-top:not(:has(> .gear)) {
    grid-template-columns: minmax(0, 1fr) auto;
    grid-template-areas: "head tools";
  }
  .hero-top > .headline-block {
    grid-area: head;
  }
  .hero-tools {
    grid-area: tools;
    display: flex;
    align-items: center;
    justify-content: flex-end;
    gap: 12px;
    min-width: 0;
  }
  .hero-tools .search {
    flex: 0 1 auto;
    box-sizing: border-box;
    width: clamp(220px, 40cqi, 460px);
    min-width: 0;
    height: 40px;
    border-radius: 20px;
  }
  .gear {
    grid-area: gear;
    width: 40px;
    height: 40px;
  }
  .gear .icon {
    width: 20px;
    height: 20px;
  }
  .still {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px;
    margin: 0 8px 8px 56px;
    padding: 8px 12px;
    border-radius: 10px;
    font-size: var(--wf-fs-s);
    color: var(--wf-text);
    background: color-mix(in srgb, var(--wf-work) 10%, transparent);
  }
  .still .icon {
    width: 16px;
    height: 16px;
    color: color-mix(in srgb, var(--wf-work) 80%, var(--wf-text));
  }
  .still > span {
    flex: 1;
    min-width: 200px;
  }
  /* A long device or integration name ("Stop watching Zigbee Home Automation", longer still in other languages)
     wraps instead of sticking out on a phone. */
  .still .btn,
  .sg-actions .btn {
    max-width: 100%;
    white-space: normal;
    text-align: start;
  }
  .suggest {
    display: flex;
    gap: 12px;
    align-items: flex-start;
    margin: 0 0 12px;
    padding: 12px;
    border-radius: 12px;
    --tone: var(--wf-warning);
    background: color-mix(in srgb, var(--wf-warning) 10%, transparent);
    border: 1px solid color-mix(in srgb, var(--wf-warning) 40%, transparent);
  }
  .sg-text {
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    gap: 4px;
    min-width: 0;
  }
  .sg-title {
    font-weight: var(--wf-fw-medium);
    font-size: var(--wf-fs-m, 14px);
  }
  .sg-help {
    font-size: var(--wf-fs-s);
    color: var(--wf-text2);
  }
  .sg-actions {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    margin-top: 6px;
  }
  .dev-list > li.grp {
    display: block;
  }
  .dev-list .grp details > summary {
    display: flex;
    align-items: center;
    gap: 8px;
    cursor: pointer;
  }
  .dev-list .grp summary .dn {
    flex: 1;
    min-width: 0;
  }
  .dev-list .grp ul li {
    grid-template-columns: minmax(0, 1fr);
  }
  .dev-list .grp summary {
    list-style: none;
  }
  .dev-list .grp summary::-webkit-details-marker {
    display: none;
  }
  .dev-list .grp details[open] .chev {
    transform: rotate(180deg);
  }
  /* 0.7.4: where to look, a line of its own under a group of Matter devices offline together (in line with its
     name: the 18 px icon and the 8 px gap). */
  .dev-list .grp details > summary {
    flex-wrap: wrap;
    row-gap: 2px;
  }
  .dev-list .grp summary > .gnote {
    order: 1;
    flex-basis: 100%;
    padding-inline-start: 26px;
    color: var(--wf-text2);
    overflow-wrap: anywhere;
  }
  .dev-list .grp ul {
    margin: 4px 0 0 26px;
    padding: 0;
    list-style: none;
    display: grid;
    gap: 2px;
  }
  .pfoot {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 4px 8px;
    margin-top: 12px;
    padding-top: 10px;
    border-top: 1px solid var(--wf-divider);
    font-size: var(--wf-fs-s);
    color: var(--wf-text2);
  }
  .pfoot .spacer {
    flex: 1;
  }
  .pf-left {
    display: inline-flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 4px 8px;
    min-width: 0;
  }
  .pf-links {
    display: inline-flex;
    flex-wrap: wrap;
    justify-content: flex-end;
    align-items: center;
    gap: 4px;
    max-width: 100%;
    margin-inline-start: auto;
  }
  .pf-links > a {
    white-space: nowrap;
  }
  /* 0.6.4: "7 ignored or paused · Review", one group that wraps as a whole. */
  .pf-sil {
    display: inline-flex;
    align-items: center;
    gap: 4px 6px;
    min-width: 0;
    white-space: nowrap;
  }
  .pf-sil-n {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    color: var(--wf-text2);
  }
  .pf-sil-n ha-icon {
    --mdc-icon-size: 18px;
    color: var(--wf-text3, var(--wf-text2));
  }
  /* Narrow (a phone, a narrow column): each group on its own line, the links right. */
  @container (max-width: 520px) {
    .pf-sil {
      flex-basis: 100%;
    }
  }
  /* The Review dialog: Home Assistant's dialog look, light and dark. */
  dialog.sil-dlg {
    width: min(560px, calc(100vw - 32px));
    max-height: min(80vh, 720px);
    padding: 0;
    border: 0;
    border-radius: var(--ha-dialog-border-radius, 24px);
    background: var(--ha-dialog-surface-background, var(--card-background-color, #fff));
    color: var(--wf-text);
    box-shadow: 0 24px 64px rgba(0, 0, 0, 0.35);
    overflow: hidden;
  }
  dialog.sil-dlg::backdrop {
    background: rgba(0, 0, 0, 0.45);
  }
  .sil-dlg .sd {
    display: flex;
    flex-direction: column;
    max-height: min(80vh, 720px);
  }
  .sil-dlg .sd-head {
    display: flex;
    align-items: center;
    gap: 10px;
    padding: 20px 16px 12px 24px;
    border-bottom: 1px solid var(--wf-divider);
  }
  .sil-dlg .sd-head h2 {
    margin: 0;
    font-size: 20px;
    font-weight: var(--wf-fw-regular, 400);
    line-height: 1.3;
  }
  .sil-dlg .sd-head .ph-meta {
    color: var(--wf-text2);
  }
  .sil-dlg .sd-close {
    margin-inline-start: auto;
  }
  .sil-dlg .sd-body {
    overflow: auto;
    padding: 8px 24px 20px;
  }
  @media (max-width: 520px) {
    dialog.sil-dlg {
      width: 100vw;
      max-width: 100vw;
      max-height: 100vh;
      height: 100vh;
      border-radius: 0;
    }
    .sil-dlg .sd {
      max-height: 100vh;
    }
    .sil-dlg .sd-head {
      padding: 16px 8px 10px 16px;
    }
    .sil-dlg .sd-body {
      padding: 8px 16px 16px;
    }
  }
  .ph .choose {
    margin-left: 4px;
  }
  .headline-block {
    display: flex;
    align-items: center;
    gap: 14px;
    min-width: 0;
  }
  .status-icon.big {
    width: 48px;
    height: 48px;
  }
  .status-icon.big .icon {
    width: 28px;
    height: 28px;
  }
  .hl {
    min-width: 0;
  }
  .headline {
    font-size: 20px;
    font-weight: var(--wf-fw-medium);
    line-height: 1.25;
  }
  /* 0.7.5 (owner): "Needs attention" and the block's own badge. */
  .headline > .count {
    vertical-align: 0.12em;
  }
  .subline {
    margin-top: 2px;
    font-size: var(--wf-fs-m);
    color: var(--wf-text);
    opacity: 0.86;
    line-height: 1.35;
  }
  .meta {
    margin-top: 4px;
    font-size: var(--wf-fs-s);
    color: var(--wf-text2);
  }
  .search {
    position: relative;
    display: flex;
    align-items: center;
    gap: 8px;
    height: 44px;
    padding: 0 10px 0 14px;
    border-radius: 22px;
    border: 1px solid var(--wf-divider);
    background: color-mix(in srgb, var(--wf-text) 4%, transparent);
    transition: border-color 0.15s, box-shadow 0.15s;
  }
  .search.focused {
    border-color: var(--wf-primary);
    box-shadow: 0 0 0 3px color-mix(in srgb, var(--wf-primary) 22%, transparent);
  }
  .s-icon {
    width: 20px;
    height: 20px;
    color: var(--wf-text2);
  }
  .search input {
    flex: 1;
    min-width: 0;
    height: 100%;
    border: 0;
    outline: none;
    background: transparent;
    color: var(--wf-text);
    font: inherit;
    font-size: 15px;
  }
  .search input::placeholder {
    color: var(--wf-text2);
  }
  kbd {
    font: inherit;
    font-size: 11px;
    line-height: 18px;
    min-width: 18px;
    text-align: center;
    padding: 0 5px;
    border-radius: 5px;
    border: 1px solid var(--wf-divider);
    color: var(--wf-text2);
  }
  .search.focused kbd {
    display: none;
  }
  .search ul,
  .hint {
    position: absolute;
    top: 50px;
    left: 0;
    right: 0;
    z-index: 4;
    padding: 6px;
    border-radius: 14px;
    border: 1px solid var(--wf-divider);
    background: var(--ha-card-background, var(--card-background-color, #fff));
    box-shadow: 0 14px 40px rgba(0, 0, 0, 0.22);
  }
  .search ul {
    max-height: 380px;
    overflow: auto;
  }
  .hint {
    padding: 10px 14px;
    font-size: var(--wf-fs-s);
    color: var(--wf-text2);
  }
  .search li {
    display: flex;
    align-items: center;
    gap: 10px;
    padding: 8px 10px;
    border-radius: 10px;
    cursor: pointer;
  }
  .search li.act {
    background: color-mix(in srgb, var(--wf-primary) 12%, transparent);
  }
  .r-icon {
    width: 30px;
    height: 30px;
    border-radius: 50%;
    display: grid;
    place-items: center;
    flex: none;
    color: var(--tone);
    background: color-mix(in srgb, var(--tone) 15%, transparent);
  }
  .r-icon .icon {
    width: 17px;
    height: 17px;
  }
  .r-main {
    flex: 1;
    min-width: 0;
    display: grid;
  }
  .r-name {
    font-size: var(--wf-fs-m);
    font-weight: var(--wf-fw-medium);
    overflow-wrap: anywhere;
  }
  .r-sub {
    font-size: var(--wf-fs-s);
    color: var(--wf-text2);
    overflow-wrap: anywhere;
  }
  .r-kind {
    font-size: 11px;
    color: var(--wf-text2);
    white-space: nowrap;
  }
  .kpis {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(168px, 1fr));
    gap: 10px;
  }
  /* 0.7.1 (owner: rows whole, never one tile alone under a full row): columns by the number of tiles. */
  .kpis.n2 {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .kpis.n3 {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
  .kpis.n4 {
    grid-template-columns: repeat(4, minmax(0, 1fr));
  }
  .kpis.n5 {
    grid-template-columns: repeat(5, minmax(0, 1fr));
  }
  @container (max-width: 900px) {
    .kpis.n4 {
      grid-template-columns: repeat(2, minmax(0, 1fr));
    }
    .kpis.n5 {
      grid-template-columns: repeat(3, minmax(0, 1fr));
    }
  }
  .kpi {
    display: grid;
    /* Rows from the top: a tile without a line keeps its value level with the others (0.6.5). */
    align-content: start;
    gap: 3px;
    min-width: 0;
    padding: 12px 14px;
    border-radius: 12px;
    border: 1px solid var(--wf-divider);
    background: color-mix(in srgb, var(--tone) 6%, transparent);
    text-align: start;
    cursor: pointer;
    transition: background 0.15s, border-color 0.15s;
  }
  .kpi:hover {
    background: color-mix(in srgb, var(--tone) 12%, transparent);
  }
  .kpi.on {
    border-color: var(--tone);
    box-shadow: inset 0 0 0 1px var(--tone);
  }
  /* 0.7.1 (owner: same places): the icon level with the title's first line, also when the title takes two. */
  .k-top {
    display: flex;
    align-items: flex-start;
    gap: 8px;
    font-size: var(--wf-fs-s);
    color: var(--wf-text2);
    min-width: 0;
  }
  .k-icon {
    width: 22px;
    height: 22px;
    border-radius: 50%;
    display: grid;
    place-items: center;
    flex: none;
    color: var(--tone);
    background: color-mix(in srgb, var(--tone) 16%, transparent);
  }
  .k-icon .icon {
    width: 14px;
    height: 14px;
  }
  .k-title {
    margin-top: 2px;
    overflow-wrap: anywhere;
  }
  .k-value {
    font-size: 18px;
    font-weight: var(--wf-fw-medium);
    line-height: 1.25;
    font-variant-numeric: tabular-nums;
  }
  /* 0.7.3 (owner's colour restraint F): a tile's value stays in the text colour ("1 needs attention"); its colour is
     in the small icon, the tint and the border only. */
  /* 0.7: never cut off: "Device health: 123 offline · 41 low batteries" wraps as far as it needs. */
  .k-sub {
    font-size: var(--wf-fs-s);
    color: var(--wf-text2);
    line-height: 1.35;
    overflow-wrap: anywhere;
  }
  /* QA 0.7.1: a part of the line ("Device health") moves to the next line whole, never "Device / health"; one wider
     than the tile wraps inside itself (never cut). */
  .k-part {
    display: inline-block;
    max-width: 100%;
    /* 0.7.3 (QA, es): a part wider than the tile wraps in even lines ("comprobado / desde fuera ·"), never leaving
       its last word and the "·" on a line of their own ("comprobado desde / fuera ·"). */
    text-wrap: balance;
  }
  /* 0.7.1 (owner: straight): a row of tiles shares its rows (subgrid: title, value, line), so a title on two lines in
     one tile keeps every value and line of the row at the same height; the host's bars take the value and line rows. */
  @supports (grid-template-rows: subgrid) {
    .kpis > .kpi {
      grid-row: span 3;
      grid-template-rows: subgrid;
      align-content: normal;
      row-gap: 3px;
    }
    .kpis > .kpi > .k-top {
      grid-row: 1;
    }
    .kpis > .kpi > .k-value {
      grid-row: 2;
      align-self: start;
    }
    .kpis > .kpi > .k-sub {
      grid-row: 3;
      align-self: start;
    }
    .kpis > .host-tile > .hbars {
      grid-row: 2 / span 2;
      align-self: start;
    }
  }
  .active-filter {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px;
    font-size: var(--wf-fs-s);
    color: var(--wf-text2);
  }

  /* ---------------- needs attention ---------------- */
  .att {
    margin: 0 -8px;
  }
  .att-row + .att-row {
    border-top: 1px solid var(--wf-divider);
  }
  .att-main {
    display: flex;
    align-items: center;
    gap: 4px;
  }
  .att-hit {
    flex: 1;
    min-width: 0;
    display: flex;
    align-items: center;
    gap: 12px;
    padding: 10px 8px;
    border: 0;
    border-radius: 10px;
    background: none;
    text-align: start;
    cursor: pointer;
  }
  .att-hit:hover {
    background: var(--wf-hover);
  }
  .att-text {
    flex: 1;
    min-width: 0;
    display: grid;
  }
  .att-name {
    font-size: var(--wf-fs-m);
    font-weight: var(--wf-fw-medium);
    overflow-wrap: anywhere;
  }
  /* 0.7: never cut: the line wraps whole. */
  /* 0.7.1: a certificate monitor folded into its site's row: one line under it, its name a link to its dialog. */
  .att-fold {
    margin: 0 0 8px 56px;
    font-size: var(--wf-fs-s);
    color: var(--wf-text2);
    overflow-wrap: anywhere;
  }
  /* 0.7.1 (owner: nothing overlapping): the row gives the line its room (no negative margin over the row). */
  .att-row:has(> .att-fold) > .att-main > .att-hit {
    padding-bottom: 6px;
  }
  .att-fold .linkish {
    padding: 0;
    border: 0;
    background: none;
    font: inherit;
    color: color-mix(in srgb, var(--wf-primary) 72%, var(--wf-text));
    cursor: pointer;
    text-align: start;
  }
  .att-fold .linkish:hover {
    text-decoration: underline;
  }
  .att-fold .linkish:focus-visible {
    outline: 2px solid var(--primary-color);
    outline-offset: 2px;
    border-radius: 4px;
  }
  /* 0.7.2: a Zigbee coordinator away holds its verdicts: said muted under the row's summary. */
  .att-held {
    font-size: var(--wf-fs-s);
    color: var(--wf-text2);
    overflow-wrap: anywhere;
  }
  .att-sum {
    font-size: var(--wf-fs-s);
    color: color-mix(in srgb, var(--tone) 55%, var(--wf-text));
    overflow-wrap: anywhere;
  }
  /* 0.7.1 QA batch 9: held after a restart: grey "Checking after restart · 0 of 5 devices back" (not judged yet). */
  .att-sum.pend {
    color: var(--wf-text2);
  }
  .since {
    font-size: var(--wf-fs-s);
    color: var(--wf-text2);
    white-space: nowrap;
  }
  .chev {
    width: 18px;
    height: 18px;
    color: var(--wf-text2);
  }
  .att-actions {
    display: flex;
    align-items: center;
    gap: 2px;
    flex: none;
  }
  /* 0.7.1 QA batch 10 (owner: straight columns): one set of columns for the rows that can show a time: icon, words,
     time, the fold's arrow, the buttons (subgrid). Every time ends at the same x inside the 900 px cap, whatever
     follows it on its row (an arrow or not, buttons beside or under). Where the time goes under the words (a panel
     up to 540 px), and in a browser without subgrid, each row keeps its own line. Rows that never show a time (the
     home waiting for a slot, "can't check") keep their own line too, so their wider buttons don't move the column. */
  @supports (grid-template-columns: subgrid) {
    @container (min-width: 541px) {
      .att {
        display: grid;
        grid-template-columns: auto minmax(0, 1fr) auto auto auto;
        column-gap: 12px;
      }
      .att > li {
        grid-column: 1 / -1;
        min-width: 0;
      }
      .att > .att-row:not(.slot-row):not(.cant-row) {
        display: grid;
        grid-template-columns: subgrid;
      }
      .att > .att-row:not(.slot-row):not(.cant-row) > * {
        grid-column: 1 / -1;
        min-width: 0;
      }
      .att > .att-row:not(.slot-row):not(.cant-row) > .att-main {
        display: grid;
        grid-template-columns: subgrid;
        column-gap: 12px;
        align-items: center;
      }
      .att > .att-row:not(.slot-row):not(.cant-row) .att-hit {
        grid-column: 1 / 5;
        display: grid;
        grid-template-columns: subgrid;
      }
      .att > .att-row:not(.slot-row):not(.cant-row) .att-hit > .status-icon {
        grid-column: 1;
      }
      .att > .att-row:not(.slot-row):not(.cant-row) .att-hit > .att-text {
        grid-column: 2;
      }
      .att > .att-row:not(.slot-row):not(.cant-row) .att-hit > .since {
        grid-column: 3;
        justify-self: end;
      }
      .att > .att-row:not(.slot-row):not(.cant-row) .att-hit > .chev {
        grid-column: 4;
      }
      /* The buttons 4 px after the row's hit area, as before (the column gap is the words' 12 px). */
      .att > .att-row:not(.slot-row):not(.cant-row) .att-actions {
        grid-column: 5;
        justify-content: flex-end;
        margin-inline-start: -8px;
      }
    }
    /* An incident's chip and buttons on a line of their own under the words (see "narrow"): its hit spans the row,
       its time stays in the column. */
    @container (min-width: 541px) and (max-width: 960px) {
      .att > .att-row.heavy > .att-main > .att-hit {
        grid-column: 1 / -1;
      }
      .att > .att-row.heavy > .att-main > .att-actions {
        grid-column: 1 / -1;
        grid-row: 2;
        justify-content: flex-start;
        margin-inline-start: 0;
      }
    }
  }
  /* 0.5.0: Ignored & paused. */
  .sil-group {
    margin-top: 10px;
  }
  .sil-group .xh {
    margin: 0 0 4px;
  }
  .sil-list {
    list-style: none;
    margin: 0;
    padding: 0;
    display: grid;
    gap: 2px;
  }
  .sil-row {
    display: flex;
    align-items: center;
    gap: 10px;
    padding: 6px 8px;
    border-radius: 10px;
  }
  .sil-row.stale {
    background: color-mix(in srgb, var(--wf-warn) 8%, transparent);
  }
  .sil-text {
    flex: 1;
    min-width: 0;
    display: grid;
    gap: 1px;
  }
  .sil-name {
    font-weight: var(--wf-fw-medium);
    overflow-wrap: anywhere;
  }
  .sil-side {
    color: var(--secondary-text-color);
    font-size: var(--wf-fs-s);
  }
  .sil-stale {
    color: color-mix(in srgb, var(--wf-warn) 50%, var(--wf-text));
    font-size: var(--wf-fs-s);
  }
  .xtip.sil-rem {
    margin: 8px 0 0;
    background: color-mix(in srgb, var(--wf-text) 4%, transparent);
    border-color: color-mix(in srgb, var(--wf-text) 12%, transparent);
  }
  /* 0.5.0: a watch's gone sensors and their fixes, under its attention row. */
  .dev-gone {
    margin: 0 8px 10px 56px;
  }
  @media (max-width: 520px) {
    .dev-gone {
      margin-inline-start: 12px;
    }
  }
  /* The Zigbee2MQTT tip sits under the problems too, not only when all is clear. */
  .xtip.z2m {
    margin: 8px 0 0;
    flex-wrap: wrap;
  }
  .xtip.z2m .xt {
    flex: 1 1 calc(100% - 44px);
  }
  .xtip.z2m .xa {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    margin-inline-start: 34px;
  }
  .dev-list {
    margin: 0 8px 10px 56px;
    padding: 4px 12px;
    border-radius: 10px;
    background: color-mix(in srgb, var(--wf-text) 4%, transparent);
    max-height: 300px;
    overflow: auto;
  }
  .dev-list li {
    display: grid;
    grid-template-columns: 18px minmax(0, 1fr) auto auto;
    align-items: center;
    gap: 10px;
    padding: 6px 0;
    font-size: var(--wf-fs-s);
  }
  /* "Ignore": on a desktop it shows on row hover or keyboard focus; on touch it is always there. */
  @media (hover: hover) {
    .dev-list li watchfor-ignore {
      opacity: 0;
      transition: opacity 0.12s;
    }
    .dev-list li:hover watchfor-ignore,
    .dev-list li:focus-within watchfor-ignore,
    .dev-list li watchfor-ignore[open] {
      opacity: 1;
    }
  }
  /* Just ignored: the line says so, with Undo, then slides away. */
  .dev-list li.ghost {
    grid-template-columns: 18px minmax(0, 1fr) auto;
    color: var(--wf-text);
    animation: wf-ghost-in 0.18s ease-out;
    max-height: 80px;
    overflow: hidden;
    transition:
      max-height 0.3s ease,
      opacity 0.3s ease,
      padding 0.3s ease;
  }
  .dev-list li.ghost .icon {
    color: var(--wf-ok);
  }
  .dev-list li.ghost.leaving {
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
    .dev-list li.ghost {
      animation: none;
      transition: none;
    }
  }
  .dev-list li + li {
    border-top: 1px solid var(--wf-divider);
  }
  /* 0.7.2: an error spike or a stopped app: its state and what to do under its name, never cut. */
  .dev-list li.said .dsub {
    display: block;
    color: var(--wf-text2);
    overflow-wrap: anywhere;
  }
  /* 0.6.5: a failing integration lays out its own row. */
  .dev-list li.ent {
    display: block;
    padding: 8px 0;
  }
  .dev-list .icon {
    width: 16px;
    height: 16px;
    color: var(--wf-text2);
  }
  .dn {
    overflow-wrap: anywhere;
  }
  .ds {
    color: var(--wf-text2);
    white-space: nowrap;
  }
  .link {
    background: none;
    border: 0;
    padding: 0;
    text-align: start;
    color: color-mix(in srgb, var(--wf-primary) 72%, var(--wf-text));
    cursor: pointer;
    overflow-wrap: anywhere;
  }
  .link:hover {
    text-decoration: underline;
  }
  .more-note {
    display: block !important;
    color: var(--wf-text2);
  }

  /* ---------------- home health ---------------- */
  /* Columns of at least --wmin; tidy-grid.ts then balances the rows and keeps "see all" whole. */
  .wgrid {
    --wmin: 156px;
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(var(--wmin), 1fr));
    gap: 8px;
  }
  /* QA: icon and words side by side; an incident's chip on its own line across the whole tile (under the icon too),
     so "Not acknowledged" or "Niepotwierdzony" has room and never breaks inside a word. */
  .wtile {
    width: 100%;
    height: 100%;
    min-height: 60px;
    display: grid;
    grid-template-columns: auto minmax(0, 1fr);
    align-items: center;
    align-content: center;
    column-gap: 10px;
    row-gap: 6px;
    padding: 10px;
    border-radius: 12px;
    border: 1px solid var(--wf-divider);
    background: transparent;
    text-align: start;
    cursor: pointer;
    box-sizing: border-box;
  }
  .wtile:hover {
    background: var(--wf-hover);
  }
  /* 0.7.1: Device health's tile with "42 batteries · see all" under it: one tile, two buttons (never nested). */
  .wcell.has-link {
    display: flex;
    flex-direction: column;
  }
  .wcell.has-link .wtile {
    flex: 1;
    height: auto;
    border-bottom-left-radius: 0;
    border-bottom-right-radius: 0;
  }
  .wlink {
    padding: 6px 10px 8px 54px;
    border: 1px solid var(--wf-divider);
    border-top: 0;
    border-radius: 0 0 12px 12px;
    background: transparent;
    color: color-mix(in srgb, var(--wf-primary) 72%, var(--wf-text));
    font: inherit;
    font-size: var(--wf-fs-s);
    text-align: start;
    cursor: pointer;
    overflow-wrap: break-word;
  }
  .wlink.tone-error,
  .wlink.tone-warning {
    background: color-mix(in srgb, var(--tone) 8%, transparent);
    border-color: color-mix(in srgb, var(--tone) 45%, transparent);
  }
  .wlink:hover,
  .wlink:hover .part {
    text-decoration: underline;
  }
  /* Each part whole: the line breaks between "2 batteries ·" and "see all" (a part wider than the line still wraps). */
  .wlink .part {
    display: inline-block;
  }
  .wlink:focus-visible {
    outline: 2px solid var(--primary-color);
    outline-offset: -2px;
  }
  .wtile.tone-error,
  .wtile.tone-warning {
    background: color-mix(in srgb, var(--tone) 8%, transparent);
    border-color: color-mix(in srgb, var(--tone) 45%, transparent);
  }
  .wtile .status-icon {
    width: 34px;
    height: 34px;
  }
  .wt {
    min-width: 0;
    display: grid;
  }
  /* 0.7: a watch's name wraps whole, never cut ("Haushaltsgerät meldet ein Problem", translated names are longer). */
  .wn {
    font-size: var(--wf-fs-s);
    font-weight: var(--wf-fw-medium);
    line-height: 1.3;
    overflow-wrap: break-word;
    min-width: 0;
  }
  /* 0.7: never cut off ("23 devices offline · 3 l…"): the tile's short form, wrapped as far as it needs. */
  .ws {
    font-size: var(--wf-fs-s);
    color: var(--wf-text2);
    white-space: normal;
    overflow-wrap: anywhere;
  }
  /* 0.6.5: why there is no verdict yet ends in when: wrapped rather than losing the time. */
  .ws.pend {
    white-space: normal;
  }
  /* 0.7.1: "· Alerts off in WatchFor" after a problem: muted, never the problem's colour. */
  .ws .woff {
    color: var(--wf-text2);
  }
  .wtile.tone-error .ws {
    color: color-mix(in srgb, var(--tone) 55%, var(--wf-text));
  }
  /* 0.7: phone width, where a long line (German) makes one tile of a row much taller: every tile's icon and words
     start at the top, so the row reads as one line of tiles, not two centred at different heights. */
  @container (max-width: 520px) {
    .wtile {
      align-items: start;
      align-content: start;
    }
  }
  /* 0.7.1, straight and tidy: tiles in a row line up. Each tile starts at the top; a row of tiles shares its rows
     (subgrid: name, line, chip, "see all"), so every icon, name, line and chip sits at the same height as its
     neighbours', and every tile of a row is as tall. Without subgrid (an old browser): top-aligned. */
  .wtile {
    align-items: start;
    align-content: start;
  }
  @supports (grid-template-rows: subgrid) {
    /* The grid's 8 px between rows of tiles; none inside a tile (its own gap). */
    .wgrid > li,
    .wgrid > li.wcell.has-link {
      display: grid;
      grid-row: span 4;
      grid-template-rows: subgrid;
      row-gap: 0;
    }
    .wgrid > li > .wtile {
      grid-row: 1 / -1;
      grid-template-rows: subgrid;
      row-gap: 0;
      height: auto;
      min-height: 0;
    }
    .wgrid > li.wcell.has-link > .wtile {
      grid-row: 1 / 4;
    }
    .wgrid > li > .wlink {
      grid-row: 4;
    }
    .wtile > .wt {
      display: contents;
    }
    .wtile > .status-icon {
      grid-column: 1;
      grid-row: 1 / span 2;
    }
    .wtile .wn {
      grid-column: 2;
      grid-row: 1;
      align-self: start;
    }
    .wtile .ws {
      grid-column: 2;
      grid-row: 2;
      align-self: start;
    }
    .wtile > .wi {
      grid-row: 3;
      margin-top: 6px;
    }
  }

  /* ---------------- monitors ---------------- */
  .pins {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
    gap: 12px;
    margin-bottom: 18px;
  }
  .group + .group {
    margin-top: 18px;
  }
  .gh {
    display: flex;
    align-items: center;
    gap: 8px;
    margin: 0 0 8px;
    font-size: var(--wf-fs-s);
    font-weight: var(--wf-fw-medium);
    color: var(--wf-text2);
  }
  .gh .icon {
    width: 16px;
    height: 16px;
  }
  .gc {
    font-weight: 400;
  }
  .gs {
    margin-left: auto;
    font-weight: 400;
    color: color-mix(in srgb, var(--tone) 55%, var(--wf-text));
  }
  .gs.tone-success {
    color: var(--wf-text2);
  }
  .mgrid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(208px, 1fr));
    gap: 8px;
  }
  /* 0.7.1: every tile of a row as tall as the row; with subgrid its name and line at the same heights too. */
  .mgrid > li > .mtile {
    height: 100%;
  }
  @supports (grid-template-rows: subgrid) {
    .mgrid > li {
      display: grid;
      grid-row: span 2;
      grid-template-rows: subgrid;
      row-gap: 0;
    }
    .mgrid > li > .mtile {
      display: grid;
      grid-row: 1 / -1;
      grid-template-columns: auto minmax(0, 1fr) auto;
      grid-template-rows: subgrid;
      align-items: start;
      row-gap: 0;
      height: auto;
      min-height: 0;
    }
    .mgrid > li > .mtile > .mt-main {
      display: contents;
    }
    .mgrid > li > .mtile > .dot,
    .mgrid > li > .mtile > .mt-side {
      grid-row: 1 / -1;
      align-self: center;
    }
    .mgrid > li > .mtile .mt-name {
      grid-column: 2;
      grid-row: 1;
      position: relative;
      z-index: 1;
    }
    .mgrid > li > .mtile .mt-meta {
      grid-column: 2;
      grid-row: 2;
      position: relative;
      z-index: 1;
    }
    .mgrid > li > .mtile > .mt-side {
      grid-column: 3;
    }
    .mgrid > li > .mtile > .mt-spark {
      grid-row: 1 / -1;
      grid-column: 1 / -1;
    }
  }
  .mtile {
    position: relative;
    overflow: hidden;
    width: 100%;
    min-height: 56px;
    display: flex;
    align-items: center;
    gap: 10px;
    padding: 9px 10px 9px 12px;
    box-sizing: border-box;
    border-radius: 10px;
    border: 1px solid var(--wf-divider);
    background: transparent;
    text-align: start;
    cursor: pointer;
    transition: background 0.15s, border-color 0.15s;
  }
  .mtile:hover {
    background: var(--wf-hover);
    border-color: color-mix(in srgb, var(--wf-text) 22%, transparent);
  }
  .mtile.att {
    background: color-mix(in srgb, var(--tone) 8%, transparent);
    border-color: color-mix(in srgb, var(--tone) 45%, transparent);
  }
  .dot {
    width: 8px;
    height: 8px;
    border-radius: 50%;
    flex: none;
    background: var(--tone);
    box-shadow: 0 0 0 3px color-mix(in srgb, var(--tone) 22%, transparent);
  }
  .mt-main {
    flex: 1;
    min-width: 0;
    display: grid;
    position: relative;
    z-index: 1;
  }
  /* 0.7 QA: a monitor's name and line wrap whole, never "Test Home · Home Assist…". */
  .mt-name {
    font-size: var(--wf-fs-s);
    font-weight: var(--wf-fw-medium);
    line-height: 1.35;
    overflow-wrap: anywhere;
  }
  .mt-meta {
    font-size: var(--wf-fs-s);
    color: var(--wf-text2);
    font-variant-numeric: tabular-nums;
    overflow-wrap: anywhere;
  }
  .mtile.att .mt-meta {
    color: color-mix(in srgb, var(--tone) 55%, var(--wf-text));
  }
  .mt-side {
    display: flex;
    align-items: center;
    gap: 4px;
    flex: none;
    position: relative;
    z-index: 1;
  }
  .ti {
    width: 16px;
    height: 16px;
    color: var(--wf-text2);
    opacity: 0.75;
  }
  .badge {
    display: inline-flex;
    align-items: center;
    gap: 3px;
    padding: 1px 6px;
    border-radius: 6px;
    font-size: 11px;
    font-weight: 600;
    line-height: 16px;
    white-space: nowrap;
    color: color-mix(in srgb, var(--tone) 48%, var(--wf-text));
    background: color-mix(in srgb, var(--tone) 15%, transparent);
  }
  .badge .icon {
    width: 12px;
    height: 12px;
  }
  .mt-spark {
    position: absolute;
    left: 0;
    right: 0;
    bottom: 0;
    height: 22px;
    opacity: 0.5;
    pointer-events: none;
    --spark-color: var(--wf-primary);
  }

  /* ---------------- servers ---------------- */
  .hlist,
  .certs {
    margin: 0 -8px;
  }
  .hrow,
  .crow {
    width: 100%;
    display: flex;
    align-items: center;
    gap: 12px;
    padding: 10px 8px;
    border: 0;
    border-radius: 10px;
    background: none;
    text-align: start;
    box-sizing: border-box;
  }
  button.hrow,
  button.crow {
    cursor: pointer;
  }
  button.hrow:hover,
  button.crow:hover,
  .crow.clickable:hover {
    background: var(--wf-hover);
  }
  .crow.clickable {
    cursor: pointer;
  }
  .c-open {
    padding: 0;
    border: 0;
    background: none;
    color: inherit;
    font: inherit;
    text-align: start;
    cursor: pointer;
    border-radius: 4px;
  }
  .c-go {
    display: flex;
    justify-content: flex-end;
  }
  /* "Open in WatchFor" on tiles and server rows: on hover or keyboard focus only. */
  .go-wrap {
    position: relative;
  }
  /* In the type icon's place (it steps aside while the link shows). */
  .go-wrap > .go {
    position: absolute;
    top: 50%;
    right: 6px;
    width: 28px;
    height: 28px;
    transform: translateY(-50%);
    background: var(--card-background-color, var(--wf-surface, #fff));
  }
  .go-wrap:hover .ti,
  .go-wrap:has(.go:focus-visible) .ti {
    visibility: hidden;
  }
  .go-row {
    display: flex;
    align-items: center;
    gap: 4px;
  }
  .go-row > .hrow {
    flex: 1;
    min-width: 0;
  }
  .go {
    opacity: 0;
    transition: opacity 0.12s;
  }
  .go-wrap:hover > .go,
  .go-row:hover > .go,
  .go:focus-visible {
    opacity: 1;
  }
  @media (hover: none) {
    .go {
      display: none;
    }
  }
  @media (prefers-reduced-motion: reduce) {
    .go {
      transition: none;
    }
  }
  .h-text,
  .c-text {
    flex: 1;
    min-width: 0;
    display: grid;
  }
  /* 0.7 QA: a server's or a certificate's name and line wrap whole, never cut. */
  .h-name,
  .c-name {
    font-size: var(--wf-fs-m);
    font-weight: var(--wf-fw-medium);
    overflow-wrap: anywhere;
  }
  .h-sub,
  .c-sub {
    font-size: var(--wf-fs-s);
    color: var(--wf-text2);
    overflow-wrap: anywhere;
  }
  .h-bars {
    display: flex;
    gap: 10px;
    flex: none;
  }
  /* 0.7.1 QA: at least 64 px, wider when the language's label needs it (its widest, "Datenträger 100 %", is laid unseen
     under the label: the same width in every row, so CPU, RAM and Disk keep their columns). */
  .hb {
    min-width: 64px;
    display: grid;
    gap: 3px;
    font-size: 11px;
    color: var(--wf-text2);
  }
  /* 0.7.1 (owner: text left, numbers right): "CPU" at the bar's start, "42 %" at its end. */
  .hb-l,
  .hb-g {
    grid-area: 1 / 1;
    display: flex;
    justify-content: space-between;
    gap: 4px;
    white-space: nowrap;
  }
  .hb-g {
    visibility: hidden;
  }
  .hb-t {
    grid-area: 2 / 1;
  }
  .hb b {
    color: var(--wf-text);
    font-weight: 500;
  }
  .hb.none {
    visibility: hidden;
  }
  .hb-t {
    height: 4px;
    border-radius: 2px;
    overflow: hidden;
    background: color-mix(in srgb, var(--wf-text) 12%, transparent);
  }
  .hb-t span {
    display: block;
    height: 100%;
    border-radius: 2px;
    background: var(--wf-ok);
  }
  .hb.warn .hb-t span {
    background: var(--wf-warn);
  }
  .hb.err .hb-t span {
    background: var(--wf-error);
  }

  /* ---------------- certificates ---------------- */
  .c-icon {
    width: 34px;
    height: 34px;
    border-radius: 50%;
    display: grid;
    place-items: center;
    flex: none;
    color: var(--tone);
    background: color-mix(in srgb, var(--tone) 15%, transparent);
  }
  .c-icon .icon {
    width: 18px;
    height: 18px;
  }
  .c-date {
    font-size: var(--wf-fs-s);
    color: var(--wf-text2);
    white-space: nowrap;
  }


  /* ---------------- status pulse (WatchFor's sonar) ----------------
     One element: the dot itself; ::before and ::after are the rings. Only transform and opacity animate.
     ping = two staggered rings while something is firing; beat = one slow ring when calm. */
  .pulse {
    --p: var(--wf-neutral);
    position: relative;
    flex: none;
    width: 14px;
    height: 14px;
    margin: 17px;
    border-radius: 50%;
    background: var(--p);
  }
  .pulse.sm {
    width: 8px;
    height: 8px;
    margin: 0 0 0 auto;
  }
  .status-icon > .pulse.sm {
    margin: 0;
    width: 10px;
    height: 10px;
  }
  .pulse.s-problem { --p: #ef4444; }
  .pulse.s-warning { --p: #fbbf24; }
  /* 0.7.5 (owner): all acknowledged: the badge's blue, WatchFor's primary. */
  .pulse.s-acked { --p: var(--wf-primary); }
  .pulse.s-ok { --p: #10b981; }
  .pulse.s-none { --p: color-mix(in srgb, var(--wf-text2) 55%, transparent); }
  .pulse::before,
  .pulse::after {
    content: "";
    position: absolute;
    inset: 0;
    border-radius: 50%;
    border: 1.5px solid var(--p);
    opacity: 0;
    will-change: transform, opacity;
  }
  .pulse.ping::before,
  .pulse.ping::after {
    animation: wf-sonar 1.6s ease-out infinite;
  }
  .pulse.ping::after {
    animation-delay: 0.8s;
  }
  .pulse.beat::before {
    animation: wf-sonar 2.4s ease-out infinite;
  }
  .pulse.s-none::before,
  .pulse.s-none::after,
  .pulse.beat::after {
    animation: none;
  }
  .pulse.still::before,
  .pulse.still::after {
    animation-play-state: paused;
  }
  @keyframes wf-sonar {
    0% {
      opacity: 0.6;
      transform: scale(1);
    }
    80%,
    100% {
      opacity: 0;
      transform: scale(3);
    }
  }
  @media (prefers-reduced-motion: reduce) {
    .pulse::before,
    .pulse::after {
      animation: none !important;
      display: none;
    }
  }

  /* ---------------- open incidents ---------------- */
  .incs {
    list-style: none;
    margin: 0;
    padding: 0;
    display: grid;
    gap: 8px;
  }
  /* Wider than that, a translation still longer than these: the buttons wrap under the text as one group (at the
     right), never squeezing it below 260 px. */
  .inc-row {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 12px;
    padding: 10px 12px;
    border-radius: 12px;
    border: 1px solid color-mix(in srgb, var(--tone) 40%, transparent);
    background: color-mix(in srgb, var(--tone) 7%, transparent);
  }
  .inc-row .status-icon {
    width: 34px;
    height: 34px;
  }
  .inc-text {
    /* Never under its icon on a very narrow phone. */
    flex: 1 1 min(260px, calc(100% - 46px));
    min-width: 0;
    display: grid;
    gap: 1px;
  }
  .inc-title {
    font-size: var(--wf-fs-m);
    font-weight: var(--wf-fw-medium);
  }
  .inc-src,
  .inc-why,
  .inc-hold {
    font-size: var(--wf-fs-s);
    color: var(--wf-text2);
  }
  .inc-why {
    color: color-mix(in srgb, var(--tone) 55%, var(--wf-text));
  }
  .inc-side {
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    justify-content: flex-end;
    gap: 8px;
    margin-left: auto;
  }
  /* 0.7.1 QA batch 10 (owner: straight columns): beside the words (a panel over 960 px), every incident's time, chip
     and buttons in one set of columns (subgrid): an acknowledged one (a shorter chip, no Acknowledge) no longer moves
     its time. The widest group (English, not acknowledged: about 550 px) still leaves the words 260 px at 961 px.
     Under the words (960 px and less) and without subgrid, as before. */
  @supports (grid-template-columns: subgrid) {
    @container (min-width: 961px) {
      .incs {
        grid-template-columns: auto minmax(0, 1fr) repeat(6, auto);
        column-gap: 8px;
      }
      .incs > .inc-row {
        display: grid;
        grid-template-columns: subgrid;
        grid-column: 1 / -1;
        column-gap: 8px;
      }
      .incs > .inc-row > .status-icon {
        grid-column: 1;
      }
      /* 12 px from the icon and from the time, as before (the columns' gap is the buttons' 8 px). */
      .incs > .inc-row > .inc-text {
        grid-column: 2;
        margin-inline: 4px;
      }
      .incs > .inc-row > .inc-side {
        grid-column: 3 / -1;
        display: grid;
        grid-template-columns: subgrid;
        margin-left: 0;
      }
      .incs > .inc-row > .inc-side > .since {
        grid-column: 1;
        justify-self: end;
      }
      .incs > .inc-row > .inc-side > .chip {
        grid-column: 2;
        justify-self: start;
      }
      .incs > .inc-row > .inc-side > button.btn:not(.text) {
        grid-column: 3;
      }
      .incs > .inc-row > .inc-side > button.btn.text {
        grid-column: 4;
      }
      .incs > .inc-row > .inc-side > .icon-btn {
        grid-column: 5;
      }
      .incs > .inc-row > .inc-side > .go-wf {
        grid-column: 6;
      }
    }
  }
  .chip.inc .inc-state {
    font-weight: 400;
  }
  /* QA: an incident's chip wraps whole ("Incident open · Not acknowledged"), never "Acknowledg…". */
  .chip.inc {
    max-width: 100%;
    min-width: 0;
    white-space: normal;
    border-radius: 10px;
  }
  /* A word breaks only when nothing else fits ("anywhere" let the chip shrink and split "Acknowledge|d"). */
  .chip.inc .ct {
    min-width: 0;
    overflow-wrap: break-word;
  }
  .chip.inc .icon {
    flex: none;
  }
  /* 0.7.3 (owner): a Needs attention row's incident chip is a button: it shows the incident in Open incidents. */
  button.chip.go-inc {
    border: 0;
    font-family: inherit;
    text-align: start;
    cursor: pointer;
    transition: background 0.15s;
  }
  button.chip.go-inc:hover {
    background: color-mix(in srgb, var(--tone, var(--wf-neutral)) 24%, transparent);
  }
  button.chip.go-inc:focus-visible {
    outline: 2px solid var(--primary-color);
    outline-offset: 2px;
  }
  /* The incident it shows: focused (a ring only from the keyboard) and flashed once. */
  .inc-row:focus {
    outline: none;
  }
  .inc-row:focus-visible {
    outline: 2px solid var(--primary-color);
    outline-offset: 2px;
  }
  .inc-row.flash {
    animation: wf-inc-flash 1.8s ease-out;
  }
  @keyframes wf-inc-flash {
    0%,
    35% {
      background: color-mix(in srgb, var(--tone) 24%, transparent);
      box-shadow: 0 0 0 2px color-mix(in srgb, var(--tone) 55%, transparent);
    }
  }
  @media (prefers-reduced-motion: reduce) {
    .inc-row.flash {
      animation: none;
      box-shadow: 0 0 0 2px color-mix(in srgb, var(--tone) 55%, transparent);
    }
  }
  .wi {
    grid-column: 1 / -1;
    display: flex;
    min-width: 0;
  }
  .wgrid.one {
    grid-template-columns: minmax(0, 520px);
  }

  /* ---------------- certificates table ---------------- */
  .c-summary {
    margin: -4px 0 10px;
    font-size: var(--wf-fs-s);
    color: color-mix(in srgb, var(--tone) 55%, var(--wf-text));
  }
  .ctable {
    display: grid;
    margin: 0 -8px;
  }
  .c-head,
  .ctable .crow {
    display: grid;
    grid-template-columns: minmax(0, 2.4fr) minmax(0, 1.1fr) minmax(0, 1fr) minmax(0, 0.9fr) 32px;
    align-items: center;
    gap: 12px;
  }
  .c-head {
    padding: 6px 8px;
    font-size: var(--wf-fs-xs);
    font-weight: var(--wf-fw-medium);
    color: var(--wf-text2);
    border-bottom: 1px solid var(--wf-divider);
  }
  .ctable .num {
    text-align: end;
  }
  .c-n {
    display: flex;
    align-items: center;
    gap: 10px;
    min-width: 0;
  }
  .c-kind {
    font-size: var(--wf-fs-s);
    color: var(--wf-text2);
  }
  .c-mob {
    display: none;
    font-size: var(--wf-fs-s);
    color: var(--wf-text2);
  }
  .add {
    margin-top: 8px;
  }

  /* ---------------- narrow ---------------- */
  /* 0.7.1 (QA on real HA): an incident's chip and buttons take about 450–610 px; beside them in a panel under about
     960 px the name and summary were squeezed to a word a line. Below that the row's text keeps the width (at least
     about 260 px left for it at 961 px) and the chip and buttons go under it. */
  @container (max-width: 960px) {
    /* Name and summary keep the full width; the incident's chip and buttons wrap below. */
    .att-row.heavy .att-main {
      flex-wrap: wrap;
    }
    .att-row.heavy .att-hit {
      flex-basis: 100%;
      padding-bottom: 2px;
    }
    /* 0.7.1 (owner: straight, nothing overlapping): under the text as one group from its left edge, the same gap
       between each. */
    .att-row.heavy .att-actions {
      width: 100%;
      box-sizing: border-box;
      flex-wrap: wrap;
      justify-content: flex-start;
      column-gap: 8px;
      padding: 0 0 8px 56px;
    }
    /* An open incident likewise: its text keeps the width (it was squeezed beside the buttons); when, the state and
       the buttons under it as one group from its left edge, the same gap between each. */
    .inc-row {
      flex-wrap: wrap;
    }
    .inc-side {
      width: 100%;
      box-sizing: border-box;
      justify-content: flex-start;
      padding-left: 46px;
      margin-left: 0;
    }
  }
  /* 0.7.1 (owner: never a ragged wrap): narrower, when and the state on one line, the buttons on the next (all on
     one line under the text needs about 650 px). */
  @container (max-width: 720px) {
    .inc-side {
      row-gap: 0;
    }
    .inc-side::before {
      content: "";
      flex-basis: 100%;
      order: 1;
    }
    .inc-side > :not(.since):not(.chip) {
      order: 2;
      margin-top: 6px;
    }
  }
  /* Narrower (a tablet, a laptop with the sidebar): the headline keeps its row; search, How it works and the gear share
     the next one. */
  @container (max-width: 900px) {
    .hero-top {
      grid-template-columns: minmax(0, 1fr) auto;
      grid-template-areas: "head head" "tools gear";
    }
    .hero-top:not(:has(> .gear)) {
      grid-template-columns: minmax(0, 1fr);
      grid-template-areas: "head" "tools";
    }
    .hero-tools .search {
      flex: 1 1 auto;
      width: auto;
    }
    .hero-tools.no-search {
      justify-content: flex-start;
    }
  }
  @container (max-width: 640px) {
    .hero-top {
      grid-template-columns: minmax(0, 1fr) auto;
      grid-template-areas: "head gear" "tools tools";
    }
    .hero-top:not(:has(> .gear)) {
      grid-template-columns: minmax(0, 1fr);
      grid-template-areas: "head" "tools";
    }
    .hero-tools .search {
      flex: 1 1 auto;
      width: auto;
    }
    .hero-tools.no-search {
      justify-content: flex-start;
    }
    /* On the headline's first line (20 px, line-height 1.25; 17 px on a phone, below). */
    .gear {
      align-self: start;
      margin-top: calc((20px * 1.25 - 40px) / 2);
    }
  }
  @container (max-width: 540px) {
    .hero {
      padding: 16px;
    }
    .headline {
      font-size: 17px;
    }
    .gear {
      margin-top: calc((17px * 1.25 - 40px) / 2);
    }
    /* 0.7.4: the search and How it works share a phone's line: the search keeps room for its words ("/" needs a
       keyboard, so its hint goes; the shortcut still works with one). */
    .hero-tools {
      gap: 8px;
    }
    .hero-tools .search kbd {
      display: none;
    }
    .pulse:not(.sm) {
      margin: 12px 8px 12px 4px;
    }
    .kpis {
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 8px;
    }
    .kpis.n3,
    .kpis.n4,
    .kpis.n5 {
      grid-template-columns: repeat(2, minmax(0, 1fr));
    }
    /* 0.7.1 (owner: never one alone under a full row): an odd last tile takes the whole row. */
    .kpis > :last-child:nth-child(odd) {
      grid-column: 1 / -1;
    }
    /* 0.7.3: the incident's chip and the row's icon buttons on one line (Acknowledge and Resolve are in Open incidents
       now); the chip wraps whole when it has to (owner: a chip is one line, never a lone arrow under it). */
    .att-row.heavy .att-actions {
      flex-wrap: nowrap;
    }
    .kpi {
      padding: 10px 12px;
    }
    .mt-side .ti {
      display: none;
    }
    /* QA: a narrow row keeps its "since" (under the summary) and its chevron on the row. */
    .att-hit {
      display: grid;
      grid-template-columns: auto minmax(0, 1fr) auto;
      column-gap: 12px;
      row-gap: 2px;
    }
    .att-hit .status-icon {
      grid-row: 1 / span 2;
    }
    .att-hit .att-text {
      grid-column: 2;
      grid-row: 1;
    }
    .att-hit .since {
      grid-column: 2;
      grid-row: 2;
      white-space: normal;
    }
    .att-hit .chev {
      grid-column: 3;
      grid-row: 1 / span 2;
    }
    .c-head {
      display: none;
    }
    .ctable .crow {
      grid-template-columns: minmax(0, 1fr) auto 32px;
      row-gap: 2px;
    }
    .ctable .c-go {
      grid-column: 3;
      grid-row: 1 / span 2;
    }
    .ctable .c-n {
      grid-column: 1;
      grid-row: 1 / span 2;
    }
    .ctable .c-kind,
    .ctable .c-date {
      display: none;
    }
    .ctable .c-mob {
      display: block;
    }
    /* 0.7.1: ↗ as in Needs attention (its words in its tooltip and for screen readers). */
    .inc-side > .go-wf {
      width: 32px;
      min-height: 32px;
      padding: 0;
      border-radius: 50%;
      box-shadow: none;
      color: var(--wf-text2);
    }
    .inc-side > .go-wf .lbl {
      position: absolute;
      width: 1px;
      height: 1px;
      overflow: hidden;
      clip: rect(0 0 0 0);
      white-space: nowrap;
    }
    .dev-list,
    .still {
      margin-left: 8px;
    }
    /* Narrow: the name keeps the width, "since …" / the hint goes under it, Ignore stays on the right. */
    .dev-list li:not(.ghost):not(.grp):not(.more-note):not(.ent) {
      grid-template-columns: 18px minmax(0, 1fr) auto;
      row-gap: 2px;
    }
    .dev-list li:not(.ghost):not(.grp) > .ds {
      grid-column: 2;
      grid-row: 2;
    }
    .dev-list li > watchfor-ignore {
      grid-column: 3;
      grid-row: 1 / span 2;
    }
    /* 0.7.4: a group's devices are one name each (the rule above squeezed it into the icon's 18 px: "Ga ra ge"); its
       count and since go under its name, the chevron stays on the right. */
    .dev-list .grp ul li:not(.ghost):not(.grp):not(.more-note):not(.ent) {
      grid-template-columns: minmax(0, 1fr);
    }
    .dev-list .grp details > summary {
      display: grid;
      grid-template-columns: 18px minmax(0, 1fr) auto;
      column-gap: 8px;
      row-gap: 2px;
    }
    .dev-list .grp summary > .ds {
      grid-column: 2;
      grid-row: 2;
    }
    .dev-list .grp summary > .chev {
      grid-column: 3;
      grid-row: 1;
    }
    .dev-list .grp summary > .gnote {
      grid-column: 2;
      grid-row: 3;
      padding-inline-start: 0;
    }
    /* 0.7.2: an error spike or a stopped app keeps Open app and Ignore side by side. */
    .dev-list li.said:not(.ghost):not(.grp):not(.more-note):not(.ent) {
      grid-template-columns: 18px minmax(0, 1fr) auto auto;
    }
    .dev-list li.said > watchfor-ignore {
      grid-column: 4;
      grid-row: 1;
    }
    .hrow {
      flex-wrap: wrap;
    }
    .h-bars {
      width: 100%;
      padding-left: 48px;
      box-sizing: border-box;
    }
    .mgrid {
      grid-template-columns: repeat(auto-fill, minmax(150px, 1fr));
    }
  }
`;
