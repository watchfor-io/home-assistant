/*
 * QA batch 10 (stage): the Certificates & domains header said "✓ 1 certificate · none expires within 30 days" while a
 * second SSL monitor, with no data yet, was down with an open incident. The header now counts every certificate and
 * domain monitor it lists:
 * - "1 down" first (red, never the check mark) for a dedicated SSL / RDAP monitor that is down;
 * - then what the dated ones say ("1 certificate · none expires within 30 days"), and "reading 2 more from WatchFor";
 * - then the ones with no expiry yet in batch 8's grey words ("no report yet: 1"): grey, never the check mark either,
 *   unless something amber or red already speaks.
 * An HTTP monitor's certificate (not dedicated) is down when its site is, not its certificate: it isn't counted down.
 */
import type { Expiry, UnreportedExpiry } from "./groups";
import type { Strings } from "./i18n";
import { isExpiringSoon } from "./overview";
import { certsTone, type SectionTone } from "./section-tone";
import type { StatusWords } from "./status-words";

export interface CertsHeader {
  tone: SectionTone;
  /** The check mark: only when every listed one has a reading, none is down and none expires soon. */
  ok: boolean;
  text: string;
  down: number;
  noReport: number;
}

/** "No report yet" mid-sentence ("no report yet: 1"); its first letter only (German nouns keep theirs). */
const midSentence = (text: string, lang?: string) => (text ? text.charAt(0).toLocaleLowerCase(lang) + text.slice(1) : text);

export function certsHeader(
  dated: readonly Pick<Expiry, "kind" | "days" | "monitorId" | "dedicated">[],
  waiting: readonly Pick<UnreportedExpiry, "monitorId">[],
  isDown: (monitorId: string | null) => boolean,
  pending: number,
  t: Pick<Strings, "kpiDown" | "certsSummary" | "certsReading">,
  sw: Pick<StatusWords, "noReport">,
  lang?: string,
): CertsHeader {
  const down = dated.filter((e) => e.dedicated && isDown(e.monitorId)).length + waiting.filter((e) => isDown(e.monitorId)).length;
  const noReport = waiting.filter((e) => !isDown(e.monitorId)).length;
  const certs = dated.filter((e) => e.kind === "certificate").length;
  const soon = dated.filter((e) => isExpiringSoon(e.days)).length;
  const parts = [
    down ? t.kpiDown(down) : null,
    dated.length ? t.certsSummary(certs, dated.length - certs, soon) : null,
    pending ? t.certsReading(pending) : null,
    noReport && (dated.length || down) ? `${midSentence(sw.noReport, lang)}: ${noReport}` : null,
  ].filter((x): x is string => !!x);
  // Nothing dated and nothing down: as before ("No report yet", or "reading 2 more from WatchFor").
  const text = parts.length ? parts.join(" · ") : sw.noReport;
  const datedTone = certsTone(dated);
  const tone: SectionTone = down ? "error" : datedTone === "error" || datedTone === "warning" ? datedTone : noReport ? "neutral" : datedTone;
  return { tone, ok: tone === "success", text, down, noReport };
}
