/*
 * Card texts for a WatchFor server's charts (integration 0.7.1). The metric names, "peak … at …" and "Disk" come
 * from host-i18n.ts, so both host dialogs say them the same way. Kept apart from i18n.ts (like cant-check-i18n.ts);
 * every language says everything (the type requires it).
 */

import { clockOr } from "./format";
import { gluedOnce } from "./nbsp";

export interface ServerStrings {
  /** The charts' heading for the range shown. */
  last24h: string;
  last7d: string;
  /** The range toggle's name and its two buttons (also the captions' "24 h · peak …"). */
  rangeLabel: string;
  r24h: string;
  r7d: string;
  load: string;
  network: string;
  /** A metric with nothing in the range shown. */
  noData: string;
  /** A metric this agent doesn't send (an older version). */
  notSent(version: string | null): string;
  /** CPU's foot: the I/O wait's peak. */
  iowait(value: string, time: string): string;
  swap(size: string): string;
  noSwap: string;
  /** Load's foot: what the number is. */
  loadHint: string;
  /** Network: received and sent. */
  inOut(inRate: string, outRate: string): string;
  /** A bucket's tooltip: CPU's I/O wait beside its use. */
  tipIowait(value: string): string;
  /** A bucket's tooltip, from a WatchFor that sends each bucket's highest sample: its average and its highest. */
  tipAvg(value: string): string;
  tipHighest(value: string): string;
  tipNoData: string;
  offlineSince(time: string): string;
  offline: string;
  noDataYet: string;
  loadError: string;
  retry: string;
  /** 0.7.3: still loading, a short wait (counting down; read again by itself): why, in plain words. */
  rateLimited(seconds: number): string;
  almostFull: string;
  adminsOnly: string;
  loading: string;
}

const en: ServerStrings = {
  last24h: "Last 24 hours",
  last7d: "Last 7 days",
  rangeLabel: "Time range",
  r24h: "24 h",
  r7d: "7 d",
  load: "Load",
  network: "Network",
  noData: "Nothing reported in this time",
  notSent: (v) => (v ? `Not sent by this agent (${v}); a newer agent sends it` : "Not sent by this agent version; a newer one sends it"),
  iowait: (v, t) => `I/O wait peak ${v} at ${t}`,
  swap: (s) => `swap: ${s} used`,
  noSwap: "no swap used",
  loadHint: "average over 1 minute",
  inOut: (i, o) => `in ${i} · out ${o}`,
  tipIowait: (v) => `I/O wait ${v}`,
  tipAvg: (v) => `average ${v}`,
  tipHighest: (v) => `highest ${v}`,
  tipNoData: "no data",
  offlineSince: (t) => `Offline since ${t}. These are its last values.`,
  offline: "Offline. These are its last values.",
  noDataYet: "No data from this server yet. Its charts appear a few minutes after its agent first reports.",
  loadError: "Couldn't read the charts from WatchFor just now.",
  retry: "Try again",
  rateLimited: (n) => `WatchFor is loading a lot at once. The charts follow in ${n} s.`,
  almostFull: "Almost full",
  adminsOnly: "Only Home Assistant administrators can see this organization's WatchFor servers here.",
  loading: "Reading the charts…",
};

const lt: ServerStrings = {
  last24h: "Paskutinės 24 valandos",
  last7d: "Paskutinės 7 dienos",
  rangeLabel: "Laikotarpis",
  r24h: "24 val.",
  r7d: "7 d.",
  load: "Apkrova",
  network: "Tinklas",
  noData: "Per šį laiką duomenų nėra",
  notSent: (v) => (v ? `Šis agentas (${v}) jo nesiunčia; naujesnis siunčia` : "Ši agento versija jo nesiunčia; naujesnė siunčia"),
  iowait: (v, t) => `I/O laukimas daugiausia ${v} ${t}`,
  swap: (s) => `sukeitimų sritis: naudojama ${s}`,
  noSwap: "sukeitimų sritis nenaudojama",
  loadHint: "1 minutės vidurkis",
  inOut: (i, o) => `gaunama ${i} · siunčiama ${o}`,
  tipIowait: (v) => `I/O laukimas ${v}`,
  tipAvg: (v) => `vidutiniškai ${v}`,
  tipHighest: (v) => `daugiausia ${v}`,
  tipNoData: "duomenų nėra",
  offlineSince: (t) => `Atsijungęs nuo ${t}. Rodomos paskutinės jo reikšmės.`,
  offline: "Atsijungęs. Rodomos paskutinės jo reikšmės.",
  noDataYet: "Iš šio serverio duomenų dar nėra. Grafikai atsiras praėjus kelioms minutėms po pirmosios agento ataskaitos.",
  loadError: "Šiuo metu nepavyko gauti grafikų iš WatchFor.",
  retry: "Bandyti dar kartą",
  rateLimited: (n) => `WatchFor vienu metu įkelia daug duomenų. Grafikai atsiras po ${n} s.`,
  almostFull: "Beveik pilnas",
  adminsOnly: "Šios organizacijos WatchFor serverius čia mato tik Home Assistant administratoriai.",
  loading: "Skaitomi grafikai…",
};

const de: ServerStrings = {
  last24h: "Letzte 24 Stunden",
  last7d: "Letzte 7 Tage",
  rangeLabel: "Zeitraum",
  r24h: "24 Std.",
  r7d: "7 Tage",
  load: "Last",
  network: "Netzwerk",
  noData: "In diesem Zeitraum nichts gemeldet",
  notSent: (v) => (v ? `Von diesem Agent (${v}) nicht gesendet; ein neuerer sendet es` : "Von dieser Agent-Version nicht gesendet; eine neuere sendet es"),
  iowait: (v, t) => `I/O-Wartezeit Spitze ${v} ${clockOr(t, "um", "am")}`,
  swap: (s) => `Swap: ${s} belegt`,
  noSwap: "kein Swap belegt",
  loadHint: "Mittel über 1 Minute",
  inOut: (i, o) => `ein ${i} · aus ${o}`,
  tipIowait: (v) => `I/O-Wartezeit ${v}`,
  tipAvg: (v) => `Mittel ${v}`,
  tipHighest: (v) => `Spitze ${v}`,
  tipNoData: "keine Daten",
  offlineSince: (t) => `Offline seit ${t}. Das sind seine letzten Werte.`,
  offline: "Offline. Das sind seine letzten Werte.",
  noDataYet: "Von diesem Server gibt es noch keine Daten. Die Diagramme erscheinen einige Minuten nach der ersten Meldung seines Agents.",
  loadError: "Die Diagramme konnten gerade nicht aus WatchFor gelesen werden.",
  retry: "Erneut versuchen",
  rateLimited: (n) => `WatchFor lädt gerade viel auf einmal. Die Diagramme folgen in ${n} s.`,
  almostFull: "Fast voll",
  adminsOnly: "Nur Home-Assistant-Administratoren sehen hier die WatchFor-Server dieser Organisation.",
  loading: "Diagramme werden gelesen…",
};

const nl: ServerStrings = {
  last24h: "Afgelopen 24 uur",
  last7d: "Afgelopen 7 dagen",
  rangeLabel: "Periode",
  r24h: "24 u",
  r7d: "7 d",
  load: "Belasting",
  network: "Netwerk",
  noData: "Niets gemeld in deze periode",
  notSent: (v) => (v ? `Niet verstuurd door deze agent (${v}); een nieuwere doet het wel` : "Niet verstuurd door deze agentversie; een nieuwere doet het wel"),
  iowait: (v, t) => `I/O-wachttijd piek ${v} ${clockOr(t, "om", "op")}`,
  swap: (s) => `swap: ${s} in gebruik`,
  noSwap: "geen swap in gebruik",
  loadHint: "gemiddelde over 1 minuut",
  inOut: (i, o) => `in ${i} · uit ${o}`,
  tipIowait: (v) => `I/O-wachttijd ${v}`,
  tipAvg: (v) => `gemiddeld ${v}`,
  tipHighest: (v) => `piek ${v}`,
  tipNoData: "geen gegevens",
  offlineSince: (t) => `Offline sinds ${t}. Dit zijn de laatste waarden.`,
  offline: "Offline. Dit zijn de laatste waarden.",
  noDataYet: "Nog geen gegevens van deze server. De grafieken verschijnen een paar minuten nadat de agent voor het eerst rapporteert.",
  loadError: "De grafieken konden nu niet uit WatchFor worden gelezen.",
  retry: "Opnieuw proberen",
  rateLimited: (n) => `WatchFor laadt nu veel tegelijk. De grafieken volgen over ${n} s.`,
  almostFull: "Bijna vol",
  adminsOnly: "Alleen Home Assistant-beheerders zien hier de WatchFor-servers van deze organisatie.",
  loading: "Grafieken worden gelezen…",
};

const fr: ServerStrings = {
  last24h: "Dernières 24 heures",
  last7d: "7 derniers jours",
  rangeLabel: "Période",
  r24h: "24 h",
  r7d: "7 j",
  load: "Charge",
  network: "Réseau",
  noData: "Rien de reçu sur cette période",
  notSent: (v) => (v ? `Non envoyé par cet agent (${v}) ; un agent plus récent l'envoie` : "Non envoyé par cette version de l'agent ; une plus récente l'envoie"),
  iowait: (v, t) => `attente E/S : pic ${v} ${clockOr(t, "à", "le")}`,
  swap: (s) => `swap : ${s} utilisés`,
  noSwap: "swap inutilisé",
  loadHint: "moyenne sur 1 minute",
  inOut: (i, o) => `entrant ${i} · sortant ${o}`,
  tipIowait: (v) => `attente E/S ${v}`,
  tipAvg: (v) => `moyenne ${v}`,
  tipHighest: (v) => `pic ${v}`,
  tipNoData: "pas de données",
  offlineSince: (t) => `Hors ligne depuis ${t}. Voici ses dernières valeurs.`,
  offline: "Hors ligne. Voici ses dernières valeurs.",
  noDataYet: "Pas encore de données de ce serveur. Ses graphiques apparaissent quelques minutes après le premier envoi de son agent.",
  loadError: "Impossible de lire les graphiques depuis WatchFor pour le moment.",
  retry: "Réessayer",
  rateLimited: (n) => `WatchFor charge beaucoup de données à la fois. Les graphiques arrivent dans ${n} s.`,
  almostFull: "Presque plein",
  adminsOnly: "Seuls les administrateurs de Home Assistant voient ici les serveurs WatchFor de cette organisation.",
  loading: "Lecture des graphiques…",
};

const pl: ServerStrings = {
  last24h: "Ostatnie 24 godziny",
  last7d: "Ostatnie 7 dni",
  rangeLabel: "Zakres",
  r24h: "24 godz.",
  r7d: "7 dni",
  load: "Obciążenie",
  network: "Sieć",
  noData: "Brak danych w tym okresie",
  notSent: (v) => (v ? `Ten agent (${v}) tego nie wysyła; nowszy wysyła` : "Ta wersja agenta tego nie wysyła; nowsza wysyła"),
  iowait: (v, t) => `oczekiwanie na I/O: szczyt ${v} ${clockOr(t, "o", "")}`,
  swap: (s) => `swap: zajęte ${s}`,
  noSwap: "swap nieużywany",
  loadHint: "średnia z 1 minuty",
  inOut: (i, o) => `przychodzące ${i} · wychodzące ${o}`,
  tipIowait: (v) => `oczekiwanie na I/O ${v}`,
  tipAvg: (v) => `średnio ${v}`,
  tipHighest: (v) => `szczyt ${v}`,
  tipNoData: "brak danych",
  offlineSince: (t) => `Offline od ${t}. To jego ostatnie wartości.`,
  offline: "Offline. To jego ostatnie wartości.",
  noDataYet: "Brak jeszcze danych z tego serwera. Wykresy pojawią się kilka minut po pierwszym raporcie agenta.",
  loadError: "Nie udało się teraz odczytać wykresów z WatchFor.",
  retry: "Spróbuj ponownie",
  rateLimited: (n) => `WatchFor wczytuje teraz dużo naraz. Wykresy pojawią się za ${n} s.`,
  almostFull: "Prawie pełny",
  adminsOnly: "Tylko administratorzy Home Assistant widzą tu serwery WatchFor tej organizacji.",
  loading: "Odczytywanie wykresów…",
};

const es: ServerStrings = {
  last24h: "Últimas 24 horas",
  last7d: "Últimos 7 días",
  rangeLabel: "Periodo",
  r24h: "24 h",
  r7d: "7 d",
  load: "Carga",
  network: "Red",
  noData: "Nada recibido en este periodo",
  notSent: (v) => (v ? `Este agente (${v}) no lo envía; uno más reciente sí` : "Esta versión del agente no lo envía; una más reciente sí"),
  iowait: (v, t) => `espera de E/S: pico ${v} ${clockOr(t, "a las", "el")}`,
  swap: (s) => `swap: ${s} en uso`,
  noSwap: "sin swap en uso",
  loadHint: "media de 1 minuto",
  inOut: (i, o) => `entrada ${i} · salida ${o}`,
  tipIowait: (v) => `espera de E/S ${v}`,
  tipAvg: (v) => `media ${v}`,
  tipHighest: (v) => `pico ${v}`,
  tipNoData: "sin datos",
  offlineSince: (t) => `Sin conexión desde ${t}. Estos son sus últimos valores.`,
  offline: "Sin conexión. Estos son sus últimos valores.",
  noDataYet: "Aún no hay datos de este servidor. Sus gráficos aparecen unos minutos después del primer informe de su agente.",
  loadError: "No se pudieron leer los gráficos de WatchFor en este momento.",
  retry: "Reintentar",
  rateLimited: (n) => `WatchFor está cargando muchos datos a la vez. Los gráficos llegan en ${n} s.`,
  almostFull: "Casi lleno",
  adminsOnly: "Solo los administradores de Home Assistant ven aquí los servidores de WatchFor de esta organización.",
  loading: "Leyendo los gráficos…",
};

const pt: ServerStrings = {
  last24h: "Últimas 24 horas",
  last7d: "Últimos 7 dias",
  rangeLabel: "Período",
  r24h: "24 h",
  r7d: "7 d",
  load: "Carga",
  network: "Rede",
  noData: "Nada recebido neste período",
  notSent: (v) => (v ? `Este agente (${v}) não o envia; um mais recente envia` : "Esta versão do agente não o envia; uma mais recente envia"),
  iowait: (v, t) => `espera de E/S: pico ${v} ${clockOr(t, "às", "a")}`,
  swap: (s) => `swap: ${s} em uso`,
  noSwap: "swap sem uso",
  loadHint: "média de 1 minuto",
  inOut: (i, o) => `entrada ${i} · saída ${o}`,
  tipIowait: (v) => `espera de E/S ${v}`,
  tipAvg: (v) => `média ${v}`,
  tipHighest: (v) => `pico ${v}`,
  tipNoData: "sem dados",
  offlineSince: (t) => `Offline desde ${t}. Estes são os últimos valores.`,
  offline: "Offline. Estes são os últimos valores.",
  noDataYet: "Ainda não há dados deste servidor. Os gráficos aparecem alguns minutos depois do primeiro relatório do agente.",
  loadError: "Não foi possível ler os gráficos do WatchFor agora.",
  retry: "Tentar novamente",
  rateLimited: (n) => `O WatchFor está a carregar muitos dados ao mesmo tempo. Os gráficos aparecem dentro de ${n} s.`,
  almostFull: "Quase cheio",
  adminsOnly: "Só os administradores do Home Assistant veem aqui os servidores do WatchFor desta organização.",
  loading: "A ler os gráficos…",
};

const ptBR: ServerStrings = {
  ...pt,
  iowait: (v, t) => `espera de E/S: pico ${v} ${clockOr(t, "às", "em")}`,
  rateLimited: (n) => `O WatchFor está carregando muitos dados ao mesmo tempo. Os gráficos aparecem em ${n} s.`,
  retry: "Tentar de novo",
  loading: "Lendo os gráficos…",
  noDataYet: "Ainda não há dados deste servidor. Os gráficos aparecem alguns minutos depois do primeiro relatório do agente.",
};

export const SERVER_LANGS: Record<string, ServerStrings> = { en, lt, de, nl, fr, pl, es, pt, "pt-BR": ptBR };

/** The texts in `language` (its base language, else English). */

const glued = gluedOnce<ServerStrings>();
export function serverStrings(language: string | undefined): ServerStrings {
  const code = (language ?? "en").toLowerCase();
  const exact = Object.keys(SERVER_LANGS).find((k) => k.toLowerCase() === code);
  return glued(SERVER_LANGS[exact ?? code.split("-")[0] ?? "en"] ?? en);
}
