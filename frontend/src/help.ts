/*
 * 0.7.4 (owner): "How it works", a button in the hero (right of the search, left of the gear) that opens "How WatchFor
 * works": the two sides it watches from and who hears it, what the colours mean (the dashboard's own colours and
 * icons), what you can do. On a person's first visit the button has a soft ring until they open it once (Home
 * Assistant's per-user frontend storage, so it follows them to every device). Never opens by itself, no tour.
 * Texts kept apart from i18n.ts (like other-homes.ts); the words the dashboard already has come from there.
 */

import { css, html, nothing, type TemplateResult } from "lit";
import type { Lang, Strings } from "./i18n";
import { icon, ICONS } from "./icons";
import { glue } from "./nbsp";
import type { HomeAssistant } from "./types";

export interface HelpStrings {
  button: string;
  title: string;
  lead: string;
  outTitle: string;
  outText: string;
  outWho: string;
  inTitle: string;
  inText: string;
  inWho: string;
  whoTitle: string;
  /** Where it shows: the dashboard's "Needs attention". */
  whoText: (attention: string) => string;
  whoWho: string;
  coloursTitle: string;
  okText: string;
  checkingText: string;
  attentionText: string;
  down: string;
  downText: string;
  ackedText: string;
  ignored: string;
  ignoredText: string;
  actionsTitle: string;
  ackText: string;
  ignoreText: string;
  dontWatch: string;
  /** Where it comes back: the dashboard's "Ignored & paused". */
  dontWatchText: (where: string) => string;
  gotIt: string;
}

const en: HelpStrings = {
  button: "How it works",
  title: "How WatchFor works",
  lead: "WatchFor watches your home from two sides, and tells the right people.",
  outTitle: "From outside",
  outText: "Home Assistant checks in with WatchFor every minute. If that stops (a power cut, the internet or Home Assistant down), WatchFor still notices.",
  outWho: "checked by WatchFor",
  inTitle: "From inside",
  inText: "Home Assistant checks offline devices, low batteries, backups, Zigbee and disk. You choose what is watched.",
  inWho: "checked by Home Assistant",
  whoTitle: "Who hears it",
  whoText: (att) => `When something is wrong it shows in ${att}. WatchFor tells the people you chose, as urgently as you set.`,
  whoWho: "set in WatchFor",
  coloursTitle: "What the colours mean",
  okText: "Everything works.",
  checkingText: "Just installed or restarted. After a restart it waits up to 15 min for devices to come back.",
  attentionText: "Something is wrong, not critical.",
  down: "Down",
  downText: "Not working, or a critical incident.",
  ackedText: "Someone is on it.",
  ignored: "Ignored",
  ignoredText: "You chose to ignore it for a while, or not to watch it.",
  actionsTitle: "What you can do",
  ackText: "You're on it: reminders and escalations stop. It stays open until it's fixed.",
  ignoreText: "For a while: until it works again, or until its battery is replaced.",
  dontWatch: "Don't watch",
  dontWatchText: (w) => `For good, even while it's OK. Bring it back under ${w}.`,
  gotIt: "Got it",
};

const LANGS: Record<Lang, HelpStrings> = {
  en,
  lt: {
    button: "Kaip tai veikia",
    title: "Kaip veikia WatchFor",
    lead: "WatchFor saugo jūsų namus iš dviejų pusių ir praneša tiems, kam reikia.",
    outTitle: "Iš išorės",
    outText: "Home Assistant kas minutę praneša WatchFor, kad veikia. Jei pranešimai nutrūksta (dingo elektra, internetas ar sustojo Home Assistant), WatchFor vis tiek pastebi.",
    outWho: "tikrina WatchFor",
    inTitle: "Iš vidaus",
    inText: "Home Assistant tikrina įrenginius be ryšio, senkančias baterijas, atsargines kopijas, Zigbee ir diską. Ką stebėti, renkatės jūs.",
    inWho: "tikrina Home Assistant",
    whoTitle: "Kas sužino",
    whoText: (att) => `Kai kas negerai, tai matosi skiltyje „${att}“. WatchFor praneša jūsų pasirinktiems žmonėms ir taip skubiai, kaip nustatėte.`,
    whoWho: "nustatoma WatchFor",
    coloursTitle: "Ką reiškia spalvos",
    okText: "Viskas veikia.",
    checkingText: "Ką tik įdiegta ar paleista iš naujo. Po paleidimo laukiama iki 15 min., kol įrenginiai sugrįš.",
    attentionText: "Kažkas negerai, bet ne kritiškai.",
    down: "Neveikia",
    downText: "Neveikia arba kritinis incidentas.",
    ackedText: "Kažkas jau tuo užsiima.",
    ignored: "Ignoruojama",
    ignoredText: "Nusprendėte kurį laiką to nepaisyti arba nestebėti.",
    actionsTitle: "Ką galite padaryti",
    ackText: "Jūs tuo užsiimate: priminimai ir eskalavimas sustoja. Incidentas lieka atidarytas, kol bus sutvarkytas.",
    ignoreText: "Kurį laiką: kol vėl veiks arba kol pakeisite bateriją.",
    dontWatch: "Nestebėti",
    dontWatchText: (w) => `Visam laikui, net kai viskas gerai. Grąžinti galite skiltyje „${w}“.`,
    gotIt: "Supratau",
  },
  de: {
    button: "So funktioniert’s",
    title: "So funktioniert WatchFor",
    lead: "WatchFor überwacht dein Zuhause von zwei Seiten und sagt es den richtigen Leuten.",
    outTitle: "Von außen",
    outText: "Home Assistant meldet sich jede Minute bei WatchFor. Bleibt das aus (Stromausfall, Internet oder Home Assistant weg), merkt WatchFor es trotzdem.",
    outWho: "prüft WatchFor",
    inTitle: "Von innen",
    inText: "Home Assistant prüft Geräte offline, schwache Batterien, Backups, Zigbee und den Speicher. Was überwacht wird, wählst du.",
    inWho: "prüft Home Assistant",
    whoTitle: "Wer es erfährt",
    whoText: (att) => `Stimmt etwas nicht, steht es unter „${att}“. WatchFor sagt es den Personen, die du gewählt hast, so dringend wie eingestellt.`,
    whoWho: "eingestellt in WatchFor",
    coloursTitle: "Was die Farben bedeuten",
    okText: "Alles funktioniert.",
    checkingText: "Gerade installiert oder neu gestartet. Nach einem Neustart wartet es bis zu 15 Min., bis Geräte zurück sind.",
    attentionText: "Etwas stimmt nicht, aber nicht kritisch.",
    down: "Ausgefallen",
    downText: "Funktioniert nicht, oder ein kritischer Vorfall.",
    ackedText: "Jemand kümmert sich darum.",
    ignored: "Ignoriert",
    ignoredText: "Du hast entschieden, es eine Weile zu ignorieren oder nicht zu überwachen.",
    actionsTitle: "Was du tun kannst",
    ackText: "Du kümmerst dich: Erinnerungen und Eskalationen hören auf. Es bleibt offen, bis es behoben ist.",
    ignoreText: "Für eine Weile: bis es wieder geht oder die Batterie gewechselt ist.",
    dontWatch: "Nicht überwachen",
    dontWatchText: (w) => `Dauerhaft, auch wenn alles OK ist. Zurückholen unter „${w}“.`,
    gotIt: "Verstanden",
  },
  nl: {
    button: "Zo werkt het",
    title: "Zo werkt WatchFor",
    lead: "WatchFor bewaakt je huis van twee kanten en laat het de juiste mensen weten.",
    outTitle: "Van buitenaf",
    outText: "Home Assistant meldt zich elke minuut bij WatchFor. Stopt dat (stroomstoring, internet of Home Assistant weg), dan merkt WatchFor het toch.",
    outWho: "gecontroleerd door WatchFor",
    inTitle: "Van binnenuit",
    inText: "Home Assistant controleert offline apparaten, bijna lege batterijen, back-ups, Zigbee en de schijf. Jij kiest wat er bewaakt wordt.",
    inWho: "gecontroleerd door Home Assistant",
    whoTitle: "Wie het hoort",
    whoText: (att) => `Klopt er iets niet, dan staat het onder ‘${att}’. WatchFor laat het de mensen weten die je koos, zo dringend als je instelde.`,
    whoWho: "ingesteld in WatchFor",
    coloursTitle: "Wat de kleuren betekenen",
    okText: "Alles werkt.",
    checkingText: "Net geïnstalleerd of herstart. Na een herstart wacht het tot 15 min tot apparaten terug zijn.",
    attentionText: "Er klopt iets niet, maar niet kritiek.",
    down: "Uitgevallen",
    downText: "Werkt niet, of een kritiek incident.",
    ackedText: "Iemand is ermee bezig.",
    ignored: "Genegeerd",
    ignoredText: "Je koos ervoor het een tijdje te negeren of niet te bewaken.",
    actionsTitle: "Wat je kunt doen",
    ackText: "Jij pakt het op: herinneringen en escalaties stoppen. Het blijft open tot het is opgelost.",
    ignoreText: "Een tijdje: tot het weer werkt, of tot de batterij is vervangen.",
    dontWatch: "Niet bewaken",
    dontWatchText: (w) => `Voorgoed, ook als alles OK is. Terughalen onder ‘${w}’.`,
    gotIt: "Begrepen",
  },
  fr: {
    button: "Mode d’emploi",
    title: "Comment fonctionne WatchFor",
    lead: "WatchFor surveille votre maison de deux côtés et prévient les bonnes personnes.",
    outTitle: "De l’extérieur",
    outText: "Home Assistant se signale à WatchFor chaque minute. Si cela s’arrête (coupure de courant, d’internet ou Home Assistant arrêté), WatchFor le remarque quand même.",
    outWho: "vérifié par WatchFor",
    inTitle: "De l’intérieur",
    inText: "Home Assistant vérifie les appareils hors ligne, les batteries faibles, les sauvegardes, Zigbee et le disque. Vous choisissez ce qui est surveillé.",
    inWho: "vérifié par Home Assistant",
    whoTitle: "Qui est prévenu",
    whoText: (att) => `Quand quelque chose ne va pas, cela apparaît dans «\u00a0${att}\u00a0». WatchFor prévient les personnes choisies, avec l’urgence que vous avez définie.`,
    whoWho: "réglé dans WatchFor",
    coloursTitle: "Ce que signifient les couleurs",
    okText: "Tout fonctionne.",
    checkingText: "Tout juste installé ou redémarré. Après un redémarrage, il attend jusqu’à 15 min le retour des appareils.",
    attentionText: "Quelque chose ne va pas, sans être critique.",
    down: "En panne",
    downText: "Ne fonctionne pas, ou incident critique.",
    ackedText: "Quelqu’un s’en occupe.",
    ignored: "Ignoré",
    ignoredText: "Vous avez choisi de l’ignorer un moment ou de ne pas le surveiller.",
    actionsTitle: "Ce que vous pouvez faire",
    ackText: "Vous vous en chargez\u00a0: rappels et escalades s’arrêtent. L’incident reste ouvert jusqu’à sa résolution.",
    ignoreText: "Pour un temps\u00a0: jusqu’à ce que ça remarche, ou que la batterie soit remplacée.",
    dontWatch: "Ne pas surveiller",
    dontWatchText: (w) => `Pour de bon, même quand tout va bien. À retrouver sous «\u00a0${w}\u00a0».`,
    gotIt: "Compris",
  },
  pl: {
    button: "Jak to działa",
    title: "Jak działa WatchFor",
    lead: "WatchFor pilnuje twojego domu z dwóch stron i powiadamia właściwe osoby.",
    outTitle: "Z zewnątrz",
    outText: "Home Assistant co minutę zgłasza się do WatchFor. Gdy to ustanie (brak prądu, internetu albo Home Assistant stoi), WatchFor i tak to zauważy.",
    outWho: "sprawdza WatchFor",
    inTitle: "Od środka",
    inText: "Home Assistant sprawdza urządzenia offline, słabe baterie, kopie zapasowe, Zigbee i dysk. To ty wybierasz, co jest obserwowane.",
    inWho: "sprawdza Home Assistant",
    whoTitle: "Kto się dowie",
    whoText: (att) => `Gdy coś jest nie tak, widać to w „${att}”. WatchFor powiadamia wybrane osoby tak pilnie, jak to ustawiono.`,
    whoWho: "ustawiane w WatchFor",
    coloursTitle: "Co znaczą kolory",
    okText: "Wszystko działa.",
    checkingText: "Dopiero zainstalowane lub uruchomione ponownie. Po restarcie czeka do 15 min, aż urządzenia wrócą.",
    attentionText: "Coś jest nie tak, ale nie krytycznie.",
    down: "Nie działa",
    downText: "Nie działa albo krytyczny incydent.",
    ackedText: "Ktoś już się tym zajmuje.",
    ignored: "Ignorowane",
    ignoredText: "Postanowiono to na jakiś czas ignorować albo nie obserwować.",
    actionsTitle: "Co możesz zrobić",
    ackText: "Zajmujesz się tym: przypomnienia i eskalacje ustają. Incydent zostaje otwarty, dopóki nie zostanie naprawiony.",
    ignoreText: "Na jakiś czas: aż znów zadziała albo bateria zostanie wymieniona.",
    dontWatch: "Nie obserwuj",
    dontWatchText: (w) => `Na stałe, nawet gdy wszystko jest OK. Przywrócisz to w „${w}”.`,
    gotIt: "Rozumiem",
  },
  es: {
    button: "Cómo funciona",
    title: "Cómo funciona WatchFor",
    lead: "WatchFor vigila tu casa desde dos lados y avisa a las personas adecuadas.",
    outTitle: "Desde fuera",
    outText: "Home Assistant se reporta a WatchFor cada minuto. Si deja de hacerlo (un corte de luz, sin internet o Home Assistant parado), WatchFor lo nota igualmente.",
    outWho: "lo comprueba WatchFor",
    inTitle: "Desde dentro",
    inText: "Home Assistant comprueba dispositivos sin conexión, baterías bajas, copias de seguridad, Zigbee y el disco. Tú eliges qué se vigila.",
    inWho: "lo comprueba Home Assistant",
    whoTitle: "Quién se entera",
    whoText: (att) => `Cuando algo va mal, aparece en «${att}». WatchFor avisa a las personas que elegiste, con la urgencia que configuraste.`,
    whoWho: "se ajusta en WatchFor",
    coloursTitle: "Qué significan los colores",
    okText: "Todo funciona.",
    checkingText: "Recién instalado o reiniciado. Tras un reinicio espera hasta 15 min a que vuelvan los dispositivos.",
    attentionText: "Algo va mal, pero no es crítico.",
    down: "Caído",
    downText: "No funciona, o un incidente crítico.",
    ackedText: "Alguien se está ocupando.",
    ignored: "Ignorado",
    ignoredText: "Elegiste ignorarlo un tiempo o no vigilarlo.",
    actionsTitle: "Qué puedes hacer",
    ackText: "Te encargas tú: los recordatorios y escalados se detienen. Sigue abierto hasta que se arregle.",
    ignoreText: "Un tiempo: hasta que vuelva a funcionar o se cambie la batería.",
    dontWatch: "No vigilar",
    dontWatchText: (w) => `Para siempre, aunque esté OK. Recupéralo en «${w}».`,
    gotIt: "Entendido",
  },
  pt: {
    button: "Como funciona",
    title: "Como funciona o WatchFor",
    lead: "O WatchFor vigia a sua casa de dois lados e avisa as pessoas certas.",
    outTitle: "De fora",
    outText: "O Home Assistant dá sinal ao WatchFor a cada minuto. Se isso parar (falha de luz, de internet ou o Home Assistant parado), o WatchFor nota na mesma.",
    outWho: "verificado pelo WatchFor",
    inTitle: "De dentro",
    inText: "O Home Assistant verifica dispositivos sem ligação, baterias fracas, cópias de segurança, Zigbee e o disco. A escolha do que é vigiado é sua.",
    inWho: "verificado pelo Home Assistant",
    whoTitle: "Quem fica a saber",
    whoText: (att) => `Quando algo está mal, aparece em «${att}». O WatchFor avisa as pessoas que escolheu, com a urgência que definiu.`,
    whoWho: "definido no WatchFor",
    coloursTitle: "O que significam as cores",
    okText: "Tudo funciona.",
    checkingText: "Acabado de instalar ou reiniciar. Após um reinício espera até 15 min que os dispositivos voltem.",
    attentionText: "Algo está mal, mas não é crítico.",
    down: "Em baixo",
    downText: "Não funciona, ou um incidente crítico.",
    ackedText: "Alguém está a tratar disso.",
    ignored: "Ignorado",
    ignoredText: "Escolheu ignorá-lo durante algum tempo ou não o vigiar.",
    actionsTitle: "O que pode fazer",
    ackText: "Está a tratar disso: lembretes e escalamentos param. Fica aberto até ser resolvido.",
    ignoreText: "Durante algum tempo: até voltar a funcionar ou a bateria ser trocada.",
    dontWatch: "Não vigiar",
    dontWatchText: (w) => `De vez, mesmo quando está OK. Recupere-o em «${w}».`,
    gotIt: "Percebi",
  },
  "pt-BR": {
    button: "Como funciona",
    title: "Como o WatchFor funciona",
    lead: "O WatchFor vigia sua casa de dois lados e avisa as pessoas certas.",
    outTitle: "De fora",
    outText: "O Home Assistant dá sinal ao WatchFor a cada minuto. Se isso parar (queda de energia, de internet ou o Home Assistant parado), o WatchFor percebe mesmo assim.",
    outWho: "verificado pelo WatchFor",
    inTitle: "De dentro",
    inText: "O Home Assistant verifica dispositivos offline, baterias fracas, backups, Zigbee e o disco. Você escolhe o que é vigiado.",
    inWho: "verificado pelo Home Assistant",
    whoTitle: "Quem fica sabendo",
    whoText: (att) => `Quando algo está errado, aparece em “${att}”. O WatchFor avisa as pessoas que você escolheu, com a urgência que você definiu.`,
    whoWho: "definido no WatchFor",
    coloursTitle: "O que as cores significam",
    okText: "Tudo funciona.",
    checkingText: "Acabou de ser instalado ou reiniciado. Depois de reiniciar, espera até 15 min os dispositivos voltarem.",
    attentionText: "Algo está errado, mas não é crítico.",
    down: "Fora do ar",
    downText: "Não funciona, ou um incidente crítico.",
    ackedText: "Alguém já está cuidando disso.",
    ignored: "Ignorado",
    ignoredText: "Você escolheu ignorar por um tempo ou não vigiar.",
    actionsTitle: "O que você pode fazer",
    ackText: "Você está cuidando: lembretes e escalonamentos param. Fica aberto até ser resolvido.",
    ignoreText: "Por um tempo: até voltar a funcionar ou a bateria ser trocada.",
    dontWatch: "Não vigiar",
    dontWatchText: (w) => `De vez, mesmo quando está OK. Traga de volta em “${w}”.`,
    gotIt: "Entendi",
  },
};

export function helpStrings(lang: string): HelpStrings {
  return LANGS[lang as Lang] ?? en;
}

/* ----- first visit: a soft ring until the dialog has been opened once (per Home Assistant user) ----- */

export const HELP_SEEN_KEY = "watchfor_help_seen";
let seen: boolean | null = null;
let loading: Promise<boolean> | null = null;

/** Whether this person opened "How it works" before (true until known: never a ring that blinks away). */
export function helpSeen(): boolean {
  return seen !== false;
}

export function loadHelpSeen(hass: HomeAssistant): Promise<boolean> {
  if (!loading) {
    loading = hass
      .callWS<{ value: unknown }>({ type: "frontend/get_user_data", key: HELP_SEEN_KEY })
      .then((r) => (seen = r?.value === true))
      // Not known (an older Home Assistant, no connection): no ring rather than one that never goes.
      .catch(() => (seen = true));
  }
  return loading;
}

export async function markHelpSeen(hass: HomeAssistant | undefined): Promise<void> {
  if (seen === true) return;
  seen = true;
  try {
    await hass?.callWS({ type: "frontend/set_user_data", key: HELP_SEEN_KEY, value: true });
  } catch {
    /* gone for this page anyway */
  }
}

/** For tests. */
export function resetHelpSeen(): void {
  seen = null;
  loading = null;
}

/* ----- the button and the dialog ----- */

export function helpButton(h: HelpStrings, ring: boolean, open: () => void): TemplateResult {
  return html`<button class="btn outline help-btn ${ring ? "ring" : ""}" type="button" data-help aria-haspopup="dialog" @click=${open}>
    ${icon(ICONS.help)}<span>${h.button}</span>
  </button>`;
}

export interface HelpDialogOpts {
  h: HelpStrings;
  t: Strings;
  /** "Ignored & paused", as the dashboard names it. */
  silencedTitle: string;
  /** The home's page in WatchFor (null: no link). */
  watchforUrl: string | null;
  /** Edit watches (administrators; null for anyone else). */
  editWatches: (() => void) | null;
  close: () => void;
  onClose: () => void;
}

/** The colours, each with the dashboard's own icon and tone. */
function legend(o: HelpDialogOpts): TemplateResult {
  const { h, t } = o;
  const rows: [string, string, string, string][] = [
    ["success", ICONS.ok, t.watchState.ok ?? "OK", h.okText],
    ["neutral", ICONS.pending, t.watchState.unknown ?? "", h.checkingText],
    ["warning", ICONS.warning, t.pulse.warning ?? "", h.attentionText],
    ["error", ICONS.problem, h.down, h.downText],
    ["work", ICONS.incident, t.acknowledged, h.ackedText],
    ["neutral", ICONS.hide, h.ignored, h.ignoredText],
  ];
  return html`<ul class="hw-legend">
    ${rows.map(([tone, ic, label, text]) => html`<li class="hw-chip tone-${tone}"><b>${icon(ic)}<span>${label}</span></b><span>${glue(text)}</span></li>`)}
  </ul>`;
}

export function helpDialog(o: HelpDialogOpts): TemplateResult {
  const { h, t } = o;
  const boxes: [string, string, string, string][] = [
    [ICONS.web, h.outTitle, h.outText, h.outWho],
    [ICONS.ha, h.inTitle, h.inText, h.inWho],
    [ICONS.incident, h.whoTitle, h.whoText(t.needsAttention), h.whoWho],
  ];
  const acts: [string, string][] = [
    [t.acknowledge, h.ackText],
    [t.ignore, h.ignoreText],
    [h.dontWatch, h.dontWatchText(o.silencedTitle)],
  ];
  return html`<dialog class="sil-dlg help-dlg" aria-labelledby="wf-help-dlg" @click=${(e: MouseEvent) => e.target === e.currentTarget && o.close()} @close=${o.onClose}>
    <div class="sd">
      <div class="sd-head">
        <span class="ph-icon" aria-hidden="true">${icon(ICONS.help)}</span>
        <h2 id="wf-help-dlg">${h.title}</h2>
        <button class="icon-btn sd-close" title=${t.close} aria-label=${t.close} @click=${o.close}>${icon(ICONS.close)}</button>
      </div>
      <div class="sd-body hw-body">
        <p class="hw-lead">${h.lead}</p>
        <ol class="hw-flow">
          ${boxes.map(
            ([ic, title, text, who], n) => html`${n ? html`<li class="hw-arrow" aria-hidden="true">${icon(ICONS.chevronRight)}</li>` : nothing}<li class="hw-box">
                <h3>${icon(ic)}<span>${title}</span></h3>
                <p>${text}</p>
                <p class="hw-who">${who}</p>
              </li>`,
          )}
        </ol>
        <h3 class="hw-h">${h.coloursTitle}</h3>
        ${legend(o)}
        <h3 class="hw-h">${h.actionsTitle}</h3>
        <ul class="hw-acts">
          ${acts.map(([title, text]) => html`<li><b>${title}</b><span>${text}</span></li>`)}
        </ul>
      </div>
      <div class="hw-foot">
        ${o.editWatches ? html`<button class="btn outline" type="button" data-hw="edit" @click=${o.editWatches}>${t.editWatches}</button>` : nothing}
        ${o.watchforUrl
          ? html`<a class="btn outline" data-hw="open" href=${o.watchforUrl} target="_blank" rel="noopener noreferrer">${t.openWatchfor}</a>`
          : nothing}
        <button class="btn" type="button" data-hw="ok" @click=${o.close}>${h.gotIt}</button>
      </div>
    </div>
  </dialog>`;
}

export const helpStyles = css`
  /* The hero's button: 40 px like the search and the gear (one centre line), icon and words at every width. */
  .help-btn {
    flex: none;
    height: 40px;
    min-height: 40px;
    padding: 0 16px 0 12px;
    gap: 8px;
    font-size: var(--wf-fs-m, 14px);
    transition: box-shadow 0.2s ease;
  }
  .help-btn .icon {
    width: 18px;
    height: 18px;
  }
  /* A phone: beside the search, a little tighter so the search keeps room for its words. */
  @container (max-width: 540px) {
    .help-btn {
      padding: 0 12px 0 10px;
      gap: 6px;
    }
  }
  /* First visit: a soft ring until it has been opened once. */
  .help-btn.ring {
    box-shadow:
      inset 0 0 0 1px color-mix(in srgb, var(--wf-primary) 55%, transparent),
      0 0 0 4px color-mix(in srgb, var(--wf-primary) 20%, transparent);
  }
  dialog.help-dlg {
    width: var(--wf-dialog-wide);
    max-height: min(90vh, 900px);
  }
  .help-dlg .sd {
    max-height: min(90vh, 900px);
  }
  .help-dlg .sd-head .ph-icon .icon {
    width: 22px;
    height: 22px;
  }
  .hw-body {
    display: grid;
    gap: 12px;
    padding-top: 4px;
  }
  .hw-lead {
    margin: 0;
    color: var(--wf-text2);
    line-height: 1.5;
  }
  .hw-flow {
    display: grid;
    grid-template-columns: minmax(0, 1fr) 24px minmax(0, 1fr) 24px minmax(0, 1fr);
    margin: 0;
    padding: 0;
    list-style: none;
  }
  .hw-box {
    display: flex;
    flex-direction: column;
    gap: 6px;
    padding: 14px;
    border: 1px solid var(--wf-divider);
    border-radius: 14px;
    background: color-mix(in srgb, var(--wf-text) 3%, transparent);
  }
  .hw-box h3 {
    display: flex;
    align-items: center;
    gap: 8px;
    margin: 0;
    font-size: var(--wf-fs-m, 14px);
    font-weight: var(--wf-fw-medium);
  }
  .hw-box h3 .icon {
    width: 18px;
    height: 18px;
    color: var(--wf-text2);
  }
  .hw-box p {
    margin: 0;
    font-size: var(--wf-fs-s);
    line-height: 1.5;
  }
  .hw-box .hw-who {
    margin-top: auto;
    padding-top: 4px;
    font-size: var(--wf-fs-xs);
    color: var(--wf-text2);
  }
  .hw-arrow {
    display: grid;
    place-items: center;
    color: var(--wf-text2);
  }
  .hw-arrow .icon {
    width: 20px;
    height: 20px;
  }
  .hw-h {
    margin: 8px 0 0;
    font-size: var(--wf-fs-m, 14px);
    font-weight: var(--wf-fw-medium);
  }
  .hw-legend,
  .hw-acts {
    display: grid;
    gap: 10px;
    margin: 0;
    padding: 0;
    list-style: none;
  }
  .hw-legend {
    grid-template-columns: repeat(auto-fill, minmax(132px, 1fr));
  }
  .hw-chip {
    display: flex;
    flex-direction: column;
    gap: 4px;
    padding: 10px;
    border-radius: 10px;
    font-size: var(--wf-fs-s);
    line-height: 1.4;
    background: color-mix(in srgb, var(--tone) 12%, transparent);
  }
  .hw-chip b {
    display: flex;
    align-items: center;
    gap: 6px;
    font-weight: var(--wf-fw-medium);
    /* 0.7.5: the Needs attention words' colours (WCAG AA on the chip's wash: 78% read 4.2:1 green, 2.8:1 amber). */
    color: color-mix(in srgb, var(--tone) 62%, var(--wf-text));
  }
  .hw-chip.tone-warning b {
    color: color-mix(in srgb, var(--wf-warn) 55%, var(--wf-text));
  }
  .hw-chip b .icon {
    width: 16px;
    height: 16px;
    color: var(--tone);
  }
  .hw-acts {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
  .hw-acts li {
    display: flex;
    flex-direction: column;
    gap: 3px;
    padding: 10px 12px;
    border: 1px solid var(--wf-divider);
    border-radius: 10px;
    font-size: var(--wf-fs-s);
    line-height: 1.45;
  }
  .hw-acts b {
    font-weight: var(--wf-fw-medium);
  }
  .hw-foot {
    display: flex;
    flex-wrap: wrap;
    justify-content: flex-end;
    gap: 10px;
    padding: 14px 24px 18px;
    border-top: 1px solid var(--wf-divider);
  }
  .hw-foot .btn {
    min-height: 36px;
  }
  /* A phone: a bottom sheet, the three boxes one under the other (arrows down), two colours a row, one action a row. */
  @media (max-width: 520px) {
    dialog.help-dlg {
      inset: auto 0 0 0;
      margin: auto 0 0;
      width: 100vw;
      max-width: 100vw;
      height: auto;
      max-height: 92vh;
      border-radius: var(--ha-dialog-border-radius, 24px) var(--ha-dialog-border-radius, 24px) 0 0;
    }
    .help-dlg .sd {
      max-height: 92vh;
    }
    .hw-flow {
      grid-template-columns: minmax(0, 1fr);
      gap: 4px;
    }
    .hw-arrow {
      height: 20px;
    }
    .hw-arrow .icon {
      transform: rotate(90deg);
    }
    .hw-legend {
      grid-template-columns: repeat(2, minmax(0, 1fr));
    }
    .hw-acts {
      grid-template-columns: minmax(0, 1fr);
    }
    .hw-foot {
      padding: 12px 16px 16px;
    }
  }
`;
